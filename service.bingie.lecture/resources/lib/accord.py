# -*- coding: utf-8 -*-
"""Demande une fois s'il faut envoyer les visionnages a Trakt (2026-12-24).

Rien ne part tant que la reponse n'est pas oui. La question vient sur l'accueil, assistant du skin termine, avec un compte
connecte ; elle est inutile si les choix viennent de l'add-on Trakt (reprise_trakt.py), ou s'il s'en charge encore. Installe sans
compte, il ne s'en charge pas : la question se pose.

Choix repris de l'add-on Trakt (2026-12-29) : ils valaient pour lui et pour SON compte. Le jour ou il ne s'en charge plus, la question
se pose avant que ce service prenne le relais, par le compte connecte dans TMDb Helper.
"""
import threading

import xbmc
import xbmcaddon
import xbmcgui

from .commun import ID, journal, texte
from .video import addon_connecte, addon_trakt

DEMANDE = "trakt.demande"
MOMENT = ("Window.IsActive(home) + !System.HasActiveModalDialog + !Player.HasMedia + System.IdleTime(3) + "
          "Skin.HasSetting(BingieFirstStartupDone) + Skin.HasSetting(BingieSecondStartupDone) + "
          "!String.IsEmpty(Window(Home).Property(Bingie.Trakt.Connecte))")
QUESTION = 32218
IMPORTE = "trakt.importe"
RELAIS = 30              # passages de suite, une minute : l'add-on Trakt disparait un instant pendant sa mise a jour
AIDE, REPERES, DEMANDE_REPERES, QUESTION_REPERES = "plugin.video.themoviedb.helper", "trakt_watchedindicators", "reperes.demande", 32265


class Accord:
    def __init__(self, trakt, reglages):
        self.trakt, self.reglages, self.seul, self.posee = trakt, reglages, 0, False
        self.fait = xbmcaddon.Addon(ID).getSettingBool(DEMANDE) or any(reglages.vus.values())
        self.reperes = xbmcaddon.Addon(ID).getSettingBool(DEMANDE_REPERES)

    def surveiller(self):
        if self.reglages.importe and not self.posee and self.relais():
            self.posee = True
            threading.Thread(target=self.demander, args=(True,), daemon=True).start()
            return
        if self.fait:
            self.surveiller_reperes()
            return
        if not xbmc.getSkinDir().startswith("skin.bingie") or not xbmc.getCondVisibility(MOMENT) or addon_connecte():
            return
        self.fait = True
        threading.Thread(target=self.demander, daemon=True).start()

    def relais(self):
        """Vrai si l'add-on Trakt ne se charge plus de ce qu'il envoyait, et que le moment convient a une question"""
        laisses = any(v and not addon_trakt("scrobble", genre) for genre, v in self.reglages.voulus.items())
        self.seul = self.seul + 1 if laisses else 0
        return self.seul >= RELAIS and xbmc.getSkinDir().startswith("skin.bingie") and xbmc.getCondVisibility(MOMENT)

    def demander(self, relais=False):
        oui = xbmcgui.Dialog().yesno("Trakt", texte(QUESTION))
        a = xbmcaddon.Addon(ID)
        if not (relais and oui):               # relais accepte : films ou episodes, comme dans l'add-on Trakt
            for nom in ("vus.film", "vus.episode"):
                a.setSettingBool(nom, oui)
        a.setSettingBool(DEMANDE, True)
        a.setSettingBool(IMPORTE, False)

    # Coches « vu » et barres de progression en streaming : TMDb Helper ne les donne que si son reglage « Sync watched and resume » est
    # allume, et il est eteint d'origine. La connexion a Trakt ne l'allume pas. Une question, une seule fois (2026-12-25).

    def surveiller_reperes(self):
        if self.reperes or not xbmc.getSkinDir().startswith("skin.bingie") or not xbmc.getCondVisibility(MOMENT):
            return
        self.reperes = True
        threading.Thread(target=self.demander_reperes, daemon=True).start()

    @staticmethod
    def demander_reperes():
        try:
            aide = xbmcaddon.Addon(AIDE)
            if aide.getSetting(REPERES) != "true" and xbmcgui.Dialog().yesno("Bingie Plus", texte(QUESTION_REPERES)):
                aide.setSetting(REPERES, "true")
            xbmcaddon.Addon(ID).setSettingBool(DEMANDE_REPERES, True)
        except RuntimeError as e:
            journal("reperes de TMDb Helper : %s" % e, xbmc.LOGWARNING)
