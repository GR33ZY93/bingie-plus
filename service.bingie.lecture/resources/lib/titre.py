# -*- coding: utf-8 -*-
"""Complete ce que TMDb Helper affiche pour le titre choisi, et pour le titre en lecture (2026-12-23).

TMDb Helper remplit la liste cachee 17195 (titre choisi) et les proprietes TMDbHelper.Player.* (lecture). Ce
fichier les lit et pose, dans la fenetre Home, ce que Bingie montrait grace aux correctifs de l'ancienne copie :
  Bingie.Titre.<note>, Bingie.Lecture.<note>    notes au format du skin ; pour un episode, celles de la SERIE
  Bingie.Titre.Logo, Bingie.Lecture.Logo        premier studio ou chaine dont le logo existe
  Bingie.Titre.LogoPack, Bingie.Lecture.LogoPack   ce logo vient du pack complementaire (voir logos.py)
  Bingie.Titre.Match, Bingie.Titre.Libelle      score Trakt personnel, et le titre auquel il appartient
  Bingie.Titre.Hype                             titre pas encore sorti : le mot a ecrire a la place de « Match »
  Bingie.Titre.SansMatch                        titre sans score personnel : le skin y montre la note du public.
                                                Tant que rien n'est dit, il attend, au lieu de montrer l'une puis l'autre
TMDb Helper n'est pas modifie. Hors changement de titre, un passage ne lit que trois textes.
"""
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from .commun import journal, texte
from .logos import Logos
from .notes import LUES, PROPRIETES, afficher

LISTE = "Container(17195).ListItem."
LECTURE = "Window(Home).Property(TMDbHelper.Player.%s)"
PAS, PAS_LECTURE, PAS_VEILLE = 0.25, 1.0, 2.0
REPOS = 8                # secondes sans telecommande : plus rien ne change, un passage par seconde suffit
POSE = 0.4               # secondes sur un titre avant de demander a Trakt : rien pendant un defilement
SAGA = ("Set.Rating", "Set.Genres", "Set.Years", "Set.NumItems")   # pour une saga seulement, pas pour ses films
PATIENCE = 4.0           # secondes sans score personnel avant de laisser voir la note du public
SUIVI = 1.5              # secondes de relecture apres un changement, meme si TMDb Helper n'annonce rien


class Bloc:
    """Un jeu de proprietes : le titre choisi, ou celui en lecture"""

    def __init__(self, accueil, prefixe, lire, statut):
        self.accueil, self.prefixe, self.lire, self.statut = accueil, prefixe, lire, statut
        self.pose = {}
        self.cle = self.ident = None
        self.film = self.episode = self.demande = False
        self.depuis = 0
        self.dernier = False

    def montrer(self, textes):
        for nom in [n for n in self.pose if not textes.get(n)]:
            self.accueil.clearProperty(self.prefixe + nom)
        for nom, v in textes.items():
            if v and self.pose.get(nom) != v:
                self.accueil.setProperty(self.prefixe + nom, v)
        self.pose = {n: v for n, v in textes.items() if v}


class Titre(threading.Thread):
    def __init__(self, analyses, saison=None):
        super().__init__(name="Titre", daemon=True)
        self.analyses, self.saison = analyses, saison
        self.accueil = xbmcgui.Window(10000)
        self.logos = Logos(xbmcvfs.translatePath("special://home/addons/"))
        info = xbmc.getInfoLabel
        self.choisi = Bloc(self.accueil, "Bingie.Titre.", lambda n: info(LISTE + "Property(%s)" % n), "TMDbHelper.ListItem.IsUpdatingRatings")
        self.lecture = Bloc(self.accueil, "Bingie.Lecture.", lambda n: info(LECTURE % n), None)
        for nom in PROPRIETES + SAGA + ("Logo", "LogoPack", "Match", "Hype", "Libelle", "SansMatch"):      # restes d'un service relance
            self.accueil.clearProperty("Bingie.Titre." + nom)
            self.accueil.clearProperty("Bingie.Lecture." + nom)

        self.vu, self.vu_depuis, self.sans = "", 0.0, ""

    def run(self):
        moniteur, erreurs = xbmc.Monitor(), 0
        attente = PAS
        while not moniteur.waitForAbort(attente):
            try:
                attente = self.passage()
                erreurs = 0
            except Exception as e:        # jamais d'arret : au pire, l'ecran garde ce que TMDb Helper affiche
                erreurs += 1
                attente = PAS_VEILLE
                if erreurs == 1:
                    journal("titre choisi : %s %s" % (type(e).__name__, e), xbmc.LOGERROR)

    def passage(self):
        condition = xbmc.getCondVisibility
        if condition("System.ScreenSaverActive") or not xbmc.getSkinDir().startswith("skin.bingie"):
            return PAS_VEILLE
        video = condition("Player.HasVideo")
        if video:
            self.suivre(self.lecture, self.titre_lecture())
        elif self.lecture.ident:
            self.suivre(self.lecture, (None, "", ""))
        if video and condition("Window.IsVisible(fullscreenvideo) + !Window.IsVisible(movieinformation)"):
            return PAS_LECTURE
        self.suivre(self.choisi, self.titre_choisi())
        self.sans_score()
        if self.saison:
            self.saison.passage()
        return PAS_LECTURE if condition("System.IdleTime(%d)" % REPOS) else PAS

    def sans_score(self):
        """Le libelle lu est celui du skin : un titre que TMDb Helper ne suit pas a aussi sa note, au bout de la patience"""
        label, maintenant, bloc = xbmc.getInfoLabel("ListItem.Label"), time.monotonic(), self.choisi
        if label != self.vu:
            self.vu, self.vu_depuis = label, maintenant
        suivi = bool(bloc.ident) and bloc.ident[2] == label
        if suivi and bloc.pose.get("Match"):
            sans = ""
        elif suivi and bloc.cle and self.analyses.lire_accueil(bloc.cle).get("tm"):
            sans = label                          # Trakt a repondu : pas de score pour ce titre
        else:
            sans = label if maintenant - self.vu_depuis > PATIENCE else ""
        if sans != self.sans:
            self.sans = sans
            self.accueil.setProperty("Bingie.Titre.SansMatch", sans)

    def titre_choisi(self):
        info = xbmc.getInfoLabel
        return info(LISTE + "Property(tmdb_id)"), info(LISTE + "DBType"), info(LISTE + "Property(base_label)")

    def titre_lecture(self):
        genre = "movie" if xbmc.getCondVisibility("VideoPlayer.Content(movies)") else (
            "episode" if xbmc.getCondVisibility("VideoPlayer.Content(episodes)") else "")
        nom = "tvshow.tmdb_id" if genre == "episode" else "tmdb_id"
        return self.lecture.lire(nom) or self.lecture.lire("tmdb_id"), genre, xbmc.getInfoLabel("VideoPlayer.Title")

    def suivre(self, bloc, ident):
        maintenant = time.monotonic()
        if ident != bloc.ident:
            tmdb, genre, _ = bloc.ident = ident
            bloc.film, bloc.episode = genre == "movie", genre in ("season", "episode")
            bloc.cle = "%s.%s" % ("movie" if bloc.film else "tvshow", tmdb) if str(tmdb).isdigit() and genre in (
                "movie", "tvshow", "season", "episode") else None
            bloc.depuis, bloc.demande, bloc.dernier = maintenant, False, True
        if not bloc.cle and ident[1] != "set":
            if bloc.pose:
                bloc.montrer({})
            return
        en_cours = maintenant - bloc.depuis < SUIVI * (4 if bloc is self.lecture else 1) or bool(
            bloc.statut and self.accueil.getProperty(bloc.statut))
        if en_cours or bloc.dernier or (bloc.cle and self.analyses.nouveau(bloc)):
            bloc.dernier = en_cours        # une lecture de plus une fois les notes completes
            self.composer(bloc)
        if bloc.cle and not bloc.demande and maintenant - bloc.depuis > POSE:
            bloc.demande = True
            self.analyses.demander_accueil(bloc.cle)

    def composer(self, bloc):
        garde = self.analyses.lire_accueil(bloc.cle) if bloc.cle else {}
        textes = afficher({n: bloc.lire(n) for n in LUES}, garde.get("notes"), bloc.episode)
        if bloc.ident[1] == "set":
            textes.update({n: bloc.lire(n) for n in SAGA})
        logo = self.logos.choisir(bloc.film, self.noms(bloc, "studio", 8), self.noms(bloc, "network", 4),
                                  self.plateformes(bloc) if bloc.film else ())
        textes.update(LogoPack=self.logos.paquet(logo), Logo=logo)
        match = garde.get("match") or {}
        if isinstance(match.get("match"), (int, float)):
            textes.update(Match=str(int(match["match"])), Libelle=bloc.ident[2],
                          Hype=texte(32239) if match.get("kind") == "hype" else "")
        bloc.montrer(textes)

    @staticmethod
    def noms(bloc, sorte, nombre):
        noms = []
        for i in range(1, nombre + 1):
            nom = bloc.lire("%s.%d.name" % (sorte, i))
            if not nom:
                break
            noms.append(nom)
        return noms

    @staticmethod
    def plateformes(bloc):
        noms = []
        for i in range(1, 9):
            nom = bloc.lire("provider.%d.name" % i)
            if not nom:
                break
            if "flatrate" in bloc.lire("provider.%d.type" % i):
                noms.append(nom)
        return noms
