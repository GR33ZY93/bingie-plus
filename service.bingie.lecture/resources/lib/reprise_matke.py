# -*- coding: utf-8 -*-
"""Reprend l'accueil et les reglages du skin Bingie de matke (skin.bingie) dans Bingie Plus (2026-12-24).
Ceux de TMDb Bingie Helper vont ensuite dans TMDb Helper : reprise_helper.py (2026-12-25).

La question vient une fois, pendant l'assistant du premier demarrage, si l'appareil garde des reglages de skin.bingie ; le
reglage « Reprendre son accueil et ses reglages » la repose. L'ancien skin n'est que lu. Ni compte ni jeton ne sont copies.
Tout est converti en memoire d'abord : une donnee illisible arrete le transfert avant la premiere ecriture. Les fichiers en
place sont copies, puis remplaces un par un ; a la moindre erreur ils sont remis. Les menus absents de l'ancien skin sont gardes.
"""
import json
import os
import shutil
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from . import conversion, reprise_helper
from .commun import ID, chaine, coche, journal, notifier, texte

DEMANDE = "matke.demande"
MOMENT = ("[Window.IsActive(1101) | Window.IsActive(1102) | Window.IsActive(1104)] + "
          "[!Skin.HasSetting(BingieFirstStartupDone) | !Skin.HasSetting(BingieSecondStartupDone)] + "
          "!System.HasActiveModalDialog + !Player.HasMedia + System.IdleTime(2)")      # jamais sur un double appui
EXTENSIONS = "1104"         # page de l'assistant qui propose de connecter Trakt, puis mene a l'accueil
TITRE = "Bingie Plus"


class NonRemis(Exception):
    """Une erreur, et les fichiers d'avant n'ont pas pu etre remis"""


def dossier(chemin):
    return xbmcvfs.translatePath(chemin)


class RepriseMatke:
    def __init__(self):
        self.profil = dossier("special://profile/")
        self.reglages = os.path.join(self.profil, "addon_data", conversion.ANCIEN, "settings.xml")
        self.existe = os.path.isfile(self.reglages)
        self.verrou = threading.Lock()
        self.fait = not self.existe or xbmcaddon.Addon(ID).getSettingBool(DEMANDE)
        if self.existe:
            xbmcgui.Window(10000).setProperty("Bingie.Matke", "1")      # montre le bouton des reglages

    def surveiller(self):
        if self.fait or xbmc.getSkinDir() != conversion.NEUF or not xbmc.getCondVisibility(MOMENT):
            return
        self.fait = True
        threading.Thread(target=self.demander, args=(32223, True), daemon=True).start()

    def sur_demande(self):
        if not self.existe or xbmc.getSkinDir() != conversion.NEUF:
            notifier(TITRE, texte(32231))
            return
        threading.Thread(target=self.demander, args=(32230, False), daemon=True).start()

    def demander(self, question, assistant):
        if not self.verrou.acquire(blocking=False):          # deja en cours
            return
        try:
            self.poser_question(question, assistant)
        finally:
            self.verrou.release()

    def poser_question(self, question, assistant):
        oui = xbmcgui.Dialog().yesno(TITRE, texte(question))
        xbmcaddon.Addon(ID).setSettingBool(DEMANDE, True)
        if not oui:
            return
        try:
            bilan = self.transferer()
        except Exception as e:
            journal("reprise de %s impossible : %s : %s" % (conversion.ANCIEN, type(e).__name__, e), xbmc.LOGERROR)
            xbmcgui.Dialog().ok(TITRE, texte(32235) if isinstance(e, NonRemis) else texte(32227))
            return
        journal("reprise de %s : %d rangees, %d entrees de menu, %d listes disparues, menus laisses de cote : %s" % (
            conversion.ANCIEN, bilan.rangees, bilan.entrees, len(bilan.perdues), ", ".join(bilan.ignores) or "aucun"))
        if bilan.rangees:
            message = texte(32224 if assistant else 32232) % bilan.rangees
        elif bilan.entrees:
            message = texte(32236)
        else:
            message = texte(32225 if assistant else 32233)
        if bilan.perdues or bilan.ignores:
            suite = [texte(32226) % ", ".join(bilan.perdues + bilan.ignores)]
        else:
            suite = []
        for m in [message] + suite + self.helper() + [texte(32243)]:    # une fenetre chacun : la leur n'a que trois lignes. Cles et comptes : jamais copies
            xbmcgui.Dialog().ok(TITRE, m)
        xbmc.executebuiltin("ReplaceWindow(%s)" % EXTENSIONS if assistant else "ReloadSkin()")

    def helper(self):
        """Messages. A part : un echec ici ne defait pas l'accueil deja repris"""
        try:
            fait = reprise_helper.reprendre(os.path.join(self.profil, "addon_data"))
        except Exception as e:
            journal("reprise de %s impossible : %s : %s" % (conversion.COPIE, type(e).__name__, e), xbmc.LOGERROR)
            return [texte(32273)]
        return [texte(32272) % fait] if fait and any(fait) else []

    def transferer(self):
        reglages = conversion.reglages(self.reglages)
        raccourcis = os.path.join(self.profil, "addon_data", "script.skinshortcuts", "")
        menus = conversion.lire(raccourcis) if os.path.isdir(raccourcis) else {}
        bilan, fichiers = conversion.Bilan(), {}
        if any(menus.values()) and not coche("KeepHomeMenu"):       # accueil garde tel quel, voulu par l'utilisateur
            options = conversion.lire_options(raccourcis)
            if xbmc.getInfoLabel("System.AddonVersion(script.skinshortcuts)").startswith("2."):
                fichiers, bilan = conversion.pour_version2(menus, options, conversion.lire_options(raccourcis, conversion.NEUF))
            else:
                nom = conversion.NEUF + ".userdata.json"
                contenu, bilan = conversion.pour_version3(menus, options, dossier("special://skin/shortcuts/menus.xml"),
                                                          self.present(os.path.join(raccourcis, nom)))
                if contenu:
                    fichiers[nom] = json.dumps(contenu, indent=2)
        self.meme_utilisateur()
        self.ecrire(raccourcis, fichiers, lambda: self.meme_utilisateur() or self.poser(reglages))
        return bilan

    def meme_utilisateur(self):
        """Les reglages de l'un ne vont pas dans le profil de l'autre, ni dans un autre skin"""
        if dossier("special://profile/") != self.profil or xbmc.getSkinDir() != conversion.NEUF:
            raise RuntimeError("profil ou skin change pendant la reprise")

    @staticmethod
    def present(chemin):
        try:
            with open(chemin, encoding="utf-8") as f:
                lu = json.load(f)
            return lu if isinstance(lu, dict) else None
        except FileNotFoundError:
            return None
        except ValueError:                  # Skin Shortcuts 3 ne sait pas le lire non plus : il repart des choix du skin
            return None

    @staticmethod
    def ecrire(cible, fichiers, ensuite):
        """Remplace les fichiers puis appelle `ensuite` ; en cas d'erreur, remet tout. Les copies d'avant restent, datees"""
        suffixe, faits = ".avant-reprise-" + time.strftime("%Y%m%d-%H%M%S"), []
        while any(n.endswith(suffixe) for n in (os.listdir(cible) if fichiers else ())):
            suffixe += "b"
        try:
            for nom, contenu in fichiers.items():
                with open(os.path.join(cible, nom + ".neuf"), "w", encoding="utf-8") as f:
                    f.write(contenu)
                    f.flush()
                    os.fsync(f.fileno())
            # sans leur empreinte, Skin Shortcuts refait l'accueil
            empreintes = [n for n in (conversion.NEUF + ".hash", conversion.NEUF + ".hashes") if fichiers]
            for nom in list(fichiers) + empreintes:
                chemin = os.path.join(cible, nom)
                avant = os.path.isfile(chemin)
                if avant:
                    shutil.copyfile(chemin, chemin + suffixe)
                elif nom in empreintes:
                    continue
                faits.append((chemin, avant))
                if nom in empreintes:
                    os.remove(chemin)
                else:
                    os.replace(chemin + ".neuf", chemin)
            ensuite()
        except Exception as e:
            manques = []
            for chemin, avant in reversed(faits):
                try:
                    if avant:
                        shutil.copyfile(chemin + suffixe, chemin + ".remis")
                        os.replace(chemin + ".remis", chemin)
                    elif os.path.isfile(chemin):
                        os.remove(chemin)
                except OSError as e2:
                    manques.append("%s (%s)" % (os.path.basename(chemin), e2))
            if manques:
                raise NonRemis("%s : %s ; non remis : %s" % (type(e).__name__, e, ", ".join(manques))) from e
            raise
        finally:
            for nom in fichiers:
                if os.path.isfile(os.path.join(cible, nom + ".neuf")):
                    os.remove(os.path.join(cible, nom + ".neuf"))

    @staticmethod
    def poser(reglages):
        """Par les commandes du skin : il garde ses reglages en memoire et reecrirait un fichier modifie sous lui"""
        for nom, valeur in reglages:
            if valeur is True:
                xbmc.executebuiltin("Skin.SetBool(%s)" % nom)
            elif valeur:
                xbmc.executebuiltin('Skin.SetString(%s,"%s")' % (nom, chaine(valeur)))
            elif coche(nom) or xbmc.getInfoLabel("Skin.String(%s)" % nom):
                xbmc.executebuiltin("Skin.Reset(%s)" % nom)
        xbmc.executebuiltin("Skin.SetBool(BingieSecondStartupDone)")
        xbmc.executebuiltin("Skin.SetBool(BingieFirstStartupDone)", True)
