# -*- coding: utf-8 -*-
"""Studio ou chaine a montrer : le premier qui a un logo dans le pack (2026-12-06, puis 2026-12-23).

TMDb liste d'abord des societes creees pour un seul film, sans logo, et le skin ne peut pas tester l'existence
d'une image. Une seule regle pour les films et les series (27/12/2026) : d'abord qui est a l'origine du titre,
a defaut ou le regarder. Origine d'un film : premier studio avec logo. Origine d'une serie : premiere chaine avec logo,
sinon « nom + Studios », nom raccourci (« NHK Educational TV » -> « NHK »), puis premier studio avec logo.
A defaut, ou d'abord si l'utilisateur le demande, la plateforme : abonnement, sinon gratuit, sinon location ou achat. Le
skin dit lequel des trois et cite JustWatch, d'ou vient l'information (TMDb l'exige). La vente ne sert que si le titre
n'est ni en abonnement ni gratuit. Une plateforme sans logo dans les packs prend l'icone de TMDb, lue sur Internet par
Kodi. Sans aucun logo : le premier nom, comme avant.
Un nom en « Plus » vaut le meme nom en « + » (« Disney Plus » -> « Disney+ »).
« Amazon Prime Video » et « Amazon Video » prennent le logo « Prime Video » : dans les packs, les images a leur nom sont
des logos d'Amazon (27/12/2026).
resource.images.studios.bingie complete le pack officiel en couleurs : paquet() dit au skin quand s'en servir.
"""
import os
import struct

PRIME = ("amazon prime video", "amazon prime video with ads", "amazon video")
MEMES = {"apple tv store": "Apple TV", "canal vod": "Canal+", "tf1+": "TF1"}      # sans logo a leur nom : celui de la maison
CHAINES_DE = (" amazon channel", " apple tv channel")
SORTES = (("abonnement", ("flatrate",)), ("gratuit", ("free", "ads")), ("vente", ("rent", "buy")))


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

    def choisir(self, film, studios, chaines=(), plateformes=(), ou_regarder=False):
        """(nom, sorte, icone) ; plateformes : (nom, type, icone). Sorte vide : c'est l'origine du titre. Icone : adresse de
        l'image a montrer, seulement si les packs n'ont pas ce logo"""
        noms = self.lire()
        studios, chaines = ([self.avec_plus(n, noms) for n in liste] for liste in (studios, chaines))
        avec = [s for s in studios if s.lower() in noms]
        origine = avec if film else [c for c in chaines if c.lower() in noms] + [
            c for c in (self.raccourcir(c, noms) for c in chaines) if c] + avec
        ou = self.plateforme(plateformes, noms) if ou_regarder or not origine else None
        return ou or (next(iter(origine or (studios if film else chaines + studios)), ""), "", "")

    def plateforme(self, plateformes, noms):
        for sorte, types in SORTES:
            ici = [(self.avec_plus(n, noms), icone) for n, t, icone in plateformes if any(x in t for x in types)]
            if sorte == "vente" and len(ici) < len(plateformes):
                return None                    # inclus ou gratuit ailleurs : ne pas envoyer payer
            for nom, _ in ici:
                if nom.lower() in noms:
                    return nom, sorte, ""
            for nom, icone in ici:
                if icone:
                    return nom, sorte, icone.replace("/t/p/original/", "/t/p/w185/")
        return None

    def paquet(self, nom):
        """« plus » : seul le pack complementaire a ce logo ; « plus-couleur » : le pack blanc l'a aussi ; sinon rien"""
        self.lire()
        couleur, blanc, plus = (nom.lower() in p for p in self.packs)
        return "" if couleur or not plus else ("plus-couleur" if blanc else "plus")

    @staticmethod
    def avec_plus(nom, noms):
        for fin in CHAINES_DE:
            if nom.lower().endswith(fin):
                nom = nom[:-len(fin)]
        if nom.lower() in PRIME and "prime video" in noms:
            return "Prime Video"
        if nom.lower() in MEMES and nom.lower() not in noms:
            return MEMES[nom.lower()]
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
