# -*- coding: utf-8 -*-
"""« Scene apres le generique » : sur la fiche d'un film, et un mot vers la fin de sa lecture (2026-12-25), ou des que la
lecture commence ou reprend (2026-12-27) : un reglage pour chacun.

Trakt le sait par ses membres (after_credits, during_credits ; documente). Un film peu connu n'a pas l'information : rien n'est alors
affiche, surtout pas « aucune scene ». Idee vue chez MikeSiLVO (script.skin.info.service) ; aucun code repris.
"""
import json
import os
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .commun import ID, coche, journal, notifier, texte

GENRE, FILM = "Bingie.Generique", "Bingie.Generique.Film"
AGE, AGE_VIDE, MAXIMUM = 90 * 86400, 7 * 86400, 3000        # un film recent est complete dans les jours qui suivent
MOTS = {"apres": 32262, "pendant": 32263, "deux": 32264}
MOTS_DEBUT = {"apres": 32284, "pendant": 32285, "deux": 32286}
DEBUT = 5                # secondes de lecture avant le mot du debut : l'image est la, la reprise est faite
MOMENT = 0.88            # part du film : le generique commence a peu pres la


class Generique:
    def __init__(self, lecteur, reglages, moniteur):
        self.lecteur, self.reglages, self.moniteur = lecteur, reglages, moniteur
        self.chemin = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")), "generiques.json")
        self.accueil, self.verrou, self.film = xbmcgui.Window(10000), threading.Lock(), None
        self.accueil.clearProperty(FILM)
        try:
            with open(self.chemin, encoding="utf-8") as f:
                self.connus = {c: v for c, v in json.load(f).items() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], (int, float))}
        except (OSError, ValueError, AttributeError):
            self.connus = {}

    def garde(self, tmdb):
        """« apres », « pendant », « deux », « » ou None s'il faut le demander"""
        date, genre = self.connus.get(tmdb, (0, ""))
        return genre if 0 <= time.time() - date < (AGE if genre else AGE_VIDE) else None

    def chercher(self, tmdb):
        genre = self.garde(tmdb)
        if genre is not None:
            return genre
        trouves = self.moniteur.listes.trakt.demander("search", "tmdb", tmdb, type="movie", extended="full")
        if trouves is None:
            return ""                      # pas de reponse : redemande la prochaine fois
        film = next((t.get("movie") or {} for t in trouves if isinstance(t, dict)), {})
        apres, pendant = film.get("after_credits") is True, film.get("during_credits") is True
        genre = "deux" if apres and pendant else "apres" if apres else "pendant" if pendant else ""
        with self.verrou:
            self.connus[tmdb] = [int(time.time()), genre]
            for c in sorted(self.connus, key=lambda c: self.connus[c][0])[:max(0, len(self.connus) - MAXIMUM)]:
                del self.connus[c]
            try:
                os.makedirs(os.path.dirname(self.chemin), exist_ok=True)
                with open(self.chemin + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(self.connus, f)
                os.replace(self.chemin + ".tmp", self.chemin)
            except OSError as e:
                journal("scenes de fin non gardees : %s" % e, xbmc.LOGWARNING)
        return genre

    # ------------------------------------------------------------------ fiche

    def message(self, donnees):
        tmdb = str(donnees[0]) if donnees else ""
        self.film = tmdb
        self.accueil.clearProperty(FILM)
        if tmdb.isdigit() and not coche("HideCreditsScene"):
            threading.Thread(target=self.montrer, args=(tmdb,), daemon=True).start()

    def montrer(self, tmdb):
        try:
            genre = self.chercher(tmdb)
            if genre and self.film == tmdb:
                self.accueil.setProperty(GENRE, genre)
                self.accueil.setProperty(FILM, tmdb)
        except Exception as e:
            journal("scene de fin : %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)

    # ------------------------------------------------------------------ lecture

    def surveiller(self, v):
        """Boucle du service, position relevee. Pas pour une bande-annonce (courts.py : moins de dix minutes)"""
        if v["genre"] != "movie" or v["duree"] < 1800 or "tmdb" not in v["ids"]:
            return
        part = v["position"] / v["duree"]
        if self.reglages.scene_actif and not v.get("generique") and MOMENT <= part < 0.99:
            v["generique"] = v["generique_debut"] = True          # film repris si pres de la fin : un seul mot suffit
            threading.Thread(target=self.prevenir, args=(v, MOTS), daemon=True).start()
        elif self.reglages.scene_debut and not v.get("generique_debut") and part < 0.99:
            if time.monotonic() - v.setdefault("generique_vu", time.monotonic()) >= DEBUT:
                v["generique_debut"] = True
                threading.Thread(target=self.prevenir, args=(v, MOTS_DEBUT), daemon=True).start()

    def prevenir(self, v, mots):
        try:
            genre = self.chercher(str(v["ids"]["tmdb"]))
            if genre and self.lecteur.en_cours is v:
                notifier(v["titre"], texte(mots[genre]), 8000)
        except Exception as e:
            journal("scene de fin : %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)
