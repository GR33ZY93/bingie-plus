# -*- coding: utf-8 -*-
"""Signale au lancement un episode d'anime hors histoire ou recapitulatif (2026-12-22, D11).

Sources, sans compte ni cle :
- correspondance TMDb -> MyAnimeList : fichier public Fribb/anime-lists (index refait tous les 14 jours) ;
- drapeaux « filler » et « recap » de MyAnimeList, lus par l'API publique Tenrai, qui parle
  le meme format que Jikan (service public ferme pour de bon le 2026-10-01 ; remplace le 2026-12-23) ;
- en SECOURS, quand Tenrai ne repond pas : la page de la serie sur animefillerlist.com
  (2026-12-22). Ce site se lit par nom de serie : la correspondance TMDb -> page est une table
  livree avec le service (resources/data/anime_filler_list.json, faite par generer_table_afl.py).
  Il ne signale pas les recapitulatifs ; ses episodes « mixtes » comptent comme normaux.

L'episode se reconnait par sa DATE DE DIFFUSION (a un jour pres, decalage horaire du Japon), pas par
son numero : TMDb et MyAnimeList ne decoupent pas les saisons de la meme facon. Au moindre doute
(aucune date, deux episodes possibles, serveur muet), rien ne s'affiche.
Seul l'identifiant ou le nom de page de la serie est envoye au serveur.
"""
import contextlib
import datetime
import json
import os
import re
import threading
import time
import urllib.request

INDEX_URL = "https://raw.githubusercontent.com/Fribb/anime-lists/master/anime-list-mini.json"
TENRAI = "https://api.tenrai.org/v1/anime/%d/episodes?page=%d"
AFL = "https://www.animefillerlist.com/shows/%s"
TABLE_AFL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "anime_filler_list.json")
PAUSE_AFL = 10               # delai entre deux pages demande par le robots.txt du site
AGE_INDEX = 14 * 86400
AGE_RECENT = 7 * 86400       # serie encore diffusee : les drapeaux arrivent apres coup
AGE_ANCIEN = 180 * 86400
DELAI = 4                    # secondes sans rien recevoir : Kodi attend la fin de la demande pour se fermer
PAGES_MAX = 20               # 100 episodes par page
CANDIDATS_MAX = 6
TROP_TARD = 120              # secondes apres le debut : la notification n'a plus d'interet


def jour(texte):
    try:
        return datetime.date.fromisoformat((texte or "")[:10])
    except ValueError:
        return None


def telecharger(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Kodi", "Accept": "application/json"})
    with urllib.request.urlopen(r, timeout=DELAI) as f:
        return json.load(f)


def telecharger_page(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Kodi", "Accept": "text/html"})
    with urllib.request.urlopen(r, timeout=DELAI) as f:
        return f.read().decode("utf-8", "replace")


class SourceMuette(Exception):
    """Le serveur ne repond pas et ce qu'on a garde est trop ancien pour conclure."""


class Arret(Exception):
    """Kodi se ferme : ne plus rien demander."""


LIGNE_AFL = re.compile(r'<tr[^>]*\bid="eps-[^"]*"[^>]*>(.*?)</tr>', re.S)
CASE_AFL = re.compile(r'<td class="(Number|Type|Date)"[^>]*>(.*?)</td>', re.S)


def lire_afl(page):
    """Meme forme que les episodes de MyAnimeList : [numero, date, hors_histoire, recapitulatif]."""
    liste = []
    for ligne in LIGNE_AFL.findall(page):
        c = {k: re.sub(r"<[^>]+>", "", v).strip() for k, v in CASE_AFL.findall(ligne)}
        if set(c) != {"Number", "Type", "Date"} or not c["Type"]:
            raise ValueError("presentation du site changee")
        numero = int(c["Number"]) if c["Number"].isdigit() else c["Number"]
        liste.append([numero, c["Date"][:10], c["Type"].lower() == "filler", False])
    if not liste:
        raise ValueError("aucun episode dans la page")
    return liste


class Base:
    """Donnees et cache ; aucune dependance a Kodi, pour pouvoir l'essayer ailleurs."""

    def __init__(self, dossier, dormir=time.sleep, lire=telecharger, lire_page=telecharger_page):
        self.dossier, self.dormir, self.lire, self.lire_page = dossier, dormir, lire, lire_page
        with contextlib.suppress(OSError):          # sans dossier : tout marche, rien n'est garde
            os.makedirs(dossier, exist_ok=True)

    def cache(self, nom):
        try:
            with open(os.path.join(self.dossier, nom), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def garder(self, nom, donnees):
        chemin = os.path.join(self.dossier, nom)
        with contextlib.suppress(OSError):
            with open(chemin + ".tmp", "w", encoding="utf-8") as f:
                json.dump(donnees, f, separators=(",", ":"))
            os.replace(chemin + ".tmp", chemin)

    def index(self):
        ancien = self.cache("index_tmdb_mal.json")
        if ancien and time.time() - ancien["le"] < AGE_INDEX:
            return ancien["series"]
        try:
            series = {}
            for a in self.lire(INDEX_URL):
                t = a.get("themoviedb_id")
                t = t.get("tv") if isinstance(t, dict) else None
                if t and a.get("mal_id") and a.get("type") in ("TV", "ONA"):
                    series.setdefault(str(t), []).append([a["mal_id"], (a.get("season") or {}).get("tmdb")])
            if len(series) < 1000:
                raise ValueError("index anormalement court")
            self.garder("index_tmdb_mal.json", {"le": time.time(), "series": series})
            return series
        except Exception:
            if ancien:
                return ancien["series"]
            raise

    def episodes(self, nom, date, charger):
        """(episodes, sur) ; le cache sert de secours si le serveur est muet, « sur » est alors faux
        quand l'episode cherche est plus recent que ce qu'on a garde."""
        garde = self.cache(nom)
        manque = False
        if garde:
            dernier = max((e[1] for e in garde["episodes"] if jour(e[1])), default="")
            recent = not dernier or (datetime.date.today() - jour(dernier)).days < 60
            manque = not dernier or date > jour(dernier)
            if time.time() - garde["le"] < (AGE_RECENT if recent or manque else AGE_ANCIEN):
                return garde["episodes"], True
        try:
            liste = charger()
        except Exception:
            if garde:
                return garde["episodes"], not manque
            raise
        self.garder(nom, {"le": time.time(), "episodes": liste})
        return liste, True

    def attendre(self, secondes):
        if self.dormir(secondes):            # waitForAbort rend vrai quand Kodi s'arrete
            raise Arret

    def charger_mal(self, mal):
        liste, page = [], 1
        while page <= PAGES_MAX:
            r = self.lire(TENRAI % (mal, page))
            liste += [[e.get("mal_id"), (e.get("aired") or "")[:10], bool(e.get("filler")), bool(e.get("recap"))]
                      for e in r.get("data") or []]
            if not (r.get("pagination") or {}).get("has_next_page"):
                break
            page += 1
            self.attendre(1.2)       # Tenrai : 4 demandes par seconde et 120 par minute au plus
        return liste

    def charger_afl(self, page):
        attente = PAUSE_AFL - (time.time() - getattr(self, "derniere_page", 0))
        if attente > 0:
            self.attendre(attente)
        self.derniere_page = time.time()
        return lire_afl(self.lire_page(AFL % page))

    @staticmethod
    def reconnaitre(episodes, date, episode):
        """L'episode diffuse a cette date, None s'il n'y en a pas, False si deux sont possibles."""
        proches = [e for e in episodes if jour(e[1]) and abs((jour(e[1]) - date).days) <= 1]
        proches = [e for e in proches if jour(e[1]) == date] or proches
        if len(proches) > 1:
            meme_numero = [e for e in proches if e[0] == episode]
            if not meme_numero and len({(e[2], e[3]) for e in proches}) > 1:
                return False
            proches = meme_numero or proches
        return proches[0] if proches else None

    def parcourir(self, sources, date, episode, site):
        """sources = [(nom du cache, libelle, chargeur)], essayees dans l'ordre."""
        doute = False
        for nom, libelle, charger in sources:
            try:
                episodes, sur = self.episodes(nom, date, charger)
            except ValueError:           # page vide ou illisible : la suivante peut convenir
                doute = True
                continue
            e = self.reconnaitre(episodes, date, episode)
            if e is False:
                return None, "deux episodes le meme jour (%s)" % libelle, site
            if e:
                return ("recap" if e[3] else "hors" if e[2] else "normal"), "%s episode %s" % (libelle, e[0]), site
            doute = doute or not sur
        if doute:
            raise SourceMuette(site)
        return None, "aucun episode a cette date (%s)" % site, site

    def par_mal(self, tmdb, saison, episode, date):
        candidats = self.index().get(tmdb)
        if not candidats:
            return None, "pas un anime connu", ""
        candidats = sorted(candidats, key=lambda c: 0 if c[1] == saison else 1 if c[1] is None else 2)

        def chargeur(i, mal):
            def charger():
                if i:
                    self.attendre(1.2)
                return self.charger_mal(mal)
            return charger
        return self.parcourir([("mal_%d.json" % mal, "MyAnimeList %d" % mal, chargeur(i, mal))
                               for i, (mal, _) in enumerate(candidats[:CANDIDATS_MAX])], date, episode, "MyAnimeList")

    def par_afl(self, tmdb, episode, date):
        """None si le site n'a pas cette serie."""
        with open(TABLE_AFL, encoding="utf-8") as f:
            pages = json.load(f).get(tmdb)
        if not pages:
            return None
        return self.parcourir([("afl_%s.json" % re.sub(r"[^A-Za-z0-9-]", "_", p), "Anime Filler List %s" % p,
                                lambda p=p: self.charger_afl(p)) for p in pages], date, episode, "Anime Filler List")

    def chercher(self, tmdb, saison, episode, diffusion):
        """(verdict, detail, site) ; verdict = 'hors', 'recap', 'normal' ou None quand on ne sait pas."""
        tmdb, date = str(tmdb), jour(diffusion)
        if not date or saison < 1:
            return None, "sans date de diffusion", ""
        try:
            return self.par_mal(tmdb, saison, episode, date)
        except Arret:
            raise
        except Exception:
            secours = self.par_afl(tmdb, episode, date)
            if secours is None:
                raise
            return secours


class HorsHistoire:
    def __init__(self, lecteur, reglages, moniteur):
        import xbmcaddon
        import xbmcvfs
        from .commun import ID
        self.lecteur, self.reglages, self.moniteur = lecteur, reglages, moniteur
        dossier = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")), "animes")
        self.base = Base(dossier, dormir=moniteur.waitForAbort, lire=self.demander(telecharger), lire_page=self.demander(telecharger_page))
        self.verrou = threading.Lock()

    def demander(self, fonction):
        """Rien ne part vers un serveur une fois que Kodi se ferme"""
        def lire(url):
            if self.moniteur.abortRequested():
                raise Arret
            return fonction(url)
        return lire

    def en_cours(self, fichier):
        try:
            return self.lecteur.getPlayingFile() == fichier
        except RuntimeError:
            return False

    def demarrage(self):
        if not self.reglages.hors_actif:
            return
        from .video import serie_tmdb
        try:
            tag = self.lecteur.getVideoInfoTag()
            tmdb = serie_tmdb(tag) if tag.getMediaType() == "episode" else ""
            if not tmdb:
                return
            demande = (tmdb, tag.getSeason(), tag.getEpisode(), tag.getFirstAiredAsW3C() or tag.getPremieredAsW3C())
            fichier = self.lecteur.getPlayingFile()
        except RuntimeError:
            return
        threading.Thread(target=self.traiter, args=(demande, fichier, time.time()), daemon=True).start()

    def traiter(self, demande, fichier, debut):
        import xbmc
        from .commun import journal, notifier, texte
        with self.verrou:
            # une recherche precedente a pu garder le verrou longtemps
            if self.moniteur.abortRequested() or time.time() - debut > TROP_TARD or not self.en_cours(fichier):
                return
            try:
                verdict, detail, site = self.base.chercher(*demande)
            except Exception as e:
                journal("hors histoire : source muette (%s)" % type(e).__name__, xbmc.LOGWARNING)
                return
        if verdict is None and not site:
            return
        journal("anime tmdb:%s S%dE%d (%s) : %s, %s" % (demande + (verdict or "inconnu", detail)))
        if verdict not in ("hors", "recap"):
            return
        attente = max(0.1, 4 - (time.time() - debut))        # laisser passer l'ouverture de la video
        if self.moniteur.waitForAbort(attente) or time.time() - debut > TROP_TARD:
            return
        if not self.en_cours(fichier):
            return
        if verdict == "hors":
            notifier(texte(32090), texte(32091) % site, 8000)
        else:
            notifier(texte(32092), texte(32093) % site, 8000)
