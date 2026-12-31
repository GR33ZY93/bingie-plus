# -*- coding: utf-8 -*-
"""Propose de montrer au demarrage les rangees de la derniere fois (rangees_gardees.py), eteint d'origine (2026-12-27).

Deux occasions, une fois chacune : a l'installation, puis, si l'option est restee eteinte, apres TROIS demarrages lents de suite.
Lent : l'accueil est reste vide SEUIL secondes sous les yeux de l'utilisateur ; service.py mesure cette attente, sans l'intro.
Au bout d'une minute, service.py n'attend plus : on guette alors ici l'arrivee des rangees. Hors connexion, elles ne viennent
pas et le demarrage ne compte pas. Le demarrage de l'installation, toujours lent, ne compte pas : le compte commence une fois la premiere question posee.
Rien a garder (bibliotheque de Kodi, rangees d'autres add-ons) : la question attend, l'option ne changerait rien.
"""
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

from .commun import ID, journal, lire_textes, texte
from .rangees_gardees import SPOTLIGHT, RangeesGardees

ACTIF, DEMANDE, RELANCE, LENTS = "rangees.actif", "rangees.demande", "rangees.relance", "rangees.lents"
SEUIL, TROIS = 15, 3
ENCORE = 10              # secondes entre deux regards sur les rangees
MOMENT = ("Window.IsActive(home) + !System.HasActiveModalDialog + !Player.HasMedia + System.IdleTime(3) + "
          "Skin.HasSetting(BingieFirstStartupDone) + Skin.HasSetting(BingieSecondStartupDone)")
RANGEES = tuple("Container(%d).NumItems" % n for n in [1508] + [p * 10000 + 3003 for p in range(1, 10)])
TITRE, INSTALLATION, APRES, OUI, NON = 32277, 32278, 32279, 32280, 32281


class QuestionRangees:
    def __init__(self, reglages, attente=None, vide=False):
        self.reglages, self.question, self.attendue = reglages, None, None
        self.gardees, self.prochain, self.regard = RangeesGardees(reglages, ""), 0.0, 0.0       # gardees ne sert qu'a lire l'accueil
        a = xbmcaddon.Addon(ID)
        if reglages.rangees_actif:
            return
        if not a.getSettingBool(DEMANDE):
            self.question = (INSTALLATION, DEMANDE)
        elif attente is not None and not a.getSettingBool(RELANCE):
            if vide:
                self.attendue = attente
            else:
                self.compter(attente)

    def compter(self, attente):
        a = xbmcaddon.Addon(ID)
        avant = a.getSettingInt(LENTS)
        lents = avant + 1 if attente >= SEUIL else 0
        if lents != avant:
            a.setSettingInt(LENTS, lents)
        if lents:
            journal("accueil vide pendant %.0f s au moins : %d demarrages lents de suite" % (attente, lents))
        if lents >= TROIS:
            self.question = (APRES, RELANCE)

    def surveiller(self):
        if self.attendue is not None and time.monotonic() >= self.regard and xbmc.getCondVisibility("Window.IsActive(home)"):
            self.regard = time.monotonic() + ENCORE
            if any(v not in ("", "0") for v in (lire_textes(RANGEES) or {}).values()):
                attente, self.attendue = self.attendue, None
                self.compter(attente)
        if not self.question or not xbmc.getSkinDir().startswith("skin.bingie") or not xbmc.getCondVisibility(MOMENT):
            return
        if time.monotonic() < self.prochain:
            return
        self.prochain = time.monotonic() + ENCORE
        if not any(n != SPOTLIGHT for n in self.gardees.rangees() or ()):      # rien, ou accueil encore en fabrication
            return
        question, self.question = self.question, None
        if not self.reglages.rangees_actif:                 # allumee entre-temps dans les reglages
            threading.Thread(target=self.demander, args=question, daemon=True).start()

    @staticmethod
    def demander(message, drapeau):
        oui = xbmcgui.Dialog().yesno(texte(TITRE), texte(message), texte(NON), texte(OUI))
        a = xbmcaddon.Addon(ID)
        a.setSettingBool(drapeau, True)
        if oui:
            a.setSettingBool(ACTIF, True)
