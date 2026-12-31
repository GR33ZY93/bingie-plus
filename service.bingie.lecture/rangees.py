# -*- coding: utf-8 -*-
"""Rangees de l'accueil telles qu'elles etaient la derniere fois (2026-12-26).

Au demarrage, chaque rangee demandee a TMDb Helper recharge tout son code, et les add-ons Python passent un par un : sur un
appareil lent, la premiere met 40 secondes. Ce greffon rend la copie faite par le service (resources/lib/rangees_gardees.py),
puis le skin redemande la vraie rangee (1080i/IncludesRangees.xml). Il n'importe donc presque rien.
Adresse : plugin://service.bingie.lecture/?<numero de la rangee>&<adresse de la vraie rangee>
"""
import json
import os
import sys
import time
import zlib

import xbmc
import xbmcgui
import xbmcplugin
import xbmcvfs

DOSSIER = "special://profile/addon_data/service.bingie.lecture/rangees/"
AGE = 14 * 86400
APRES, TOUTES = "00:06", "00:01"      # minutes:secondes, d'ici les vraies : une copie peut encore venir ; toutes sont rendues
RENDUE = "Bingie.Rendue.%s"
TEXTES = (("title", "setTitle"), ("plot", "setPlot"), ("tagline", "setTagLine"), ("mpaa", "setMpaa"), ("premiered", "setPremiered"),
          ("showtitle", "setTvShowTitle"), ("trailer", "setTrailer"), ("imdbnumber", "setIMDBNumber"), ("lastplayed", "setLastPlayed"),
          ("firstaired", "setFirstAired"))
NOMBRES = (("year", "setYear"), ("runtime", "setDuration"), ("playcount", "setPlaycount"), ("userrating", "setUserRating"))
LISTES = (("genre", "setGenres"), ("director", "setDirectors"), ("writer", "setWriters"), ("studio", "setStudios"), ("country", "setCountries"))


def signature(adresse):
    """La meme rangee, avec ou sans son signal de rechargement"""
    return "%08x" % zlib.crc32("&".join(p for p in adresse.split("&") if not p.startswith("reload=")).encode("utf-8"))


def lire(numero, adresse):
    if not numero.isdigit():
        return None
    try:
        with open(xbmcvfs.translatePath(DOSSIER + numero + ".json"), encoding="utf-8") as f:
            copie = json.load(f)
        if copie["signature"] == signature(adresse) and 0 <= time.time() - copie["date"] < AGE:
            return copie
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def element(e):
    li = xbmcgui.ListItem(e.get("label", ""), e.get("label2", ""), path=e["file"], offscreen=True)
    li.setArt(e.get("art") or {})
    li.setProperties({k: str(v) for k, v in (e.get("customproperties") or {}).items()})
    v = li.getVideoInfoTag()
    genre = e.get("type") or ""
    if genre not in ("", "unknown"):
        v.setMediaType(genre)
    for nom, poser in TEXTES:
        if e.get(nom):
            getattr(v, poser)(e[nom])
    for nom, poser in NOMBRES:
        if e.get(nom):
            getattr(v, poser)(int(e[nom]))
    for nom, poser in LISTES:
        if e.get(nom):
            getattr(v, poser)(e[nom])
    if e.get("rating"):
        v.setRating(float(e["rating"]), int(str(e.get("votes") or 0).replace(",", "") or 0))
    for nom, poser in (("season", v.setSeason), ("episode", v.setEpisode)):       # pour une serie : leur nombre
        if e.get(nom, -1) >= 0:
            poser(e[nom])
    if e.get("uniqueid"):
        v.setUniqueIDs({k: str(i) for k, i in e["uniqueid"].items()})
    reprise = e.get("resume") or {}
    if reprise.get("position"):
        v.setResumePoint(reprise["position"], reprise.get("total") or 0)
    if e.get("id"):
        v.setDbId(e["id"])
    return e["file"], li, e.get("filetype") == "directory"


def delai(numero):
    """Le skin demande toutes ses rangees d'un coup, trois a la fois : la derniere rendue, plus rien a attendre. Une marque par rangee
    et non un compteur : deux rendues au meme instant y compteraient pour une"""
    accueil = xbmcgui.Window(10000)
    accueil.setProperty(RENDUE % numero, "1")
    attendues = [n[:-5] for n in os.listdir(xbmcvfs.translatePath(DOSSIER)) if n.endswith(".json")]
    return TOUTES if all(accueil.getProperty(RENDUE % n) for n in attendues) else APRES


def main(prise, demande):
    numero, _, adresse = demande[1:].partition("&")
    copie = lire(numero, adresse)
    try:
        elements = [element(e) for e in copie["elements"]] if copie else None
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        xbmc.log("[service.bingie.lecture] rangee gardee %s illisible : %s" % (numero, type(e).__name__), xbmc.LOGWARNING)
        elements = None
    if elements is None:
        xbmcplugin.endOfDirectory(prise, False, cacheToDisc=False)
        if numero:                      # rangee changee depuis, ou copie perdue : toutes les vraies, sans attendre
            xbmc.executebuiltin("SetProperty(Bingie.Frais,1,Home)")
        return
    if copie.get("contenu"):
        xbmcplugin.setContent(prise, copie["contenu"])
    xbmcplugin.addDirectoryItems(prise, elements, len(elements))
    xbmcplugin.endOfDirectory(prise, cacheToDisc=False)
    # meme nom : l'alarme repart de zero a chaque rangee
    xbmc.executebuiltin("AlarmClock(bingie_frais,SetProperty(Bingie.Frais,1,Home),%s,silent)" % delai(numero))


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
