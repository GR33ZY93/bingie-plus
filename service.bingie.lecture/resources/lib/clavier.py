# -*- coding: utf-8 -*-
"""Clavier physique dans la recherche de Bingie (2026-12-24).

L'ecran de recherche dessine son propre clavier, fait pour les fleches d'une telecommande : Kodi n'y donne les lettres
d'un vrai clavier a personne. Un fichier de touches, pose dans userdata/keymaps et limite a cette fenetre, les envoie
au service, qui complete le texte. Fleches, OK et Retour gardent leur role. Fonction coupee : le fichier est retire.
"""
import json
import os
import threading

import xbmc
import xbmcgui
import xbmcvfs

from .commun import ID, chaine, journal

FICHIER = "special://profile/keymaps/bingie-recherche.xml"
FENETRE = 1109
CHIFFRES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
TOUCHES = dict({c: c for c in "abcdefghijklmnopqrstuvwxyz"}, **{n: str(i) for i, n in enumerate(CHIFFRES)})
TOUCHES.update({"numpad" + n: str(i) for i, n in enumerate(CHIFFRES)}, minus="-", period=".", quote="'", space=" ")
EFFACER = ("backspace", "delete")
PAUSE = 0.8              # secondes sans frappe avant de chercher


def proteger(texte):
    """Rien qui coupe une adresse plugin://"""
    for signe, code in (("%", "%25"), ("&", "%26"), ("+", "%2B")):
        texte = texte.replace(signe, code)
    return texte


def annoncer_recherche(accueil, texte):
    """Texte pour les rangees. Dans la bibliotheque, il entre en plus dans un filtre JSON, qu'un guillemet ou une barre
    inverse casserait ; cette version-la est posee d'abord : l'autre declenche les rangees"""
    local = proteger(json.dumps(texte, ensure_ascii=False)[1:-1]).replace("\\", "%5C").replace('"', "%22")
    accueil.setProperty("BingieSearchQueryLocal", local)
    accueil.setProperty("BingieSearchQuery", proteger(texte))


def fichier_touches():
    lignes = ['<?xml version="1.0" encoding="UTF-8"?>',
              "<!-- Written by Bingie Playback Companion: physical keyboard on the search screen. Turn the option off there to remove it -->",
              "<keymap>", "  <window%d>" % FENETRE, "    <keyboard>"]
    for nom in tuple(TOUCHES) + EFFACER:
        action = "NotifyAll(%s,touche.%s)" % (ID, nom)
        lignes.append("      <%s>%s</%s>" % (nom, action, nom))
        if nom not in EFFACER:                       # majuscules, et chiffres d'un clavier francais
            lignes.append('      <%s mod="shift">%s</%s>' % (nom, action, nom))
    lignes += ["      <tab>SetFocus(77777)</tab>", "    </keyboard>", "  </window%d>" % FENETRE, "</keymap>", ""]
    return "\n".join(lignes)


class Clavier:
    def __init__(self):
        self.texte = ""
        self.minuterie = None
        self.accueil = xbmcgui.Window(10000)

    @staticmethod
    def installer(actif):
        chemin, voulu = xbmcvfs.translatePath(FICHIER), fichier_touches() if actif else None
        try:
            with open(chemin, encoding="utf-8") as f:
                present = f.read()
        except OSError:
            present = None
        if present == voulu:
            return
        if actif:
            os.makedirs(os.path.dirname(chemin), exist_ok=True)
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(voulu)
        else:
            os.remove(chemin)
        xbmc.executebuiltin("Action(reloadkeymaps)")
        journal("recherche : clavier physique %s" % ("branche" if actif else "debranche"))

    def fermer(self):
        """Service arrete. Kodi se ferme : le fichier reste. Service desactive ou desinstalle : personne ne recevrait plus les
        lettres, le fichier est retire. Une version modifiee a la main est laissee."""
        if self.minuterie:
            self.minuterie.cancel()
        if xbmc.getCondVisibility("System.AddonIsEnabled(%s)" % ID):
            return
        try:
            with open(xbmcvfs.translatePath(FICHIER), encoding="utf-8") as f:
                notre = f.read() == fichier_touches()
            if notre:
                self.installer(False)
        except OSError:
            pass

    def touche(self, nom):
        """Kodi rend le texte sans son espace final : il est garde ici jusqu'a la lettre suivante"""
        lu = xbmc.getInfoLabel("Skin.String(CustomSearchTerm)")
        texte = self.texte if self.texte.strip() == lu.strip() else lu
        if nom == "backspace" and not texte:          # touche Retour de certaines telecommandes, et role d'origine de la touche
            xbmc.executebuiltin("Action(Back)")
            return
        if nom in EFFACER:
            texte = texte[:-1]
        elif nom in TOUCHES:
            texte = (texte + TOUCHES[nom]).lstrip()
        self.texte = texte
        if texte.strip() != lu.strip():
            # attend : la lettre suivante doit lire celle-ci
            xbmc.executebuiltin('Skin.SetString(CustomSearchTerm,"%s")' % chaine(texte.strip()) if texte.strip() else "Skin.Reset(CustomSearchTerm)", True)
            # le skin (Custom_1156) cherche en voyant le texte changer, mais manque une frappe trop proche de la precedente
            self.accueil.setProperty("BingieSearchInputSeen", texte.strip())
        if self.minuterie:
            self.minuterie.cancel()
        self.minuterie = threading.Timer(PAUSE, self.chercher)
        self.minuterie.daemon = True
        self.minuterie.start()

    def chercher(self):
        """Memes proprietes que Custom_1156 : le texte pour les rangees, puis une seconde pour les laisser partir"""
        texte = xbmc.getInfoLabel("Skin.String(CustomSearchTerm)").strip()
        self.accueil.setProperty("BingieSearchInputSeen", texte)
        if not texte:
            self.accueil.clearProperty("BingieSearchQueryLocal")
            self.accueil.clearProperty("BingieSearchQuery")
            return
        annoncer_recherche(self.accueil, texte)
        self.accueil.setProperty("BingieSearchGo", "1")
        xbmc.executebuiltin("AlarmClock(bingierecherche_go,ClearProperty(BingieSearchGo,Home),00:01,silent)")
