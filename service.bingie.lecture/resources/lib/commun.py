# -*- coding: utf-8 -*-
"""Outils partages du service de lecture de Bingie."""
import json
import os
import re
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ID = "service.bingie.lecture"
LOGO = "bingie/notifications/%s.png"        # images du skin ; celle de Trakt vient de l'add-on Trakt


def journal(texte, niveau=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ID, texte), niveau)


def rpc(methode, **params):
    r = json.loads(xbmc.executeJSONRPC(json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": methode, "params": params})))
    return r.get("result")


def lire_textes(noms):
    """Textes de l'ecran {nom: valeur}, lus d'un coup par le fil principal de Kodi ; None s'il n'a pas repondu.
    A employer pour tout ce qui vient d'un element de liste : lu d'ici par getInfoLabel pendant que Kodi vide la liste,
    l'element est efface deux fois et Kodi s'arrete (26/12/2026)"""
    lus = rpc("XBMC.GetInfoLabels", labels=list(noms))
    return lus if lus and all(n in lus for n in noms) else None


def texte(numero):
    """Message dans la langue de Kodi (resources/language) ; l'anglais sert de repli"""
    return xbmcaddon.Addon(ID).getLocalizedString(numero)


def chaine(valeur):
    """Entre guillemets dans une commande de Kodi : Skin.SetString(nom,"...")"""
    return valeur.replace("\\", "\\\\").replace('"', '\\"')


class Tour:
    """Fin de la derniere notification a titre : la ligne du milieu est commune a toutes, une seule a la fois"""
    verrou, fin = threading.Lock(), 0.0
    en_attente = None        # (minuterie, heure de depart) d'un message que le suivant peut remplacer
    minuteries, ferme = [], False        # messages qui attendent ; le service s'arrete


def notifier(titre, message, duree=5000, milieu="", remplacable=False):
    """milieu : ligne ajoutee entre les deux par le skin (1080i/DialogNotification.xml), seulement au-dessus de ce message
    remplacable : encore en attente derriere une autre, elle cede sa place a la suivante"""
    if not milieu and titre != "Trakt":
        montrer(titre, message, duree, milieu)
        return
    with Tour.verrou:
        maintenant = time.monotonic()
        if Tour.en_attente:
            minuterie, depart = Tour.en_attente
            if depart > maintenant:
                minuterie.cancel()
                Tour.fin = depart
            Tour.en_attente = None
        attente = max(0.0, Tour.fin - maintenant)
        if attente and Tour.ferme:
            return
        Tour.fin = maintenant + attente + duree / 1000.0 + 0.7        # 0,7 s : elle s'efface
        if attente:
            fil = threading.Timer(attente, montrer, (titre, message, duree, milieu))
            fil.daemon = True
            fil.start()
            Tour.minuteries = [m for m in Tour.minuteries if m.is_alive()] + [fil]
            if remplacable:
                Tour.en_attente = fil, maintenant + attente
    if not attente:
        montrer(titre, message, duree, milieu)


def taire():
    """Le service s'arrete : les messages qui attendent leur tour retiendraient Kodi. Ce qu'ils annoncent est deja fait"""
    with Tour.verrou:
        Tour.ferme = True
        for minuterie in Tour.minuteries:
            minuterie.cancel()
        Tour.minuteries = []


def montrer(titre, message, duree, milieu):
    if milieu or titre == "Trakt":
        accueil = xbmcgui.Window(10000)
        accueil.setProperty("Bingie.Notification.Title", milieu)
        accueil.setProperty("Bingie.Notification.Message", message)
    # avec son : Kodi le joue ou non selon ses propres reglages (d'office, jamais pendant une lecture)
    xbmcgui.Dialog().notification(titre, message, LOGO % ("trakt" if titre == "Trakt" else "bingie"), duree, True)


def base_tmdb_helper():
    """Fichier ItemDetails.db de TMDb Helper : dans son profil, ou dans le dossier choisi dans ses reglages (cache_location)"""
    aide = "plugin.video.themoviedb.helper"
    try:
        choisi = xbmcaddon.Addon(aide).getSetting("cache_location")
    except RuntimeError:
        choisi = ""
    racine = xbmcvfs.translatePath(choisi or "special://profile/addon_data/%s/" % aide)
    try:                                    # database_07 aujourd'hui ; une mise a jour ouvre un dossier de plus et laisse l'ancien
        versions = sorted((n for n in os.listdir(racine) if re.match(r"database_\d+$", n)), key=lambda n: -int(n[9:]))
    except OSError:
        versions = []
    chemins = [os.path.join(racine, v, "ItemDetails.db") for v in versions] or [os.path.join(racine, "database_07", "ItemDetails.db")]
    return next((c for c in chemins if os.path.isfile(c)), chemins[0])


def coche(nom):
    """Option des reglages de Bingie. « Hide... » absent = fonction active"""
    return xbmc.getCondVisibility("Skin.HasSetting(%s)" % nom)


class Reglages:
    """Relus a chaque changement (Monitor.onSettingsChanged), jamais en boucle."""

    def __init__(self):
        self.relire()

    def relire(self):
        a = xbmcaddon.Addon(ID)
        self.recul_actif = a.getSettingBool("recul.actif")
        self.recul_pause = a.getSettingInt("recul.pause")
        self.recul_secondes = a.getSettingInt("recul.secondes")
        self.langue_actif = a.getSettingBool("langue.actif")
        self.langue_notifier = a.getSettingBool("langue.notifier")
        self.hors_actif = a.getSettingBool("hors.actif")
        self.video_vide_actif = a.getSettingBool("videovide.actif")
        self.clavier_actif = a.getSettingBool("clavier.actif")
        self.menu_pause_actif = a.getSettingBool("menupause.actif")
        self.note_actif = a.getSettingBool("note.actif")
        self.note_episode = a.getSettingBool("note.episode")
        self.note_seuil = a.getSettingInt("note.seuil")
        self.note_refaire = a.getSettingBool("note.refaire")
        self.note_depart = a.getSettingInt("note.depart")
        self.voulus = {"movie": a.getSettingBool("vus.film"), "episode": a.getSettingBool("vus.episode")}
        # choix repris de l'add-on Trakt : rien ne part d'ici tant que la question de accord.py n'a pas eu sa reponse
        self.importe = a.getSettingBool("trakt.importe")
        self.vus = dict.fromkeys(self.voulus, False) if self.importe else self.voulus
        self.passer_actif = a.getSettingBool("passer.actif")
        self.passer_auto = a.getSettingBool("passer.auto")
        self.passer_duree = a.getSettingInt("passer.duree")      # 0 : jusqu'a la fin du passage
        self.scene_actif = a.getSettingBool("scene.actif")
        self.scene_debut = a.getSettingBool("scene.debut")
        self.recherches_actif = a.getSettingBool("recherches.actif")
        self.rangees_actif = a.getSettingBool("rangees.actif")
        self.vus_notifier = a.getSettingBool("vus.notifier")
        self.vus_titre = a.getSettingBool("vus.titre")
        self.vus_titre2 = a.getSettingBool("vus.titre2")
        self.vus_decalage = a.getSettingInt("vus.decalage")
        self.exclure_http = a.getSettingBool("exclure.http")
        self.exclure_plugin = a.getSettingBool("exclure.plugin")
        self.exclure_script = a.getSettingBool("exclure.script")
        dossiers = [a.getSettingString("exclure.dossier%d" % n) for n in range(1, 13)]
        self.exclure_dossiers = [d for d in dossiers if d]
