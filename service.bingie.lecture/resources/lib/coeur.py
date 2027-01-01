# -*- coding: utf-8 -*-
"""Service de lecture de Bingie (2026-12-22), charge par service.py une fois l'accueil affiche.

Un seul service pour plusieurs petites fonctions de lecture : un interpreteur Python au lieu de
trois. Un fil a part complete le titre choisi (titre.py) ; hors lecture, la boucle principale ne verifie que la
frequence de l'ecran (video_vide) ; le reste vient de messages que le skin lui adresse (NotifyAll, destinataire =
l'identifiant du service).
"""
import json
import threading

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .accord import Accord
from .accueil import Accueil
from .analyses import Analyses
from .barre_episodes import BarreEpisodes
from .clavier import Clavier, annoncer_recherche
from .commun import ID, Reglages, journal, taire
from .courts import Courts
from .generique import Generique
from .hors_histoire import HorsHistoire
from .langue import Langue
from .liste_episodes import ListeEpisodes
from .listes import Listes
from .menu_pause import MenuPause
from .note_fiche import NoteFiche
from .note_fin import NoteFin
from .notes_episodes import NotesEpisodes
from . import intro, pays, reprise_trakt, video
from .passer import Passer
from .pistes import Pistes
from .page_reglages import PageReglages
from .page_suivante import PageSuivante
from .police import Police
from .question_rangees import QuestionRangees
from .rangees_gardees import RangeesGardees
from .recherches import Recherches
from .recul import Recul
from .reprise_matke import RepriseMatke
from .saison_ouverte import SaisonOuverte
from .sortie_france import SortieFrance
from .suite_serie import SuiteSerie
from .titre import Titre
from .tmdbh import Trakt
from .video_vide import VideoVide
from .visionnages import Visionnages

PERIODE = 2.0        # secondes entre deux lectures des pistes, pendant un episode seulement


class Lecteur(xbmc.Player):
    def preparer(self, reglages, moniteur):
        self.reglages, self.en_cours = reglages, None
        self.recul = Recul(self, reglages)
        self.langue = Langue(self, reglages)
        self.hors = HorsHistoire(self, reglages, moniteur)
        self.video_vide = VideoVide(reglages)
        self.menu_pause = MenuPause(reglages, moniteur, lambda: self.passer.bouton)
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
        video.prendre_annonce()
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
        self.proteger(self.passer.en_pause)
        self.proteger(self.menu_pause.en_pause)
        self.proteger(self.pistes.relire)

    def onPlayBackResumed(self):
        self.proteger(self.recul.reprise)
        self.proteger(self.visionnages.reprise)
        self.proteger(self.menu_pause.reprise)

    def onPlayBackSeek(self, temps, decalage):
        self.recul.oublier()                 # saut demande juste avant la reprise : la position lue peut encore etre l'ancienne
        if self.en_cours and self.a_l_ecran():     # sans attendre la boucle : la lecture peut finir juste apres le saut
            self.en_cours["position"] = max(0.0, temps / 1000.0)      # « depuis le debut » demande un temps negatif
        self.proteger(self.visionnages.saut)

    def onPlayBackSeekChapter(self, chapitre):
        self.recul.oublier()
        if self.en_cours and self.a_l_ecran():
            self.en_cours["retour"] = float("-inf")      # Kodi ne dit pas ou : la prochaine position sera crue, meme en arriere
        self.proteger(self.visionnages.saut)

    def a_l_ecran(self):
        """Faux si Kodi montre deja la video suivante, qu'il n'a pas encore annoncee : Up Next y saute parfois aussitot"""
        try:
            return self.getPlayingFile() == self.en_cours["fichier"] and not video.suivant(self.getVideoInfoTag(), self.en_cours)
        except RuntimeError:
            return True                      # lecture finie juste apres le saut : il etait pour elle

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
            self.lecteur.proteger(self.page.publier)
            self.lecteur.proteger(lambda: self.clavier.installer(self.reglages.clavier_actif))
            self.lecteur.proteger(self.recherches.montrer)
            self.lecteur.proteger(self.rangees.reglage_change)

    def preparer(self, lecteur):
        trakt = Trakt()
        self.listes = Listes(trakt)
        self.sortie = SortieFrance()
        self.suite = SuiteSerie(trakt)
        self.recherches = Recherches(self.reglages)
        self.analyses = Analyses(trakt)
        self.analyses.a_la_deconnexion.append(lecteur.visionnages.oublier)
        trakt.au_nom.append(lecteur.visionnages.nommer)
        self.note_fiche = NoteFiche(self.listes, self.analyses, self.reglages)
        self.accord = Accord(trakt, self.reglages)
        self.reprise = RepriseMatke()
        self.protection = Accueil()
        self.police = Police()
        self.page_suivante = PageSuivante()
        self.page = PageReglages()
        self.rangees = RangeesGardees(self.reglages, xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")))
        self.analyses.au_depart.append(self.rangees.oublier_tout)
        self.clavier = Clavier()
        lecteur.proteger(lambda: self.clavier.installer(self.reglages.clavier_actif))
        self.titre = Titre(self.analyses, SaisonOuverte(lecteur.hors, self.reglages),
                           NotesEpisodes(trakt, xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile"))))
        self.titre.start()
        self.saisons = ListeEpisodes(lecteur.hors, self.reglages, self)
        self.barre = BarreEpisodes(lecteur, self)
        self.lecteur = lecteur

    def recevoir(self, methode, donnees):
        """Demande du skin, transmise par service.py (Veille)"""
        if self.lecteur:
            self.lecteur.proteger(lambda: self.aiguiller(methode.split(".", 1)[-1], json.loads(donnees or "null")))

    def aiguiller(self, sujet, donnees):
        if sujet.startswith("touche."):
            self.clavier.touche(sujet.split(".", 1)[1])
        elif sujet.startswith(("fiche.", "geste.")):
            self.listes.message(sujet, donnees)
            if sujet == "fiche.movie":
                self.sortie.message(donnees)
                self.lecteur.generique.message(donnees)
            elif sujet in ("fiche.tvshow", "fiche.episode", "fiche.season"):
                self.suite.message(donnees)
            if sujet.startswith("fiche."):
                self.analyses.fiche(sujet.split(".", 1)[1], donnees)
        elif sujet.startswith("noter."):
            self.note_fiche.message(sujet.split(".", 1)[1], donnees)
        elif sujet.startswith("reglage."):
            self.page.changer(sujet.split(".", 1)[1])
        elif sujet == "ma_note":
            self.analyses.demander_note()
        elif sujet == "reprendre":
            threading.Thread(target=reprise_trakt.sur_demande, daemon=True).start()
        elif sujet == "bingie_matke":
            self.reprise.sur_demande()
        elif sujet.startswith("reprise."):
            self.reprise.depuis_page(sujet == "reprise.oui")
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


def rattraper(lecteur):
    """Video lancee pendant le chargement du service : Kodi l'a annoncee trop tot pour lui"""
    try:
        if lecteur.isPlayingVideo() and not lecteur.en_cours and intro.MARQUEUR not in lecteur.getPlayingFile():
            lecteur.onAVStarted()
    except RuntimeError:
        pass                          # lecture terminee entre deux appels


def main(veille, pourquoi, attente=None, vide=False):
    reprise_trakt.au_premier_demarrage()
    reglages = Reglages()
    moniteur = Moniteur(reglages)
    lecteur = Lecteur()
    lecteur.preparer(reglages, moniteur)
    moniteur.preparer(lecteur)
    question = QuestionRangees(reglages, attente, vide)
    veille.transmettre(moniteur.recevoir)
    journal("demarre (recul %s, langue %s, hors histoire %s) : %s" % (
        reglages.recul_actif, reglages.langue_actif, reglages.hors_actif, pourquoi))
    lecteur.proteger(lambda: rattraper(lecteur))
    while not moniteur.waitForAbort(PERIODE):
        if lecteur.langue.cle:
            lecteur.proteger(lecteur.langue.surveiller)
        lecteur.proteger(lecteur.surveiller)
        lecteur.proteger(lecteur.pistes.surveiller)
        lecteur.proteger(lecteur.video_vide.surveiller)
        lecteur.proteger(video.perimer_annonce)
        lecteur.proteger(moniteur.analyses.surveiller_connexion)
        lecteur.proteger(moniteur.accord.surveiller)
        lecteur.proteger(question.surveiller)
        lecteur.proteger(moniteur.reprise.surveiller)
        lecteur.proteger(moniteur.protection.surveiller)
        lecteur.proteger(moniteur.police.surveiller)
        lecteur.proteger(moniteur.page_suivante.surveiller)
        lecteur.proteger(moniteur.page.surveiller)
        lecteur.proteger(moniteur.rangees.surveiller)
    # Kodi attend la fin de tous les fils : plus de message en attente, plus de demande qui peut se refaire au prochain demarrage
    taire()
    moniteur.listes.trakt.presser()
    lecteur.note_fin.fermer()
    lecteur.passer.fermer()
    lecteur.visionnages.fermer()
    moniteur.note_fiche.fermer()
    moniteur.clavier.fermer()
    moniteur.page.fermer()

