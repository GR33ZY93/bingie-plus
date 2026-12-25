# -*- coding: utf-8 -*-
"""Studio ou chaine a montrer : le premier qui a un logo dans le pack (2026-12-06, puis 2026-12-23).

TMDb liste d'abord des societes creees pour un seul film, sans logo, et le skin ne peut pas tester l'existence
d'une image. Regles deja approuvees : film, premier studio avec logo, sinon premiere plateforme d'abonnement ;
serie, premiere chaine avec logo, sinon « nom + Studios », nom raccourci (« NHK Educational TV » -> « NHK »),
puis premier studio avec logo. Sans aucun logo : le premier nom, comme avant.
Un nom en « Plus » vaut le meme nom en « + » (« Disney Plus » -> « Disney+ »).
resource.images.studios.bingie complete le pack officiel en couleurs : paquet() dit au skin quand s'en servir.
"""
import os
import struct


class Logos:
    """Noms lus dans l'en-tete des packs (Textures.xbt), relus seulement si un pack change."""

    def __init__(self, addons):
        self.fichiers = [os.path.join(addons, "resource.images.studios.%s" % c, "resources", "Textures.xbt") for c in ("coloured", "white", "bingie")]
        self.cle, self.noms, self.packs = None, frozenset(), ()

    def lire(self):
        cle = tuple(os.stat(f).st_mtime if os.path.isfile(f) else 0 for f in self.fichiers)
        if cle != self.cle:
            packs = []
            for f in self.fichiers:
                try:
                    packs.append(frozenset(self.lire_pack(f)))
                except (OSError, struct.error):
                    packs.append(frozenset())
            self.cle, self.noms, self.packs = cle, frozenset().union(*packs), packs
        return self.noms

    @staticmethod
    def lire_pack(fichier):
        noms = []
        with open(fichier, "rb") as x:
            if x.read(5) != b"XBTF2":
                return noms
            for _ in range(struct.unpack("<I", x.read(4))[0]):
                nom = x.read(256).split(b"\0")[0].decode("utf-8", "replace").lower()
                x.seek(struct.unpack("<II", x.read(8))[1] * 40, 1)
                if nom.endswith(".png"):
                    noms.append(nom[:-4])
        return noms

    def choisir(self, film, studios, chaines=(), plateformes=()):
        noms = self.lire()
        studios, chaines, plateformes = ([self.avec_plus(n, noms) for n in liste] for liste in (studios, chaines, plateformes))
        avec = [s for s in studios if s.lower() in noms]
        if film:
            return next(iter(avec + [p for p in plateformes if p.lower() in noms] + list(studios)), "")
        for c in chaines:
            if c.lower() in noms:
                return c
        for c in chaines:
            court = self.raccourcir(c, noms)
            if court:
                return court
        return next(iter(avec + list(chaines) + list(studios)), "")

    def paquet(self, nom):
        """« plus » : seul le pack complementaire a ce logo ; « plus-couleur » : le pack blanc l'a aussi ; sinon rien"""
        self.lire()
        couleur, blanc, plus = (nom.lower() in p for p in self.packs)
        return "" if couleur or not plus else ("plus-couleur" if blanc else "plus")

    @staticmethod
    def avec_plus(nom, noms):
        court = nom[:-5] + "+" if nom.lower().endswith(" plus") else ""
        return court if court and nom.lower() not in noms and court.lower() in noms else nom

    @staticmethod
    def raccourcir(nom, noms):
        mots = nom.split()
        if (nom + " Studios").lower() in noms:
            return nom + " Studios"
        while len(mots) > 1:
            mots.pop()
            if " ".join(mots).lower() in noms:
                return " ".join(mots)
