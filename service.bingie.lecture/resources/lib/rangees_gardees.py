# -*- coding: utf-8 -*-
"""Garde une copie des rangees de l'accueil pour le demarrage suivant (2026-12-26) ; rangees.py la rend.

Seulement les rangees de TMDb Helper et le Spotlight, jamais une liste tiree au sort. Une a la fois, l'accueil au repos depuis un
moment : chaque copie redemande la rangee a TMDb Helper. Le skin sait qu'une rangee a sa copie par Skin.String(Bingie.Rangee.<numero>).
"""
import json
import os
import re
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET

import xbmc
import xbmcaddon
import xbmcvfs

from rangees import signature as signer

from . import conversion
from .accueil import CALME, FABRIQUE, PRET, signature as etat_fichier
from .commun import ID, coche, journal, rpc

AIDE = "plugin://plugin.video.themoviedb.helper"
DRAPEAU, SPOTLIGHT, VARIABLES = "Bingie.Rangee.%s", "1508", "RangeeGardee"
REPOS = "System.IdleTime(15) + !String.IsEmpty(Window(Home).Property(Bingie.Frais))"
AGE, ECART, ECHEC = 6 * 3600, 10, 900        # copie refaite ; secondes entre deux ; nouvel essai
RECHARGEMENT = "Window(Home).Property(TMDbHelper.Widgets.Reload)"
HASARD = re.compile(r"(?i)random|info=(trakt|sync)_because")      # listes tirees au sort : la vraie serait toujours autre
SUIVIE = re.compile(r"[?&]info=(trakt|sync)_")          # listes du compte : TMDb Helper les nomme des deux facons
VARIABLE, EXPRESSION = re.compile(r"\$VAR\[(\w+)\]"), re.compile(r"\$EXP\[(\w+)\]")
CACHES = {"ideas": "playcount", "ideas_shows": "watchedepisodes"}      # comme $VAR[HideSeen] et $VAR[HideSeenShows]
EXCLURE = "&exclude_key=%s&exclude_value=1&exclude_operator=ge"
# le Spotlight d'origine montre les tendances ($VAR[DefSpotlightWidgetContent]) ; ses autres choix sont tires au sort, rien a garder
TENDANCES = ("!Library.HasContent(Movies) + !Library.HasContent(TVShows) + ![System.HasAddon(script.module.tmdbhelper.sync.trakt) + "
             "[Skin.HasSetting(TraktConnected) | !String.IsEmpty(Window(Home).Property(TMDbHelper.TraktIsAuth))]]")
SECRET = re.compile(r"(?i)(token|api_?key|client_(id|secret)|signature|password)(%3d|=)")
CHAMPS = ["title", "plot", "tagline", "genre", "year", "rating", "votes", "runtime", "mpaa", "premiered", "firstaired", "art", "uniqueid",
          "imdbnumber", "season", "episode", "showtitle", "playcount", "lastplayed", "resume", "director", "writer", "studio", "country",
          "trailer", "userrating", "customproperties"]


def image(adresse):
    """« image://https%3a%2f%2f.../ » : l'adresse d'origine, celle que TMDb Helper avait donnee"""
    if adresse.startswith("image://") and "@" not in adresse:
        return urllib.parse.unquote(adresse[8:].rstrip("/"))
    return adresse


def adresses_du_skin(dossier):
    """({variable: [(condition, valeur)]}, {expression: condition}, numeros). L'accueil d'origine donne « $VAR[DefWidgetContent] » : le skin
    choisit l'adresse d'apres la bibliotheque et Trakt. On lit ses propres fichiers, pour ne jamais en differer. Les numeros sont ceux
    qu'il sait montrer (IncludesRangees.xml) : aucun avec un Bingie Plus plus ancien"""
    def lire(nom, genre):
        return ET.parse(os.path.join(dossier, "1080i", nom)).getroot().iter(genre)
    try:
        numeros = {v.get("name", "")[len(VARIABLES):] for v in lire("IncludesRangees.xml", "variable") if v.get("name", "").startswith(VARIABLES)}
    except FileNotFoundError:
        return {}, {}, set()
    variables = {v.get("name"): [(x.get("condition", ""), x.text or "") for x in v.findall("value")] for v in lire("IncludesPaths.xml", "variable")}
    return variables, {e.get("name"): e.text or "" for e in lire("Includes.xml", "expression")}, numeros


def rangees_du_fichier(chemin, profil, numeros):
    """{numero: (adresse, sorte)} de l'accueil fabrique ; celui du profil passe avant l'accueil commun"""
    trouvees = {}
    racine = ET.parse(chemin).getroot()
    for nom in ("skinshortcuts-template-Widgets-%s" % profil, "skinshortcuts-template-Widgets"):
        for bloc in racine.iter("include"):
            if bloc.get("name") != nom:
                continue
            for rangee in bloc.iter("include"):
                p = {x.get("name"): x.get("value") if x.get("value") is not None else (x.text or "") for x in rangee.findall("param")}
                numero = p.get("widgetid", "")
                if numero in numeros and p.get("widgetPath") and p.get("widgetSortBy") != "random":
                    trouvees.setdefault(numero, (p["widgetPath"], p.get("contentStyle", "")))
        if trouvees:
            break
    return trouvees


class RangeesGardees:
    def __init__(self, reglages, dossier):
        self.reglages, self.dossier = reglages, os.path.join(dossier, "rangees")
        self.skin = xbmcvfs.translatePath("special://home/addons/%s/" % conversion.NEUF)
        self.vu, self.fichier, self.variables, self.expressions, self.numeros = None, {}, {}, {}, set()
        self.essais, self.prochain, self.fil, self.suivi = {}, 0.0, None, {}
        self.verifie, self.rechargement = False, None
        self.verrou, self.generation = threading.RLock(), 0       # generation : change quand les copies demandees avant ne valent plus rien

    # ------------------------------------------------------------------ rangees a garder

    def rangees(self):
        chemin = os.path.join(self.skin, FABRIQUE)
        etat = etat_fichier(chemin)
        if etat is None:
            return None                         # accueil en cours de fabrication : ne rien effacer
        if etat != self.vu:
            try:
                self.variables, self.expressions, numeros = adresses_du_skin(self.skin)
                self.fichier, self.numeros = rangees_du_fichier(chemin, xbmc.getInfoLabel("System.ProfileName"), numeros), numeros
                self.vu = etat
            except (OSError, ET.ParseError):
                return None
        if not self.numeros:
            return {}                           # ce skin ne montre pas les copies
        cacher = xbmc.getCondVisibility("Skin.HasSetting(HideSeenTMDb)")
        voulues = {SPOTLIGHT: xbmc.getInfoLabel("Skin.String(spotlighthome.path)")}
        if not voulues[SPOTLIGHT] and xbmc.getCondVisibility(TENDANCES):
            voulues[SPOTLIGHT] = AIDE + "/?info=trending_day&tmdb_type=movie&widget=true" + (EXCLURE % "playcount" if cacher else "")
        if coche("DisableSpotlightContent"):
            del voulues[SPOTLIGHT]              # eteint : le skin ne la demanderait jamais, et le demarrage l'attendrait
        for numero, (adresse, sorte) in self.fichier.items():
            if cacher:
                adresse += EXCLURE % CACHES[sorte] if sorte in CACHES else ""
            voulues[numero] = self.traduire(adresse)
        # une adresse que le skin calcule encore ($INFO...) n'est pas la notre a refaire ; seul le signal de rechargement est connu
        return {n: a for n, a in voulues.items()
                if a.startswith(AIDE) and not HASARD.search(a) and "$" not in re.sub(r"reload=[^&]*", "", a)}

    def traduire(self, adresse):
        """L'adresse que le skin montre en ce moment pour « $VAR[...] » ; une variable inconnue reste, et la rangee n'est pas gardee"""
        if not VARIABLE.search(adresse):
            return adresse
        for _ in range(5):                      # une variable peut en contenir une autre
            adresse = VARIABLE.sub(self.valeur, adresse)
        return "&".join(p for p in adresse.split("&") if not p.startswith("reload="))

    def valeur(self, m):
        for condition, valeur in self.variables.get(m.group(1), [("", m.group(0))]):
            for _ in range(5):
                condition = EXPRESSION.sub(lambda e: "[%s]" % self.expressions.get(e.group(1), "false"), condition)
            if not condition or xbmc.getCondVisibility(condition):
                return valeur
        return ""

    def chemin(self, numero):
        return os.path.join(self.dossier, "%s.json" % numero)

    def copie(self, numero):
        """(date, signature, rechargement) d'une copie, sans la relire a chaque passage"""
        if numero not in self.suivi:
            try:
                with open(self.chemin(numero), encoding="utf-8") as f:
                    c = json.load(f)
                self.suivi[numero] = (float(c["date"]), c["signature"], c.get("rechargement", ""))
            except (OSError, ValueError, KeyError, TypeError):
                self.suivi[numero] = None
        return self.suivi[numero]

    def a_refaire(self, voulues):
        maintenant = time.time()
        rechargement = xbmc.getInfoLabel(RECHARGEMENT)
        for numero, adresse in voulues.items():
            c = self.copie(numero)
            if c and c[1] == signer(adresse) and 0 <= maintenant - c[0] < AGE and not (SUIVIE.search(adresse) and c[2] != rechargement):
                continue
            if maintenant >= self.essais.get(numero, 0):
                return numero, adresse, rechargement
        return None

    # ------------------------------------------------------------------ boucle du service

    def premiere_fois(self):
        """Aucune copie a rendre : l'accueil a deja ses vraies rangees, rien a attendre"""
        self.verifie = True
        try:
            aucune = not any(n.endswith(".json") for n in os.listdir(self.dossier))
        except OSError:
            aucune = True
        if aucune:
            xbmc.executebuiltin("SetProperty(Bingie.Frais,1,Home)")

    def perimer(self):
        """Film ou episode vu : les copies des listes Trakt (a suivre, reprendre) sont fausses tout de suite. Kodi peut etre ferme avant
        qu'elles soient refaites : mieux vaut aucune copie au demarrage suivant"""
        avant, self.rechargement = self.rechargement, xbmc.getInfoLabel(RECHARGEMENT)
        if avant in (None, self.rechargement):
            return
        self.perdre()                           # une demande partie avant le visionnage rendrait la rangee d'avant
        if not xbmc.getInfoLabel("Window(Home).Property(Bingie.Frais)"):
            return
        for numero, adresse in (self.rangees() or {}).items():
            if SUIVIE.search(adresse) and self.copie(numero):
                self.oublier(numero)

    def perdre(self):
        with self.verrou:
            self.generation += 1

    def oublier_tout(self):
        """Option eteinte, compte Trakt deconnecte ou change : les copies partent, et celle qui est en route n'arrivera pas"""
        self.perdre()
        self.nettoyer({})

    def surveiller(self):
        if not self.verifie:
            self.premiere_fois()
        self.perimer()
        if self.fil and self.fil.is_alive() or time.monotonic() < self.prochain:
            return
        if xbmc.getSkinDir() != conversion.NEUF or not xbmc.getCondVisibility("%s + %s + %s" % (PRET, CALME, REPOS)):
            return
        self.prochain = time.monotonic() + ECART
        if not self.reglages.rangees_actif:
            self.nettoyer({})
            return
        voulues = self.rangees()
        if voulues is None:
            return
        self.nettoyer(voulues)
        travail = self.a_refaire(voulues)
        if travail:
            self.fil = threading.Thread(target=self.garder, args=travail + (self.generation,), daemon=True)
            self.fil.start()

    def reglage_change(self):
        """Option eteinte : les copies partent tout de suite, sinon le demarrage suivant les montrerait encore une fois"""
        if not self.reglages.rangees_actif:
            self.oublier_tout()

    def nettoyer(self, voulues):
        """Rangee retiree ou changee : plus de copie"""
        try:
            presentes = [n[:-5] for n in os.listdir(self.dossier) if n.endswith(".json")]
        except OSError:
            return
        for numero in presentes:
            c = self.copie(numero)
            if numero not in voulues or not c or c[1] != signer(voulues[numero]):
                self.oublier(numero)

    def oublier(self, numero):
        with self.verrou:
            self.suivi.pop(numero, None)
            try:
                os.remove(self.chemin(numero))
            except OSError:
                pass
            if xbmc.getInfoLabel("Skin.String(%s)" % (DRAPEAU % numero)):
                xbmc.executebuiltin("Skin.Reset(%s)" % (DRAPEAU % numero))

    def garder(self, numero, adresse, rechargement, generation):
        try:
            r = rpc("Files.GetDirectory", directory=adresse, media="video", properties=CHAMPS, limits={"start": 0, "end": self.limite(numero)})
            elements = (r or {}).get("files")
            if r is None or elements is None:           # TMDb Helper n'a pas repondu : la copie d'avant reste
                self.essais[numero] = time.time() + ECHEC
                journal("rangee %s : pas de reponse, copie remise a plus tard" % numero)
                return
            if not elements:
                self.oublier(numero)
                self.essais[numero] = time.time() + ECHEC
                return
            for e in elements:
                e["art"] = {k: image(v) for k, v in (e.get("art") or {}).items()}
            texte = json.dumps({"signature": signer(adresse), "date": time.time(), "rechargement": rechargement,
                                "contenu": self.contenu(elements), "elements": elements}, ensure_ascii=False)
            if SECRET.search(texte):                    # jamais une cle ni un jeton dans nos fichiers
                self.oublier(numero)
                self.essais[numero] = time.time() + 86400
                journal("rangee %s non gardee : elle porte une cle ou un jeton" % numero)
                return
            with self.verrou:
                if generation != self.generation or not self.reglages.rangees_actif:
                    return                              # film vu, option eteinte ou compte change pendant la demande
                os.makedirs(self.dossier, exist_ok=True)
                with open(self.chemin(numero) + ".tmp", "w", encoding="utf-8") as f:
                    f.write(texte)
                os.replace(self.chemin(numero) + ".tmp", self.chemin(numero))
                self.suivi.pop(numero, None)
                self.essais.pop(numero, None)
                if not xbmc.getInfoLabel("Skin.String(%s)" % (DRAPEAU % numero)):
                    xbmc.executebuiltin("Skin.SetString(%s,1)" % (DRAPEAU % numero))
        except Exception as e:
            self.essais[numero] = time.time() + ECHEC
            journal("rangee %s non gardee : %s" % (numero, type(e).__name__), xbmc.LOGWARNING)

    @staticmethod
    def limite(numero):
        if numero == SPOTLIGHT:
            return 1                # il n'en montre qu'un
        voulue = xbmc.getInfoLabel("Skin.String(WidgetsGlobalLimit)").strip()
        return min(int(voulue), 100) if voulue.isdigit() and int(voulue) else 25

    @staticmethod
    def contenu(elements):
        sortes = {e.get("type") for e in elements} - {None, "", "unknown"}
        return {"movie": "movies", "tvshow": "tvshows", "episode": "episodes", "season": "seasons"}.get(sortes.pop(), "") if len(sortes) == 1 else "videos"
