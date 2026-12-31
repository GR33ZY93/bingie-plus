# -*- coding: utf-8 -*-
"""Reglages de l'add-on montres dans la page « Bingie Plus features » du skin (2026-12-27).

Ils restent enregistres ICI : le skin ne fait que montrer leur etat, pose dans la fenetre Home, et demander un changement
(NotifyAll « reglage.<nom> »). Un seul etat, donc jamais deux avis, et une remise a zero du skin ne les perd pas.
  Bingie.Reglage.<nom>    « 1 » si allume ; pour un nombre, sa valeur
  Bingie.Reglages         la page du skin les montre : settings.xml cache alors les siens et ne garde que les reglages avances
"""
import re
import threading

import xbmc
import xbmcaddon
import xbmcgui

from . import conversion
from .commun import ID, texte

PRETS, ETAT, DEPUIS = "Bingie.Reglages", "Bingie.Reglage.%s", (1, 1, 38)        # premiere version du skin qui a la page
SANS = re.compile(r"1\.2\.0~beta[1-4](?!\d)")        # publiees avant la page, malgre un numero plus grand
OPTIONS = ("recul.actif", "langue.actif", "langue.notifier", "hors.actif", "videovide.actif", "menupause.actif", "passer.actif", "passer.auto",
           "scene.debut", "scene.actif", "rangees.actif", "clavier.actif", "recherches.actif", "note.actif", "note.episode", "note.refaire",
           "vus.film", "vus.episode", "vus.notifier")
# nombre : (choix proposes, intitule de la fenetre) ; memes bornes que settings.xml
NOMBRES = {"recul.pause": ((10, 20, 30, 60, 90, 120, 180, 300, 600), 32012), "recul.secondes": (tuple(range(2, 11)) + (15, 20, 30), 32013),
           "note.seuil": (tuple(range(50, 101, 5)), 32102), "note.depart": (tuple(range(1, 11)), 32129),
           "passer.duree": ((5, 10, 15, 20, 30, 45, 60, 0), 32295)}
MOTS = {("passer.duree", 0): 32296}         # nombre qui se dit en toutes lettres ; propose en dernier
ACCORD = {"passer.actif": (32250, 32256, 32281, 32280)}      # envoie quelque chose a un site : dit avant d'allumer


def page_presente():
    """Le skin en service a la page ; un autre skin, ou un Bingie Plus plus ancien, laisse les reglages dans l'add-on"""
    if xbmc.getSkinDir() != conversion.NEUF:
        return False
    try:
        version = xbmcaddon.Addon(conversion.NEUF).getAddonInfo("version")
    except RuntimeError:
        return False
    return not SANS.match(version) and tuple(int(n) for n in re.findall(r"\d+", version)[:3]) >= DEPUIS


class PageReglages:
    def __init__(self):
        self.accueil, self.pose, self.verrou = xbmcgui.Window(10000), {}, threading.Lock()
        self.publier()

    def publier(self):
        a, etats = xbmcaddon.Addon(ID), {}
        if page_presente():
            etats = {ETAT % n: "1" if a.getSettingBool(n) else "" for n in OPTIONS}
            etats.update({ETAT % n: self.dire(n, a.getSettingInt(n)) for n in NOMBRES})
            etats[PRETS] = "1"
        for nom in set(self.pose) | set(etats) | {PRETS}:
            valeur = etats.get(nom, "")
            if valeur:
                self.accueil.setProperty(nom, valeur)
            else:
                self.accueil.clearProperty(nom)
        self.pose = etats

    @staticmethod
    def dire(nom, valeur):
        return texte(MOTS[nom, valeur]) if (nom, valeur) in MOTS else str(valeur)

    def surveiller(self):
        """Skin change en cours de route"""
        if bool(self.pose) != page_presente():
            self.publier()

    def changer(self, nom):
        """Demande de la page ; un nom inconnu est ignore"""
        if nom in OPTIONS or nom in NOMBRES:
            threading.Thread(target=self.appliquer, args=(nom,), daemon=True).start()

    def appliquer(self, nom):
        if not self.verrou.acquire(blocking=False):          # une fenetre est deja ouverte
            return
        try:
            a = xbmcaddon.Addon(ID)
            if nom in NOMBRES:
                choix, titre = NOMBRES[nom]
                actuel = a.getSettingInt(nom)
                choix = sorted(set(choix) | {actuel}, key=lambda c: ((nom, c) in MOTS, c))
                n = xbmcgui.Dialog().select(texte(titre), [self.dire(nom, c) for c in choix], preselect=choix.index(actuel))
                if n < 0 or choix[n] == actuel:
                    return
                a.setSettingInt(nom, choix[n])
            else:
                allumer = not a.getSettingBool(nom)
                if allumer and nom in ACCORD:
                    titre, message, non, oui = (texte(t) for t in ACCORD[nom])
                    if not xbmcgui.Dialog().yesno(titre, message, non, oui):
                        return
                a.setSettingBool(nom, allumer)
                if allumer and nom in ("vus.film", "vus.episode"):
                    a.setSettingBool("trakt.importe", False)          # choisi ici : ce n'est plus un choix repris de l'add-on Trakt
            self.publier()
        finally:
            self.verrou.release()

    def fermer(self):
        for nom in list(self.pose):
            self.accueil.clearProperty(nom)
