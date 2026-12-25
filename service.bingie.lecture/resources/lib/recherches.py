# -*- coding: utf-8 -*-
"""Dernieres recherches, proposees quand l'ecran de recherche est vide (2026-12-25).

Une recherche n'est retenue qu'une fois un resultat atteint (message « recherche_vue » du skin) : ni a la fermeture de l'ecran, ni
une seconde apres la frappe, sinon « sou » serait retenu avant « south park ». Lecon lue dans le journal de glasgowm148.
"""
import json
import os

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .commun import ID, journal

NOMBRE = 5
PROPRIETE = "Bingie.Recherche.%d"


class Recherches:
    def __init__(self, reglages):
        self.reglages = reglages
        self.chemin = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")), "recherches.json")
        self.accueil = xbmcgui.Window(10000)
        try:
            with open(self.chemin, encoding="utf-8") as f:
                self.liste = [t for t in json.load(f) if isinstance(t, str) and t.strip()][:NOMBRE]
        except (OSError, ValueError, TypeError):
            self.liste = []
        self.montrer()

    def montrer(self):
        """Aussi quand les reglages changent"""
        liste = self.liste if self.reglages.recherches_actif else []
        for i in range(NOMBRE):
            if i < len(liste):
                self.accueil.setProperty(PROPRIETE % (i + 1), liste[i])
            else:
                self.accueil.clearProperty(PROPRIETE % (i + 1))

    def noter(self):
        t = " ".join(xbmc.getInfoLabel("Skin.String(CustomSearchTerm)").split())
        if not t or not self.reglages.recherches_actif or self.liste[:1] == [t]:
            return
        self.liste = ([t] + [a for a in self.liste if a.casefold() != t.casefold()])[:NOMBRE]
        self.ecrire()

    def effacer(self):
        self.liste = []
        self.ecrire()

    def ecrire(self):
        self.montrer()
        try:
            os.makedirs(os.path.dirname(self.chemin), exist_ok=True)
            with open(self.chemin + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.liste, f, ensure_ascii=False)
            os.replace(self.chemin + ".tmp", self.chemin)
        except OSError as e:
            journal("recherches non gardees : %s" % e, xbmc.LOGWARNING)
