# -*- coding: utf-8 -*-
"""Synopsis de la serie, pour un episode qui n'en a pas (2026-12-27).

TMDb recoit souvent le synopsis d'un episode apres sa diffusion, et TMDb Helper ne donne pas celui de la serie avec un episode.
Il est lu dans sa base, en lecture seule : la serie y est des qu'un de ses episodes s'affiche. Rien ne part sur Internet.
"""
import sqlite3
from urllib.parse import quote

from .commun import base_tmdb_helper, texte

MENTION = 32282


class Synopsis:
    def __init__(self):
        self.chemin, self.lus = None, {}

    def serie(self, tmdb):
        """Texte a montrer, mention comprise ; vide si la serie n'en a pas non plus"""
        if not str(tmdb).isdigit():
            return ""
        if not self.lus.get(tmdb):                  # un vide n'est pas retenu : TMDb Helper peut l'ecrire juste apres
            if len(self.lus) > 200:
                self.lus.clear()
            self.lus[tmdb] = self.lire(tmdb)
        return "%s %s" % (texte(MENTION), self.lus[tmdb]) if self.lus[tmdb] else ""

    def lire(self, tmdb):
        self.chemin = self.chemin or base_tmdb_helper()
        try:
            base = sqlite3.connect("file:%s?mode=ro" % quote(self.chemin), uri=True, timeout=1)
            try:
                ligne = base.execute("SELECT plot FROM tvshow WHERE id=?", ("tv.%s" % tmdb,)).fetchone()
            finally:
                base.close()
        except sqlite3.Error:                       # base occupee ou d'une autre forme : l'ecran reste comme avant
            self.chemin = None
            return ""
        return ((ligne or [""])[0] or "").strip()
