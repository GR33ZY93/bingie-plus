# -*- coding: utf-8 -*-
"""Court metrage ou bande-annonce ? (2026-12-25)

Une bande-annonce porte souvent les identifiants de son film : sans controle, la regarder marquerait le film comme vu. Un film de
moins de dix minutes n'est donc envoye a Trakt, et sa note proposee, que si sa duree est bien celle du titre : Trakt la connait.
Duree inconnue ou Trakt muet : traite comme une bande-annonce.
"""
import threading
from urllib.parse import quote

from .commun import journal

COURT = 600              # secondes : a partir de la, un film est toujours un film
PART = 0.7               # part de la duree connue qu'il faut avoir a l'ecran (Trakt arrondit a la minute)
ATTENTES = (0, 5, 20)    # secondes avant chaque demande, si Trakt n'a pas repondu


def bref(v):
    return v["genre"] == "movie" and 0 < v["duree"] < COURT


def nu(t):
    return "".join(c for c in str(t or "").casefold() if c.isalnum())


def minutes(trakt, v):
    """Duree du film selon Trakt, en minutes ; 0 s'il ne la connait pas, None s'il n'a pas repondu"""
    nom = next((n for n in ("tmdb", "imdb") if v["ids"].get(n)), None)
    if nom:
        trouves = trakt.demander("search", nom, str(v["ids"][nom]), type="movie", extended="full")
    else:
        trouves = trakt.demander("search", "movie", query=quote(v["titre"], safe=""), fields="title", limit=10, extended="full")
    if trouves is None:
        return None
    films = [t.get("movie") or {} for t in trouves or ()]
    if not nom:
        films = [f for f in films if nu(f.get("title")) == nu(v["titre"]) and f.get("year") == v["annee"]]
    return int(films[0].get("runtime") or 0) if len(films) == 1 else 0


class Courts:
    def __init__(self, lecteur, reglages, moniteur):
        self.lecteur, self.reglages, self.moniteur = lecteur, reglages, moniteur
        self.connus = {}

    def surveiller(self, v):
        """Boucle du service, position relevee. v["court"] : absent, None (demande en cours), puis vrai ou faux"""
        if bref(v) and "court" not in v and (self.reglages.vus["movie"] or self.reglages.note_actif):
            v["court"] = None
            threading.Thread(target=self.verifier, args=(v,), daemon=True).start()

    def verifier(self, v):
        court = False
        try:
            cle, duree = (v["titre"], v["annee"], tuple(sorted(v["ids"].items()))), None
            for attente in ATTENTES:
                if attente and (self.moniteur.waitForAbort(attente) or self.lecteur.en_cours is not v):
                    return
                duree = self.connus.get(cle)
                if duree is None and self.moniteur.listes.trakt.connecte():
                    duree = minutes(self.moniteur.listes.trakt, v)
                if duree is not None:
                    self.connus[cle] = duree
                    break
            court = bool(duree) and v["duree"] >= PART * 60 * duree
            journal("film de %d s, %s min selon Trakt : %s" % (v["duree"], "?" if duree is None else duree,
                                                               "court metrage" if court else "bande-annonce, ignoree"))
        except Exception as e:
            journal("duree du film : %s : %s" % (type(e).__name__, e))
        finally:
            v["court"] = court
