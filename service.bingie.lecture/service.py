# -*- coding: utf-8 -*-
"""Service de lecture de Bingie (2026-12-22).

Un seul service pour plusieurs petites fonctions de lecture : un interpreteur Python au lieu de
trois. Un fil a part complete le titre choisi (titre.py) ; hors lecture, la boucle principale ne verifie que la
frequence de l'ecran (video_vide) ; le reste vient de messages que le skin lui adresse (NotifyAll, destinataire =
l'identifiant du service).
"""
import json
import threading

import xbmc
import xbmcgui

from resources.lib.accord import Accord
from resources.lib.accueil import Accueil
from resources.lib.analyses import Analyses
from resources.lib.barre_episodes import BarreEpisodes
from resources.lib.clavier import Clavier, annoncer_recherche
from resources.lib.commun import ID, Reglages, journal
from resources.lib.courts import Courts
from resources.lib.generique import Generique
from resources.lib.hors_histoire import HorsHistoire
from resources.lib.langue import Langue
from resources.lib.liste_episodes import ListeEpisodes
from resources.lib.listes import Listes
from resources.lib.menu_pause import MenuPause
from resources.lib.note_fiche import NoteFiche
from resources.lib.note_fin import NoteFin
from resources.lib import intro, pays, reprise_trakt, video
from resources.lib.passer import Passer
from resources.lib.pistes import Pistes
from resources.lib.page_suivante import PageSuivante
from resources.lib.police import Police
from resources.lib.recherches import Recherches
from resources.lib.recul import Recul
from resources.lib.reprise_matke import RepriseMatke
from resources.lib.saison_ouverte import SaisonOuverte
from resources.lib.sortie_france import SortieFrance
from resources.lib.suite_serie import SuiteSerie
from resources.lib.titre import Titre
from resources.lib.tmdbh import Trakt
from resources.lib.video_vide import VideoVide
from resources.lib.visionnages import Visionnages

PERIODE = 2.0        # secondes entre deux lectures des pistes, pendant un episode seulement


class Lecteur(xbmc.Player):
    def preparer(self, reglages, moniteur):
        self.reglages, self.en_cours = reglages, None
        self.recul = Recul(self, reglages)
        self.langue = Langue(self, reglages)
        self.hors = HorsHistoire(self, reglages, moniteur)
        self.video_vide = VideoVide(reglages)
        self.menu_pause = MenuPause(reglages, moniteur)
        self.visionnages = Visionnages(self, reglages, moniteur)
        self.note_fin = NoteFin(self, reglages, moniteur)
        self.courts = Courts(self, reglages, moniteur)
        self.passer = Passer(self, reglages, moniteur)
        self.pistes = Pistes(self)
        self.generique = Generique(self, reglages, moniteur)

    def proteger(self, fonction):
        try:
            fonction()
        except Exception as e:        # une fonction en panne ne doit ni couper la lecture ni l'autre
            journal("erreur %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)

    def onAVStarted(self):
        self.recul.oublier()
        self.proteger(self.langue.demarrage)
        self.proteger(self.hors.demarrage)
        self.proteger(self.trakt_demarrage)
        self.pistes.oublier()
        self.proteger(self.pistes.relire)

    def onAVChange(self):
        self.proteger(self.pistes.relire)

    def trakt_demarrage(self):
        """Visionnages et note : la meme video, reconnue une fois ; une video exclue n'a ni l'un ni l'autre"""
        try:
            fichier = self.getPlayingFile()
        except RuntimeError:
            return
        v = video.identifier(self)
        if self.en_cours and self.en_cours["fichier"] == fichier and (v is None or video.meme_titre(self.en_cours, v)):
            return                      # Kodi repete l'evenement pour la meme video (frequence de l'ecran, piste)
        self.visionnages.fin()          # video suivante d'une liste : la precedente n'a pas toujours ete arretee
        self.en_cours = v = v if v and not video.exclue(v, self.reglages) else None
        self.visionnages.demarrage(v)
        self.note_fin.demarrage(v)

    def surveiller(self):
        """Boucle du service : la position n'est plus lisible une fois la lecture arretee"""
        if self.en_cours and video.relever(self, self.en_cours):
            self.courts.surveiller(self.en_cours)
            self.visionnages.surveiller()
            self.passer.surveiller(self.en_cours)
            self.generique.surveiller(self.en_cours)

    def onPlayBackPaused(self):
        self.proteger(self.recul.en_pause)
        self.proteger(self.visionnages.en_pause)
        self.proteger(self.menu_pause.en_pause)
        self.proteger(self.pistes.relire)

    def onPlayBackResumed(self):
        self.proteger(self.recul.reprise)
        self.proteger(self.visionnages.reprise)
        self.proteger(self.menu_pause.reprise)

    def onPlayBackSeek(self, temps, decalage):
        if self.en_cours:                    # sans attendre la boucle : la lecture peut finir juste apres le saut
            self.en_cours["position"] = temps / 1000.0
        self.proteger(self.visionnages.saut)

    def onPlayBackSeekChapter(self, chapitre):
        self.proteger(self.visionnages.saut)

    def fin(self, terminee=False):
        if terminee and self.en_cours:
            video.terminer(self.en_cours)
        self.en_cours = None
        self.proteger(self.visionnages.fin)
        self.proteger(self.note_fin.fin)
        self.proteger(video.oublier_annonce)
        self.recul.oublier()
        self.menu_pause.oublier()
        self.pistes.oublier()
        self.langue.oublier()

    def onPlayBackStopped(self):
        self.fin()

    def onPlayBackEnded(self):
        self.fin(terminee=True)

    def onPlayBackError(self):
        self.fin()


class Moniteur(xbmc.Monitor):
    def __init__(self, reglages):
        super().__init__()
        self.reglages = reglages
        self.lecteur = None

    def onSettingsChanged(self):
        self.reglages.relire()
        if self.lecteur:
            self.lecteur.proteger(lambda: self.clavier.installer(self.reglages.clavier_actif))
            self.lecteur.proteger(self.recherches.montrer)

    def preparer(self, lecteur):
        trakt = Trakt()
        self.listes = Listes(trakt)
        self.sortie = SortieFrance()
        self.suite = SuiteSerie(trakt)
        self.recherches = Recherches(self.reglages)
        self.analyses = Analyses(trakt)
        self.analyses.a_la_deconnexion.append(lecteur.visionnages.oublier)
        self.note_fiche = NoteFiche(self.listes, self.analyses, self.reglages)
        self.accord = Accord(trakt, self.reglages)
        self.reprise = RepriseMatke()
        self.protection = Accueil()
        self.police = Police()
        self.page_suivante = PageSuivante()
        self.clavier = Clavier()
        lecteur.proteger(lambda: self.clavier.installer(self.reglages.clavier_actif))
        self.titre = Titre(self.analyses, SaisonOuverte(lecteur.hors, self.reglages))
        self.titre.start()
        self.saisons = ListeEpisodes(lecteur.hors, self.reglages, self)
        self.barre = BarreEpisodes(lecteur, self)
        self.lecteur = lecteur

    def onNotification(self, expediteur, methode, donnees):
        if expediteur == ID and self.lecteur:
            self.lecteur.proteger(lambda: self.aiguiller(methode.split(".", 1)[-1], json.loads(donnees or "null")))

    def aiguiller(self, sujet, donnees):
        if sujet.startswith("touche."):
            self.clavier.touche(sujet.split(".", 1)[1])
        elif sujet.startswith(("fiche.", "geste.")):
            self.listes.message(sujet, donnees)
            if sujet == "fiche.movie":
                self.sortie.message(donnees)
                self.lecteur.generique.message(donnees)
            elif sujet == "fiche.tvshow":
                self.suite.message(donnees)
            if sujet.startswith("fiche."):
                self.analyses.fiche(sujet.split(".", 1)[1], donnees)
        elif sujet.startswith("noter."):
            self.note_fiche.message(sujet.split(".", 1)[1], donnees)
        elif sujet == "ma_note":
            self.analyses.demander_note()
        elif sujet == "reprendre":
            threading.Thread(target=reprise_trakt.sur_demande, daemon=True).start()
        elif sujet == "bingie_matke":
            self.reprise.sur_demande()
        elif sujet == "pays":
            threading.Thread(target=pays.choisir, daemon=True).start()
        elif sujet == "saison":
            self.saisons.message(donnees)
        elif sujet == "recherche":           # texte de la recherche, sans rien qui coupe une adresse plugin://
            proteger_recherche()
        elif sujet == "recherche_vue":
            self.recherches.noter()
        elif sujet == "recherches_effacer":
            self.recherches.effacer()
        elif sujet == "episodes":
            self.barre.message()


def proteger_recherche():
    annoncer_recherche(xbmcgui.Window(10000), xbmc.getInfoLabel("Skin.String(CustomSearchTerm)"))


def main():
    threading.Thread(target=intro.surveiller, daemon=True).start()
    reprise_trakt.au_premier_demarrage()
    reglages = Reglages()
    moniteur = Moniteur(reglages)
    lecteur = Lecteur()
    lecteur.preparer(reglages, moniteur)
    moniteur.preparer(lecteur)
    journal("demarre (recul %s, langue %s, hors histoire %s)" % (
        reglages.recul_actif, reglages.langue_actif, reglages.hors_actif))
    while not moniteur.waitForAbort(PERIODE):
        if lecteur.langue.cle:
            lecteur.proteger(lecteur.langue.surveiller)
        lecteur.proteger(lecteur.surveiller)
        lecteur.proteger(lecteur.pistes.surveiller)
        lecteur.proteger(lecteur.video_vide.surveiller)
        lecteur.proteger(video.perimer_annonce)
        lecteur.proteger(moniteur.analyses.surveiller_connexion)
        lecteur.proteger(moniteur.accord.surveiller)
        lecteur.proteger(moniteur.reprise.surveiller)
        lecteur.proteger(moniteur.protection.surveiller)
        lecteur.proteger(moniteur.police.surveiller)
        lecteur.proteger(moniteur.page_suivante.surveiller)
    lecteur.note_fin.fermer()
    lecteur.passer.fermer()
    lecteur.visionnages.fermer()
    moniteur.note_fiche.fermer()
    moniteur.clavier.fermer()


if __name__ == "__main__":
    main()
