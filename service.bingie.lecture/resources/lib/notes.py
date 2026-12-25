# -*- coding: utf-8 -*-
"""Notes d'un titre, au format affiche par Bingie. Aucune dependance a Kodi.

TMDb Helper donne des notes sur 100 (74, letterboxd 70) ; Bingie affiche 7.4 et 3.5. Trakt publie en une
demande les notes de tous les sites (ratings?extended=all) : elles remplissent les cases vides et, pour un
episode, remplacent celles de l'episode par celles de la serie.
"""

# nom affiche : (propriete de TMDb Helper, bloc de Trakt, champ, diviseur de TMDb Helper, facteur de Trakt)
NOTES = {
    "Trakt_Rating": ("trakt_rating", "trakt", "rating", 10, 1),
    "TMDb_Rating": ("tmdb_rating", "tmdb", "rating", 10, 1),
    "IMDb_Rating": ("imdb_rating", "imdb", "rating", 10, 1),
    "mal_rating": ("myanimelist_rating", "mal", "rating", 10, 1),
    "letterboxd_rating": ("letterboxd_rating", "letterboxd", "rating", 20, 1),
    "Metacritic_Rating": ("metacritic_rating", "metascore", "rating", 0, 0),
    "RottenTomatoes_Rating": ("rottentomatoes_rating", "rotten_tomatoes", "rating", 0, 0),
    "RottenTomatoes_UserMeter": ("rottentomatoes_usermeter", "rotten_tomatoes", "user_rating", 0, 0),
}
VOTES = {
    "Trakt_Votes": ("trakt_votes", "trakt"), "TMDb_Votes": ("tmdb_votes", "tmdb"), "IMDb_Votes": ("imdb_votes", "imdb"),
    "mal_votes": ("myanimelist_votes", "mal"), "letterboxd_votes": ("letterboxd_votes", "letterboxd"),
}
AVEC_VIRGULE = ("Trakt_Votes", "TMDb_Votes")
DE_L_EPISODE = ("trakt", "tmdb", "imdb")           # sites qui notent aussi chaque episode
LUES = tuple(v[0] for v in NOTES.values()) + tuple(v[0] for v in VOTES.values())
PROPRIETES = tuple(NOTES) + tuple(VOTES)


def nombre(v):
    try:
        return float(str(v).replace(",", "").replace("\u00a0", "").replace(" ", "").rstrip("%"))
    except (TypeError, ValueError):
        return 0.0


def note(v, diviseur):
    n = nombre(v)
    if n <= 0:
        return ""
    if not diviseur:
        return str(int(round(n)))
    if "." in str(v) and n <= 10:                  # deja sur 10 (ou sur 5)
        return "%.1f" % n
    return "%.1f" % (n / diviseur)


def votes(nom, v):
    n = int(nombre(v))
    return "" if n <= 0 else format(n, ",") if nom in AVEC_VIRGULE else str(n)


def afficher(helper, trakt, episode=False):
    """helper : proprietes de TMDb Helper ; trakt : reponse gardee, ou None si pas encore connue"""
    p, trakt = {}, trakt if isinstance(trakt, dict) else None

    def valeur(nom, lue, bloc, de_helper, de_trakt):
        h = de_helper(helper.get(lue))
        t = de_trakt(((trakt or {}).get(bloc) or {}))
        if episode and bloc in DE_L_EPISODE:
            v = t if trakt is not None else ""     # jamais la note de l'episode le temps de la demande
        else:
            v = h or t
        if v:
            p[nom] = v

    for nom, (lue, bloc, champ, diviseur, facteur) in NOTES.items():
        valeur(nom, lue, bloc, lambda v: note(v, diviseur),
               lambda b: ("%.1f" % nombre(b.get(champ)) if facteur else str(int(round(nombre(b.get(champ)))))) if nombre(b.get(champ)) > 0 else "")
    for nom, (lue, bloc) in VOTES.items():
        valeur(nom, lue, bloc, lambda v: votes(nom, v), lambda b: votes(nom, b.get("votes")))
    return p
