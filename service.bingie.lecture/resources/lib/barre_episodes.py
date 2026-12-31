# -*- coding: utf-8 -*-
"""Bouton « Episodes » de la barre de lecture (2026-12-22).

Met la video en pause, ouvre les episodes de la saison en cours par TMDb Helper, place la selection sur
l'episode regarde, puis, si on revient en arriere sans rien choisir, retourne a la video et la relance.
"""
import threading

CHEMIN = ("plugin://plugin.video.themoviedb.helper/?info=episodes&tmdb_type=tv"
          "&tmdb_id=%s&season=%d&nextpage=false")
VIDEOS, PLEIN_ECRAN = 10025, 12005
GARDER = "Bingie.GarderLecture"


class BarreEpisodes:
    def __init__(self, lecteur, moniteur):
        self.lecteur, self.moniteur = lecteur, moniteur
        self.verrou = threading.Lock()

    def message(self):
        threading.Thread(target=self.ouvrir, daemon=True).start()

    def ouvrir(self):
        import xbmcgui
        from .commun import journal, notifier, texte
        from .video import serie_tmdb
        if not self.verrou.acquire(blocking=False):
            return
        try:
            tag = self.lecteur.getVideoInfoTag()
            tmdb = serie_tmdb(tag)
            saison, episode = tag.getSeason(), tag.getEpisode()
            if tag.getMediaType() != "episode" or not tmdb or saison < 0:
                notifier(texte(32094), texte(32095), 4000)
                return
            accueil = xbmcgui.Window(10000)
            accueil.setProperty(GARDER, "1")             # Bingie arrete la video quand on quitte le plein ecran
            try:
                self.derouler(tmdb, saison, episode)
            finally:
                accueil.clearProperty(GARDER)
        except Exception as e:
            journal("bouton Episodes : %s : %s" % (type(e).__name__, e), 4)
        finally:
            self.verrou.release()

    def fichier(self):
        try:
            return self.lecteur.getPlayingFile()
        except RuntimeError:
            return None

    def derouler(self, tmdb, saison, episode):
        import xbmc
        import xbmcgui
        fichier = self.fichier()
        if not fichier:
            return
        en_pause = not xbmc.getCondVisibility("Player.Paused")
        if en_pause:
            self.lecteur.pause()
        xbmc.executebuiltin("Dialog.Close(videoosd,true)")
        xbmc.executebuiltin("ActivateWindow(Videos,%s,return)" % (CHEMIN % (tmdb, saison)))
        if self.attendre_liste(tmdb, saison):
            self.placer(saison, episode)
        ailleurs = 0
        while not self.moniteur.waitForAbort(0.5):
            if self.fichier() != fichier:
                return                                   # autre episode choisi, ou lecture arretee
            if xbmcgui.getCurrentWindowId() == VIDEOS or xbmcgui.getCurrentWindowDialogId() != 9999:
                ailleurs = 0
                continue
            ailleurs += 1
            if ailleurs < 2:
                continue
            if xbmcgui.getCurrentWindowId() != PLEIN_ECRAN:
                xbmc.executebuiltin("ActivateWindow(fullscreenvideo)")
            if en_pause and xbmc.getCondVisibility("Player.Paused"):
                self.lecteur.pause()                     # bascule : relance
            return

    def attendre_liste(self, tmdb, saison):
        import xbmc
        import xbmcgui
        ouverte = False
        for _ in range(60):
            if self.moniteur.waitForAbort(0.25):
                return False
            if xbmcgui.getCurrentWindowId() == VIDEOS:
                ouverte = True
            elif ouverte:
                return False                             # deja reparti, sans attendre la liste
            chemin = xbmc.getInfoLabel("Container.FolderPath") + "&"
            if ("tmdb_id=%s&" % tmdb in chemin and "season=%d&" % saison in chemin
                    and not xbmc.getCondVisibility("Container.IsUpdating")
                    and xbmc.getInfoLabel("Container.NumItems") not in ("", "0")):
                return not self.moniteur.waitForAbort(0.3)
        return False

    def placer(self, saison, episode):
        import xbmc
        import xbmcgui
        from .commun import lire_textes
        liste = xbmcgui.Window(VIDEOS).getFocusId()
        noms = ["Container.ListItemAbsolute(%d).Episode" % i for i in range(int(xbmc.getInfoLabel("Container.NumItems") or 0) + 1)]
        lus = lire_textes(noms) or {}
        for i, nom in enumerate(noms):
            if lus.get(nom) == str(episode):
                xbmc.executebuiltin("SetFocus(%d,%d,absolute)" % (liste, i))
                return
