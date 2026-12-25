# -*- coding: utf-8 -*-
"""Bouton « Passer l'intro » et « Passer le resume » (2026-12-25).

Les minutages viennent de TheIntroDB (https://theintrodb.org), une base ouverte remplie par ses utilisateurs. Elle recoit le numero de
la serie, la saison, l'episode et la duree de la video : l'option est donc ETEINTE d'origine. Une demande par episode, gardee sur le
disque. Idee vue chez Unrefundable (kdmm) et im85288 (Up Next) ; aucun code repris.

La base contient quelques erreurs (« resume » de 0 a 0, passage qui deborde) : trier() ne garde que ce qui est vraisemblable.
Le bouton prend la touche OK. Il s'efface donc au bout de AFFICHAGE secondes, ou des qu'une autre touche sert ; fleches et OK
retrouvent alors leur role. Un passage saute, refuse ou laisse passer ne revient pas pendant la meme lecture.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .commun import ID, journal, texte

ADRESSE = "https://api.theintrodb.org/v4/media?"
FENETRE, BOUTON = "script-bingie-skip.xml", 3010
GENRES = {"intro": 32251, "recap": 32252}
COURT, LONG = 5, 300     # secondes : plus bref, inutile ; plus long, douteux
MOITIE = 0.5             # un passage qui finit dans la seconde moitie n'est ni une intro ni un resume
MARGE = 2.0              # pas de bouton pour les deux dernieres secondes
AFFICHAGE = 15           # secondes
AGE, AGE_VIDE = 30 * 86400, 3 * 86400
MAXIMUM = 3000           # episodes gardes
LIBRE = "Window.IsActive(fullscreenvideo) + !Window.IsActive(videoosd) + !System.HasActiveModalDialog + !Player.Paused"
RENVOIS = {xbmcgui.ACTION_MOVE_LEFT: "StepBack", xbmcgui.ACTION_MOVE_RIGHT: "StepForward",
           xbmcgui.ACTION_MOVE_UP: "ChapterOrBigStepForward", xbmcgui.ACTION_MOVE_DOWN: "ChapterOrBigStepBack"}
FERMER = (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_STOP)


class Muette(Exception):
    """La base n'a pas repondu : a redemander une autre fois, contrairement a « je ne connais pas »"""


def trier(reponse, duree):
    """[(genre, debut, fin)] en secondes, dans l'ordre, sans les passages vides, demesures ou mal places"""
    trouves = []
    for genre in GENRES:
        for p in (reponse.get(genre) if isinstance(reponse, dict) else None) or ():
            try:
                debut, fin = (p.get("start_ms") or 0) / 1000.0, p["end_ms"] / 1000.0
            except (AttributeError, KeyError, TypeError):
                continue
            if COURT <= fin - debut <= LONG and debut >= 0 and fin <= MOITIE * duree:
                trouves.append((genre, debut, fin))
    trouves.sort(key=lambda p: p[1])
    separes = []
    for p in trouves:                      # deux passages qui se chevauchent : un seul bouton
        if not separes or p[1] >= separes[-1][2]:
            separes.append(p)
    return separes


def demander(ids, saison, episode, duree):
    """Reponse de TheIntroDB ; {} si elle ne connait pas l'episode"""
    for nom in ("tmdb", "tvdb", "imdb"):
        if nom not in ids:
            continue
        q = urlencode({nom + "_id": ids[nom], "season": saison, "episode": episode, "duration_ms": int(duree * 1000)})
        try:
            with urllib.request.urlopen(urllib.request.Request(ADRESSE + q, headers={"User-Agent": "Bingie-Plus-Kodi"}), timeout=8) as r:
                return json.loads(r.read(200000).decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in (400, 404):
                raise Muette("code %d" % e.code)
        except (OSError, ValueError) as e:
            raise Muette(type(e).__name__)
    return {}


class Carnet:
    """Reponses gardees : {cle: [date, reponse]}"""
    def __init__(self):
        self.chemin = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")), "intros.json")
        self.verrou = threading.Lock()

    def lire(self):
        try:
            with open(self.chemin, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def chercher(self, cle):
        try:
            date, reponse = self.lire()[cle]
            vide = not any(reponse.get(g) for g in GENRES)
            return reponse if 0 <= time.time() - date < (AGE_VIDE if vide else AGE) else None
        except (KeyError, TypeError, ValueError, AttributeError):
            return None

    def garder(self, cle, reponse):
        with self.verrou:
            tout = {c: v for c, v in self.lire().items() if isinstance(v, list) and v and isinstance(v[0], (int, float))}
            tout[cle] = [int(time.time()), {g: reponse.get(g) or [] for g in GENRES}]
            for c in sorted(tout, key=lambda c: tout[c][0])[:max(0, len(tout) - MAXIMUM)]:
                del tout[c]
            try:
                os.makedirs(os.path.dirname(self.chemin), exist_ok=True)
                with open(self.chemin + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(tout, f)
                os.replace(self.chemin + ".tmp", self.chemin)
            except OSError as e:
                journal("intros non gardees : %s" % e, xbmc.LOGWARNING)


class Bouton(xbmcgui.WindowXMLDialog):
    mot, choisi, numero, renvoi = "", False, 0, ""

    def onInit(self):
        self.numero = xbmcgui.getCurrentWindowDialogId()
        self.setProperty("label", self.mot)

    def onClick(self, bouton):
        if bouton == BOUTON:
            self.choisi = True
            self.close()

    def onAction(self, action):
        a = action.getId()
        if a in RENVOIS:                   # la fleche etait pour la video
            self.renvoi = RENVOIS[a]
            self.close()
        elif a in FERMER:
            self.close()


class Passer:
    def __init__(self, lecteur, reglages, moniteur):
        self.lecteur, self.reglages, self.moniteur = lecteur, reglages, moniteur
        self.carnet, self.bouton = Carnet(), None

    def surveiller(self, v):
        """Boucle du service, position relevee : un seul fil par lecture"""
        if self.reglages.passer_actif and v["genre"] == "episode" and v["duree"] > 0 and v["ids"] and not v.get("passer"):
            v["passer"] = True
            threading.Thread(target=self.suivre, args=(v,), daemon=True).start()

    def passages(self, v):
        cle = "%s.%d.%d" % (next("%s:%s" % (n, v["ids"][n]) for n in ("tmdb", "tvdb", "imdb") if n in v["ids"]), v["saison"], v["episode"])
        reponse = self.carnet.chercher(cle)
        if reponse is None:
            try:
                reponse = demander(v["ids"], v["saison"], v["episode"], v["duree"])
            except Muette as e:
                journal("TheIntroDB n'a pas repondu : %s" % e)
                return []
            self.carnet.garder(cle, reponse)
        trouves = trier(reponse, v["duree"])
        journal("%s : %s" % (cle, ", ".join("%s de %d a %d s" % p for p in trouves) or "ni intro ni resume connus"))
        return trouves

    def suivre(self, v):
        try:
            restants = self.passages(v)
            while restants and self.lecteur.en_cours is v and not self.moniteur.waitForAbort(0.5):
                if not self.reglages.passer_actif:
                    return
                t = self.lecteur.getTime()
                restants = [p for p in restants if t < p[2] - MARGE]          # un retour en arriere ne ramene pas le bouton
                passage = next((p for p in restants if p[1] <= t), None)
                if passage and (self.reglages.passer_auto or xbmc.getCondVisibility(LIBRE)):
                    restants.remove(passage)
                    if self.reglages.passer_auto or self.proposer(v, passage):
                        self.sauter(passage)
        except RuntimeError:                # lecture arretee
            pass
        except Exception as e:
            journal("passer l'intro : %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)

    def sauter(self, passage):
        if passage[1] - 1 <= self.lecteur.getTime() < passage[2] - 1:
            self.lecteur.seekTime(passage[2])

    def proposer(self, v, passage):
        """Vrai si le bouton a ete choisi. Fenetre creee et ouverte dans ce fil : Kodi ne rend les appuis qu'a lui"""
        f = Bouton(FENETRE, xbmcaddon.Addon(ID).getAddonInfo("path"), "Default", "1080i")
        f.mot, fini = texte(GENRES[passage[0]]), threading.Event()
        self.bouton = f
        threading.Thread(target=self.veiller, args=(f, v, passage, fini), daemon=True).start()
        try:
            f.doModal()
        finally:
            fini.set()
            self.bouton = None
        choisi, renvoi = f.choisi, f.renvoi
        del f
        # tant que la fenetre s'efface, elle avale les actions
        if renvoi and not self.moniteur.waitForAbort(0.4) and self.lecteur.en_cours is v:
            xbmc.executebuiltin("Action(%s)" % renvoi)
        return choisi and self.lecteur.en_cours is v

    def veiller(self, f, v, passage, fini):
        """Ferme le bouton a temps : duree d'affichage, fin du passage, autre video"""
        from .note_fin import fermer
        limite = time.monotonic() + AFFICHAGE
        try:
            while not fini.wait(0.3):
                if (time.monotonic() > limite or self.lecteur.en_cours is not v or self.moniteur.abortRequested()
                        or not passage[1] - 1 <= self.lecteur.getTime() < passage[2] - MARGE):
                    break
        except RuntimeError:
            pass
        if not fini.is_set():
            fermer(f)

    def fermer(self):
        from .note_fin import fermer
        fermer(self.bouton)
