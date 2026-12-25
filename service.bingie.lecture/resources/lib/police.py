# -*- coding: utf-8 -*-
"""Netflix Sans choisie toute seule chez qui l'a deja (2026-12-25).

La version publique du skin ne contient pas cette police, protegee, mais garde son jeu dans Font.xml. Si ses trois fichiers
sont dans le dossier des polices de Kodi (media/Fonts), elle est choisie une fois, sur l'accueil et assistant termine. Le choix
fait ensuite dans les reglages de Kodi n'est plus touche. Rien n'est copie ni telecharge.
"""
import os

import xbmc
import xbmcaddon
import xbmcvfs

from . import conversion
from .accueil import CALME, PRET
from .commun import ID, journal, rpc

CHOISIE = "police.netflix"
JEU, REGLAGE = "Netflix Sans", "lookandfeel.font"
FICHIERS = {"netflix-sans-%s.ttf" % n for n in ("bold", "medium", "light")}


class Police:
    def __init__(self):
        self.fait = xbmcaddon.Addon(ID).getSettingBool(CHOISIE)

    def surveiller(self):
        """Boucle du service ; un seul passage utile par demarrage"""
        if self.fait or xbmc.getSkinDir() != conversion.NEUF or not xbmc.getCondVisibility("%s + %s" % (PRET, CALME)):
            return
        self.fait = True
        if not self.presente() or not self.proposee():
            return                          # police absente, ou skin ou Netflix Sans est deja celle d'origine
        if (rpc("Settings.GetSettingValue", setting=REGLAGE) or {}).get("value") == "Default" \
                and not rpc("Settings.SetSettingValue", setting=REGLAGE, value=JEU):
            journal("Netflix Sans presente mais non choisie : Kodi a refuse")
            return                          # nouvel essai au prochain demarrage
        xbmcaddon.Addon(ID).setSettingBool(CHOISIE, True)
        journal("Netflix Sans trouvee dans media/Fonts")

    @staticmethod
    def presente():
        try:
            return FICHIERS <= set(os.listdir(xbmcvfs.translatePath("special://home/media/Fonts/")))      # minuscules, comme dans Font.xml
        except OSError:
            return False

    @staticmethod
    def proposee():
        try:
            with open(xbmcvfs.translatePath("special://home/addons/%s/1080i/Font.xml" % conversion.NEUF), encoding="utf-8") as f:
                return '<fontset id="%s"' % JEU in f.read()
        except (OSError, ValueError):
            return False
