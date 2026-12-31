# -*- coding: utf-8 -*-
"""Demarrage du service de lecture de Bingie, en deux temps (2026-12-26).

Dans Kodi, les add-ons Python calculent chacun leur tour : tout ce que le service charge au demarrage retarde d'autant les
rangees de l'accueil, surtout sur un appareil lent. Il n'arrete donc d'abord que l'intro, puis charge le reste (coeur.py) des
que l'accueil montre quelque chose, ou tout de suite si l'on s'en sert : autre fenetre, video, demande du skin.
"""
import threading
import time

import xbmc

from resources.lib import intro
from resources.lib.commun import ID, lire_textes

PATIENCE = 60            # secondes : accueil sans rangee, ou sans reseau
PAS = 0.5
SPOTLIGHT, MENU = "Container(1508).NumItems", "900"
# rangees.py ; une copie du Spotlight ne compte que s'il est affiche. Rangees : le premier chiffre est la place d'« Accueil » dans le menu
GARDEES = ("String.IsEmpty(Window(Home).Property(Bingie.Frais)) + [!String.IsEmpty(Skin.String(Bingie.Rangee.1508)) + "
           "!Skin.HasSetting(DisableSpotlightContent) | %s]" % " | ".join(
               "!String.IsEmpty(Skin.String(Bingie.Rangee.%d300%d))" % (place, n) for place in range(1, 10) for n in range(3, 9)))
NEUF = "!Skin.HasSetting(BingieFirstStartupDone) | !Skin.HasSetting(BingieSecondStartupDone)"      # assistant : il attend le service
AFFICHE, TOUJOURS = "accueil affiche", "accueil toujours vide"
CHOISI, COMMANDE = "ListItem.Label", "System.CurrentControlID"


class Veille(xbmc.Monitor):
    """Recoit seule les demandes du skin : gardees pendant l'attente, puis transmises au fil de l'eau"""

    def __init__(self):
        super().__init__()
        self.gardees, self.suite = [], None

    def onNotification(self, expediteur, methode, donnees):
        if expediteur != ID:
            return
        if self.suite:
            self.suite(methode, donnees)
        else:
            self.gardees.append((methode, donnees))

    def transmettre(self, suite):
        self.suite, gardees, self.gardees = suite, self.gardees, []
        for methode, donnees in gardees:
            suite(methode, donnees)


def raison(veille, depuis):
    """Pourquoi charger le reste maintenant ; None : attendre encore"""
    condition = xbmc.getCondVisibility
    if veille.gardees:
        return "demande du skin"
    if xbmc.getSkinDir().startswith("skin.bingie") and condition(NEUF):
        return "premier demarrage"
    if time.monotonic() - depuis > PATIENCE:
        return TOUJOURS
    if condition("Player.HasMedia"):
        return None if condition("String.Contains(Player.Filename,%s)" % intro.MARQUEUR) else "lecture"
    if not condition("Window.IsActive(home)"):
        return None if condition("Window.IsActive(startup)") else "autre fenetre"
    if condition("System.HasActiveModalDialog") or condition(GARDEES):      # copies des rangees encore en chemin
        return None
    lus = lire_textes((SPOTLIGHT, CHOISI, COMMANDE)) or {}
    # rangees longues a venir : le skin donne la main au menu, dont le libelle ne dit rien des rangees
    if lus.get(SPOTLIGHT, "") not in ("", "0") or (lus.get(CHOISI) and lus.get(COMMANDE) != MENU):
        return AFFICHE
    return None


def vide():
    """L'accueil est a l'ecran, sans intro ni fenetre devant : ce que raison() attend encore, l'utilisateur l'attend aussi"""
    return xbmc.getCondVisibility("Window.IsActive(home) + !Player.HasMedia + !System.HasActiveModalDialog")


def main():
    threading.Thread(target=intro.surveiller, daemon=True).start()
    veille, depuis = Veille(), time.monotonic()
    pourquoi, attente, avant = None, 0.0, depuis
    while pourquoi is None:
        if veille.waitForAbort(PAS):
            return
        pourquoi, maintenant = raison(veille, depuis), time.monotonic()
        if vide():
            attente += maintenant - avant
        avant = maintenant
    from resources.lib import coeur
    coeur.main(veille, "%s, apres %.0f s" % (pourquoi, time.monotonic() - depuis), attente if pourquoi in (AFFICHE, TOUJOURS) else None,
               pourquoi == TOUJOURS)


if __name__ == "__main__":
    main()
