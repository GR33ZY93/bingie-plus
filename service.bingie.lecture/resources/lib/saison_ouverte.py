# -*- coding: utf-8 -*-
"""Marque « hors histoire » ou « recapitulatif » de l'episode CHOISI, avec TMDb Helper d'origine (2026-12-24).

TMDb Helper fabrique la liste d'une saison sans rien demander a personne : le service la relit une fois par JSON-RPC
(memes numeros, vraies dates), seulement pour un anime connu, cherche ses marques, puis pose celle de l'episode choisi
dans Bingie.Titre.HorsHistoire. Le skin l'ecrit a cote de la duree. La marque de tous les episodes a la fois demande le
correctif de TMDb Helper (liste_episodes.py) : s'il est pose, ce fichier ne fait rien.
"""
import os
import threading
from urllib.parse import parse_qsl, urlsplit

import xbmc
import xbmcgui
import xbmcvfs

from . import hors_histoire
from .commun import journal, lire_textes, rpc, texte
from .liste_episodes import MARQUES, verdicts

PROPRIETE = "Bingie.Titre.HorsHistoire"
AIDE = "plugin.video.themoviedb.helper"
CORRIGE = "special://home/addons/%s/resources/tmdbhelper/lib/items/directories/tmdb/lists_seasons.py" % AIDE


def saison_du(chemin):
    """(identifiant TMDb, saison) d'une liste d'episodes de TMDb Helper, sinon None"""
    u = urlsplit(chemin)
    p = dict(parse_qsl(u.query))
    if u.netloc == AIDE and p.get("info") == "episodes" and p.get("tmdb_id", "").isdigit() and p.get("season", "").isdigit():
        return p["tmdb_id"], int(p["season"])
    return None


class SaisonOuverte:
    def __init__(self, hors, reglages):
        self.hors, self.reglages = hors, reglages
        self.accueil = xbmcgui.Window(10000)
        self.accueil.clearProperty(PROPRIETE)
        self.chemin, self.marques, self.pose = "", {}, ""
        try:
            with open(xbmcvfs.translatePath(CORRIGE), encoding="utf-8") as f:
                self.inutile = "marquer_hors_histoire" in f.read()
        except OSError:
            self.inutile = False

    def passage(self):
        """Quatre fois par seconde : un texte lu par passage, et seulement dans une fenetre de videos"""
        if self.inutile:
            return
        liste = self.reglages.hors_actif and xbmc.getCondVisibility("Window.IsVisible(videos)")
        chemin = xbmc.getInfoLabel("Container.FolderPath") if liste else ""
        if chemin != self.chemin:
            self.chemin, self.marques = chemin, {}
            saison = saison_du(chemin)
            if saison and saison[1] > 0:
                threading.Thread(target=self.charger, args=(chemin,) + saison, daemon=True).start()
        marques = self.marques
        voulu = marques.get((lire_textes(("ListItem.Episode",)) or {}).get("ListItem.Episode"), "") if marques else ""
        if voulu != self.pose:
            self.pose = voulu
            if voulu:
                self.accueil.setProperty(PROPRIETE, voulu)
            else:
                self.accueil.clearProperty(PROPRIETE)

    def charger(self, chemin, tmdb, saison):
        try:
            if tmdb not in self.hors.base.index():
                return
            lus = (rpc("Files.GetDirectory", directory=chemin, media="video", properties=["episode", "season", "firstaired", "premiered"]) or {}).get("files")
            dates = [(e, next((d for d in (e.get("firstaired"), e.get("premiered")) if hors_histoire.jour(d)), None)) for e in lus or ()]
            episodes = [(e["episode"], d) for e, d in dates if d and e.get("season") == saison and e.get("episode", -1) >= 0]
            for en_ligne in (False, True):            # ce qui est sur le disque d'abord, le reste ensuite
                if chemin != self.chemin or not episodes:
                    return
                with self.hors.verrou:
                    trouves, manque = verdicts(hors_histoire, self.hors.base.dossier, tmdb, saison, episodes, en_ligne,
                                               self.hors.moniteur.waitForAbort, self.hors.demander)
                if chemin == self.chemin:
                    self.marques = {str(n): texte(MARQUES[v]) for n, v in trouves.items() if v in MARQUES}
                if not manque:
                    break
            journal("anime tmdb:%s S%d : %d episode(s) a marquer sur %d" % (tmdb, saison, len(self.marques), len(episodes)))
        except Exception as e:
            journal("marques de la saison : %s" % type(e).__name__, xbmc.LOGWARNING)
