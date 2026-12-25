# -*- coding: utf-8 -*-
"""Traduit l'accueil et les reglages du skin Bingie (skin.bingie) pour Bingie Plus (2026-12-24). Aucun appel a Kodi.

L'accueil de skin.bingie est toujours ecrit par Skin Shortcuts 2 : un fichier skin.bingie-<menu>.DATA.xml par menu, et
skin.bingie.properties pour les options de chaque rangee. Skin Shortcuts 2 relit les memes fichiers sous le nouveau nom ;
Skin Shortcuts 3 attend un seul fichier JSON, qui decrit les ecarts avec shortcuts/menus.xml.
"""
import ast
import json
import os
import re
import unicodedata
import xml.etree.ElementTree as ET

ANCIEN, NEUF = "skin.bingie", "skin.bingie.plus"
FIN = ".DATA.xml"
NOM = re.compile(r"skin\.bingie(?!\.plus|[\w-])")
COPIE = "plugin.video.tmdb.bingie.helper"
# Listes que TMDb Helper n'a plus ; all_items est reste pour les sagas, sous un autre nom.
SAGAS = re.compile(r"info=all_items(&(?:amp;)?tmdb_type=collection)")
PERDUES = re.compile(re.escape(COPIE) + r"/?\?(?:[^\"]*&)?info=(all_items|random_keyword|episode_group_episodes)\b")
# Reglages propres a chaque installation, ou calcules par le skin
LAISSES = re.compile(r"^(keephomemenu$|homebuiltfor$|traktconnected$|bingieaddonsstartupdone$|skinshortcuts|"
                     r"tmdb(bingie)?helper\.(service|directcallauto|monitorcontainer|disableratings)$)", re.I)
ALLUMES = {"enablestudiologo", "ratings_mal"}      # allumes d'office par Bingie Plus, jamais par skin.bingie : son « non » ne dit rien
OPTIONS = ("widgetTarget", "widgetSortBy", "widgetSortOrder", "widgetLimit", "widgetTags", "widgetstyle", "layout")
RANGEES = {"10000-1": "homewidgets", "moviehub": "moviehub", "tvshowhub": "tvshowhub", "newhub": "newhub", "musichub": "musichub",
           "customhub": "customhub", "mylisthub": "mylisthub", "somethinghub": "somethinghub"}
MENUS = {"mainmenu": "mainmenu", "powermenu": "powermenu", "searchmenu": "searchmenu", "tmdbsearchmenu": "tmdbsearchmenu",
         "movies": "mainmenu/movies", "shows": "mainmenu/shows", "31566": "mainmenu/shows", "tvshows": "mainmenu/shows"}
FENETRES = {"videos": "videos", "music": "music", "programs": "programs", "pictures": "pictures", "tvguide": "tvguide"}
SIGNES = str.maketrans({"–": "-", "—": "--", "‐": "-", "‑": "-", "’": "'", "‘": "'", "œ": "oe", "æ": "ae", "ß": "ss", "ø": "o", "ł": "l"})
NOMS_KODI = {"3": "videos", "2": "music", "342": "movies", "20343": "tvshows", "32022": "livetv", "20389": "musicvideos",
             "10002": "pictures", "12600": "weather", "10001": "programs", "32032": "dvd", "10004": "settings", "32087": "radio"}


def perdue(t):
    return bool(PERDUES.search(SAGAS.sub(r"info=all_collections\1", t or "")))


def convertir(t):
    """Adresses de TMDb Bingie Helper vers TMDb Helper, et nom du skin"""
    t = SAGAS.sub(r"info=all_collections\1", t or "") if COPIE in (t or "") else t or ""
    return NOM.sub(NEUF, t.replace(COPIE, "plugin.video.themoviedb.helper").replace("TMDbBingieHelper.", "TMDbHelper."))


# ------------------------------------------------------------------ reglages

def reglages(chemin):
    """[(nom, vrai/faux ou texte)] a poser dans Bingie Plus"""
    lus = {}
    for s in sorted(ET.parse(chemin).getroot().iter("setting"), key=lambda s: "bingiehelper" in s.get("id", "").lower()):
        nom, valeur = s.get("id", ""), s.text or ""
        if not nom or LAISSES.match(nom):
            continue
        cle = re.sub("tmdbbingiehelper", "tmdbhelper", nom, flags=re.I).lower()
        lus[cle] = (re.sub("TMDbBingieHelper", "TMDbHelper", nom, flags=re.I), valeur == "true" if s.get("type") == "bool" else convertir(valeur))
    logo = lus.get("enablestudiologoinfodialog", ("", False))[1]
    if logo:
        lus["enablestudiologo"] = ("EnableStudioLogo", True)
    return [v for c, v in lus.items() if v[1] or c not in ALLUMES]


# ------------------------------------------------------------------ accueil : lecture

def lire(dossier, skin=ANCIEN):
    """{menu: [rangees]} ; un fichier illisible, ou d'une autre nature, arrete le transfert avant toute ecriture"""
    menus = {}
    for f in sorted(os.listdir(dossier)):
        if f.startswith(skin + "-") and f.endswith(FIN):
            racine = ET.parse(os.path.join(dossier, f)).getroot()
            if racine.tag != "shortcuts" or any(r.find("label") is None or r.find("action") is None for r in racine.findall("shortcut")):
                raise ValueError("%s n'est pas un menu de Skin Shortcuts" % f)
            menus[f[len(skin) + 1:-len(FIN)]] = racine.findall("shortcut")
    return menus


def lire_options(dossier, skin=ANCIEN):
    """Seule l'absence du fichier vaut « aucune option » ; illisible, il arrete le transfert"""
    try:
        with open(os.path.join(dossier, skin + ".properties"), encoding="utf-8") as f:
            brut = f.read()
    except FileNotFoundError:
        return []
    try:
        lues = json.loads(brut)
    except ValueError:
        lues = ast.literal_eval(brut)
    if not isinstance(lues, list):
        raise ValueError("%s.properties : contenu inattendu" % skin)
    return [list(x) for x in lues if isinstance(x, (list, tuple)) and len(x) >= 4]


def champ(rangee, nom):
    return (rangee.findtext(nom) or "").strip()


def numero(libelle):
    """« 342 », « $LOCALIZE[342] », « ::LOCAL::342 », « $SKIN[31227|skin.bingie|New] » -> le numero"""
    m = re.match(r"^(?:::(?:LOCAL|SCRIPT)::|\$LOCALIZE\[|\$ADDON\[script\.skinshortcuts |\$SKIN\[)?\s*(\d+)\s*(?:\]|\|.*\])?$", libelle)
    return m.group(1) if m else None


def nu(t):
    """Forme des noms de fichiers de Skin Shortcuts 2"""
    return re.sub(r"-{2,}", "-", re.sub(r"[^-a-z0-9]+", "-", t.lower().replace("'", ""))).strip("-")


def cle(rangee, vues):
    """Nom sous lequel Skin Shortcuts 2 range les options d'une rangee"""
    libelle, action = champ(rangee, "label"), champ(rangee, "action")
    t = (numero(libelle) or libelle).replace(" ", "").lower()
    try:
        from unidecode import unidecode
        t = unidecode(t)
    except ImportError:
        t = unicodedata.normalize("NFKD", t.translate(SIGNES)).encode("ascii", "ignore").decode()
    t = nu(t)
    t = NOMS_KODI.get(t, t)
    m = re.match(r"^Run(?:AddOn|Script)\(([^,]+)\)$", action)
    if m:
        t = m.group(1)
    elif "plugin://" in action and "?" not in action and action.count(",") >= 1:
        t = action[15:-1].split(",")[1].replace('"', "")[9:]
    unique, n = t, 0
    while unique in vues:
        unique, n = "%s--%d" % (t, n), n + 1
    vues.add(unique)
    return unique


def toutes_cles(rangees, groupe, options):
    """Cle de chaque rangee. Sans unidecode, un nom en cyrillique ou en japonais donne une cle vide : si ce menu a juste autant
    d'options sans rangee, ce sont les siennes, dans l'ordre"""
    vues = set()
    cles = [cle(r, vues) for r in rangees]
    muettes = [i for i, c in enumerate(cles) if not c.split("--")[0]]
    if muettes:
        seules = list(dict.fromkeys(x[1] for x in options if x[0] == groupe and x[1] not in cles))
        if len(seules) == len(muettes):
            for i, c in zip(muettes, seules):
                cles[i] = c
    return cles


def groupes(menus):
    """{nom de fichier: nom du menu dans les options}. Skin Shortcuts 2 nomme un sous-menu d'apres le libelle de son entree :
    « Cinema » -> cinema.DATA.xml ; ses rangees -> cinema-1.DATA.xml, groupe « cinema.1 »"""
    g, vues = {m: m for m in menus}, set()
    if "10000-1" in g:
        g["10000-1"] = "10000.1"
    for r in menus.get("mainmenu", []):
        c = cle(r, vues)
        g[nu(c)], g[nu(c) + "-1"] = c, c + ".1"
    return g


# ------------------------------------------------------------------ accueil : Skin Shortcuts 2

def vide(menu, rangees):
    """Un menu lateral ou des rangees sans rien d'utilisable : mieux vaut garder ceux de Bingie Plus"""
    return not any(champ(r, "action") and not perdue(champ(r, "action")) for r in rangees) and (menu == "mainmenu" or menu in RANGEES)


def pour_version2(menus, options, presentes=()):
    """{nom de fichier: contenu} et bilan. `presentes` : options de Bingie Plus, gardees pour les menus qui ne sont pas repris"""
    fichiers, bilan, noms = {}, Bilan(), groupes(menus)
    change, suite = {}, {}          # options : (groupe, cle) -> cle ; sous-menus : cle de l'entree -> cle
    for menu, rangees in sorted(menus.items(), key=lambda m: m[0] != "mainmenu"):
        if vide(menu, rangees):
            bilan.perdues += [titre(r) for r in rangees]
            continue
        racine, apres = ET.Element("shortcuts"), set()
        # sur la liste entiere : deux « Top » donnent top et top--0
        for r, ancienne in zip(rangees, toutes_cles(rangees, noms[menu], options)):
            if perdue(champ(r, "action")):
                bilan.perdues.append(titre(r))
                continue
            for e in r.iter():
                if e.text and e.text.strip():
                    e.text = convertir(e.text)
            racine.append(r)
            nouvelle = cle(r, apres)
            change[noms[menu], ancienne] = nouvelle = nouvelle if nouvelle.split("--")[0] else ancienne
            if menu == "mainmenu":
                suite[ancienne] = nouvelle
            bilan.compter(menu, noms[menu].endswith(".1"))
        base, niveau = (noms[menu][:-2], ".1") if noms[menu].endswith(".1") else (noms[menu], "")
        nom = nu(suite[base]) + ("-1" if niveau else "") if base in suite else menu
        fichiers["%s-%s%s" % (NEUF, nom, FIN)] = ET.tostring(racine, encoding="unicode")
    if fichiers:
        repris, neuves = {g for g, _ in change}, []
        for x in options:
            if (x[0], x[1]) in change:
                base, niveau = (x[0][:-2], ".1") if x[0].endswith(".1") else (x[0], "")
                neuves.append([suite.get(base, base) + niveau, change[x[0], x[1]], x[2], convertir(x[3]) if isinstance(x[3], str) else x[3]])
        neuves += [x for x in presentes if x[0] not in repris]
        fichiers[NEUF + ".properties"] = json.dumps(neuves, indent=4)
    return fichiers, bilan


# ------------------------------------------------------------------ accueil : Skin Shortcuts 3

def libelle3(t):
    n = numero(t)
    if not n:
        return convertir(t)
    return "$ADDON[script.skinshortcuts %s]" % n if 32000 <= int(n) < 33000 else "$LOCALIZE[%s]" % n


def simple(action):
    return re.sub(r"[\s\"]|,return(?=\)$)", "", action).lower()


def adresse(action):
    """ActivateWindow(Videos,"plugin://...",return) -> (fenetre, plugin://...)"""
    m = re.match(r"^ActivateWindow\(\s*([^,()]+)\s*,(.*?)(?:,\s*return\s*)?\)?$", action, re.I | re.S)
    return (m.group(1).strip().lower(), m.group(2).strip().strip('"')) if m else ("", action)


def defauts(menus_xml):
    """{menu: [(nom, action, icone)]} de shortcuts/menus.xml"""
    d = {}
    for m in ET.parse(menus_xml).getroot():
        if m.tag in ("menu", "submenu"):
            nom = "mainmenu/" + m.get("name") if m.tag == "submenu" else m.get("name")
            d[nom] = [(i.get("name"), simple(convertir(i.findtext("action") or "")), i.findtext("icon") or "")
                      for i in m.findall("item")]
    return d


def pour_version3(menus, options, menus_xml, present=None):
    """Contenu de skin.bingie.plus.userdata.json et bilan. `present` : le contenu actuel, dont les autres menus sont gardes"""
    d, sortie, bilan, noms = defauts(menus_xml), {}, Bilan(), groupes(menus)
    par_rangee, propres = {}, {}        # propres : {fichier: menu}, sous-menus nommes d'apres une entree du menu lateral
    for x in options:
        par_rangee.setdefault((x[0], x[1]), {})[x[2]] = x[3]
    for menu, rangees in sorted(menus.items(), key=lambda m: m[0] != "mainmenu"):
        cible = propres.get(menu) or RANGEES.get(menu) or MENUS.get(menu)
        if cible is None:
            bilan.ignores += [menu] if rangees else []
            continue
        if menu not in propres and cible in propres.values() and any(propres.get(m) == cible for m in menus):
            continue                                    # reste d'avant un changement de nom : l'entree a son propre fichier
        en_rangees = cible in RANGEES.values()
        if vide(menu, rangees) or not rangees and en_rangees:      # un sous-menu vide a ete vide expres : il le reste
            bilan.perdues += [titre(r) for r in rangees]
            continue
        libres, items = {a: (n, i) for n, a, i in reversed(d.get(cible, []))}, []
        for r, nom in zip(rangees, toutes_cles(rangees, noms[menu], options)):
            action = champ(r, "action")
            o = par_rangee.get((noms[menu], nom), {})
            if perdue(action):
                bilan.perdues.append(titre(r))
                continue
            action = convertir(action)
            item = {"name": "reprise-%d" % (len(items) + 1), "label": libelle3(champ(r, "label")), "position": len(items)}
            image = [convertir(i) for i in (o.get("thumb"), o.get("icon"), champ(r, "thumb"), champ(r, "icon"))
                     if i and i not in ("thumb", "DefaultShortcut.png")]
            if champ(r, "disabled") == "True":
                item["disabled"] = True
            if en_rangees:
                fenetre, chemin = adresse(action)
                p = {"widgetPath": chemin, "widgetLabel": item["label"]}
                if fenetre in FENETRES:
                    p["widgetTarget"] = FENETRES[fenetre]
                p.update((n, convertir(o[n])) for n in OPTIONS if o.get(n))
                item.update(is_new=True, properties=p)
            else:
                connu, icone = libres.pop(simple(action), (None, ""))
                if connu:
                    item["name"] = connu
                    if numero(champ(r, "label")):
                        del item["label"]                    # le libelle du skin, deja traduit
                    if image and image[0] != icone:
                        item["icon"] = image[0]
                else:
                    item.update(is_new=True, actions=[{"action": action}])
                    item["icon"] = image[0] if image else "DefaultShortcut.png"
                if menu == "mainmenu":
                    propres.setdefault(nu(nom), "mainmenu/" + item["name"])
                    if connu == "home":
                        propres.setdefault(nu(nom) + "-1", "homewidgets")
                p = {n: convertir(o[n]) for n in OPTIONS if o.get(n)}
                if p:
                    item["properties"] = p
            items.append(item)
            bilan.compter(menu, en_rangees)
        gardes = {i["name"] for i in items}
        diff = {"items": items, "removed": [x[0] for x in d.get(cible, []) if x[0] not in gardes]}
        sortie[cible] = {k: v for k, v in diff.items() if v}
    if not sortie:
        return None, bilan
    contenu = dict(present or {})
    contenu["menus"] = dict(contenu.get("menus") or {}, **sortie)
    return contenu, bilan


def titre(rangee):
    return re.sub(r"\[/?[A-Z]+[^\]]*\]", "", champ(rangee, "label"))


class Bilan:
    def __init__(self):
        self.rangees, self.entrees, self.perdues, self.ignores = 0, 0, [], []

    def compter(self, menu, rangee=False):
        if rangee or menu in RANGEES:
            self.rangees += 1
        else:
            self.entrees += 1
