# -*- coding: utf-8 -*-
# Bingie : texte de recherche contenant un « et » commercial (2026-12-22).
# Pose tel quel dans une adresse plugin://, il couperait la recherche (« fast & furious » -> « fast »).
# Dans la bibliotheque, il entre en plus dans un filtre JSON, qu'un guillemet ou une barre inverse casserait (2026-12-24).
import json
import xbmc
import xbmcgui


def proteger(texte, signes):
    for signe, code in signes:
        texte = texte.replace(signe, code)
    return texte


ADRESSE = (('%', '%25'), ('&', '%26'), ('+', '%2B'))
texte = xbmc.getInfoLabel('Skin.String(CustomSearchTerm)')
accueil = xbmcgui.Window(10000)
accueil.setProperty('BingieSearchQueryLocal', proteger(json.dumps(texte, ensure_ascii=False)[1:-1], ADRESSE + (('\\', '%5C'), ('"', '%22'))))
accueil.setProperty('BingieSearchQuery', proteger(texte, ADRESSE))
