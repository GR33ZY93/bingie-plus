# -*- coding: utf-8 -*-
"""Precision sur la piste audio et les sous-titres en cours, pour le menu de lecture (2026-12-25).

Kodi ne donne au skin que la langue : « French » pour la VFF comme pour la VFQ. Ce fichier pose, sur la fenetre Home, ce que la piste
dit d'elle-meme : Bingie.Piste.Audio (« VFF », « VFQ », « commentary »...) et Bingie.Piste.SousTitres (« forced »...). Vide si rien ne
le dit : jamais de supposition sur une piste sans nom, sauf un cas sur, le nom du fichier quand il n'y a qu'une piste francaise.

Lu au demarrage, quand Kodi annonce un changement, et toutes les deux secondes tant que le menu ou la pause sont a l'ecran.
"""
import re
from urllib.parse import unquote

import xbmc
import xbmcgui

from .commun import texte
from .langue import code, variante

AUDIO, SOUS_TITRES = "Bingie.Piste.Audio", "Bingie.Piste.SousTitres"
MOTS = {"commentaire": 32253, "description": 32254, "LAT": 32266, "CAST": 32267, "BR": 32268, "PT": 32269}
FORCES, SIGNES = re.compile(r"forc[eé]", re.I), re.compile(r"\bsigns?\b|\bsongs?\b|panneau|chanson", re.I)
FICHIER = re.compile(r"(?<![A-Za-z0-9])(VFF|TRUE\.?FRENCH|VFQ|VFI)(?![A-Za-z0-9])", re.I)
ECRAN = "Player.HasVideo + [Window.IsActive(videoosd) | Player.Paused | Window.IsActive(osdaudiosettings) | Window.IsActive(osdsubtitlesettings)]"


def du_fichier(p, nom_du_fichier):
    """VFF, VFQ ou VFI d'apres le nom du fichier : une seule piste francaise, et une seule des trois mentions"""
    if sum(code(a.get("language")) == "fre" for a in p.get("audiostreams") or []) != 1:
        return ""
    vues = {"VFF" if m.upper().startswith("TRUE") else m.upper() for m in FICHIER.findall(nom_du_fichier)}
    return vues.pop() if len(vues) == 1 else ""


def precisions(p, nom_du_fichier=""):
    """(audio, sous-titres) a ecrire apres la langue ; « » si la piste ne dit rien"""
    a, s = p.get("currentaudiostream") or {}, p.get("currentsubtitle") or {}
    v = variante(a) or ("description" if a.get("isimpaired") else "")
    if not v and code(a.get("language")) == "fre":
        v = du_fichier(p, nom_du_fichier)
    audio = texte(MOTS[v]) if v in MOTS else v
    if not (p.get("subtitleenabled") and s):
        return audio, ""
    v, nom = variante(s), s.get("name") or ""
    mots = [texte(MOTS[v]) if v in MOTS else v] if v and v != "description" else []
    if s.get("isforced") or FORCES.search(nom):
        mots.append(texte(32270))
    elif SIGNES.search(nom):
        mots.append(texte(32271))
    return audio, ", ".join(mots)


class Pistes:
    def __init__(self, lecteur):
        self.lecteur, self.pose = lecteur, None
        self.accueil = xbmcgui.Window(10000)
        self.montrer("", "")

    def montrer(self, audio, sous_titres):
        if (audio, sous_titres) == self.pose:
            return
        self.pose = audio, sous_titres
        for nom, valeur in ((AUDIO, audio), (SOUS_TITRES, sous_titres)):
            if valeur:
                self.accueil.setProperty(nom, valeur)
            else:
                self.accueil.clearProperty(nom)

    def relire(self):
        if not self.lecteur.isPlayingVideo():
            return
        p = self.lecteur.langue.pistes()
        if p:
            adresse = self.lecteur.getPlayingFile().split("?")[0].split("|")[0]
            self.montrer(*precisions(p, unquote(adresse.rstrip("/").rsplit("/", 1)[-1])))

    def surveiller(self):
        """Boucle du service : le choix d'une piste se fait dans le menu"""
        if xbmc.getCondVisibility(ECRAN):
            self.relire()

    def oublier(self):
        self.montrer("", "")
