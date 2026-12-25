# -*- coding: utf-8 -*-
"""Marque les episodes hors histoire dans la LISTE des episodes d'un anime (2026-12-22).

Deux moities, dans deux programmes :
- TMDb Helper, en fabriquant la liste, appelle marquer() (correctif patch_tmdbhelper_hors_histoire.py).
  Elle ne lit que ce que le service a deja garde sur le disque : la liste ne s'ouvre pas moins vite.
  S'il manque quelque chose, elle demande au service de l'obtenir (message « saison ») ;
- le service telecharge en arriere-plan, puis recharge la liste si elle est encore a l'ecran et s'il a
  trouve au moins un episode a marquer.
La marque est la propriete « hors_histoire » de l'episode ; le skin l'ecrit a cote de la duree.
Sans ce correctif de TMDb Helper, rien n'est marque dans la liste : reste la notification au lancement de l'episode.
"""
import functools
import importlib.util
import json
import os
import threading
import time

ID = "service.bingie.lecture"
MARQUES = {"hors": 32216, "recap": 32217}
REPOS = 600        # secondes avant de redemander la meme saison : pas de boucle si une source est muette


def _base():
    """Module voisin, charge par son chemin : TMDb Helper n'a pas ce dossier dans les siens."""
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hors_histoire.py")
    spec = importlib.util.spec_from_file_location("bingie_hors_histoire", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.jour = functools.lru_cache(maxsize=None)(module.jour)       # une saison relit les memes dates
    return module


def verdicts(module, dossier, tmdb, saison, episodes, en_ligne=False, dormir=time.sleep, demander=lambda f: f):
    """({numero: verdict}, il manque des episodes) ; episodes = [(numero, date)]. demander : garde posee autour de chaque
    telechargement, pour ne plus rien demander quand Kodi se ferme."""
    manque = []

    class Lot(module.Base):
        """Une seule lecture par fichier et une seule demande par serveur pour toute la saison."""
        def cache(self, nom):
            if nom not in self.vus:
                self.vus[nom] = super().cache(nom)
            return self.vus[nom]

        def garder(self, nom, donnees):
            super().garder(nom, donnees)
            self.vus[nom] = donnees

        def une_fois(self, nom, fonction, *args):
            if nom in self.pannes or not en_ligne:
                raise module.SourceMuette(nom)
            try:
                return fonction(*args)
            except Exception:
                self.pannes.add(nom)
                raise

        def charger_mal(self, mal):
            return self.une_fois("mal%s" % mal, super().charger_mal, mal)

        def charger_afl(self, page):
            return self.une_fois("afl%s" % page, super().charger_afl, page)

    dernier = [0.0]

    def lire(url):
        if not en_ligne:
            raise module.SourceMuette(url)
        dernier[0] = time.time()
        return demander(module.telecharger)(url)

    def attendre(secondes):
        """Espace les demandes au serveur ; sans demande recente, il n'y a rien a espacer."""
        reste = dernier[0] + secondes - time.time()
        return en_ligne and reste > 0 and dormir(reste)

    lot = Lot(dossier, dormir=attendre, lire=lire, lire_page=demander(module.telecharger_page))
    lot.vus, lot.pannes = {}, set()
    trouves = {}
    try:
        if str(tmdb) not in lot.index():
            return {}, False
    except Exception:
        return {}, True
    for numero, date in episodes:
        try:
            trouves[numero] = lot.chercher(tmdb, saison, numero, date)[0]
        except module.Arret:
            return trouves, False
        except Exception:
            manque.append(numero)
    return trouves, bool(manque)


def marquer(elements, tmdb, saison):
    """Appelee par TMDb Helper ; ne leve jamais, ne retarde jamais : au pire, aucune marque."""
    try:
        import xbmc
        import xbmcaddon
        import xbmcvfs
        saison = int(saison)
        episodes = [(int(i["infolabels"]["episode"]), i["infolabels"].get("premiered") or i["infolabels"].get("aired"))
                    for i in elements if (i.get("infolabels") or {}).get("episode") is not None]
        episodes = [e for e in episodes if e[1] and e[1][:10] <= time.strftime("%Y-%m-%d")]
        service = xbmcaddon.Addon(ID)
        if saison < 1 or not episodes or not service.getSettingBool("hors.actif"):
            return elements
        dossier = os.path.join(xbmcvfs.translatePath(service.getAddonInfo("profile")), "animes")
        trouves, manque = verdicts(_base(), dossier, tmdb, saison, episodes)
        for i in elements:
            marque = MARQUES.get(trouves.get((i.get("infolabels") or {}).get("episode")))
            if marque:
                i.setdefault("infoproperties", {})["hors_histoire"] = service.getLocalizedString(marque)
        if manque:
            xbmc.executeJSONRPC(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "JSONRPC.NotifyAll", "params": {
                "sender": ID, "message": "saison", "data": {"tmdb": str(tmdb), "saison": saison, "episodes": episodes}}}))
    except Exception:
        pass
    return elements


class ListeEpisodes:
    def __init__(self, hors, reglages, moniteur):
        self.hors, self.reglages, self.moniteur = hors, reglages, moniteur
        self.demandes = {}

    def message(self, donnees):
        cle = (str(donnees["tmdb"]), int(donnees["saison"]))
        if not self.reglages.hors_actif or time.time() - self.demandes.get(cle, 0) < REPOS:
            return
        self.demandes[cle] = time.time()
        threading.Thread(target=self.traiter, args=cle + (donnees["episodes"],), daemon=True).start()

    def traiter(self, tmdb, saison, episodes):
        import xbmc
        from . import hors_histoire
        from .commun import journal
        with self.hors.verrou:
            trouves, manque = verdicts(hors_histoire, self.hors.base.dossier, tmdb, saison,
                                       [tuple(e) for e in episodes], True, self.moniteur.waitForAbort)
        nombre = sum(1 for v in trouves.values() if v in MARQUES)
        journal("liste anime tmdb:%s S%d : %d a marquer sur %d%s" % (
            tmdb, saison, nombre, len(episodes), ", source incomplete" if manque else ""))
        if not nombre:
            return
        chemin = xbmc.getInfoLabel("Container.FolderPath")
        voulu = "tmdb_id=%s&" % tmdb in chemin + "&" and "season=%d&" % saison in chemin + "&"
        if voulu and "info=episodes" in chemin and xbmc.getCondVisibility("Window.IsVisible(videos)"):
            xbmc.executebuiltin("Container.Refresh")
