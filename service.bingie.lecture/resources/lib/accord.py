# -*- coding: utf-8 -*-
"""Demande une fois s'il faut envoyer les visionnages a Trakt (2026-12-24).

Rien ne part tant que la reponse n'est pas oui. La question vient sur l'accueil, assistant du skin termine, avec un compte
connecte ; elle est inutile si les choix viennent de l'add-on Trakt (reprise_trakt.py), ou s'il s'en charge encore.
"""
import threading

import xbmc
import xbmcaddon
import xbmcgui

from .commun import ID, texte

DEMANDE = "trakt.demande"
MOMENT = ("Window.IsActive(home) + !System.HasActiveModalDialog + !Player.HasMedia + System.IdleTime(3) + "
          "Skin.HasSetting(BingieFirstStartupDone) + Skin.HasSetting(BingieSecondStartupDone) + "
          "!String.IsEmpty(Window(Home).Property(Bingie.Trakt.Connecte)) + !System.AddonIsEnabled(script.trakt)")
QUESTION = 32218


class Accord:
    def __init__(self, trakt, reglages):
        self.trakt = trakt
        self.fait = xbmcaddon.Addon(ID).getSettingBool(DEMANDE) or any(reglages.vus.values())

    def surveiller(self):
        if self.fait or not xbmc.getSkinDir().startswith("skin.bingie") or not xbmc.getCondVisibility(MOMENT):
            return
        self.fait = True
        threading.Thread(target=self.demander, daemon=True).start()

    def demander(self):
        oui = xbmcgui.Dialog().yesno("Trakt", texte(QUESTION))
        a = xbmcaddon.Addon(ID)
        for nom in ("vus.film", "vus.episode"):
            a.setSettingBool(nom, oui)
        a.setSettingBool(DEMANDE, True)
