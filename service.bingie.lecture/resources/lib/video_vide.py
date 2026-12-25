# -*- coding: utf-8 -*-
"""La video vide de TMDb Helper suit la frequence de l'interface (2026-12-22).

TMDb Helper et sa copie pour Bingie jouent resources/dummy.mp4 avant la liste des sources. Kodi adapte
l'ecran a la cadence de chaque video : ce clip etant a 29,97 images par seconde, le projecteur se
resynchronisait deux fois (ecran noir). Le service met a sa place le meme clip, a la cadence de
l'interface du moment (resources/clips/<frequence>.mp4, image, son et duree d'origine).

- Lu seulement quand aucune video ne joue, et une fois la frequence stable : pendant un film a 24 Hz,
  c'est la frequence de l'interface qui compte, pas celle du film.
- Une mise a jour de l'add-on remet le clip d'origine : il est remplace au passage suivant, sans
  redemarrer Kodi. Un clip inconnu (change par l'auteur) n'est jamais touche.
- Fonction coupee dans les reglages : le clip d'origine est remis.
- Eteinte d'origine : c'est le seul fichier d'un autre add-on que ce service change. Avant de desinstaller le service,
  la couper ; sinon le clip reste jusqu'a la prochaine mise a jour de TMDb Helper.
"""
import hashlib
import os
import re
import shutil

ADDONS = ("plugin.video.themoviedb.helper", "plugin.video.tmdb.bingie.helper")
CLIPS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips")
STABLE = 3               # lectures identiques de suite avant d'agir (une toutes les 2 secondes)


def empreinte(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Clips:
    """Aucune dependance a Kodi, pour pouvoir l'essayer ailleurs."""

    def __init__(self, dossier_addons, dossier_clips=CLIPS):
        self.cibles = [os.path.join(dossier_addons, a, "resources", "dummy.mp4") for a in ADDONS]
        self.dossier = dossier_clips
        self.noms = {}                                        # empreinte -> nom du clip
        for f in os.listdir(dossier_clips):
            if f.endswith(".mp4") and not f.startswith("."):      # fichiers parasites du Mac
                self.noms[empreinte(os.path.join(dossier_clips, f))] = f[:-4]
        self.vus = {}                                         # cible -> (signature du fichier, nom)

    def pour(self, frequence):
        """Nom du clip le plus proche, None s'il n'y en a pas (a 0,03 Hz pres : Kodi arrondit 23,976 a 23,98)."""
        ecart, nom = min((abs(float(n) - frequence), n) for n in self.noms.values() if n != "origine")
        return nom if ecart < 0.03 else None

    def en_place(self, cible):
        """Nom du clip installe ; « ? » s'il est inconnu, None si l'add-on n'est pas la."""
        try:
            s = os.stat(cible)
            signature = (s.st_mtime_ns, s.st_size, s.st_ino)
            if self.vus.get(cible, (None,))[0] != signature:
                self.vus[cible] = (signature, self.noms.get(empreinte(cible), "?"))
            return self.vus[cible][1]
        except OSError:
            return None

    def poser(self, nom):
        """Met ce clip en place partout ou il manque ; renvoie le nombre de fichiers changes."""
        n = 0
        for cible in self.cibles:
            if self.en_place(cible) in (nom, None, "?"):
                continue
            tmp = cible + ".tmp"
            shutil.copyfile(os.path.join(self.dossier, nom + ".mp4"), tmp)
            os.replace(tmp, cible)
            n += 1
        return n


class VideoVide:
    def __init__(self, reglages):
        import xbmcvfs
        self.reglages = reglages
        self.derniere, self.fois = None, 0
        self.inconnue = None
        self.refus = False                                    # dossier non accessible : un seul essai
        try:
            self.clips = Clips(xbmcvfs.translatePath("special://home/addons/"))
        except OSError:
            self.refus = True

    def surveiller(self):
        """Toutes les 2 secondes ; ne lit que deux dates de fichier et un texte de Kodi."""
        import xbmc
        from .commun import journal
        if self.refus:
            return
        try:
            self.passage(xbmc, journal)
        except OSError as e:
            self.refus = True
            journal("video vide : ecriture refusee, fonction arretee jusqu'au prochain demarrage : %s" % e, xbmc.LOGWARNING)

    def passage(self, xbmc, journal):
        if xbmc.getCondVisibility("Player.HasVideo"):
            self.fois = 0
            return
        if not self.reglages.video_vide_actif:
            if self.clips.poser("origine"):
                journal("video vide : clip d'origine remis")
            return
        trouve = re.search(r"@\s*([\d.]+)", xbmc.getInfoLabel("System.ScreenResolution"))
        frequence = float(trouve.group(1)) if trouve else None
        self.fois = self.fois + 1 if frequence == self.derniere else 1
        self.derniere = frequence
        if frequence is None or self.fois < STABLE:
            return
        nom = self.clips.pour(frequence)
        if nom is None:
            if self.inconnue != frequence:
                self.inconnue = frequence
                journal("video vide : pas de clip a %s Hz, rien n'est change" % frequence)
        elif self.clips.poser(nom):
            journal("video vide : clip a %s images par seconde, comme l'interface" % nom)
