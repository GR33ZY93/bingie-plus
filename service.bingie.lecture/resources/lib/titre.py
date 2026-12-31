# -*- coding: utf-8 -*-
"""Complete ce que TMDb Helper affiche pour le titre choisi, et pour le titre en lecture (2026-12-23).

TMDb Helper remplit la liste cachee 17195 (titre choisi) et les proprietes TMDbHelper.Player.* (lecture). Ce
fichier les lit et pose, dans la fenetre Home, ce que Bingie montrait grace aux correctifs de l'ancienne copie :
  Bingie.Titre.<note>, Bingie.Lecture.<note>    notes au format du skin ; pour un episode, celles de la SERIE
  Bingie.Titre.Logo, Bingie.Lecture.Logo        premier studio ou chaine dont le logo existe, sinon plateforme
  Bingie.Titre.Plateforme                       ce logo est celui d'une plateforme (source : JustWatch) : abonnement,
                                                gratuit ou vente ; vide si c'est l'origine du titre
  Bingie.Titre.LogoIcone                        icone de TMDb pour une plateforme absente des paquets de logos
  Bingie.Titre.LogoPack, Bingie.Lecture.LogoPack   ce logo vient du pack complementaire (voir logos.py)
  Bingie.Titre.Match, Bingie.Titre.Libelle      score Trakt personnel, et le titre auquel il appartient
  Bingie.Titre.Hype                             titre pas encore sorti : le mot a ecrire a la place de « Match »
  Bingie.Titre.SynopsisSerie                    pour un episode sans synopsis : celui de la serie (synopsis.py)
  Bingie.Titre.SansMatch                        titre sans score personnel : le skin y montre la note du public.
                                                Tant que rien n'est dit, il attend, au lieu de montrer l'une puis l'autre
TMDb Helper n'est pas modifie. La liste est lue par Kodi lui-meme (commun.lire_textes) : un appel par passage, un de plus
quand le titre change.
"""
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from .commun import coche, journal, lire_textes, texte
from .logos import Logos
from .notes import LUES, PROPRIETES, afficher
from .synopsis import Synopsis

LISTE = "Container(17195).ListItem."
IDENT = tuple(LISTE + n for n in ("Property(tmdb_id)", "DBType", "Property(base_label)"))
LIBELLE = "ListItem.Label"
PLOT = LISTE + "Plot"
LECTURE = "Window(Home).Property(TMDbHelper.Player.%s)"
PAS, PAS_LECTURE, PAS_VEILLE = 0.25, 1.0, 2.0
REPOS = 8                # secondes sans telecommande : plus rien ne change, un passage par seconde suffit
POSE = 0.4               # secondes sur un titre avant de demander a Trakt : rien pendant un defilement
SAGA = ("Set.Rating", "Set.Genres", "Set.Years", "Set.NumItems")   # pour une saga seulement, pas pour ses films
PATIENCE = 4.0           # secondes sans score personnel avant de laisser voir la note du public
STUDIOS, CHAINES, PLATEFORMES = 8, 4, 12
OU_REGARDER = "Skin.HasSetting(PlatformLogoFirst)"
SUIVI = 1.5              # secondes de relecture apres un changement, meme si TMDb Helper n'annonce rien


# tout ce que composer() peut demander a la liste, en un appel
TOUT = LUES + SAGA + tuple("%s.%d.name" % (s, i) for s, n in (("studio", STUDIOS), ("network", CHAINES), ("provider", PLATEFORMES))
                           for i in range(1, n + 1)) + tuple("provider.%d.%s" % (i, s) for i in range(1, PLATEFORMES + 1) for s in ("type", "icon"))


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
    def __init__(self, analyses, saison=None, episodes=None):
        super().__init__(name="Titre", daemon=True)
        self.analyses, self.saison, self.episodes = analyses, saison, episodes
        self.accueil = xbmcgui.Window(10000)
        self.synopsis = Synopsis()
        self.logos = Logos(xbmcvfs.translatePath("special://home/addons/"))
        self.lus = {}
        self.choisi = Bloc(self.accueil, "Bingie.Titre.", lambda n: self.lus.get(n, ""), "TMDbHelper.ListItem.IsUpdatingRatings")
        self.lecture = Bloc(self.accueil, "Bingie.Lecture.", lambda n: xbmc.getInfoLabel(LECTURE % n), None)
        for nom in PROPRIETES + SAGA + ("SynopsisSerie", "Plateforme", "LogoIcone", "Logo", "LogoPack", "Match", "Hype", "Libelle", "SansMatch"):      # restes d'un service relance
            self.accueil.clearProperty("Bingie.Titre." + nom)
            self.accueil.clearProperty("Bingie.Lecture." + nom)

        self.vu, self.vu_depuis, self.sans = "", 0.0, ""
        self.ou_regarder = False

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
        if condition(OU_REGARDER) != self.ou_regarder:      # reglage change : le titre deja choisi est relu
            self.ou_regarder, self.choisi.dernier = not self.ou_regarder, True
        lus = lire_textes(IDENT + (LIBELLE,))
        if lus:
            self.suivre(self.choisi, tuple(lus[n] for n in IDENT))
            self.sans_score(lus[LIBELLE])
        if self.saison:
            self.saison.passage()
        if self.episodes:
            self.episodes.passage()
        return PAS_LECTURE if condition("System.IdleTime(%d)" % REPOS) else PAS

    def sans_score(self, label):
        """Le libelle lu est celui du skin : un titre que TMDb Helper ne suit pas a aussi sa note, au bout de la patience"""
        maintenant, bloc = time.monotonic(), self.choisi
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

    def relever(self):
        """Toutes les proprietes du titre choisi ; faux si la liste a change de titre depuis le debut du passage"""
        noms = {n: LISTE + "Property(%s)" % n for n in TOUT}
        lus = lire_textes(IDENT + (PLOT,) + tuple(noms.values()))
        if not lus or tuple(lus[n] for n in IDENT) != self.choisi.ident:
            return False
        self.lus = {n: lus[c] for n, c in noms.items()}
        self.lus[PLOT] = lus[PLOT]
        return True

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
            if bloc is self.lecture or self.relever():
                bloc.dernier = en_cours        # une lecture de plus une fois les notes completes
                self.composer(bloc)
            else:
                bloc.dernier = True            # rien lu : au passage suivant
        if bloc.cle and not bloc.demande and maintenant - bloc.depuis > POSE:
            bloc.demande = True
            self.analyses.demander_accueil(bloc.cle)

    def composer(self, bloc):
        garde = self.analyses.lire_accueil(bloc.cle) if bloc.cle else {}
        textes = afficher({n: bloc.lire(n) for n in LUES}, garde.get("notes"), bloc.episode)
        if bloc.ident[1] == "set":
            textes.update({n: bloc.lire(n) for n in SAGA})
        # en lecture, comme avant : films, abonnement en repli ; series, leur chaine. Dire ou regarder n'a d'interet qu'avant
        choisi = bloc is self.choisi
        plateformes = self.plateformes(bloc) if choisi else [
            (n, t, "") for n, t, _ in self.plateformes(bloc) if "flatrate" in t] if bloc.film else ()
        logo, plateforme, icone = self.logos.choisir(bloc.film, self.noms(bloc, "studio", STUDIOS), self.noms(bloc, "network", CHAINES),
                                              plateformes, choisi and self.ou_regarder)
        textes.update(Plateforme=plateforme if choisi else "", LogoIcone=icone, LogoPack=self.logos.paquet(logo), Logo=logo)
        if choisi and bloc.ident[1] == "episode" and not self.lus.get(PLOT) and not coche("HideShowPlot"):
            textes["SynopsisSerie"] = self.synopsis.serie(bloc.ident[0])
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
        for i in range(1, PLATEFORMES + 1):
            nom = bloc.lire("provider.%d.name" % i)
            if not nom:
                break
            noms.append((nom, bloc.lire("provider.%d.type" % i), bloc.lire("provider.%d.icon" % i)))
        return noms
