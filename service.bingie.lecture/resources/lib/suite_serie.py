# -*- coding: utf-8 -*-
"""Vraie date du prochain episode, quand celle de TMDb Helper est passee (2026-12-24).

TMDb Helper garde l'ancien « prochain episode » une fois qu'il est diffuse : jusqu'a une semaine pour une serie en cours,
parfois sans fin. Le skin n'affiche plus une date passee ; ce fichier demande la bonne a Trakt, seulement a l'ouverture d'une
fiche dont la date est passee et dont la serie n'est ni finie ni annulee. Sans reponse, le skin ecrit l'etat de la serie.
  Bingie.Suite        « S2 E8 · Tue 29 Dec »
  Bingie.Suite.Serie  identifiant TMDb de la serie a laquelle elle appartient
  Bingie.Suite.Premiere  « 1 » si c'est le tout premier episode, a venir : le skin l'ecrit en rouge
"""
import datetime
import sqlite3
import threading
import time
from urllib.parse import quote

import xbmc
import xbmcgui

from .commun import base_tmdb_helper, coche, journal, texte

TEXTE, SERIE, PREMIERE = "Bingie.Suite", "Bingie.Suite.Serie", "Bingie.Suite.Premiere"
JOURS, MOIS, AUJOURDHUI = 41, 50, 32205      # jours abreges de Kodi : 41 (lundi) a 47 ; mois : 51 a 62
FINIES = ("Ended", "Canceled")
AGE = 6 * 3600           # secondes avant de reposer la meme question


def perimee(chemin, tmdb, aujourdhui):
    """Vrai si TMDb Helper annonce comme prochain un episode deja diffuse, pour une serie toujours en cours"""
    base = sqlite3.connect("file:%s?mode=ro" % quote(chemin), uri=True, timeout=1)
    try:
        ligne = base.execute("SELECT t.status, e.premiered FROM tvshow t JOIN episode e ON e.id=t.next_episode_to_air_id "
                             "WHERE t.id=?", ("tv.%s" % tmdb,)).fetchone()
    finally:
        base.close()
    return bool(ligne) and ligne[0] not in FINIES and bool(ligne[1]) and ligne[1][:10] < aujourdhui.isoformat()


def locale(moment):
    """« 2026-12-30T02:00:00.000Z » -> date d'ici"""
    utc = datetime.datetime(*(int(x) for x in (moment[:4], moment[5:7], moment[8:10], moment[11:13], moment[14:16])),
                            tzinfo=datetime.timezone.utc)
    return utc.astimezone().date()


def ligne(episode, aujourdhui):
    """Meme ecriture que le skin (BingieNextEpisodeDate) ; vide sans date a venir"""
    if not episode or not episode.get("first_aired"):
        return ""
    jour = locale(episode["first_aired"])
    if jour < aujourdhui:
        return ""
    if jour == aujourdhui:
        date = texte(AUJOURDHUI)
    else:
        mois = xbmc.getLocalizedString(MOIS + jour.month)
        date = "%s %d %s" % (xbmc.getLocalizedString(JOURS + jour.weekday()), jour.day, mois) if jour.year == aujourdhui.year else (
            "%d %s %d" % (jour.day, mois, jour.year))
    return "S%d E%d · %s" % (episode["season"], episode["number"], date)


def premier(episode, aujourdhui):
    """Vrai si la serie n'a pas commence : son prochain episode est le S1 E1, plus tard qu'aujourd'hui"""
    return (episode["season"], episode["number"]) == (1, 1) and locale(episode["first_aired"]) > aujourdhui


class SuiteSerie:
    def __init__(self, trakt):
        self.trakt, self.accueil = trakt, xbmcgui.Window(10000)
        self.serie, self.connues = "", {}          # tmdb -> (quand, reponse de Trakt)

    def message(self, donnees):
        """[serie], ou « serie.saison.episode » depuis la fiche d'un episode ou d'une saison"""
        self.serie = str(donnees[0]).split(".", 1)[0] if donnees else ""
        self.accueil.clearProperty(SERIE)
        if self.serie.isdigit() and not coche("HideNextEpisode"):
            threading.Thread(target=self.chercher, args=(self.serie,), daemon=True).start()

    def chercher(self, tmdb):
        try:
            aujourdhui = datetime.date.today()
            if not perimee(base_tmdb_helper(), tmdb, aujourdhui):
                return
            quand, episode = self.connues.get(tmdb, (0, None))
            if time.time() - quand > AGE:
                trakt = self.trakt.identifiant("show", tmdb)
                episode = self.trakt.demander("shows", trakt, "next_episode", extended="full") if trakt else None
                if episode is None:                 # pas de reponse : a redemander a la prochaine ouverture
                    return
                self.connues[tmdb] = (time.time(), episode)
            suite = ligne(episode, aujourdhui)
            if suite and self.serie == tmdb:
                self.accueil.setProperty(TEXTE, suite)
                self.accueil.setProperty(PREMIERE, "1" if premier(episode, aujourdhui) else "")
                self.accueil.setProperty(SERIE, tmdb)
        except sqlite3.Error:
            pass                                    # base absente, occupee ou d'une autre version
        except Exception as e:
            journal("prochain episode, serie %s : %s %s" % (tmdb, type(e).__name__, e), xbmc.LOGWARNING)
