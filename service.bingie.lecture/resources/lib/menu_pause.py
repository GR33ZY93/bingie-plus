# -*- coding: utf-8 -*-
"""La touche Pause ouvre le meme menu de lecture que la touche OK (2026-12-23).

Kodi ne montre a la pause qu'une barre d'informations. On ouvre donc le menu (videoosd) juste apres la pause,
et on le referme a la reprise s'il est encore seul a l'ecran. Rien ne s'ouvre si la pause vient du bouton
« Episodes », d'une fenetre deja ouverte (« Toujours la ? » d'Up Next, sous-titres...) ou hors du plein ecran.
"""
import threading

DELAI = 0.1          # secondes : laisse a la fenetre qui a demande la pause le temps de s'afficher
GARDER = "Bingie.GarderLecture"     # pose par le bouton « Episodes »
LIBRE = ("Player.Paused + Player.HasVideo + Window.IsActive(fullscreenvideo) + !Window.IsActive(videoosd) + "
         "!System.HasActiveModalDialog + String.IsEmpty(Window(Home).Property(%s))" % GARDER)
MENU = 12901         # fenetre videoosd


class MenuPause:
    def __init__(self, reglages, moniteur):
        self.reglages, self.moniteur = reglages, moniteur
        self.ouvert = False

    def en_pause(self):
        self.ouvert = False
        if self.reglages.menu_pause_actif:
            threading.Thread(target=self.ouvrir, daemon=True).start()

    def ouvrir(self):
        import xbmc
        if self.moniteur.waitForAbort(DELAI) or not xbmc.getSkinDir().startswith("skin.bingie") or not xbmc.getCondVisibility(LIBRE):
            return
        self.ouvert = True
        xbmc.executebuiltin("ActivateWindow(videoosd)")

    def reprise(self):
        import xbmc
        import xbmcgui
        if self.ouvert and xbmcgui.getCurrentWindowDialogId() == MENU:
            xbmc.executebuiltin("Dialog.Close(videoosd)")
        self.ouvert = False

    def oublier(self):
        self.ouvert = False
