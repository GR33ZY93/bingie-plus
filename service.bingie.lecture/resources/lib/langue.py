# -*- coding: utf-8 -*-
"""Choix manuel de la langue retenu par serie (2026-12-22, choix D7).

Kodi applique une seule regle partout : la langue audio de ses reglages (« Preferred audio language »),
qui sert ici de REFERENCE. « User interface language » : la langue de l'interface. « Media default » et
« Original language » ne designent aucune langue : la reference est alors celle que Kodi a choisie au
demarrage de l'episode. Ici, quand
la piste audio ou les sous-titres changent PENDANT un episode juste apres un appui sur la
telecommande, l'etat est retenu pour la serie et rejoue au demarrage des episodes suivants.

Regles :
- les pistes se choisissent par LANGUE, jamais par numero : l'ordre change d'une source a l'autre ;
- plusieurs pistes de la meme langue (2026-12-25) : celle qui a ete choisie se retrouve par sa variante (VFF, VFQ, commentaire...),
  lue dans son nom ou dans sa region, puis par son nom exact. Sans variante ni nom retrouves, Kodi garde la sienne ;
- revenir a la normale (audio de reference, sous-titres coupes ou forces) efface le choix retenu ;
- si la source n'offrait pas la langue de reference, l'audio n'est pas un choix : seuls les sous-titres sont
  retenus, et ils ne sont rejoues que si l'episode suivant est dans la meme langue ;
- films, bandes-annonces et intro ne sont jamais concernes.
"""
import contextlib
import json
import os
import re
import time

import xbmc
import xbmcaddon
import xbmcvfs

from .commun import ID, journal, notifier, rpc, texte
from .video import serie_tmdb

EQUIVALENTS = {"fra": "fre", "fr": "fre", "deu": "ger", "zho": "chi", "nld": "dut", "ces": "cze",
               "ell": "gre", "fas": "per", "ron": "rum", "slk": "slo",
               "sqi": "alb", "hye": "arm", "eus": "baq", "mya": "bur", "kat": "geo", "isl": "ice",
               "mkd": "mac", "msa": "may", "mri": "mao", "bod": "tib", "cym": "wel",
               "scc": "srp",         # serbe, ancien code encore donne par Kodi 21
               "pob": "por"}         # portugais du Bresil : les fichiers disent « por » ou « pt-BR »
INCONNUES = ("", "und", "unk", "mis", "mul", "zxx")
APPUI = 5            # secondes : un changement suivant un appui de plus pres est tenu pour manuel
NOMS = {"fre": 32080, "jpn": 32081, "eng": 32082, "kor": 32083, "spa": 32084,
        "ger": 32085, "ita": 32086, "chi": 32087}      # numeros des messages traduits


def code(langue):
    l = (langue or "").strip().lower().split("-")[0]
    if len(l) == 2:
        l = xbmc.convertLanguage(l, xbmc.ISO_639_2) or l
    l = EQUIVALENTS.get(l, l)
    return "" if l in INCONNUES else l


# Dans l'ordre : le premier motif trouve l'emporte (« Commentary (VFF) » est un commentaire)
VARIANTES = tuple((v, re.compile(m, re.I)) for v, m in (
    ("commentaire", r"comment(ary|aire)|kommentar|commento"),
    ("description", r"audio.?desc|descriptive|visually impaired|malvoyant|\bAD\b"),
    ("VF2", r"\bVF2\b|\bVFF?\s*[+&/]\s*VFQ\b"),
    ("VFQ", r"\bVFQ\b|qu[e\u00e9]b[e\u00e9]c|canad|\bfr-ca\b"),
    ("VFF", r"\bVFF\b|true.?french|\bfrance\b|parisian|\bfr-fr\b"),
    ("VFI", r"\bVFI\b"),
    ("LAT", r"latin|\blat\b|\bes-(419|mx|ar)\b|mexic"),
    ("CAST", r"castel|castil|espa[n\u00f1]a|\bspain\b|\bes-es\b|european spanish"),
    ("BR", r"brasil|brazil|\bpt-br\b"),
    ("PT", r"\bportugal\b|european portuguese|\bpt-pt\b")))
EPISODES = 300           # episodes d'une serie deja lus avec son choix
PARTIELS = re.compile(r"forc|sign|song|chanson|panneau|comment", re.I)      # sous-titres qui ne traduisent pas les dialogues


def variante(piste):
    """Ce qui distingue cette piste des autres de sa langue ; « » si rien ne le dit"""
    ecrit = "%s %s" % (piste.get("name") or "", piste.get("language") or "")
    return next((v for v, motif in VARIANTES if motif.search(ecrit)), "")


def signature(piste):
    """Nom de la piste, ou son format si elle n'en a pas"""
    return " ".join((piste.get("name") or "").split()) or ("%s %s" % (piste.get("codec") or "", piste.get("channels") or "")).strip()


def retrouver(pistes, langue, voulue, active):
    """Piste de cette langue la plus proche de celle qui avait ete choisie. voulue : {"nom", "variante"} ou None"""
    memes = [a for a in pistes if code(a.get("language")) == langue]
    if voulue:
        proches = [a for a in memes if voulue.get("variante") and variante(a) == voulue["variante"]]
        exacte = next((a for a in proches or memes if signature(a) == voulue.get("nom")), None)
        if exacte or proches:
            return exacte or proches[0]
    en_cours = next((a for a in memes if a.get("index") == active.get("index")), None)
    return en_cours or next((a for a in memes if variante(a) not in ("commentaire", "description")), memes[0] if memes else None)


def nom(langue):
    if langue in NOMS:
        return texte(NOMS[langue])
    return langue and (xbmc.convertLanguage(langue, xbmc.ENGLISH_NAME) or langue)


def reference():
    """Code de la langue audio reglee dans Kodi ; vide si le reglage ne designe pas une langue precise"""
    choix = (rpc("Settings.GetSettingValue", setting="locale.audiolanguage") or {}).get("value") or ""
    if choix in ("mediadefault", "original"):
        return ""
    if choix == "default":
        return code(xbmc.getLanguage(xbmc.ISO_639_2))
    return code(xbmc.convertLanguage(choix, xbmc.ISO_639_2)
                or xbmc.convertLanguage(choix.split(" (")[0], xbmc.ISO_639_2))


class Magasin:
    def __init__(self):
        dossier = xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile"))
        self.chemin, self.series = os.path.join(dossier, "langues_par_serie.json"), {}
        try:
            os.makedirs(dossier, exist_ok=True)
            with open(self.chemin, encoding="utf-8") as f:
                self.series = json.load(f)
            if not isinstance(self.series, dict):
                raise ValueError("contenu inattendu")
        except FileNotFoundError:
            pass
        except ValueError:
            self.series = {}
            with contextlib.suppress(OSError):
                os.replace(self.chemin, self.chemin + ".illisible-" + time.strftime("%Y%m%d-%H%M%S"))
            journal("fichier des langues illisible : mis de cote", xbmc.LOGWARNING)
        except OSError as e:                # dossier refuse : les choix valent pour la seance
            journal("fichier des langues inaccessible : %s" % e, xbmc.LOGWARNING)

    def ecrire(self):
        tmp = self.chemin + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.series, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.chemin)
        except OSError as e:
            journal("choix de langue non enregistre : %s" % e, xbmc.LOGWARNING)


class Langue:
    def __init__(self, lecteur, reglages):
        self.lecteur, self.reglages = lecteur, reglages
        self.magasin = Magasin()
        self.oublier()

    def oublier(self):
        self.cle = self.titre = self.etat = self.fichier = self.numero = None
        self.attente = None            # changement vu une fois, a confirmer au passage suivant
        self.debut = 0.0
        self.reference, self.precise = "", False      # langue normale ; precise : nommee par les reglages de Kodi
        self.normale = None            # piste que Kodi avait prise de lui-meme

    # -- lecture des pistes

    def pistes(self):
        for j in rpc("Player.GetActivePlayers") or []:
            if j.get("type") == "video":
                return rpc("Player.GetProperties", playerid=j["playerid"], properties=[
                    "audiostreams", "currentaudiostream", "subtitles", "currentsubtitle", "subtitleenabled"])
        return None

    @staticmethod
    def resumer(p):
        a, s = p.get("currentaudiostream") or {}, p.get("currentsubtitle") or {}
        actif = bool(p.get("subtitleenabled") and s)
        return {"audio": code(a.get("language")), "piste": {"nom": signature(a), "variante": variante(a)},
                "st": {"langue": code(s.get("language")), "force": bool(s.get("isforced")),
                       "nom": s.get("name") or ""} if actif else None}

    # -- demarrage d'un episode : rejouer le choix retenu

    def demarrage(self):
        self.oublier()
        try:
            tag = self.lecteur.getVideoInfoTag()
            titre = tag.getTVShowTitle()
            tmdb = serie_tmdb(tag)
            if tag.getMediaType() != "episode" or not (titre or tmdb):
                return
            fichier, numero = self.lecteur.getPlayingFile(), "%d.%d" % (tag.getSeason(), tag.getEpisode())
        except RuntimeError:
            return
        self.cle = "tmdb:%s" % tmdb if tmdb else "titre:%s" % titre.strip().lower()
        self.titre, self.debut, self.fichier, self.numero = titre or texte(32070), time.time(), fichier, numero
        if not self.reglages.langue_actif:
            return                         # rien a lire ; surveiller() reprend ici si l'option est rallumee
        p = self.pistes()
        if not p:
            self.oublier()
            return
        retenu = self.magasin.series.get(self.cle)
        self.situer(p, retenu)
        if retenu:
            self.rejouer(retenu, p)
            p = self.pistes() or p
        self.etat = self.resumer(p)
        journal("episode de %s (%s) : audio %s, sous-titres %s" % (titre, self.cle, self.etat["audio"] or "?", self.etat["st"]))

    def situer(self, p, retenu):
        voulue = reference()
        self.precise = bool(voulue)
        a = p.get("currentaudiostream") or {}
        if retenu and self.numero in retenu.get("episodes", (self.numero,)) and self.deja_choisie(a, retenu, voulue):
            # episode repris : Kodi garde la piste par fichier, et rouvre celle du choix. Elle ne dit rien de la sienne. Un episode
            # jamais vu avec ce choix peut aussi commencer de lui-meme par cette piste : c'est alors bien la sienne (2026-12-29)
            normale = retenu.get("normale") or {}
            self.reference, self.normale = voulue or normale.get("audio") or "", normale.get("piste")
            return
        self.reference = voulue or code(a.get("language"))
        self.normale = {"nom": signature(a), "variante": variante(a)}

    @staticmethod
    def deja_choisie(a, retenu, voulue):
        """Vrai si la piste active est deja celle du choix retenu pour la serie"""
        piste = retenu.get("piste")
        if not retenu.get("audio") or code(a.get("language")) != retenu["audio"]:
            return False
        if not piste:                      # seule la langue a ete choisie
            return retenu["audio"] != voulue
        return variante(a) == piste["variante"] if piste.get("variante") else signature(a) == piste.get("nom")

    def marquer(self, retenu):
        """Cet episode a ete lu avec le choix de la serie : Kodi rouvrira le fichier sur cette piste"""
        if self.numero not in retenu.get("episodes", (self.numero,)):       # choix d'une version plus ancienne : pas de liste, rien a noter
            retenu["episodes"] = retenu["episodes"][1 - EPISODES:] + [self.numero]
            self.magasin.ecrire()

    def rejouer(self, retenu, p):
        active = p.get("currentaudiostream") or {}
        audio = code(active.get("language"))
        voulu = retenu.get("audio")
        if voulu:
            piste = retrouver(p.get("audiostreams") or [], voulu, retenu.get("piste"), active)
            if piste is None:
                journal("audio %s absent de cette source : regle normale de Kodi" % voulu)
                return
            if voulu != audio or piste.get("index") != active.get("index"):
                self.lecteur.setAudioStream(piste["index"])
                self.marquer(retenu)
            audio = voulu
        if audio != retenu.get("audio_st"):
            return                     # sous-titres choisis pour une autre langue parlee
        st = retenu.get("st")
        if st is None:
            if p.get("subtitleenabled"):
                self.lecteur.showSubtitles(False)
            return
        memes = [s for s in p.get("subtitles") or [] if code(s.get("language")) == st["langue"]
                 and bool(s.get("isforced")) == st["force"]]
        if not memes:
            notifier(self.titre, texte(32071) % nom(st["langue"]))
            journal("sous-titres %s absents de cette source" % st["langue"])
            return
        partiels = bool(PARTIELS.search(st["nom"] or ""))
        choix = next((s for s in memes if (s.get("name") or "") == st["nom"]), None) or min(
            memes, key=lambda s: (bool(PARTIELS.search(s.get("name") or "")) != partiels, bool(s.get("isimpaired"))))
        self.lecteur.setSubtitleStream(choix["index"])
        self.lecteur.showSubtitles(True)
        journal("choix rejoue pour %s : audio %s, sous-titres %s" % (self.titre, audio, st["langue"]))

    # -- pendant l'episode : reperer un changement fait a la telecommande

    def surveiller(self):
        if not self.cle:
            return
        if not self.reglages.langue_actif:
            self.etat = self.attente = None
            return
        # Au passage d'un episode a l'autre, Kodi montre deja les pistes du suivant avant de
        # l'annoncer : sans ces deux gardes, le choix de l'episode suivant passerait pour un
        # changement de piste (vu a l'essai du 2026-12-22).
        if not self.lecteur.isPlayingVideo() or self.lecteur.getPlayingFile() != self.fichier:
            self.attente = None
            return
        p = self.pistes()
        if not p:
            return
        etat = self.resumer(p)
        if self.etat is None:              # option rallumee en cours de lecture : on part d'ici
            self.situer(p, self.magasin.series.get(self.cle))
            self.etat = etat
        if etat == self.etat:
            self.attente = None
            return
        inactif = xbmc.getGlobalIdleTime()
        manuel = inactif <= APPUI and inactif < time.time() - self.debut - 1
        if self.attente is None or self.attente[0] != etat:
            self.attente = (etat, manuel or bool(self.attente and self.attente[1]))
            return
        manuel, self.attente, avant, self.etat = self.attente[1], None, self.etat, etat
        if not manuel:
            journal("changement de piste non retenu : aucun appui sur la telecommande")
            return
        self.retenir(etat, p, avant)

    def retenir(self, etat, p, avant):
        """`avant` : l'etat precedent. L'audio n'est retenu que s'il a ete choisi : allumer des sous-titres sur un episode sans
        la langue de Kodi ne doit pas imposer l'audio de cet episode aux suivants"""
        st, connu = etat["st"], self.magasin.series.get(self.cle) or {}
        langues = {code(a.get("language")) for a in p.get("audiostreams") or []}
        if connu.get("audio") and connu["audio"] not in langues:
            # cet episode n'a pas la langue choisie pour la serie : ce qui y est regle ne vaut que pour lui
            journal("audio %s absent de cette source : choix de la serie garde" % connu["audio"])
            return
        # deja choisi pour la serie : il le reste, meme si cet episode n'existe que dans cette langue
        choisi = etat["audio"] if etat["audio"] and etat["audio"] == connu.get("audio") or (
            len(langues) > 1 and etat["audio"] != avant["audio"]) else None
        # une piste precise de cette langue : choisie a l'instant, ou deja retenue pour la serie
        memes = sum(code(a.get("language")) == etat["audio"] for a in p.get("audiostreams") or [])
        change = (etat["audio"], etat.get("piste")) != (avant["audio"], avant.get("piste"))
        normale = {"audio": self.reference, "piste": self.normale}
        garde = bool(choisi) and not change       # seuls les sous-titres ont change : l'audio de la serie reste un choix, meme sur un
        if garde:                                 # episode qui commence de lui-meme par lui, ou qui n'existe que dans cette langue
            normale = connu.get("normale") or {"audio": self.reference if self.precise else "", "piste": self.normale}
        piste = etat.get("piste") if change and memes > 1 else connu.get("piste") if not change and connu.get("audio") == etat["audio"] else None
        if piste and not garde and etat["audio"] == normale.get("audio") and piste == normale.get("piste"):
            piste = None                   # retour a celle que Kodi prend de lui-meme
        if piste:
            choisi = etat["audio"]
        if (etat["audio"] == normale.get("audio") and not piste or choisi is None) and (st is None or st["force"]):
            if self.magasin.series.pop(self.cle, None):
                self.magasin.ecrire()
                self.dire(texte(32076) % (nom(normale.get("audio")) or texte(32075)))
            return
        self.magasin.series[self.cle] = {"titre": self.titre, "audio": choisi, "audio_st": etat["audio"],
                                         "piste": piste, "st": st, "normale": normale, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
                                         "episodes": [n for n in connu.get("episodes") or [] if n != self.numero][1 - EPISODES:] + [self.numero]}
        self.magasin.ecrire()
        precis = (piste or {}).get("variante") or (piste or {}).get("nom") or ""
        self.dire(texte(32072) % ((nom(etat["audio"]) or texte(32075)) + (" (%s)" % {"commentaire": texte(32253), "description": texte(32254)}.get(
            precis, precis[:30]) if precis else ""),
                  texte(32073) % (nom(st["langue"]) or texte(32075)) if st else texte(32074)))

    def dire(self, message):
        journal("%s : %s" % (self.titre, message))
        if self.reglages.langue_notifier:
            notifier(self.titre, message)
