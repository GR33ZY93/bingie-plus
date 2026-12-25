# -*- coding: utf-8 -*-
"""Reprend dans TMDb Helper les reglages et les lecteurs de TMDb Bingie Helper, l'add-on du Bingie de matke (2026-12-25).

Appele par reprise_matke.py, apres l'accueil et les reglages du skin. L'ancien add-on n'est que lu, meme desinstalle : ses
donnees suffisent. Un reglage deja choisi dans TMDb Helper est garde ; un fichier deja present aussi. Ne sont jamais repris :
cles, comptes, jetons et leur partage ; mise a jour automatique de la bibliotheque (elle ecrirait seule, en double de l'ancien
add-on) ; dossier de la base (un seul add-on par base) ; journaux.
"""
import os
import xml.etree.ElementTree as ET

import xbmc
import xbmcaddon

from . import conversion
from .commun import journal

AIDE = "plugin.video.themoviedb.helper"
MEMES = ("language", "ignore_regionreleasefilter", "mpaa_prefix", "flatten_seasons", "widgets_nextpage", "calendar_flatten",
         "nextaired_linklibrary", "calendar_art", "trakt_nextepisodesort", "nextepisodes_usecalendar", "movies_library",
         "tvshows_library", "auto_update", "ignore_folderchecking", "alternative_nfo", "fanarttv_lookup", "trakt_becausewatchedseed",
         "trakt_cacheownlists", "default_player_provider", "default_player_kodi", "combined_players", "bundled_players", "players_url",
         "provider_allowlist", "service_container_content_fallback", "pagemulti_tmdb", "pagemulti_trakt", "pagemulti_sync",
         "contextmenu_related_lists", "contextmenu_refresh_details", "contextmenu_add_to_library", "contextmenu_make_node",
         "genre_icon_location", "trakt_genre_icon_location", "provider_icon_location", "startup_notifications", "sync_notifications",
         "connection_notifications", "dummy_duration", "dummy_delay", "only_resolve_strm", "force_recache_kodidb",
         "use_alternate_api_url", "max_threads")
LECTEURS = ("default_player_movies", "default_player_episodes")         # « lecteur.json play_movie » : seulement si le fichier existe
QUALITE = {"0": "4", "1": "1", "2": "2", "3": "3"}                      # « Original » est passe de 0 a 4
REPERES = "trakt_watchedindicators"                                     # allume d'origine dans l'ancien, eteint dans le nouveau
TRAKT = "script.module.tmdbhelper.sync.trakt"                            # il garde ces trois choix pour lui, et ne relit plus ceux de TMDb Helper
CHEZ_TRAKT = {"trakt_cacheownlists": "cache_own_lists", "trakt_genre_icon_location": "genre_icon_location",
              "nextepisodes_usecalendar": "use_calendar"}
DOSSIERS = ("players", "reconfigured_players", "nodes")


def lire(chemin):
    """{nom: (valeur, garde d'origine)} ; aucun fichier : rien n'a ete change"""
    try:
        racine = ET.parse(chemin).getroot()
    except FileNotFoundError:
        return {}
    return {s.get("id"): (s.text or "", s.get("default") == "true") for s in racine.iter("setting") if s.get("id")}


def a_poser(avant, apres, existe):
    """[(nom, valeur)]. `existe(fichier)` : ce lecteur est-il disponible dans TMDb Helper ?"""
    def libre(nom):
        return nom not in apres or apres[nom][1]

    voulus = []
    for nom in MEMES + LECTEURS + ("artwork_quality", REPERES):
        valeur, origine = avant.get(nom, ("", True))
        if nom == REPERES:
            origine = valeur != "true"
        if origine or not libre(nom):
            continue
        if nom == "artwork_quality":
            valeur = QUALITE.get(valeur, "")
        elif nom in LECTEURS and not existe(valeur.split(" ")[0]):
            continue
        valeur = conversion.convertir(valeur)
        if valeur and valeur != apres.get(nom, ("",))[0]:
            voulus.append((nom, valeur))
    return voulus


def copier(source, cible):
    """Fichiers JSON absents de la cible ; l'adresse de l'ancien add-on y devient celle du nouveau"""
    faits = 0
    for d in DOSSIERS:
        de, vers = os.path.join(source, d), os.path.join(cible, d)
        for f in sorted(os.listdir(de)) if os.path.isdir(de) else ():
            fin = os.path.join(vers, f)
            if not f.lower().endswith(".json") or not os.path.isfile(os.path.join(de, f)) or os.path.exists(fin):
                continue
            try:
                with open(os.path.join(de, f), encoding="utf-8") as lu:
                    contenu = conversion.convertir(lu.read())
                os.makedirs(vers, exist_ok=True)
                with open(fin + ".neuf", "w", encoding="utf-8") as ecrit:
                    ecrit.write(contenu)
                os.replace(fin + ".neuf", fin)
                faits += 1
            except (OSError, ValueError) as e:
                journal("reprise de %s/%s impossible : %s" % (d, f, e), xbmc.LOGWARNING)
                if os.path.isfile(fin + ".neuf"):
                    os.remove(fin + ".neuf")
    return faits


def chez_trakt(donnees, avant):
    """Module Trakt absent : rien a faire, il prendra les choix de TMDb Helper a sa premiere utilisation"""
    try:
        module, deja = xbmcaddon.Addon(TRAKT), lire(os.path.join(donnees, TRAKT, "settings.xml"))
        for nom, sien in CHEZ_TRAKT.items():
            valeur, origine = avant.get(nom, ("", True))
            if valeur and not origine and deja.get(sien, ("", True))[1]:
                module.setSetting(sien, conversion.convertir(valeur))
    except (RuntimeError, TypeError, ET.ParseError) as e:
        journal("reglages du module Trakt laisses : %s" % e)


def reprendre(donnees):
    """(reglages poses, fichiers copies), ou None si TMDb Bingie Helper n'a rien laisse. `donnees` : le dossier addon_data"""
    source, cible = os.path.join(donnees, conversion.COPIE), os.path.join(donnees, AIDE)
    if not os.path.isdir(source):
        return None
    aide = xbmcaddon.Addon(AIDE)                    # absent ou desactive : RuntimeError, avant toute ecriture
    avant, apres = lire(os.path.join(source, "settings.xml")), lire(os.path.join(cible, "settings.xml"))
    fichiers = copier(source, cible)
    fournis = os.path.join(aide.getAddonInfo("path"), "resources", "players")
    lieux = [os.path.join(cible, "players"), os.path.join(cible, "reconfigured_players"), fournis]
    poses = []
    for nom, valeur in a_poser(avant, apres, lambda f: any(os.path.isfile(os.path.join(x, f)) for x in lieux)):
        try:
            aide.setSetting(nom, valeur)
            if aide.getSetting(nom) == valeur:
                poses.append(nom)
                continue
        except (RuntimeError, TypeError) as e:
            journal("TMDb Helper, %s : %s" % (nom, e), xbmc.LOGWARNING)
        journal("TMDb Helper a refuse le reglage %s" % nom, xbmc.LOGWARNING)
    chez_trakt(donnees, avant)
    journal("reprise de %s : %d fichiers ; reglages : %s" % (conversion.COPIE, fichiers, ", ".join(poses) or "aucun"))
    return len(poses), fichiers
