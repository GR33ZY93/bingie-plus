# -*- coding: utf-8 -*-
"""Pays des dates de sortie (2026-12-24).

Reglage du skin « ReleaseCountry » (code ISO, « FR ») ; vide, c'est le pays regle dans Kodi. Une region de Kodi
n'est pas toujours un pays (« Central Europe ») : dans ce cas, pas de date tant qu'aucun pays n'est choisi.
La liste s'ouvre depuis les options de Bingie (message « pays »).
"""
import os

FICHIER = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "pays.tsv")


def lire_noms(chemin=FICHIER):
    with open(chemin, encoding="utf-8") as f:
        lignes = [x.rstrip("\n").split("\t") for x in f if "\t" in x and not x.startswith("#")]
    return dict(lignes)


def code_region(langue, noms):
    """« en-us » -> « US » ; vide si la region n'est pas un pays"""
    code = str(langue or "").replace("_", "-").rpartition("-")[2].upper()
    return code if "-" in str(langue or "").replace("_", "-") and code in noms else ""


def pays_de_kodi(noms):
    import xbmc
    code = code_region(xbmc.getLanguage(xbmc.ISO_639_1, True), noms)
    if code:
        return code
    # « en- », sans pays, pour les Etats-Unis, le Royaume-Uni ou l'Australie : leur code n'est pas aussi celui d'une langue (2026-12-25)
    iso = xbmc.getInfoLabel("System.Locale(iso)").strip().upper()
    return iso if iso in noms else ""


def pays():
    import xbmc
    choisi = xbmc.getInfoLabel("Skin.String(ReleaseCountry)").strip().upper()
    return choisi or pays_de_kodi(lire_noms())


def choisir():
    """Ouvre la liste ; a lancer dans un fil, elle attend la reponse"""
    import xbmc
    import xbmcaddon
    import xbmcgui
    from .commun import ID
    noms, texte = lire_noms(), xbmcaddon.Addon(ID).getLocalizedString
    kodi = pays_de_kodi(noms)
    codes = [""] + sorted(noms, key=lambda c: noms[c].lower())
    libelles = ["%s (%s)" % (texte(32061), noms.get(kodi) or texte(32062))] + [noms[c] for c in codes[1:]]
    actuel = xbmc.getInfoLabel("Skin.String(ReleaseCountry)").strip().upper()
    n = xbmcgui.Dialog().select(texte(32060), libelles, preselect=codes.index(actuel) if actuel in codes else 0)
    if n < 0:
        return
    if n == 0:
        xbmc.executebuiltin("Skin.Reset(ReleaseCountry)")
        xbmc.executebuiltin("Skin.Reset(ReleaseCountry.label)")
    else:
        xbmc.executebuiltin("Skin.SetString(ReleaseCountry,%s)" % codes[n])
        xbmc.executebuiltin('Skin.SetString(ReleaseCountry.label,"%s")' % libelles[n])
