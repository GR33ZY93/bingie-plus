# -*- coding: utf-8 -*-
"""Choix et nettoyage des commentaires de membres de Trakt (2026-12-23). Aucune dependance a Kodi."""
import re
from html import unescape

# Commentaires : sans spoiler, en francais puis en anglais, les plus aimes d'abord ; ni reponses, ni remarques
# sur le catalogue de Trakt (dates, episodes absents), ni messages trop courts
HORS_SUJET = (r"\b(trakt|tmdb|tvdb|air ?date|release date|correct date|wrong (date|order|season|episode)|not (listed|showing|available)|"
              r"missing (episode|season)|episodes? (is|are) missing|metadata|streaming on|where (can|to) (i |we )?watch)\b")


def nettoyer(texte):
    texte = unescape(texte)
    texte = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', texte)                # images, puis liens
    texte = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', texte)
    texte = re.sub(r'https?://\S+|:[a-z0-9_+-]{3,}:|[*_`~#]+|^>\s*', '', texte, flags=re.M)
    texte = ''.join(c for c in texte if ord(c) < 0x2600 or 0x2C00 <= ord(c) < 0xFE00)   # emojis : petits carres a l'ecran
    return ' '.join(texte.replace('[', '(').replace(']', ')').replace('\u200d', '').split())


def choisir(commentaires, nombre=6):
    bons = []
    for c in commentaires if isinstance(commentaires, list) else []:
        brut, langue = c.get('comment') or '', c.get('language')
        if c.get('spoiler') or c.get('parent_id') or langue not in ('fr', 'en') or '[spoiler' in brut.lower():
            continue
        texte = nettoyer(brut)
        if len(texte) < 40 or re.search(HORS_SUJET, texte, re.I):
            continue
        bons.append({'nom': nettoyer(str((c.get('user') or {}).get('username') or '')), 'note': c.get('user_rating') or 0,
                     'aime': c.get('likes') or 0, 'langue': langue, 'texte': texte[:1500] + ('...' if len(texte) > 1500 else '')})
    return sorted(bons, key=lambda c: (c['langue'] != 'fr', -c['aime']))[:nombre]
