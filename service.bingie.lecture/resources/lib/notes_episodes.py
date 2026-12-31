# -*- coding: utf-8 -*-
"""Note IMDb de chaque episode visible dans la liste d'une saison (2026-12-26).

TMDb Helper ne donne que celle de l'episode choisi. Trakt les publie une par une : seuls les episodes a l'ecran, et ceux qui
suivent de pres, sont demandes, une fois la liste arretee ; chaque note est gardee un jour, sur le disque.
Le skin (1080i/View_525_Bingie_Episodes.xml) cherche l'episode d'une ligne dans douze cases, rangees par numero modulo 12 :
  Bingie.IMDb.<case>.E    numero de l'episode
  Bingie.IMDb.<case>.N    sa note, « 8.2 » ; « - » si Trakt a repondu sans note IMDb (logo gris), rien tant qu'il n'a pas repondu
"""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import xbmc
import xbmcgui

from .commun import coche, journal, lire_textes
from .notes import nombre
from .saison_ouverte import saison_du

CASES = 12
AUTOUR = range(-2, 6)            # lignes autour de l'episode choisi ; moins que de cases
LIGNES = {n: "Container(525).ListItemNoWrap(%d).Episode" % n for n in AUTOUR}
CALME = 0.4                      # secondes sans bouger avant de demander
GARDE, SANS_NOTE, REESSAI = 24 * 3600, 6 * 3600, 60
AUCUNE = "-"
SAISONS = 60                     # saisons gardees sur le disque
ENSEMBLE = 4


class NotesEpisodes:
    def __init__(self, trakt, dossier):
        self.trakt, self.accueil = trakt, xbmcgui.Window(10000)
        self.fichier = os.path.join(dossier, "notes_episodes.json")
        self.verrou = threading.Lock()
        self.notes = self.lire()         # "serie.saison" -> {"episode": [jusqu'a, note]}
        self.cases, self.ici, self.vues, self.depuis, self.occupe = {}, None, (), 0.0, False
        for c in range(CASES):           # reste d'un service relance
            self.accueil.clearProperty("Bingie.IMDb.%d.E" % c)
            self.accueil.clearProperty("Bingie.IMDb.%d.N" % c)

    def lire(self):
        try:
            with open(self.fichier, encoding="utf-8") as f:
                lu = json.load(f)
            return {s: {e: [float(v[0]), str(v[1])] for e, v in n.items() if v[1]} for s, n in lu.items()}      # vide : avant le tiret, a redemander
        except (OSError, ValueError, TypeError, AttributeError, IndexError, KeyError):
            return {}

    def garder(self):
        """Avec le verrou"""
        while len(self.notes) > SAISONS:
            del self.notes[next(iter(self.notes))]
        try:
            with open(self.fichier + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.notes, f)
            os.replace(self.fichier + ".tmp", self.fichier)
        except OSError as e:
            journal("notes des episodes non gardees : %s" % e, xbmc.LOGWARNING)

    def montrer(self, voulues):
        """voulues : {case: (episode, note)}"""
        for c in [c for c in self.cases if c not in voulues]:
            self.accueil.clearProperty("Bingie.IMDb.%d.E" % c)
            self.accueil.clearProperty("Bingie.IMDb.%d.N" % c)
        for c, (episode, note) in voulues.items():
            if self.cases.get(c) != (episode, note):
                self.accueil.clearProperty("Bingie.IMDb.%d.E" % c)     # jamais la note de l'un a cote de l'autre
                self.accueil.setProperty("Bingie.IMDb.%d.N" % c, note)
                self.accueil.setProperty("Bingie.IMDb.%d.E" % c, episode)
        self.cases = dict(voulues)

    def passage(self):
        """Appele par titre.py ; hors d'une saison de TMDb Helper, une condition lue et rien d'autre"""
        ouverte = xbmc.getCondVisibility("Window.IsVisible(videos)") and not coche("HideEpisodeIMDb")
        ici = saison_du(xbmc.getInfoLabel("Container.FolderPath")) if ouverte else None
        if ici != self.ici:
            self.ici, self.vues = ici, ()
            self.montrer({})
        if not ici:
            return
        lus = lire_textes(LIGNES.values())
        if not lus:
            return
        vues = tuple(sorted({int(lus[n]) for n in LIGNES.values() if lus[n].isdigit()}))
        maintenant = time.time()
        if vues != self.vues:
            self.vues, self.depuis = vues, maintenant
        with self.verrou:
            connues = dict(self.notes.get("%s.%d" % ici, {}))
        self.montrer({e % CASES: (str(e), connues[str(e)][1]) for e in vues if connues.get(str(e), (0, ""))[1]})
        manquent = [e for e in vues if connues.get(str(e), (0, ""))[0] < maintenant]
        if manquent and not self.occupe and maintenant - self.depuis >= CALME:
            self.occupe = True
            threading.Thread(target=self.chercher, args=ici + (manquent,), daemon=True).start()

    def chercher(self, serie, saison, episodes):
        try:
            numero = self.trakt.identifiant("show", serie)
            with ThreadPoolExecutor(ENSEMBLE) as ensemble:
                recues = list(ensemble.map(lambda e: self.une(numero, saison, e), episodes))
            with self.verrou:
                garde = self.notes.pop("%s.%d" % (serie, saison), {})      # remise en dernier : la plus ancienne part la premiere
                for e, note in zip(episodes, recues):
                    avant = garde.get(str(e), [0, ""])[1]
                    garde[str(e)] = [time.time() + (REESSAI if note is None else SANS_NOTE if note == AUCUNE else GARDE), avant if note is None else note]
                self.notes["%s.%d" % (serie, saison)] = garde
                self.garder()
        except Exception as e:
            journal("notes des episodes : %s : %s" % (type(e).__name__, e), xbmc.LOGWARNING)
            self.depuis = time.time() + REESSAI
        finally:
            self.occupe = False

    def une(self, numero, saison, episode):
        """« 8.2 » ; « - » si IMDb n'a pas de note, ou si Trakt ne la connait pas ; None sans reponse"""
        r = self.trakt.demander("shows", numero, "seasons", saison, "episodes", episode, "ratings", extended="all", absent={}) if numero else None
        if r is None:
            return None
        imdb = (r.get("imdb") if isinstance(r, dict) else None) or {}
        return "%.1f" % nombre(imdb.get("rating")) if nombre(imdb.get("rating")) > 0 else AUCUNE
