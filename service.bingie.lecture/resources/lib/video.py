# -*- coding: utf-8 -*-
"""Ce que la video en cours est pour Trakt : film ou episode, identifiants, titre (2026-12-24).

Ordre de recherche : identifiants poses par l'add-on qui lit la video (« tmdb », « imdb », et « tvshow.* » pour un
episode), puis la propriete script.trakt.ids que plusieurs add-ons posent a l'intention de l'add-on Trakt, puis le
titre. Le « tmdb » nu d'un episode n'est pas utilise : selon l'add-on, c'est celui de la serie ou celui de l'episode.
Bibliotheque de Kodi : le « tmdb » d'un episode est celui de l'episode ; la serie se demande a Kodi (serie_locale).
"""
import json
import re
import time

import xbmc
import xbmcaddon
import xbmcgui

from .commun import rpc

ANNONCE, SCRIPT = "script.trakt.ids", "script.trakt.paused"       # proprietes de la fenetre Home, convention de l'add-on Trakt
TELEVISION = "PVR.IsPlayingTv | PVR.IsPlayingRadio | PVR.IsPlayingRecording"
LU = " "                 # ajoute a une annonce lue : sans effet pour qui la relit, et celle de la video suivante ne l'a pas
TARD = 5                 # secondes : un add-on peut poser son annonce juste apres le debut de la lecture
PEREMPTION = 45          # secondes sans video ni fenetre ouverte : la lecture annoncee n'est jamais partie
FIN = 4                  # secondes, deux releves de position : plus pres de la fin, une lecture terminee est complete
PART = 0.9               # ou au-dela de cette part
RETOUR = 10              # secondes : un recul plus grand, que Kodi n'a pas annonce comme un saut, est suspect
CONFIRME = 4             # secondes jouees depuis la : la position est bien celle de cette video
_vue = ["", 0.0]         # annonce en attente, et depuis quand
_debut = [0.0, False]    # debut de la derniere video, et si elle est encore en cours


def propres(ids):
    r = {}
    for nom in ("tmdb", "tvdb"):
        if str(ids.get(nom) or "").isdigit() and int(ids[nom]):
            r[nom] = int(ids[nom])
    if str(ids.get("imdb") or "").startswith("tt"):
        r["imdb"] = ids["imdb"]
    return r


def annonce():
    """Annonce de l'add-on qui lit la video : (identifiants, saison, episode) ; saison et episode a None pour un film"""
    try:
        d = json.loads(xbmcgui.Window(10000).getProperty(ANNONCE) or "{}")
        numeros = [int(d[n]) if d.get(n) not in (None, "") else None for n in ("season", "episode")]
        return propres(d), numeros[0], numeros[1]
    except (ValueError, TypeError, AttributeError):
        return {}, None, None


def annonces(saison=None, episode=None):
    """Identifiants annonces, s'ils parlent bien de cet episode ; sans numeros : d'un film. L'annonce d'un film jamais lance
    peut trainer : sans numeros, elle ne dit rien d'un episode, dont le titre de la serie suffit"""
    ids, s, e = annonce()
    return ids if (s, e) == (saison, episode) else {}


def perimer_annonce():
    """Boucle du service, hors lecture : efface l'annonce d'une lecture qui n'est jamais partie. Sinon elle donnerait
    son titre a la video suivante. Une fenetre ouverte (choix de la source) suspend le compte."""
    if time.monotonic() - _debut[0] < TARD and xbmc.getCondVisibility("Player.HasMedia"):
        marquer_annonce()
    if xbmc.getCondVisibility("Player.HasMedia | System.HasActiveModalDialog | System.AddonIsEnabled(script.trakt)"):
        _vue[1] = time.time()
        return
    valeur = xbmcgui.Window(10000).getProperty(ANNONCE)
    if valeur != _vue[0]:
        _vue[:] = [valeur, time.time()]
    elif valeur and time.time() - _vue[1] > PEREMPTION:
        oublier_annonce(tout=True)


def prendre_annonce():
    """Au debut d'une video, une fois l'annonce lue"""
    _debut[:] = [time.monotonic(), True]
    marquer_annonce()


def marquer_annonce():
    if not xbmc.getCondVisibility("System.AddonIsEnabled(script.trakt)"):
        accueil = xbmcgui.Window(10000)
        for nom in (ANNONCE, SCRIPT):
            valeur = accueil.getProperty(nom)
            if valeur and not valeur.endswith(LU):
                accueil.setProperty(nom, valeur + LU)


def serie_locale(tag):
    """Serie d'un episode de la bibliotheque de Kodi : (identifiants, annee) ; ({}, 0) ailleurs"""
    numero = tag.getDbId()
    if numero < 1 or tag.getMediaType() != "episode":
        return {}, 0
    e = (rpc("VideoLibrary.GetEpisodeDetails", episodeid=numero, properties=["tvshowid"]) or {}).get("episodedetails") or {}
    if e.get("tvshowid", 0) < 1:
        return {}, 0
    s = (rpc("VideoLibrary.GetTVShowDetails", tvshowid=e["tvshowid"], properties=["uniqueid", "year"]) or {}).get("tvshowdetails") or {}
    return propres(s.get("uniqueid") or {}), s.get("year") or 0


def serie_tmdb(tag):
    """Identifiant TMDb de la SERIE, en texte, ou "". Le « tmdb » nu ne vaut que hors de la bibliotheque"""
    ident = tag.getUniqueID("tvshow.tmdb")
    if not ident:
        ident = serie_locale(tag)[0].get("tmdb", "") if tag.getDbId() > 0 else tag.getUniqueID("tmdb")
    return str(ident) if str(ident or "").isdigit() else ""


def terminer(v):
    """« Lecture terminee » de Kodi : la vraie fin, ou un flux coupe en route, qu'il annonce de la meme facon. La position
    n'est relevee que toutes les deux secondes : pres de la fin, elle devient la fin ; ailleurs, elle reste ce qu'elle est"""
    if v["duree"] and v["position"] >= min(PART * v["duree"], max(v["duree"] - FIN, 0.5 * v["duree"])):
        v["position"] = v["duree"]


def identifier(lecteur):
    """Dictionnaire de la video en cours, ou None si elle n'est ni un film ni un episode"""
    try:
        tag, fichier = lecteur.getVideoInfoTag(), lecteur.getPlayingFile()
        genre = tag.getMediaType()
        # video vide de TMDb Helper ; television en direct et enregistrements : rien ne dit surement ce qu'ils sont
        # (getPlayingFile rend l'adresse du flux, que l'extension TV remplace parfois ; Kodi range le titre de l'episode a la place de la serie)
        origine = xbmc.getInfoLabel("Player.FilenameAndPath")
        if fichier.endswith("dummy.mp4") or fichier.startswith("pvr://") or origine.startswith("pvr://") or xbmc.getCondVisibility(TELEVISION):
            return None
        if genre in ("", "video"):          # genre oublie par l'add-on : devine si un identifiant ou une serie le confirme
            numeros = tag.getSeason() >= 0 and tag.getEpisode() > 0
            if numeros and (tag.getTVShowTitle() or propres({n: tag.getUniqueID("tvshow." + n) for n in ("tmdb", "imdb", "tvdb")})):
                genre = "episode"
            elif annonce()[1] is not None and annonce()[2] is not None:
                genre = "episode"
            elif numeros:                   # un episode, d'une serie inconnue : surtout pas un film
                return None
            elif propres({"tmdb": tag.getUniqueID("tmdb"), "imdb": tag.getUniqueID("imdb") or tag.getIMDBNumber()}) or annonces():
                genre = "movie"
        if genre not in ("movie", "episode"):
            return None
        v = {"genre": genre, "fichier": fichier, "origine": origine, "annee": tag.getYear(), "saison": None, "episode": None,
             "position": 0.0, "duree": 0.0}
        if genre == "movie":
            v["titre"] = tag.getTitle()
            v["ids"] = propres({"tmdb": tag.getUniqueID("tmdb"), "imdb": tag.getUniqueID("imdb") or tag.getIMDBNumber()}) or annonces()
            v["nom"] = v["titre"]
            v["entete"] = "%s (%s)" % (v["titre"], v["annee"]) if v["annee"] else v["titre"]
            return v if v["ids"] or v["titre"] and v["annee"] else None
        v["titre"], v["saison"], v["episode"] = tag.getTVShowTitle(), tag.getSeason(), tag.getEpisode()
        if v["saison"] < 0 or v["episode"] < 1:
            v["saison"], v["episode"] = annonce()[1:]
            if v["saison"] is None or not v["episode"]:
                return None
        locale, annee = serie_locale(tag)
        v["ids"] = propres({n: tag.getUniqueID("tvshow." + n) for n in ("tmdb", "imdb", "tvdb")}) or locale or annonces(
            v["saison"], v["episode"])
        v["nom"] = v["entete"] = " · ".join(m for m in (v["titre"], "S%s E%s" % (v["saison"], v["episode"]), tag.getTitle()) if m)
        v["annee"] = annee                  # de la serie ; celle que donne Kodi est celle de l'episode
        return v if v["ids"] or v["titre"] else None
    except RuntimeError:                    # lecture deja arretee
        return None


def relever(lecteur, v):
    """Position et duree de la video ; faux si elle n'est plus a l'ecran"""
    try:
        if lecteur.isPlayingVideo() and lecteur.getPlayingFile() == v["fichier"] and not suivant(lecteur.getVideoInfoTag(), v):
            position, duree = lecteur.getTime(), lecteur.getTotalTime()
            if duree > 0 and position >= 0 and not recul_suspect(v, position):    # un flux qui se coupe donne 0 : garder la mesure
                v["position"], v["duree"] = position, duree
                return True
    except RuntimeError:
        pass
    return False


def recul_suspect(v, position):
    """Vrai pour un retour en arriere que rien n'explique. Quand Up Next enchaine, Kodi ouvre l'episode suivant avant de l'annoncer :
    pendant deux ou trois secondes, il donne encore le nom du premier avec la position du second, zero. L'episode fini partait alors
    chez Trakt a 0 % (31/12/2026). Un saut demande est annonce (onPlayBackSeek) : la position est deja la bonne"""
    if position >= v["position"] - RETOUR or xbmc.getCondVisibility("Player.Rewinding"):
        v.pop("retour", None)
        return False
    v["retour"] = min(position, v.get("retour", position))
    if position - v["retour"] < CONFIRME:
        return True
    del v["retour"]
    return False


def suivant(tag, v):
    """Vrai si Kodi montre deja un autre episode : certains lecteurs gardent la meme adresse d'un episode a l'autre"""
    return v["genre"] == "episode" and tag.getEpisode() > 0 and tag.getSeason() >= 0 \
        and (tag.getSeason(), tag.getEpisode()) != (v["saison"], v["episode"])


def meme_titre(a, b):
    """Vrai si ces deux descriptions sont le meme film ou le meme episode. Les identifiants ont pu etre completes par Trakt. Sans
    identifiant commun, le titre et l'annee : deux films peuvent porter le meme nom"""
    if any(a[n] != b[n] for n in ("genre", "saison", "episode")):
        return False
    communs = [n for n in a["ids"] if n in b["ids"]]
    if communs:
        return all(a["ids"][n] == b["ids"][n] for n in communs)
    annees = a.get("annee"), b.get("annee")
    return bool(a["titre"]) and a["titre"] == b["titre"] and (not all(annees) or annees[0] == annees[1])


def cles(v):
    """Cles des notes de analyses.py : « tmdb:603 », « imdb:tt... », « tmdb:1396.5.1 »"""
    suite = ".%d.%d" % (v["saison"], v["episode"]) if v["genre"] == "episode" else ""
    return ["%s:%s%s" % (n, v["ids"][n], suite) for n in ("tmdb", "imdb", "tvdb") if n in v["ids"]]


def objets(v):
    """Morceau de la demande a Trakt : {"movie": ...} ou {"show": ..., "episode": ...}"""
    if v["ids"]:
        titre = {"ids": v["ids"]}
    else:
        m = re.match(r"^(.+) \((\d{4})\)$", v["titre"])
        titre = {"title": m.group(1), "year": int(m.group(2))} if m else {"title": v["titre"]}
        if v["annee"]:
            titre["year"] = v["annee"]
    if v["genre"] == "movie":
        return {"movie": titre}
    return {"show": titre, "episode": {"season": v["saison"], "number": v["episode"]}}


def exclue(v, reglages):
    f, origine = v["fichier"], v["origine"]          # adresse reelle, et celle d'ou l'add-on l'a tiree
    return (reglages.exclure_http and f.startswith(("http://", "https://"))
            or reglages.exclure_plugin and (f.startswith("plugin://") or origine.startswith("plugin://"))
            or reglages.exclure_script and xbmcgui.Window(10000).getProperty(SCRIPT).strip() == "true"
            or any(f.startswith(d) or origine.startswith(d) for d in reglages.exclure_dossiers))


def addon_trakt(action, genre):
    """Vrai si l'add-on Trakt, connecte, s'en charge deja. action : « rate » ou « scrobble »"""
    try:
        return addon_connecte() and xbmcaddon.Addon("script.trakt").getSetting("%s_%s" % (action, genre)) == "true"
    except RuntimeError:
        return False


def addon_connecte():
    """Vrai si l'add-on Trakt est la, actif, avec un compte"""
    if not xbmc.getCondVisibility("System.AddonIsEnabled(script.trakt)"):
        return False
    try:
        return bool(xbmcaddon.Addon("script.trakt").getSetting("authorization"))
    except RuntimeError:
        return False


def oublier_annonce(tout=False):
    """L'add-on Trakt l'efface lui-meme quand il est la ; sinon elle resterait pour la video suivante. A la fin d'une video, seule
    l'annonce deja lue s'efface : dans une liste, Kodi lance la suivante, qui pose la sienne, avant de dire que celle-ci est finie.
    Une fin sans debut (source en panne, attente annulee) : l'annonce etait pour cette video-la"""
    tout, _debut[1] = tout or not _debut[1], False
    if not xbmc.getCondVisibility("System.AddonIsEnabled(script.trakt)"):
        accueil = xbmcgui.Window(10000)
        for nom in (ANNONCE, SCRIPT):
            if tout or accueil.getProperty(nom).endswith(LU):
                accueil.clearProperty(nom)
