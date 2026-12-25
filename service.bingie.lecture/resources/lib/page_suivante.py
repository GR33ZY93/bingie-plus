# -*- coding: utf-8 -*-
"""Garde la case « Next page » au bout des rangees (2026-12-25).

TMDb Helper la met en dernier, apres 20 titres par page chargee (reglages « page multiplier »). Le skin coupe chaque rangee a son
propre nombre de titres (WidgetsGlobalLimit) : trop petit, il enleve la case, sans que rien ne le dise. Une fois par demarrage, si la
case est demandee dans TMDb Helper, la limite est relevee juste ce qu'il faut ; jamais abaissee. Elle vaut au chargement suivant de l'accueil.
"""
import xbmc
import xbmcaddon

from . import conversion
from .accueil import CALME, PRET
from .commun import journal

AIDE, LIMITE = "plugin.video.themoviedb.helper", "WidgetsGlobalLimit"
MULTIPLES = ("pagemulti_tmdb", "pagemulti_trakt", "pagemulti_sync")
PAGE, MARGE, PLAFOND = 20, 5, 205


def limite_voulue(reglages, actuelle):
    """Nouvelle limite, ou None s'il n'y a rien a changer. `reglages` : {nom: texte} de TMDb Helper"""
    if reglages.get("widgets_nextpage") != "true" or not actuelle.isdigit() or int(actuelle) == 0:
        return None                 # case non demandee ; limite absente ou nulle : Kodi ne coupe rien
    pages = max([int(reglages.get(m, "")) for m in MULTIPLES if reglages.get(m, "").isdigit()] or [1])
    if int(actuelle) > pages * PAGE:
        return None
    return str(pages * PAGE + MARGE) if pages * PAGE + MARGE <= PLAFOND else None


class PageSuivante:
    def __init__(self):
        self.fait = False

    def surveiller(self):
        if self.fait or xbmc.getSkinDir() != conversion.NEUF or not xbmc.getCondVisibility("%s + %s" % (PRET, CALME)):
            return
        self.fait = True
        try:
            aide = xbmcaddon.Addon(AIDE)
        except RuntimeError:
            return
        voulue = limite_voulue({n: aide.getSetting(n) for n in ("widgets_nextpage",) + MULTIPLES},
                               xbmc.getInfoLabel("Skin.String(%s)" % LIMITE).strip())
        if voulue:
            xbmc.executebuiltin("Skin.SetString(%s,%s)" % (LIMITE, voulue))
            journal("rangees : limite portee a %s titres pour garder la case « Next page »" % voulue)
