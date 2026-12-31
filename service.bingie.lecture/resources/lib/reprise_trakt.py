# -*- coding: utf-8 -*-
"""Reprend les reglages de l'add-on Trakt (2026-12-24) : une fois au premier demarrage, puis sur demande.

Seuls des choix sont copies ; ni le compte ni le jeton ne sont lus. Rien n'est change dans l'add-on Trakt.
Ses envois sont allumes d'origine : sans compte connecte, ils ne disent rien de ce que veut l'utilisateur. Ils ne sont alors pas
copies, et la question de accord.py reste a poser.
"""
import xbmc
import xbmcaddon

from .commun import ID, journal, notifier, texte
from .video import addon_connecte, addon_trakt

FAIT, IMPORTE, REVU = "trakt.repris", "trakt.importe", "trakt.revu"
OUI_NON = {"rate_movie": "note.actif", "rate_episode": "note.episode", "rate_rerate": "note.refaire",
           "scrobble_movie": "vus.film", "scrobble_episode": "vus.episode", "scrobble_notification": "vus.notifier",
           "scrobble_fallback": "vus.titre", "scrobble_secondary_title": "vus.titre2",
           "ExcludeHTTP": "exclure.http", "ExcludePlugin": "exclure.plugin", "ExcludeScript": "exclure.script"}
NOMBRES = {"rate_min_view_time": ("note.seuil", 0, 100), "rating_default": ("note.depart", 1, 10),
           "scrobble_start_offset": ("vus.decalage", 0, 60)}
ENVOIS = ("vus.film", "vus.episode")
DOSSIERS = 12


def au_premier_demarrage():
    a = xbmcaddon.Addon(ID)
    if not a.getSettingBool(FAIT):
        copier(a)
        a.setSettingBool(FAIT, True)
    elif not a.getSettingBool(REVU):        # installe avant le 29/12/2026 : l'add-on Trakt envoie encore, ce service n'a donc jamais pris le relais
        if any(a.getSettingBool(n) and addon_trakt("scrobble", g) for n, g in zip(ENVOIS, ("movie", "episode"))):
            a.setSettingBool(IMPORTE, True)
    a.setSettingBool(REVU, True)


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
    connecte = addon_connecte()
    for de, vers in OUI_NON.items():
        valeur = source.getSetting(de)
        if valeur in ("true", "false") and (connecte or vers not in ENVOIS):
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
    if connecte:
        a.setSettingBool("trakt.demande", True)      # ses choix valent reponse a la question de accord.py, tant qu'il s'en charge
        if any(a.getSettingBool(n) for n in ENVOIS):
            a.setSettingBool(IMPORTE, True)          # et avec son compte : accord.py demande avant de prendre le relais
    journal("reglages de l'add-on Trakt repris")
    return True
