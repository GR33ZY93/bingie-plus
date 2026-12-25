# -*- coding: utf-8 -*-
"""Ligne « ta note » des fiches (2026-12-24) : film, serie, saison ou episode, quatre notes distinctes chez Trakt.

Le skin envoie « noter.movie » [id], « noter.tvshow » [id], « noter.season » [« id.saison »] ou « noter.episode »
[« id.saison.episode »] ; la fenetre de note s'ouvre sur la note actuelle. La choisir de nouveau la retire, comme
dans l'add-on Trakt.
"""
import threading

import xbmc

from .analyses import morceaux
from .commun import journal, texte
from .note_fin import RETIRER, fenetre, fermer

GARDE = 0.4              # secondes : l'appui sur la ligne ne doit pas donner une note


class NoteFiche:
    def __init__(self, listes, analyses, reglages):
        self.listes, self.analyses, self.reglages, self.fenetre = listes, analyses, reglages, None
        self.verrou = threading.Lock()

    def message(self, genre, donnees):
        nombres = morceaux(genre, donnees)
        if nombres:
            # le titre se lit maintenant, tant que la fiche est devant
            threading.Thread(target=self.demander, args=(genre, nombres, self.listes.nom(genre)), daemon=True).start()

    def demander(self, genre, nombres, nom):
        if not self.verrou.acquire(False):        # deux appuis rapides : une seule fenetre
            return
        try:
            cle = "tmdb:" + ".".join(nombres)
            seance, compte = self.analyses.seance, self.listes.trakt.compte_connu()     # le compte qui note, pas un suivant
            actuelle = self.analyses.note(genre, cle)
            f = fenetre(nom)
            f.actuelle, f.garde, f.depart = actuelle, GARDE, self.reglages.note_depart
            f.retirer = texte(RETIRER[genre]) if actuelle else ""
            self.fenetre = f
            f.doModal()
            choix, self.fenetre = f.note, None
            del f
            if choix and seance == self.analyses.seance:
                note = 0 if choix == actuelle else choix
                if self.listes.envoyer_note(genre, {"tmdb": int(nombres[0])}, note, *map(int, nombres[1:]), nom=nom, compte=compte):
                    self.analyses.noter(genre, [cle], note, seance)
        except Exception as e:
            journal("note de la fiche : %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)
        finally:
            self.fenetre = None
            self.verrou.release()

    def fermer(self):
        fermer(self.fenetre)
