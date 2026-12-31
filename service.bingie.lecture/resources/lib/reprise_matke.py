# -*- coding: utf-8 -*-
"""Reprend l'accueil et les reglages du skin Bingie de matke (skin.bingie) dans Bingie Plus (2026-12-24).
Ceux de TMDb Bingie Helper vont ensuite dans TMDb Helper : reprise_helper.py (2026-12-25).

Premier demarrage : une page de l'assistant (1080i/Custom_1100) la propose si l'appareil garde des reglages de skin.bingie. Question,
attente et bilan restent sur cette page ; ce fichier fait le travail et dit ou il en est (Bingie.Reprise). Le reglage « Reprendre
son accueil et ses reglages » la repose plus tard, en fenetres. L'ancien skin n'est que lu. Ni compte ni jeton ne sont copies.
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
PAGE, SUITE = "1100", "1101"      # reprise ; premiere page de l'assistant sans reprise
ETAT, BILAN = "Bingie.Reprise", "Bingie.Reprise.Texte"
VUE = "BingieTransferDone"
MOMENT = ("[Window.IsActive(1101) | Window.IsActive(1102) | Window.IsActive(1104)] + "
          "[!Skin.HasSetting(BingieFirstStartupDone) | !Skin.HasSetting(BingieSecondStartupDone)] + "
          "!System.HasActiveModalDialog + !Player.HasMedia + System.IdleTime(2)")      # jamais sur un double appui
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
        self.vue = False                                     # page de l'assistant deja servie
        xbmcgui.Window(10000).clearProperty(ETAT)            # reste d'un service relance
        if self.existe:
            xbmcgui.Window(10000).setProperty("Bingie.Matke", "1")      # montre le bouton des reglages

    def surveiller(self):
        if self.vue or xbmc.getSkinDir() != conversion.NEUF:
            return
        if xbmc.getCondVisibility("Window.IsActive(%s)" % PAGE):
            if xbmc.getCondVisibility("Player.HasMedia | System.HasActiveModalDialog"):
                return                                       # l'intro joue par-dessus : un appui repondrait sans avoir lu
            self.vue = True
            if self.fait:                                    # skin installe, mais sans reglages, ou question deja posee
                xbmc.executebuiltin("Skin.SetBool(%s)" % VUE)
                xbmc.executebuiltin("ReplaceWindow(%s)" % SUITE)
            else:
                self.montrer("question", "101")
        elif not self.fait and xbmc.getCondVisibility(MOMENT):
            xbmc.executebuiltin("ReplaceWindow(%s)" % PAGE)  # skin desinstalle, reglages gardes : le skin ne pouvait pas le savoir

    def montrer(self, etat, bouton, message=""):
        accueil = xbmcgui.Window(10000)
        accueil.setProperty(BILAN, message)
        accueil.setProperty(ETAT, etat)
        xbmc.sleep(300)                                      # le bouton doit etre visible pour prendre la main
        xbmc.executebuiltin("SetFocus(%s)" % bouton)

    def depuis_page(self, oui):
        self.fait = True
        xbmcaddon.Addon(ID).setSettingBool(DEMANDE, True)
        if oui:
            threading.Thread(target=self.reprendre_en_page, daemon=True).start()

    def reprendre_en_page(self):
        if not self.verrou.acquire(blocking=False):          # deja en cours
            return
        try:
            reussi, messages = self.reprendre(True)
        except Exception as e:                               # la page ne doit jamais rester sur l'attente
            journal("reprise de %s : %s : %s" % (conversion.ANCIEN, type(e).__name__, e), xbmc.LOGERROR)
            reussi, messages = False, [texte(32227)]
        finally:
            self.verrou.release()
        self.montrer("bilan" if reussi else "echec", "103", "[CR][CR]".join(messages))

    def sur_demande(self):
        if not self.existe or xbmc.getSkinDir() != conversion.NEUF:
            notifier(TITRE, texte(32231))
            return
        threading.Thread(target=self.demander, daemon=True).start()

    def demander(self):
        """Depuis les reglages, donc en fenetres"""
        if not self.verrou.acquire(blocking=False):          # deja en cours
            return
        try:
            oui = xbmcgui.Dialog().yesno(TITRE, texte(32230))
            xbmcaddon.Addon(ID).setSettingBool(DEMANDE, True)
            if not oui:
                return
            reussi, messages = self.reprendre(False)
            for m in messages:                               # une fenetre chacun : la leur n'a que trois lignes
                xbmcgui.Dialog().ok(TITRE, m)
            if reussi:
                xbmc.executebuiltin("ReloadSkin()")
        finally:
            self.verrou.release()

    def reprendre(self, assistant):
        """(reussi, messages a montrer)"""
        try:
            bilan = self.transferer()
        except Exception as e:
            journal("reprise de %s impossible : %s : %s" % (conversion.ANCIEN, type(e).__name__, e), xbmc.LOGERROR)
            return False, [texte(32235) if isinstance(e, NonRemis) else texte(32227)]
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
        return True, [message] + suite + self.helper() + [texte(32243)]          # cles et comptes : jamais copies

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
