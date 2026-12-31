# -*- coding: utf-8 -*-
"""Arrete l'intro de Bingie juste avant sa fin (repris le 2026-12-24 de service.bingie.intro.arret).

Kodi compte une video « vue » des 90 % (playcountminimumpercent), l'annonce a la videotheque, et toutes les rangees de
l'accueil, remplies pendant l'intro, sont relancees. Arretee avant, l'intro n'annonce rien. L'autre cause, l'arret de la
lecture lui-meme, est traitee par le tri « playlist » donne d'office aux rangees (shortcuts/template.xml et properties.xml).
"""
import time

import xbmc

from .commun import journal

MARQUEUR = "bingie_intro"
RESTE_MIN, PART_FIN, MARGE = 1.5, 0.10, 0.5      # secondes, part de la duree, secondes : le temps que l'arret soit pris en compte
FENETRE = 120            # secondes pour la voir commencer : elle ne joue qu'au demarrage de Kodi. Commencee, elle est suivie jusqu'au bout
AUTRE = "service.bingie.intro.arret"             # meme travail, ancien add-on separe


def surveiller():
    """Dans un fil, une fois par demarrage"""
    if xbmc.getCondVisibility("System.AddonIsEnabled(%s)" % AUTRE):
        return
    moniteur, lecteur, debut, vue = xbmc.Monitor(), xbmc.Player(), time.monotonic(), False        # monotonic : l'heure peut etre reglee entre-temps
    while (vue or time.monotonic() - debut < FENETRE) and not moniteur.waitForAbort(0.1 if vue else 0.5):
        try:
            if lecteur.isPlayingVideo() and MARQUEUR in lecteur.getPlayingFile():
                vue = True
                total, position = lecteur.getTotalTime(), lecteur.getTime()
                if total > 0 and total - position <= max(RESTE_MIN, total * PART_FIN + MARGE):
                    lecteur.stop()
                    journal("intro arretee a %.1f s sur %.1f s" % (position, total))
                    return
            elif vue:
                return
        except RuntimeError:
            pass                      # lecture terminee entre deux appels
