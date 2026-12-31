# -*- coding: utf-8 -*-
"""Date de sortie d'un film dans le pays choisi (pays.py), pour sa fiche (2026-12-23 ; pays le 24).

La fiche previent le service a son ouverture (message « fiche.movie », comme pour les listes Trakt). La date
est lue dans la base de TMDb Helper, qui garde toutes les dates de TMDb pays par pays. Bingie Helper en donne
une aussi, mais la DERNIERE de chaque type : une ressortie remplacerait la sortie d'origine.

La ligne donne la premiere sortie en salles (a defaut, une sortie limitee) et la premiere sortie numerique
(achat, location ou plateforme). Sans l'une ni l'autre : television ou disque, avec la mention. Une projection en festival (« Premiere ») n'est pas une sortie. Film absent de la base : TMDb Helper
le complete lui-meme (environ 0,4 s). Aucune date dans ce pays : la premiere des autres pays, avec la mention « autres pays »
(film sorti la veille sur une plateforme, par exemple). Rien n'est affiche si TMDb n'en connait aucune, ni si l'option est eteinte.
"""
import datetime
import os
import re
import sqlite3
import threading
from urllib.parse import quote

DETAILS = "plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=movie&tmdb_id=%s"
TEXTE, FILM = "Bingie.SortieFrance", "Bingie.SortieFrance.Film"
MOIS, MOIS_LONGS = 50, 20        # noms de Kodi : 51 a 62 abreges, 21 a 32 entiers
SALLES = ("Theatrical", "Limited")
CINEMA, NUMERIQUE, AUJOURDHUI, AILLEURS = 32201, 32202, 32205, 32238
AUTRES = {"TV": 32203, "Physical": 32204}
ROUGE = "[COLOR FFE50914]%s[/COLOR]"        # sortie en salles a venir (2026-12-30)


def premiere(dates, sorte):
    return min((d[:10] for t, d in dates if t == sorte and d), default=None)


def choisir(dates):
    """[(type, « 1994-11-23T… »)] -> [(mention, date)], dans l'ordre d'affichage"""
    cinema = next((d for d in (premiere(dates, t) for t in SALLES) if d), None)
    trouve = [(m, d) for m, d in ((CINEMA, cinema), (NUMERIQUE, premiere(dates, "Digital"))) if d]
    if trouve:
        return trouve
    reste = sorted((premiere(dates, t), m) for t, m in AUTRES.items() if premiere(dates, t))
    return [(reste[0][1], reste[0][0])] if reste else []


def au_format(jour, modele, nom):
    """Format de date court des parametres regionaux de Kodi : « %m/%d/%Y », « %-d/%-m/%Y » (« %#d » sous Windows)...
    Ecrit ici : strftime ne connait ni les noms de mois de Kodi, ni les deux formes sans zero partout"""
    valeurs = {"d": "%02d" % jour.day, "-d": str(jour.day), "m": "%02d" % jour.month, "-m": str(jour.month),
               "Y": str(jour.year), "y": "%02d" % (jour.year % 100), "b": nom(MOIS + jour.month), "B": nom(MOIS_LONGS + jour.month)}
    ecrit = re.sub(r"%([-#]?[a-zA-Z])", lambda m: valeurs.get(m.group(1).replace("#", "-"), ""), modele or "").strip(" ,")
    return ecrit if str(jour.year % 100).zfill(2) in ecrit else jour.isoformat()


def ecrire(date, aujourdhui):
    import xbmc
    from .commun import texte
    jour = datetime.date(*(int(x) for x in date.split("-")))
    if jour == aujourdhui:
        return texte(AUJOURDHUI)
    return au_format(jour, xbmc.getRegion("dateshort"), xbmc.getLocalizedString)


def ligne(dates, aujourdhui):
    """« Cinema: 10/26/1994  /  Digital: 06/30/2015 », dates au format regional de Kodi ; en rouge, une sortie en salles a venir"""
    from .commun import texte
    return "  /  ".join((ROUGE if m == CINEMA and d > aujourdhui.isoformat() else "%s") % ("%s: %s" % (texte(m), ecrire(d, aujourdhui)))
                        for m, d in choisir(dates))


def lire(chemin, tmdb, pays="FR"):
    """(film connu en detail, [(type, date)] dans ce pays, [(type, date)] dans les autres)"""
    base = sqlite3.connect("file:%s?mode=ro" % quote(chemin), uri=True, timeout=1)
    try:
        film = "movie.%s" % tmdb
        connu = base.execute("SELECT 1 FROM certification WHERE parent_id=? LIMIT 1", (film,)).fetchone()
        dates = base.execute("SELECT release_type, release_date, iso_country FROM certification WHERE parent_id=?", (film,)).fetchall()
        return bool(connu), [d[:2] for d in dates if d[2] == pays], [d[:2] for d in dates if d[2] != pays]
    finally:
        base.close()


class SortieFrance:
    def __init__(self):
        import xbmcgui
        self.chemin = ""
        self.accueil = xbmcgui.Window(10000)
        self.film = None
        self.pays = ""

    def message(self, donnees):
        from resources.lib.commun import base_tmdb_helper, coche
        from resources.lib.pays import pays
        tmdb = str(donnees[0]) if donnees else ""
        self.chemin = base_tmdb_helper()
        if not tmdb.isdigit() or not os.path.isfile(self.chemin):
            return
        self.film = tmdb
        self.accueil.clearProperty(FILM)
        self.pays = "" if coche("HideReleaseDates") else pays()
        if not self.pays:
            return
        if not self.montrer(tmdb):
            threading.Thread(target=self.completer, args=(tmdb,), daemon=True).start()

    def montrer(self, tmdb):
        try:
            connu, dates, autres = lire(self.chemin, tmdb, self.pays)
        except sqlite3.Error:
            return True          # base occupee ou d'une autre version : pas de ligne
        aujourdhui = datetime.date.today()
        texte = ligne(dates, aujourdhui)
        if not texte and choisir(autres):
            from resources.lib.commun import texte as message
            texte = message(AILLEURS) % ligne(autres, aujourdhui)
        if texte and self.film == tmdb:
            self.accueil.setProperty(TEXTE, texte)
            self.accueil.setProperty(FILM, tmdb)
        return connu

    def completer(self, tmdb):
        from resources.lib.commun import journal, rpc
        try:
            rpc("Files.GetDirectory", directory=DETAILS % tmdb, media="files")
            if self.film == tmdb:
                self.montrer(tmdb)
        except Exception as e:
            journal("date de sortie, film %s : %s %s" % (tmdb, type(e).__name__, e))
