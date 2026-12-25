# -*- coding: utf-8 -*-
"""Reprend les reglages de l'add-on Trakt (2026-12-24) : une fois au premier demarrage, puis sur demande.

Seuls des choix sont copies ; ni le compte ni le jeton ne sont lus. Rien n'est change dans l'add-on Trakt.
"""
import xbmc
import xbmcaddon

from .commun import ID, journal, notifier, texte

FAIT = "trakt.repris"
OUI_NON = {"rate_movie": "note.actif", "rate_episode": "note.episode", "rate_rerate": "note.refaire",
           "scrobble_movie": "vus.film", "scrobble_episode": "vus.episode", "scrobble_notification": "vus.notifier",
           "scrobble_fallback": "vus.titre", "scrobble_secondary_title": "vus.titre2",
           "ExcludeHTTP": "exclure.http", "ExcludePlugin": "exclure.plugin", "ExcludeScript": "exclure.script"}
NOMBRES = {"rate_min_view_time": ("note.seuil", 0, 100), "rating_default": ("note.depart", 1, 10),
           "scrobble_start_offset": ("vus.decalage", 0, 60)}
DOSSIERS = 12


def au_premier_demarrage():
    a = xbmcaddon.Addon(ID)
    if not a.getSettingBool(FAIT):
        copier(a)
        a.setSettingBool(FAIT, True)


def sur_demande():
    fait = copier(xbmcaddon.Addon(ID))
    notifier("Trakt", texte(32157 if fait else 32158))


def copier(a):
    if not xbmc.getCondVisibility("System.AddonIsEnabled(script.trakt)"):
        return False
    try:
        source = xbmcaddon.Addon("script.trakt")
    except RuntimeError:
        return False
    for de, vers in OUI_NON.items():
        valeur = source.getSetting(de)
        if valeur in ("true", "false"):
            a.setSettingBool(vers, valeur == "true")
    for de, (vers, bas, haut) in NOMBRES.items():
        valeur = source.getSetting(de)
        if valeur.isdigit():
            a.setSettingInt(vers, max(bas, min(haut, int(valeur))))
    dossiers = []
    for n in [""] + list(range(2, DOSSIERS + 1)):
        if source.getSetting("ExcludePathOption%s" % n) == "true" and source.getSetting("ExcludePath%s" % n):
            dossiers.append(source.getSetting("ExcludePath%s" % n))
    for n in range(1, DOSSIERS + 1):
        a.setSettingString("exclure.dossier%d" % n, dossiers[n - 1] if n <= len(dossiers) else "")
    a.setSettingBool("trakt.demande", True)          # ses choix valent reponse a la question de accord.py
    journal("reglages de l'add-on Trakt repris")
    return True
