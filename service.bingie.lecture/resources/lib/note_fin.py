# -*- coding: utf-8 -*-
"""Fenetre de note a la fin d'un film ou d'un episode (2026-12-24).

La note part par la connexion Trakt de TMDb Helper : pas besoin de l'add-on Trakt (script.trakt) pour noter.
La fenetre ressemble a celle de l'add-on Trakt, sans rien en reprendre : elle est dessinee par depot/fenetre_note.py.

Elle ne s'ouvre que si :
- le titre a un identifiant, a ete vu jusqu'au seuil des reglages et n'est pas une bande-annonce (courts.py) ;
- un compte Trakt est connecte et le titre n'est pas deja note, sauf si les reglages permettent de changer une note ;
- l'add-on Trakt ne va pas ouvrir la sienne ;
- rien d'autre n'est lance dans l'intervalle.
"""
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

from .commun import ID, journal, texte
from .courts import bref
from .video import addon_trakt, cles

FENETRE = "script-bingie-rating.xml"
PATIENCE = 120           # secondes : attente de la fermeture des autres fenetres
GARDE = 1.0              # secondes : un appui destine au film ne doit pas donner une note
OCCUPE = ("Window.IsVisible(fullscreenvideo) | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel) | "
          "Window.IsActive(selectdialog) | Window.IsActive(yesnodialog) | Window.IsActive(okdialog)")
PREMIER = 11029          # boutons 11030 a 11039
TITRE, MOT, MOTS = 10012, 10013, 32110
RETIRER = {"movie": 32121, "tvshow": 32122, "season": 32123, "episode": 32126}
FERMER = (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_STOP)


class Fenetre(xbmcgui.WindowXMLDialog):
    titre, note, ouverte, numero = "", 0, 0.0, 0
    depart = 5                                    # note choisie a l'ouverture
    actuelle, retirer, garde = 0, "", GARDE       # note deja mise, texte montre sur elle : la choisir de nouveau la retire

    def onInit(self):
        self.ouverte, self.numero = time.time(), xbmcgui.getCurrentWindowDialogId()
        self.getControl(TITRE).setLabel(self.titre)
        self.setFocusId(PREMIER + (self.actuelle or self.depart))

    def onFocus(self, bouton):
        note = bouton - PREMIER
        mot = self.retirer if note == self.actuelle and self.retirer else texte(MOTS + note) if 1 <= note <= 10 else ""
        self.getControl(MOT).setLabel(mot)

    def onClick(self, bouton):
        if time.time() - self.ouverte < self.garde:
            return
        if PREMIER < bouton <= PREMIER + 10:
            self.note = bouton - PREMIER
            self.close()

    def onAction(self, action):
        if action.getId() in FERMER:
            self.close()


def fenetre(titre):
    """A creer et a ouvrir dans le meme fil : Kodi ne rend les appuis qu'au fil qui a cree la fenetre"""
    f = Fenetre(FENETRE, xbmcaddon.Addon(ID).getAddonInfo("path"), "Default", "720p")
    f.titre = titre
    return f


def fermer(f):
    """Depuis un autre fil. D'abord sans animation : fermee par close() seul, Kodi 22 la laisse a l'ecran"""
    if f:
        if f.numero:
            xbmc.executebuiltin("Dialog.Close(%d,true)" % f.numero, True)
        f.close()


class NoteFin:
    def __init__(self, lecteur, reglages, moniteur):
        self.lecteur, self.reglages, self.moniteur = lecteur, reglages, moniteur
        self.film = self.fenetre = None

    def demarrage(self, v):
        """v : la video reconnue (video.py), ou None ; sa position est tenue a jour par la boucle du service"""
        self.fermer()
        self.film = v if v and self.voulue(v) else None

    def voulue(self, v):
        return self.reglages.note_actif if v["genre"] == "movie" else self.reglages.note_episode

    def fin(self):
        film, self.film = self.film, None
        if not film or not film["duree"] or not self.voulue(film):
            return
        if bref(film) and not film.get("court"):
            return
        if 100 * film["position"] / film["duree"] < self.reglages.note_seuil:
            return
        threading.Thread(target=self.proposer, args=(film,), daemon=True).start()

    def libre(self):
        """Attend que Kodi ait fini de fermer la video ; faux si autre chose est lance ou si l'attente est trop longue"""
        limite = time.time() + PATIENCE
        while time.time() < limite:
            if self.moniteur.waitForAbort(1) or self.lecteur.isPlaying():
                return False
            if not xbmc.getCondVisibility(OCCUPE):
                return True
        return False

    def proposer(self, film):
        try:
            if not xbmc.getSkinDir().startswith("skin.bingie") or addon_trakt("rate", film["genre"]) or not self.libre():
                return
            if not self.moniteur.listes.trakt.connecte():
                return
            genre, siennes = film["genre"], cles(film)
            if not siennes:
                return
            notes = self.moniteur.analyses.notes_a_jour(genre)
            if notes is None:
                journal("note de fin : Trakt n'a pas repondu")
                return
            actuelle = next((notes[c] for c in siennes if c in notes), 0)
            if actuelle and not self.reglages.note_refaire:
                journal("note de fin : titre deja note")
                return
            if self.lecteur.isPlaying() or self.moniteur.abortRequested():
                return
            seance, compte = self.moniteur.analyses.seance, self.moniteur.listes.trakt.compte_connu()
            choix = self.demander(film, actuelle)
            if choix and seance == self.moniteur.analyses.seance:
                note = 0 if choix == actuelle else choix          # la meme note : retiree, comme dans l'add-on Trakt
                if self.moniteur.listes.envoyer_note(genre, film["ids"], note, film["saison"], film["episode"], film["nom"], compte):
                    self.moniteur.analyses.noter(genre, siennes, note, seance)     # la fiche encore ouverte montre la nouvelle note
        except Exception as e:
            journal("note de fin : %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)

    def demander(self, film, actuelle=0):
        f = fenetre(film["entete"])
        f.actuelle, f.depart = actuelle, self.reglages.note_depart
        f.retirer = texte(RETIRER[film["genre"]]) if actuelle else ""
        self.fenetre = f
        try:
            f.doModal()
            return f.note
        finally:
            self.fenetre = None
            del f

    def fermer(self):
        """Une autre video demarre, ou Kodi s'arrete"""
        fermer(self.fenetre)
