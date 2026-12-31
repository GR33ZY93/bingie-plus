# -*- coding: utf-8 -*-
"""Analyses personnelles de Trakt sur la fiche d'un film ou d'une serie (2026-12-23).

Le score remplace la note du public en haut de la fiche ; tout le reste est sur l'ecran « Trakt VIP » de la fiche.
La fiche previent le service a son ouverture (« fiche.movie », « fiche.tvshow »). Les analyses gardees
s'affichent aussitot ; absentes ou vieilles de plus d'un jour, elles sont demandees a Trakt par la connexion
de TMDb Helper (tmdbh.py), dans un fil a part : la fiche n'attend jamais.

Paliers, couleurs et vocabulaire sont ceux du site de Trakt : « match » pour un titre sorti, « hype » pour
un titre a venir. Le score et les gouts viennent d'une adresse que Trakt ne documente pas : si elle
disparait, il reste l'avis des membres, les points forts et les points faibles.

Sur l'accueil, titre.py demande ici le score et les notes du titre choisi : une seule memoire, donc le meme
pourcentage sur l'accueil et sur la fiche.

Le score personnel est reserve aux comptes VIP, comme sur trakt.tv (2026-12-25) : pour un autre compte, il n'est ni demande ni
montre, et la note du public garde sa place.

Options de Bingie (2026-12-24) : HideTraktVIP, HideTraktMatch, UsePublicMatch. Une option eteinte arrete aussi
les demandes qui ne servaient qu'a elle. Sans compte Trakt connecte, ni bouton ni demande d'analyses.
"""
import contextlib
import json
import os
import sqlite3
import threading
import time

import xbmc

from .commentaires import choisir
from .commun import journal, texte
from .tmdbh import MODULE, SIGNAL

AGE = 24 * 3600          # secondes : au-dela, les analyses sont redemandees
REPRISE = 3600           # une reponse incomplete est redemandee plus tot
PAGE = 250               # notes par demande
PAGES_MAX = 400          # 100 000 notes : au-dela, quelque chose ne va pas
RECONNAITRE = 30, 600    # secondes avant de redemander a qui est la connexion, puis de plus en plus tard
ATTENTE = 60             # pas deux demandes pour le meme titre en moins d'une minute
MAXIMUM = 5000           # titres gardes
POINTS = 5               # points forts, et autant de points faibles
GOUTS = 6
AVIS = 6                 # commentaires de membres
TRANCHES = ((9, 10), (7, 8), (5, 6), (1, 4))
MOIS = 20                # noms des mois de Kodi : 21 a 32
GENRES = {"movie": "movie", "tvshow": "show"}
NOTES = dict(GENRES, season="season", episode="episode")      # Trakt garde quatre notes distinctes
CLES = ("match", "ratings", "sentiments", "stats", "comments", "notes")
PREFIXE = "Bingie.Trakt."
GRIS, BLEU, VERT, JAUNE = "ffa0a0a0", "ff6cb8f0", "ff56aa73", "fff2c94c"
PALIERS = {
    "match": (1, (10, 30, 70, 90), (32163, 32164, 32165, 32166, 32167),
              (GRIS, GRIS, BLEU, VERT, JAUNE)),
    "hype": (2, (40, 70, 85), (32163, 32164, 32165, 32168, 32169),
             (GRIS, GRIS, "fff5c08a", "fff29b4b", "ffee7f22")),
}
SCORES = {"match": 32182, "hype": 32183}
VOTES, COMMENTAIRES, SPECTATEURS, LISTES, FAVORIS, AIME = 32184, 32186, 32188, 32190, 32192, 32194      # singulier ; le pluriel suit
PROPRIETES = ("MaNote", "Match", "Hype", "Score", "Niveau", "Verdict", "Couleur", "Palier4", "Palier5", "Gouts", "Note", "Votes", "Avis",
              "Part1", "Part2", "Part3", "Part4", "Public", "Source") + tuple(
    "Com%d%s" % (i, s) for i in range(1, AVIS + 1) for s in ("", ".Nom", ".Details")) + tuple(
    "%s%d%s" % (n, i, s) for n in ("Plus", "Moins") for i in range(1, POINTS + 1) for s in ("", ".N"))


def morceaux(genre, donnees):
    """[id], [« id.saison »] ou [« id.saison.episode »] -> liste de nombres en texte, ou None. Une seule valeur :
    NotifyAll coupe ses donnees a la premiere virgule"""
    nombres = str(donnees[0]).split(".") if isinstance(donnees, list) and donnees else []
    if len(nombres) == {"season": 2, "episode": 3}.get(genre, 1) and all(n.isdigit() for n in nombres):
        return nombres
    return None


def milliers(n):
    return format(int(n), ",").replace(",", " ")


def compte(n, numero):
    return texte(numero + (n != 1)) % milliers(n)


def avis_membres(n):
    """Note, votes et part des membres dans chaque tranche"""
    p = {}
    if not (n.get("votes") and n.get("rating")):
        return p
    p.update(Note="%d%%" % round(n["rating"] * 10), Votes=compte(n["votes"], VOTES))
    notes = {int(c): v for c, v in (n.get("distribution") or {}).items() if v}
    total = sum(notes.values())
    if total:
        for i, (bas, haut) in enumerate(TRANCHES, 1):
            p["Part%d" % i] = str(round(100 * sum(v for c, v in notes.items() if bas <= c <= haut) / total))
        p["Avis"] = texte(32196) % round(100 * sum(v for c, v in notes.items() if c >= 7) / total)
    return p


def points(nom, liste):
    p = {}
    for i, point in enumerate(liste[:POINTS], 1):
        phrase, n = point if isinstance(point, list) else (point, 0)   # avant la 1.9.0 : le texte seul
        p["%s%d" % (nom, i)] = phrase
        if n:
            p["%s%d.N" % (nom, i)] = compte(n, COMMENTAIRES).replace(" ", "\u00a0")   # jamais coupe en deux lignes
    return p


def presenter(a):
    """Analyses gardees -> {propriete: texte}, sans les vides"""
    p = {}
    m = a.get("match") or {}
    score, genre = m.get("match"), m.get("kind") or "match"
    if isinstance(score, (int, float)) and genre in PALIERS:
        bas, seuils, noms, couleurs = PALIERS[genre]
        niveau = bas + sum(score >= s for s in seuils)
        p.update(Score=texte(SCORES[genre]) % score, Niveau=str(niveau), Verdict=texte(noms[niveau - 1]),
                 Couleur=couleurs[niveau - 1], Palier4=texte(noms[3]), Palier5=texte(noms[4]))
        p["Match"] = str(int(score))
        if genre == "hype":                       # titre pas encore sorti : Trakt parle d'attente, pas d'affinite
            p["Hype"] = texte(32239)
        if niveau >= 3:
            p["Gouts"] = ", ".join(t["label"] for t in (m.get("taste") or [])[:GOUTS] if t.get("label"))
    p.update(avis_membres(a.get("ratings") or {}))
    s = a.get("sentiments") or {}
    p.update(points("Plus", s.get("good") or []), **points("Moins", s.get("bad") or []))
    v = a.get("stats") or {}
    if "Plus1" in p or "Moins1" in p:
        p["Source"] = texte(32198)
        n = s.get("commentaires") or 0
        if 0 < n <= (v.get("comments") or 0):   # Trakt annonce parfois 100 000 commentaires pour un film qui en a 14
            p["Source"] = compte(n, 32199)
        annee, mois = str(s.get("date") or "")[:4], str(s.get("date") or "")[5:7]
        if annee.isdigit() and mois.isdigit() and 1 <= int(mois) <= 12:
            p["Source"] += ", %s %s" % (xbmc.getLocalizedString(MOIS + int(mois)), annee)
    p["Public"] = " · ".join(t for n, t in ((v.get("watchers"), compte(v.get("watchers") or 0, SPECTATEURS)),
                                            (v.get("lists"), compte(v.get("lists") or 0, LISTES)),
                                            (v.get("favorited"), compte(v.get("favorited") or 0, FAVORIS))) if n)
    for i, c in enumerate((a.get("comments") or [])[:AVIS], 1):
        p["Com%d" % i], p["Com%d.Nom" % i] = c["texte"], c["nom"] or texte(32197)
        p["Com%d.Details" % i] = " · ".join(t for t in ("%d/10" % c["note"] if c["note"] else "",
                                                       compte(c["aime"], AIME) if c["aime"] else "") if t)
    return {c: v for c, v in p.items() if v}


def simplifier(nom, r):
    """Ne garde d'une reponse que ce qui est affiche"""
    if nom == "ratings":
        return {c: r.get(c) for c in ("rating", "votes", "distribution")}
    if nom == "notes":
        return {site: {c: v.get(c) for c in ("rating", "votes", "user_rating") if v.get(c) is not None}
                for site, v in r.items() if isinstance(v, dict) and site != "distribution"}
    if nom == "sentiments" and r:
        s = {c: [[i.get("sentiment"), len(i.get("comment_ids") or [])] for i in r.get(c) or [] if i.get("sentiment")]
             for c in ("good", "bad")}
        return dict(s, date=r.get("analyzed_at"), commentaires=r.get("comment_count"))
    if nom == "comments":
        return choisir(r)
    return r


class Magasin:
    """Une ligne par titre. Fichier abime (coupure de courant) : mis de cote, une base neuve prend sa place. Ce ne sont
    que des copies de ce que Trakt redonne : rien ici ne doit arreter le service."""

    def __init__(self, chemin):
        self.chemin = chemin
        self.repare = False
        self.essayer(self.preparer)

    def essayer(self, action, *args):
        """None si la base ne repond pas"""
        try:
            return action(*args)
        except sqlite3.Error as e:
            # « locked », « disk full »... sont des OperationalError : le fichier est bon, il n'est pas touche
            if type(e) is sqlite3.DatabaseError and not self.repare:
                self.repare = True
                journal("base des analyses illisible, mise de cote : %s" % e, xbmc.LOGWARNING)
                with contextlib.suppress(OSError):
                    os.replace(self.chemin, self.chemin + ".illisible-" + time.strftime("%Y%m%d-%H%M%S"))
                    return self.essayer(self.recommencer, action, *args)
            journal("base des analyses : %s : %s" % (type(e).__name__, e), xbmc.LOGWARNING)
            return None

    def recommencer(self, action, *args):
        self.preparer()
        return None if action == self.preparer else action(*args)

    def preparer(self):
        with self.base() as b:
            b.execute("CREATE TABLE IF NOT EXISTS analyses (cle TEXT PRIMARY KEY, t REAL, tm REAL, "
                      "match TEXT, ratings TEXT, sentiments TEXT, stats TEXT, comments TEXT, notes TEXT, tn REAL)")
            presentes = [c[1] for c in b.execute("PRAGMA table_info(analyses)")]
            for colonne in ("stats", "comments"):   # base d'une version precedente : tout redemander
                if colonne not in presentes:
                    b.execute("ALTER TABLE analyses ADD COLUMN %s TEXT" % colonne)
                    b.execute("UPDATE analyses SET t=0")
            for colonne, sorte in (("notes", "TEXT"), ("tn", "REAL")):
                if colonne not in presentes:
                    b.execute("ALTER TABLE analyses ADD COLUMN %s %s" % (colonne, sorte))
            b.execute("DELETE FROM analyses WHERE cle NOT IN (SELECT cle FROM analyses ORDER BY max(t, tm) DESC LIMIT ?)", (MAXIMUM,))

    @contextlib.contextmanager
    def base(self):
        b = sqlite3.connect(self.chemin, timeout=3)
        try:
            with b:
                yield b
        finally:
            b.close()

    def lire(self, cle):
        return self.essayer(self.lire_ligne, cle)

    def lire_ligne(self, cle):
        with self.base() as b:
            ligne = b.execute("SELECT t, tm, tn, match, ratings, sentiments, stats, comments, notes FROM analyses WHERE cle=?", (cle,)).fetchone()
        return ligne and dict(zip(CLES, (json.loads(v) if v else None for v in ligne[3:])), t=ligne[0] or 0, tm=ligne[1] or 0, tn=ligne[2] or 0)

    def a_jour(self, cle, maintenant):
        a = self.lire(cle)
        return bool(a) and 0 <= maintenant - a["t"] < AGE

    def noter(self, cle, recu, maintenant):
        """Une partie absente est une demande echouee : l'ancienne valeur est gardee.
        Un score venu de l'accueil ne compte pas comme des analyses completes : la fiche les demandera."""
        neuf = {c: json.dumps(recu[c], ensure_ascii=False) for c in CLES if recu.get(c) is not None}
        if not neuf:
            return False
        if not recu.get("accueil"):
            neuf["t"] = maintenant if len(neuf) == len(CLES) else maintenant - AGE + REPRISE
        if "match" in neuf:
            neuf["tm"] = maintenant
        if "notes" in neuf:
            neuf["tn"] = maintenant
        return bool(self.essayer(self.ecrire, cle, neuf))

    def sans_scores(self):
        """Le score « match » est celui d'un compte ; le reste est public"""
        with self.base() as b:
            b.execute("UPDATE analyses SET match=NULL, tm=0, t=0 WHERE match IS NOT NULL")
        return True

    def accorder_scores(self, vip):
        """« {} » : compte non VIP, score pas demande. Compte qui n'est plus VIP : ses scores gardes partent. Compte qui l'est
        devenu : ces titres sont redemandes sans attendre un jour"""
        with self.base() as b:
            if vip:
                return b.execute("UPDATE analyses SET match=NULL, tm=0, t=0 WHERE match = '{}'").rowcount
            return b.execute("UPDATE analyses SET match='{}' WHERE match IS NOT NULL AND match != '{}'").rowcount

    def ecrire(self, cle, neuf):
        with self.base() as b:
            b.execute("INSERT OR IGNORE INTO analyses (cle, t, tm) VALUES (?, 0, 0)", (cle,))
            b.execute("UPDATE analyses SET %s WHERE cle=?" % ", ".join("%s=?" % c for c in neuf), (*neuf.values(), cle))
        return True


class Analyses:
    def __init__(self, trakt):
        import xbmcaddon
        import xbmcgui
        import xbmcvfs
        from .commun import ID
        dossier = xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile"))
        with contextlib.suppress(OSError):          # sans dossier : tout est demande a Trakt, rien n'est garde
            os.makedirs(dossier, exist_ok=True)
        self.magasin = Magasin(os.path.join(dossier, "analyses_trakt.db"))
        self.trakt = trakt
        self.a_la_deconnexion = []            # fonctions des autres modules : ce qui attend un envoi, par exemple
        self.au_depart = []                   # les memes, seulement si un compte etait connu : sans Trakt, « deconnecte » revient a chaque fiche
        self.seance = 0                       # change a chaque deconnexion : une reponse demandee avant est ignoree
        self.signal = None                    # connexion et module Trakt, au dernier passage de la boucle
        self.accueil = xbmcgui.Window(10000)
        self.affiche = None
        self.notee = None                     # (genre, « tmdb:id.saison.episode ») de la fiche ouverte
        self.demandes = {}
        self.cherchees = set()                # fiches dont les analyses sont en route
        self.reconnu = False                  # Trakt a dit a qui est la connexion : avant, ni score ni note personnels a l'ecran
        self.verifie = None                   # connexion pour laquelle il l'a dit
        self.reprise, self.delai = 0.0, RECONNAITRE[0]
        self.verrou = threading.Lock()
        self.publication = threading.RLock()  # ce qui est a un compte s'ecrit et s'efface sous ce verrou, jamais tenu pendant une demande
        self.liens = {}                       # genre -> {cle: toutes les cles du meme titre}
        trakt.au_changement.append(self.oublier_compte)
        self.recents = {}                     # cle -> ligne du magasin, pour l'accueil
        self.versions = {}                    # cle -> numero, change a chaque reponse
        self.mes_notes = {}                   # genre -> {identifiant Trakt: note}
        self.dates = {}                       # genre -> date de ma derniere note, donnee par Trakt
        self.editions = {}                    # genre -> numero, change a chaque note mise ici
        self.trakt_ids = {}

    # ------------------------------------------------------------------ accueil et lecture (titre.py)

    def lire_accueil(self, cle):
        return self.visible(self.ligne(cle))

    def visible(self, ligne):
        """Sans le score personnel tant que le compte connecte n'est pas reconnu : il peut etre celui d'un autre"""
        return ligne if self.reconnu or not ligne.get("match") else dict(ligne, match=None, tm=0)

    def reconnaitre(self, oui):
        if oui == self.reconnu:
            return
        with self.publication:
            self.reconnu = oui
            for cle in list(self.recents):
                self.versions[cle] = self.versions.get(cle, 0) + 1
        self.montrer_note()
        if self.affiche:
            self.montrer()

    def ligne(self, cle):
        if cle not in self.recents:
            if len(self.recents) > 200:
                self.recents.clear()
            self.recents[cle] = self.magasin.lire(cle) or {}
        return self.recents[cle]

    def nouveau(self, bloc):
        """Vrai une fois apres chaque reponse de Trakt pour ce titre"""
        v = self.versions.get(bloc.cle, 0)
        change = getattr(bloc, "version", None) != (bloc.cle, v)
        bloc.version = (bloc.cle, v)
        return change

    def demander_accueil(self, cle, score=None):
        """Score et notes seulement, s'ils manquent ou datent de plus d'un jour. Pas de score si rien ne l'affiche"""
        from .commun import coche
        if score is None:
            score = not coche("UsePublicMatch")
        if not xbmc.getCondVisibility("System.HasAddon(%s)" % MODULE):
            return
        a, maintenant = self.ligne(cle), time.time()
        noms = [n for n, t in (("match", "tm"), ("notes", "tn")) if (score or n != "match") and not 0 <= maintenant - a.get(t, 0) < AGE]
        if noms and self.reserver("accueil." + cle, maintenant):
            threading.Thread(target=self.chercher, args=(cle, noms, True), daemon=True).start()

    # ------------------------------------------------------------------ demandes

    def reserver(self, cle, maintenant):
        """Pas deux demandes pour le meme titre en moins d'une minute"""
        with self.verrou:
            if maintenant - self.demandes.get(cle, 0) < ATTENTE:
                return False
            self.demandes = {c: t for c, t in self.demandes.items() if maintenant - t < ATTENTE}
            self.demandes[cle] = maintenant
            return True

    def identifiant(self, cle):
        if cle not in self.trakt_ids:
            genre, tmdb = cle.split(".")
            trouve = self.trakt.identifiant(GENRES[genre], tmdb)
            if not trouve:
                return None
            self.trakt_ids[cle] = trouve
        return self.trakt_ids[cle]

    def chercher(self, cle, noms, accueil=False):
        """Dans un fil : les demandes partent ensemble, la reponse est gardee puis montree"""
        try:
            self.chercher_tout(cle, noms, accueil)
        finally:
            if not accueil:
                self.cherchees.discard(cle)
                self.dire_absent(cle)

    def dire_absent(self, cle):
        """« Rien pour ce titre » au lieu de « chargement », des que plus rien n'est en route pour la fiche ouverte"""
        with self.verrou:                     # montrer() efface Titre un instant
            if cle == self.affiche and cle not in self.cherchees and not self.accueil.getProperty(PREFIXE + "Titre"):
                self.accueil.setProperty(PREFIXE + "Absent", cle.split(".")[1])

    def chercher_tout(self, cle, noms, accueil):
        connecte, seance = self.trakt.connecte(), self.seance
        if not connecte and not accueil:
            return
        genre = GENRES[cle.split(".")[0]] + "s"
        trakt_id, recu = self.identifiant(cle), {}

        def demander(nom):
            if nom == "notes":
                r = self.trakt.demander(genre, trakt_id, "ratings", extended="all")
            elif nom == "comments":
                r = self.trakt.demander(genre, trakt_id, nom, "likes", limit=60)
            else:
                r = self.trakt.demander(genre, trakt_id, nom)
            if r is not None:
                recu[nom] = simplifier(nom, r)

        if trakt_id:
            vip = connecte and self.trakt.vip() if "match" in noms else None
            if vip is not None and connecte:
                self.reconnaitre(True)            # le compte vient d'etre nomme : ne pas attendre la question suivante
            if vip is False:
                recu["match"] = {}                # pas de score pour ce compte : la question est reglee pour un jour
            fils = [threading.Thread(target=demander, args=(n,), daemon=True) for n in noms if n != "match" or vip]
            for f in fils:
                f.start()
            for f in fils:
                f.join()
        with self.publication:
            if seance != self.seance:
                recu.pop("match", None)           # score du compte precedent
            self.recevoir(cle, recu, accueil)

    def recevoir(self, cle, recu, accueil=False):
        if not self.magasin.noter(cle, dict(recu, accueil=accueil), time.time()):
            journal("analyses Trakt de %s : aucune reponse" % cle)
        else:
            self.recents[cle] = self.magasin.lire(cle) or {}
            self.versions[cle] = self.versions.get(cle, 0) + 1
        if cle == self.affiche:
            self.montrer()

    # ------------------------------------------------------------------ fiche

    def annoncer_connexion(self):
        """Le bouton « Trakt VIP » n'existe que si un compte est connecte. Sans reponse, rien ne change.

        Le reglage TraktConnected du skin garde la reponse d'un demarrage a l'autre : l'accueil sait aussitot
        s'il montre les listes de Trakt ou celles de TMDb."""
        from .commun import coche
        etat = self.trakt.compte()
        if etat:
            self.accueil.setProperty(PREFIXE + "Connecte", "1")
            qui = self.trakt.proprietaire()   # un autre compte que la derniere fois : tout ce qui etait au precedent s'efface
            self.verifie = self.trakt.signal() if qui else None
            self.reconnaitre(bool(qui))
            vip = self.trakt.vip()
            if vip is False:
                self.accueil.setProperty(PREFIXE + "SansVip", "1")
            else:
                self.accueil.clearProperty(PREFIXE + "SansVip")
            if vip is not None:
                self.accorder_scores(vip)
        elif etat is False or self.trakt.parti():
            self.accueil.clearProperty(PREFIXE + "Connecte")
            if etat is False:
                self.oublier_compte()
                self.reconnaitre(False)
            etat = False                      # module retire pour de bon : l'ecran le dit, mais rien ne dit que le compte a change
        if etat is not None and xbmc.getSkinDir().startswith("skin.bingie") and coche("TraktConnected") != etat:
            xbmc.executebuiltin("Skin.%s(TraktConnected)" % ("SetBool" if etat else "Reset"))

    def accorder_scores(self, vip):
        with self.publication:
            if not self.magasin.essayer(self.magasin.accorder_scores, vip):
                return
            for cle in list(self.recents):
                self.recents[cle] = self.magasin.lire(cle) or {}
                self.versions[cle] = self.versions.get(cle, 0) + 1
        if self.affiche:
            self.montrer()

    def oublier_compte(self):
        """Compte deconnecte : le suivant ne doit ni voir ses scores et ses notes, ni recevoir ses envois en attente"""
        connu = self.trakt.compte_connu()
        with self.publication:
            self.seance += 1
            self.mes_notes, self.dates, self.liens = {}, {}, {}
            self.magasin.essayer(self.magasin.sans_scores)
            for cle in list(self.recents):
                self.recents[cle] = dict(self.recents[cle], match=None, tm=0)
                self.versions[cle] = self.versions.get(cle, 0) + 1
        self.trakt.oublier_compte()
        with self.verrou:
            self.demandes.clear()
        for fonction in self.a_la_deconnexion + (self.au_depart if connu else []):
            fonction()
        self.montrer_note()
        if self.affiche:
            self.montrer()

    def surveiller_connexion(self):
        """Boucle du service : compte connecte ou deconnecte, module installe ou retire pendant la seance. Tant que Trakt n'a pas dit a
        qui est cette connexion, la question est reposee"""
        signal = (self.accueil.getProperty(SIGNAL), self.trakt.present(), self.trakt.parti())
        if signal != self.signal:
            self.signal = signal
            self.trakt.echec = 0              # le module vient peut-etre d'arriver : ne pas attendre le delai
            self.delai = RECONNAITRE[0]
        elif not signal[0] or signal[0] == self.verifie or time.monotonic() < self.reprise:
            return
        else:
            self.delai = min(2 * self.delai, RECONNAITRE[1])
        self.reprise = time.monotonic() + self.delai
        threading.Thread(target=self.annoncer_connexion, daemon=True).start()

    def fiche(self, genre, donnees):
        from .commun import coche
        self.suivre_note(genre, donnees)
        nombres = morceaux(genre, donnees) if genre in NOTES else None
        if not nombres:
            return
        genre, tmdb = genre if genre in GENRES else "tvshow", nombres[0]     # episode, saison : analyses de la serie
        cle, maintenant = "%s.%s" % (genre, tmdb), time.time()
        self.accueil.clearProperty(PREFIXE + "Absent")
        self.affiche = cle
        self.montrer()
        threading.Thread(target=self.annoncer_connexion, daemon=True).start()
        if coche("HideTraktVIP"):
            self.demander_accueil(cle, score=not (coche("HideTraktMatch") and coche("UsePublicMatch")))
            return
        if not self.magasin.a_jour(cle, maintenant) and self.reserver(cle, maintenant):
            self.cherchees.add(cle)
            threading.Thread(target=self.chercher, args=(cle, CLES), daemon=True).start()
        else:
            self.dire_absent(cle)             # deja demande il y a peu, et Trakt n'avait rien

    def suivre_note(self, genre, donnees):
        """Fiche ouverte : ligne « ta note » (film, serie, saison, episode), tout de suite puis apres relecture"""
        nombres = morceaux(genre, donnees) if genre in NOTES else None
        self.notee = (genre, "tmdb:" + ".".join(nombres)) if nombres else None
        self.montrer_note()
        self.demander_note()

    def montrer_note(self):
        note = self.note(*self.notee) if self.notee and self.reconnu else 0
        if note:
            self.accueil.setProperty("Bingie.Note", "%d/10  %s" % (note, texte(32110 + note)))
        else:
            self.accueil.clearProperty("Bingie.Note")

    def note(self, genre, cle):
        return self.mes_notes.get(NOTES[genre], {}).get(cle, 0)

    def noter(self, genre, cles, note, seance=None):
        """Note envoyee (0 : retiree) : montree sans attendre que Trakt annonce le changement. seance : celle de l'envoi"""
        with self.publication:
            if seance is not None and seance != self.seance:
                return                        # compte deconnecte entre-temps
            self.editions[NOTES[genre]] = self.editions.get(NOTES[genre], 0) + 1
            notes, liens = self.mes_notes.setdefault(NOTES[genre], {}), self.liens.get(NOTES[genre]) or {}
            if genre in GENRES:
                cles = cles + [str(self.trakt_ids[c.replace("tmdb:", genre + ".")]) for c in cles
                               if c.replace("tmdb:", genre + ".") in self.trakt_ids]
            for cle in {c for d in cles for c in liens.get(d, (d,))}:
                if note:
                    notes[cle] = note
                else:
                    notes.pop(cle, None)
        self.montrer_note()
        if self.affiche:
            self.montrer_ma_note(self.affiche)

    def demander_note(self):
        """Fiche ou ecran « Trakt VIP » ouvert : Trakt dit si les notes ont change (note mise depuis un telephone)"""
        if self.notee:
            threading.Thread(target=self.relire_notes, args=self.notee, daemon=True).start()

    def relire_notes(self, genre, cle):
        if self.notes_a_jour(NOTES[genre]) is None or (genre, cle) != self.notee:
            return
        self.montrer_note()
        titre = cle.replace("tmdb:", genre + ".")
        if genre in GENRES and titre == self.affiche:
            self.identifiant(titre)
            self.montrer_ma_note(titre)

    def montrer_ma_note(self, cle):
        """Une seule propriete change : l'ecran « Trakt VIP » ouvert ne clignote pas"""
        note = self.ma_note(cle)
        if note:
            self.accueil.setProperty(PREFIXE + "MaNote", note)
        else:
            self.accueil.clearProperty(PREFIXE + "MaNote")

    def notes_a_jour(self, genre):
        """Mes notes, relues seulement si Trakt annonce un changement ; None s'il ne repond pas"""
        activites = self.trakt.demander("sync", "last_activities") if self.trakt.connecte() else None
        if not activites:
            return None
        seance, date = self.seance, (activites.get(genre + "s") or {}).get("rated_at") or ""
        edition = self.editions.get(genre, 0)
        if self.dates.get(genre) != date:
            liens = {}
            notes = self.lire_notes(genre, liens) if date else {}
            with self.publication:
                if notes is None or seance != self.seance:
                    return None
                if edition != self.editions.get(genre, 0):      # note mise pendant la lecture : celle-ci est deja perimee
                    return self.mes_notes.get(genre)
                self.mes_notes[genre], self.dates[genre], self.liens[genre] = notes, date, liens
        return self.mes_notes.get(genre)

    def lire_notes(self, genre, liens=None):
        """{identifiant Trakt, « tmdb:... » ou « imdb:... » : note} ; None si une page manque.
        Saisons et episodes : « tmdb:serie.saison » et « tmdb:serie.saison.episode »"""
        notes, page = {}, 1
        while True:
            lot = self.trakt.demander("sync", "ratings", genre + "s", page=page, limit=PAGE)
            if lot is None or page > PAGES_MAX:         # incomplete : les notes d'avant valent mieux
                return None
            for n in lot:
                if genre in ("season", "episode"):
                    serie, e = n["show"]["ids"].get("tmdb"), n[genre]
                    if serie:
                        numeros = (e["season"], e["number"]) if genre == "episode" else (e["number"],)
                        notes["tmdb:" + ".".join(map(str, (serie,) + numeros))] = n["rating"]
                    for s in ("imdb", "tvdb") if genre == "episode" else ():
                        if n["show"]["ids"].get(s):
                            notes["%s:%s.%d.%d" % (s, n["show"]["ids"][s], e["season"], e["number"])] = n["rating"]
                    continue
                ids = n[genre]["ids"]
                toutes = (str(ids["trakt"]),) + tuple("%s:%s" % (s, ids[s]) for s in ("tmdb", "imdb", "tvdb") if ids.get(s))
                notes.update(dict.fromkeys(toutes, n["rating"]))
                if liens is not None:
                    liens.update(dict.fromkeys(toutes, toutes))
            if len(lot) < PAGE:
                return notes
            page += 1

    def ma_note(self, cle):
        note = self.mes_notes.get(GENRES[cle.split(".")[0]], {}).get(str(self.trakt_ids.get(cle)))
        return "%d/10" % note if note and self.reconnu else ""

    def montrer(self):
        """Titre est efface en premier et pose en dernier : la fiche n'affiche rien entre les deux."""
        with self.verrou:
            self.accueil.clearProperty(PREFIXE + "Titre")
            cle = self.affiche
            textes = presenter(self.visible(self.magasin.lire(cle) or {}))
            if textes:
                textes["MaNote"] = self.ma_note(cle)
            for nom in PROPRIETES:
                if textes.get(nom):
                    self.accueil.setProperty(PREFIXE + nom, textes[nom])
                else:
                    self.accueil.clearProperty(PREFIXE + nom)
            if textes:
                genre, tmdb = cle.split(".")
                self.accueil.setProperty(PREFIXE + "Genre", genre)
                self.accueil.setProperty(PREFIXE + "Titre", tmdb)
            return bool(textes)
