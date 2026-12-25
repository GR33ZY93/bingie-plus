# -*- coding: utf-8 -*-
"""Dit a la fiche d'un film ou d'une serie si le titre est deja dans les listes Trakt (2026-12-22).

La fiche previent le service a son ouverture (NotifyAll, messages « fiche.movie » et « fiche.tvshow ») ;
il repond par deux proprietes de la fenetre Home : Bingie.Favori et Bingie.AVoir. L'etat est lu dans la base
que TMDb Helper synchronise lui-meme : aucune demande a Trakt pour l'afficher.

Bouton « Add To Trakt Watchlist » : c'est TMDb Helper qui agit ; le skin previent en meme temps le service
(« geste.watchlist.movie »), qui relit la base jusqu'a ce que le changement y soit.
Notes : TMDb Helper n'a pas ces commandes ; elles partent par sa connexion Trakt (envoyer_note).
"""
import os
import sqlite3
import threading
from urllib.parse import quote

LISTES = {"favorites": "Bingie.Favori", "watchlist": "Bingie.AVoir"}
TYPES = {"movie": ("movie", "movie"), "tvshow": ("tv", "show")}      # DBType -> (debut d'id, item_type)
ATTENTE = 60             # secondes : au-dela, un geste annule ou refuse n'est plus attendu


class Etat:
    """Aucune dependance a Kodi, pour pouvoir l'essayer ailleurs."""

    def __init__(self, chemin):
        self.chemin = chemin               # fonction : le dossier peut changer dans les reglages de TMDb Helper

    def lire(self, genre, tmdb):
        """{liste: present} pour les listes que TMDb Helper a deja synchronisees"""
        prefixe, sorte = TYPES[genre]
        chemin = self.chemin()
        if not os.path.isfile(chemin):
            return {}
        try:
            base = sqlite3.connect("file:%s?mode=ro" % quote(chemin), uri=True, timeout=1)
            try:
                ligne = base.execute("SELECT favorites_listed_at, watchlist_listed_at FROM simplecache WHERE id=?",
                                     ("%s.%s" % (prefixe, tmdb),)).fetchone() or (None, None)
                dates = dict(base.execute("SELECT id, data FROM lactivities WHERE id IN (?, ?)",
                                          tuple("%s.trakt.%s" % (sorte, l) for l in LISTES)))
            finally:
                base.close()
        except sqlite3.Error:
            return {}
        return {l: bool(present) for l, present in zip(LISTES, ligne) if str(dates.get("%s.trakt.%s" % (sorte, l)))[:2] == "20"}


class Listes:
    def __init__(self, trakt):
        import xbmc
        import xbmcgui
        from .commun import base_tmdb_helper
        self.etat = Etat(base_tmdb_helper)
        self.trakt = trakt
        self.accueil = xbmcgui.Window(10000)
        self.moniteur = xbmc.Monitor()
        self.affiche = None

    def montrer(self, genre, tmdb):
        self.affiche = (genre, str(tmdb))
        etat = self.etat.lire(genre, tmdb)
        for liste, propriete in LISTES.items():
            if etat.get(liste):
                self.accueil.setProperty(propriete, "1")
            else:
                self.accueil.clearProperty(propriete)

    def suivre(self, liste, genre, tmdb):
        """TMDb Helper ecrit sa base une fois la reponse de Trakt recue"""
        avant = self.etat.lire(genre, tmdb).get(liste)
        for _ in range(ATTENTE):
            if self.moniteur.waitForAbort(1) or self.affiche != (genre, tmdb):
                return
            if self.etat.lire(genre, tmdb).get(liste) != avant:
                self.montrer(genre, tmdb)
                return

    def nom(self, genre):
        """Titre de la fiche ouverte : film, serie, « serie · saison 1 » ou « serie · S1 E5 · episode »"""
        import xbmc
        lire = xbmc.getInfoLabel
        titre, serie = lire("ListItem.Title"), lire("ListItem.TVShowTitle")
        if genre == "movie":
            return titre
        if genre == "tvshow":
            return serie or titre
        if genre == "season":
            return " · ".join(m for m in (serie, titre if titre != serie else "S%s" % lire("ListItem.Season")) if m)
        return " · ".join(m for m in (serie, "S%s E%s" % (lire("ListItem.Season"), lire("ListItem.Episode")), titre) if m)

    def envoyer_note(self, genre, ids, note, saison=None, episode=None, nom="", compte=None):
        """Note de 1 a 10, ou 0 pour la retirer ; pour une saison ou un episode, ids est celui de la serie. Vrai si faite"""
        from .commun import notifier, texte
        titre, valeur = {"ids": ids}, {"rating": note} if note else {}
        if genre == "episode":
            titre["seasons"] = [{"number": saison, "episodes": [dict(valeur, number=episode)]}]
        elif genre == "season":
            titre["seasons"] = [dict(valeur, number=saison)]
        else:
            titre.update(valeur)
        for _ in range(2):                  # sans reponse lisible : la meme note, envoyee deux fois, reste une seule note
            fait = self.trakt.envoyer("sync", "ratings", *(() if note else ("remove",)),
                                      donnees={"movies" if genre == "movie" else "shows": [titre]}, compte=compte)
            if fait is not None:
                break
        notifier("Trakt", (texte(32096) % note if note else texte(32097)) if fait else texte(32098),
                 8000 if len(nom) > 28 else 5000, nom)       # un titre long a le temps de defiler
        return bool(fait)

    def message(self, sujet, donnees):
        """« fiche.movie » [id] ; « geste.watchlist.tvshow » [id]"""
        morceaux = sujet.split(".")
        donnees = donnees if isinstance(donnees, list) else []
        tmdb = str(donnees[0]) if donnees else ""
        if morceaux[0] == "fiche" and morceaux[1] not in TYPES:       # saison, episode, saga : pas d'etat a montrer
            self.affiche = None
            for propriete in LISTES.values():
                self.accueil.clearProperty(propriete)
            return
        if not tmdb.isdigit():
            return
        if morceaux[0] == "fiche" and morceaux[1] in TYPES:
            self.montrer(morceaux[1], tmdb)
        elif morceaux[0] == "geste" and morceaux[1] in LISTES and morceaux[2] in TYPES:
            self.affiche = (morceaux[2], tmdb)
            threading.Thread(target=self.suivre, args=(morceaux[1], morceaux[2], tmdb), daemon=True).start()
