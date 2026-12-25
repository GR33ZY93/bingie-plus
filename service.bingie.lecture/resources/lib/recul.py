# -*- coding: utf-8 -*-
"""Recul de quelques secondes a la reprise d'une longue pause (2026-12-22, choix D5).

Le saut se fait A LA REPRISE et non pendant la pause : l'image arretee ne bouge pas sous les
yeux de celui qui la regarde. Rien n'est fait si la position a change pendant la pause (avance
ou retour volontaire), au tout debut du film, ou sur un direct (duree inconnue).
"""
import time

from .commun import journal

TOLERANCE = 3.0      # secondes d'ecart au-dela desquelles on tient la position pour changee expres


class Recul:
    def __init__(self, lecteur, reglages):
        self.lecteur, self.reglages = lecteur, reglages
        self.pause = None

    def en_pause(self):
        self.pause = None
        try:
            if self.lecteur.isPlayingVideo() and self.lecteur.getTotalTime() > 0:
                self.pause = (time.time(), self.lecteur.getTime(), self.lecteur.getPlayingFile())
        except RuntimeError:
            pass

    def reprise(self):
        pause, self.pause = self.pause, None
        if not pause or not self.reglages.recul_actif:
            return
        duree = time.time() - pause[0]
        if duree < self.reglages.recul_pause:
            return
        try:
            position = self.lecteur.getTime()
            if self.lecteur.getPlayingFile() != pause[2] or abs(position - pause[1]) > TOLERANCE:
                return
            cible = pause[1] - self.reglages.recul_secondes
            if cible < 1:
                return
            self.lecteur.seekTime(cible)
            journal("pause de %d s : reprise %d s plus tot" % (duree, self.reglages.recul_secondes))
        except RuntimeError:
            pass

    def oublier(self):
        self.pause = None
