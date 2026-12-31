# -*- coding: utf-8 -*-
"""La touche Pause ouvre le meme menu de lecture que la touche OK (2026-12-23).

Kodi ne montre a la pause qu'une barre d'informations. On ouvre donc le menu (videoosd) juste apres la pause,
et on le referme a la reprise s'il est encore seul a l'ecran. Rien ne s'ouvre si la pause vient du bouton
« Episodes », d'une fenetre deja ouverte (« Toujours la ? » d'Up Next, sous-titres...), d'Up Next qui charge l'episode suivant, ou
hors du plein ecran.
"""
import threading
import time

ATTENTE = 1.0        # secondes : bouton « Passer l'intro » en train de s'effacer
DELAI = 0.1          # secondes : laisse a la fenetre qui a demande la pause le temps de s'afficher
GARDER = "Bingie.GarderLecture"     # pose par le bouton « Episodes »
SUIVANT = "Bingie.Suivant"          # pose par « Regarder maintenant » : Up Next charge l'episode suivant, parfois en pause
FENETRES = ("script-upnext-upnext.xml", "script-upnext-upnext-simple.xml", "script-upnext-stillwatching.xml", "script-upnext-stillwatching-simple.xml")
# une fenetre d'Up Next en train de s'effacer n'est plus « active », mais encore visible : c'est elle qui a mis en pause
LIBRE = ("Player.Paused + Player.HasVideo + Window.IsActive(fullscreenvideo) + !Window.IsActive(videoosd) + "
         "!System.HasActiveModalDialog + String.IsEmpty(Window(Home).Property(%s)) + String.IsEmpty(Window(Home).Property(%s)) + " % (GARDER, SUIVANT)
         + " + ".join("!Window.IsVisible(%s)" % f for f in FENETRES))
MENU = 12901         # fenetre videoosd


class MenuPause:
    def __init__(self, reglages, moniteur, occupe=lambda: False):
        self.reglages, self.moniteur, self.occupe = reglages, moniteur, occupe
        self.ouvert = False

    def en_pause(self):
        self.ouvert = False
        if self.reglages.menu_pause_actif:
            threading.Thread(target=self.ouvrir, daemon=True).start()

    def ouvrir(self):
        import xbmc
        if self.moniteur.waitForAbort(DELAI):
            return
        limite = time.monotonic() + ATTENTE
        while self.occupe() and time.monotonic() < limite and not self.moniteur.waitForAbort(0.05):
            pass
        if not xbmc.getSkinDir().startswith("skin.bingie") or not xbmc.getCondVisibility(LIBRE):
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
