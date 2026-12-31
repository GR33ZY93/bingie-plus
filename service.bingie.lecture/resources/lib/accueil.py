# -*- coding: utf-8 -*-
"""L'accueil de Bingie Plus survit aux mises a jour (2026-12-24).

1. Skin Shortcuts range l'accueil fabrique dans le dossier du skin, que Kodi remplace a chaque mise a jour. Il le refait
   tout seul, sauf si l'accueil est protege (KeepHomeMenu) : le service en garde donc une copie, et la remet.
2. Skin Shortcuts 3 (Kodi 22) ne lit pas les fichiers de la version 2 (Kodi 21) : au premier demarrage avec la version 3,
   les choix faits dans Bingie Plus sont convertis. Les fichiers d'origine restent.
"""
import hashlib
import json
import os
import shutil
import xml.etree.ElementTree as ET

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from . import conversion
from .commun import ID, coche, journal, notifier, texte
from .reprise_matke import RepriseMatke

FABRIQUE = "1080i/script-skinshortcuts-includes.xml"
CONVERTI = "accueil.version3"
PASSAGES = 3             # fois de suite, toutes les 2 secondes : pendant une mise a jour, le fichier manque un instant
REPRISE = 150            # passages avant de retenter une conversion ratee : cinq minutes
ENCORE = 30              # passages entre deux essais, si l'accueil n'a pas pu etre ecrit ou fabrique
PRET = "Skin.HasSetting(BingieFirstStartupDone) + Skin.HasSetting(BingieSecondStartupDone)"
CALME = "Window.IsActive(home) + !System.HasActiveModalDialog + !Player.HasMedia"


def lisible(chemin):
    try:
        return ET.parse(chemin).getroot().find(".//include") is not None
    except (OSError, ET.ParseError, ValueError):
        return False


def empreinte(chemin):
    try:
        with open(chemin, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except OSError:
        return None


def signature(chemin):
    try:
        s = os.stat(chemin)
        return s.st_mtime_ns, s.st_size
    except OSError:
        return None


def recharger():
    """Kodi 21 plante si le skin se recharge pendant que TMDb Helper lit une fiche : son service attend (voir Home.xml)"""
    if xbmc.getInfoLabel("System.BuildVersion").startswith("21"):
        xbmc.executebuiltin("SetProperty(TMDbHelper.ServicePause,1,Home)")
        xbmc.executebuiltin("AlarmClock(home_build,ClearProperty(TMDbHelper.ServicePause,Home),00:20,silent)")
    # le masque noir du demarrage se leve quand l'accueil prend le focus : sans rangees, jamais ; il rejouerait aussi l'intro
    xbmc.executebuiltin("ClearProperty(StartupMask,Home)")
    xbmc.executebuiltin("ReloadSkin()")


class Accueil:
    def __init__(self):
        self.skin = xbmcvfs.translatePath("special://home/addons/%s/" % conversion.NEUF)
        self.copie = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")), "accueil.xml")
        self.fabricant = xbmcvfs.translatePath("special://masterprofile/addon_data/%s/accueil_profil.json" % ID)
        self.raccourcis = xbmcvfs.translatePath("special://profile/addon_data/script.skinshortcuts/")
        self.vu, self.absent, self.a_recharger, self.attente, self.ratee = None, 0, False, 0, 0
        self.a_convertir = not xbmcaddon.Addon(ID).getSettingBool(CONVERTI)

    def surveiller(self):
        """Boucle du service"""
        if xbmc.getSkinDir() != conversion.NEUF or not xbmc.getCondVisibility(PRET):
            return
        if self.a_recharger and xbmc.getCondVisibility(CALME):      # pendant l'intro, l'ecran resterait noir
            self.a_recharger = False
            recharger()
            return
        protege = coche("KeepHomeMenu")
        self.garder(protege)
        if not protege and self.a_convertir and xbmc.getCondVisibility(CALME):
            self.convertir()

    # ------------------------------------------------------------------ copie de l'accueil, remise s'il est protege

    def garder(self, protege=True):
        """La copie suit aussi un accueil modifiable (2026-12-25) : les services de repose s'en servent, elle ne doit pas etre perimee.
        Le fichier du skin est commun aux profils de Kodi : celui qu'un autre profil a fabrique ne prend pas la place de la copie de
        celui-ci, qui remet la sienne (2026-12-29)"""
        fabrique = os.path.join(self.skin, FABRIQUE)
        etat = signature(fabrique)
        if etat and etat == self.vu:
            return
        if lisible(fabrique):
            self.absent = 0
            self.ratee += 1                 # l'etat n'est retenu qu'une fois la copie faite : ratee, elle est refaite une minute apres
            if self.ratee % ENCORE != 1:
                return
            present, tenue = empreinte(fabrique), empreinte(self.copie) if lisible(self.copie) else None
            if tenue and tenue != present and self.d_un_autre(present):
                if self.copier(self.copie, fabrique):
                    self.vu, self.ratee, self.a_recharger = signature(fabrique), 0, True
                    self.signer(tenue)
                    journal("accueil d'un autre profil : celui de ce profil est remis")
                return
            if tenue and tenue != present:  # un accueil plus ancien a pu revenir a la place du bon : la copie d'avant reste a cote
                self.copier(self.copie, self.copie + ".avant")
            if tenue == present or self.copier(fabrique, self.copie):
                self.vu, self.ratee = etat, 0
                self.signer(present)
            return
        self.ratee = 0
        if not protege:
            self.absent = 0                 # Skin Shortcuts le refait lui-meme
            return
        if not os.path.isfile(os.path.join(self.skin, "addon.xml")) or not os.path.isdir(os.path.dirname(fabrique)):
            self.absent = 0                 # le skin lui-meme n'est pas encore revenu
            return
        self.absent += 1
        if self.absent % ENCORE != PASSAGES:
            return
        if lisible(self.copie):
            if not self.copier(self.copie, fabrique):
                return                      # nouvel essai une minute plus tard
            journal("accueil protege remis apres une mise a jour du skin")
        else:                               # aucune copie : mieux vaut un accueil refait qu'un accueil vide
            xbmc.executebuiltin("Skin.Reset(KeepHomeMenu)", True)
            journal("accueil protege perdu et sans copie : Skin Shortcuts le refait", xbmc.LOGWARNING)
        self.a_recharger = True

    @staticmethod
    def seul():
        nombre = xbmc.getInfoLabel("System.ProfileCount")
        return not nombre.isdigit() or int(nombre) < 2

    def d_un_autre(self, present):
        """Vrai si le service a vu un autre profil fabriquer ou remettre exactement cet accueil"""
        if self.seul():
            return False
        try:
            with open(self.fabricant, encoding="utf-8") as f:
                note = json.load(f)
            return note["accueil"] == present and note["profil"] != xbmc.getInfoLabel("System.ProfileName")
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def signer(self, present):
        """L'accueil du skin est celui de ce profil"""
        if self.seul():
            return
        try:
            os.makedirs(os.path.dirname(self.fabricant), exist_ok=True)
            with open(self.fabricant + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"accueil": present, "profil": xbmc.getInfoLabel("System.ProfileName")}, f)
            os.replace(self.fabricant + ".tmp", self.fabricant)
        except OSError as e:
            journal("profil de l'accueil non note : %s" % e, xbmc.LOGWARNING)

    @staticmethod
    def copier(source, cible):
        """A cote, puis mis en place d'un coup"""
        try:
            with open(source, "rb") as s, open(cible + ".neuf", "wb") as d:
                shutil.copyfileobj(s, d)
                d.flush()
                os.fsync(d.fileno())
            if not lisible(cible + ".neuf"):        # copie coupee, ou source en cours d'ecriture : l'ancienne reste
                return False
            os.replace(cible + ".neuf", cible)
            return True
        except OSError as e:
            journal("copie de l'accueil : %s" % e, xbmc.LOGWARNING)
            return False

    # ------------------------------------------------------------------ de Skin Shortcuts 2 a 3

    def convertir(self):
        version = xbmc.getInfoLabel("System.AddonVersion(script.skinshortcuts)")
        if not version or version.startswith("2."):
            return                          # pas encore : la question se reposera avec la version 3
        # La premiere fabrication de Skin Shortcuts 3 est sans fenetre. Convertir pendant qu'elle tourne : elle garde l'accueil
        # d'origine et note l'empreinte des choix convertis, donc plus rien a refaire. Son fichier d'empreintes dit qu'elle est finie.
        empreintes = os.path.join(self.raccourcis, conversion.NEUF + ".hashes")
        self.attente += 1
        if self.attente < 0 or xbmcgui.Window(10000).getProperty("skinshortcuts-isbuilding") or (not os.path.isfile(empreintes) and self.attente < ENCORE):
            return
        self.a_convertir = False
        nom = conversion.NEUF + ".userdata.json"
        try:
            if not os.path.isfile(os.path.join(self.raccourcis, nom)) and os.path.isdir(self.raccourcis):
                menus = conversion.lire(self.raccourcis, conversion.NEUF)
                contenu, bilan = conversion.pour_version3(menus, conversion.lire_options(self.raccourcis, conversion.NEUF),
                                                          os.path.join(self.skin, "shortcuts", "menus.xml"))
                if contenu:
                    RepriseMatke.ecrire(self.raccourcis, {nom: json.dumps(contenu, indent=2)}, lambda: None)
                    if os.path.isfile(empreintes):
                        os.remove(empreintes)               # force une nouvelle fabrication
                    journal("accueil converti pour Skin Shortcuts %s : %d rangees, %d entrees de menu" % (
                        version, bilan.rangees, bilan.entrees))
                    notifier("Bingie Plus", texte(32237), 8000)
                    recharger()
        except Exception as e:
            journal("conversion de l'accueil impossible : %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)
            self.a_convertir, self.attente = True, -REPRISE      # panne passagere : nouvel essai, rien n'est coche
            return
        # une seule fois : une remise a zero demandee plus tard dans Skin Shortcuts ne doit pas etre defaite
        xbmcaddon.Addon(ID).setSettingBool(CONVERTI, True)
