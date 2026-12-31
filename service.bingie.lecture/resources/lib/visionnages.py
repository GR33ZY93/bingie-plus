# -*- coding: utf-8 -*-
"""Envoi des visionnages a Trakt (2026-12-24) : debut, pause, reprise, arret, comme l'add-on Trakt.

Bingie ne s'en charge que si personne d'autre ne le fait : ni l'add-on Trakt (connecte, envoi allume), ni TMDb Helper,
qui envoie lui-meme les titres qu'il a lances si Trakt est coche dans ses reglages. Trakt decide de la suite : arret
apres 80 % = ajoute a l'historique, avant = position gardee pour reprendre.

Un arret (2026-12-25) est ecrit dans arrets.json AVANT d'etre envoye, et n'en sort que sur une reponse certaine de Trakt : ni une
panne, ni une coupure, ni la fermeture de Kodi ne le perdent. Sans reponse, il est repris, d'abord vite, puis toutes les heures et
des que Trakt repond, pendant sept jours : l'historique est alors relu, puis complete a la vraie date. Le fichier garde le titre, la
position et une empreinte du compte ; ni adresse ni jeton. Le compte se deconnecte, ou un autre se connecte : il est vide.
"""
import json
import os
import queue
import threading
import time
from urllib.parse import quote

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .commun import ID, journal, notifier, texte
from .courts import bref
from .tmdbh import PERSONNE
from .video import addon_trakt, meme_titre, objets, propres, relever

DELAI = 3                # secondes : la reprise a la position gardee est un saut qui suit le demarrage
ECART = 15               # secondes entre la position attendue et la vraie : au-dela, la lecture a ete deplacee
RECUL = 4                # secondes apres une reprise : un petit saut est le retour en arriere automatique (recul.py)
LANCE_PAR_TMDBH = "TMDbHelper.PlayerInfoString"
ESSAIS = (5, 30, 120, 600)      # secondes avant de reprendre un arret que Trakt n'a pas recu
ENSUITE = 3600                  # puis toutes les heures
GARDES = ("genre", "titre", "annee", "saison", "episode", "ids", "nom", "objets", "compte", "connexion", "progres", "le", "envoi")
AGE_GARDE = 7 * 24 * 3600        # au-dela, un arret oublie n'est plus envoye
MARGE = 900                      # secondes autour d'un arret ou l'historique est relu


class Incertain(Exception):
    """Trakt n'a pas tout dit : ne rien conclure, reprendre plus tard"""


def meme_nom(a, b):
    def nu(t):
        return "".join(c for c in t.casefold() if c.isalnum())
    return bool(nu(a)) and nu(a) == nu(b)


def definitif(code):
    """Vrai si Trakt a tranche, oui ou non. 0 : reseau ; 401 : connexion a renouveler ; 408, 429 et 5xx : plus tard"""
    return code not in (0, 401, 408, 429) and code < 500


def valide(v):
    """Un arret lu sur le disque, champs verifies ; None s'il ne vaut rien"""
    try:
        genre, le, progres = v["genre"], float(v["le"]), float(v["progres"])
        r = {"genre": genre, "le": le, "progres": progres, "titre": str(v.get("titre") or ""), "annee": int(v.get("annee") or 0),
             "saison": None, "episode": None, "ids": propres(v.get("ids") or {}), "compte": v.get("compte") or None,
             "connexion": str(v.get("connexion") or ""),
             "envoi": float(v["envoi"]) if v.get("envoi") else None}
        if genre == "episode":
            r["saison"], r["episode"] = int(v["saison"]), int(v["episode"])
        o = v.get("objets")
        if isinstance(o, dict) and isinstance((o.get("movie" if genre == "movie" else "show") or {}).get("ids"), dict):
            r["objets"] = o
        r["nom"] = str(v.get("nom") or r["titre"])
        bon = genre in ("movie", "episode") and 0 <= progres <= 100 and 0 < le < time.time() + 86400 and (r["ids"] or r["titre"])
        return r if bon else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


class Visionnages:
    def __init__(self, lecteur, reglages, moniteur):
        self.lecteur, self.reglages, self.moniteur = lecteur, reglages, moniteur
        self.video = None
        self.file = queue.Queue()
        self.fil = None
        self.arrets = []                # arrets sans reponse certaine de Trakt : le contenu du fichier
        self.reportes = []              # (heure, arret) : ceux d'entre eux qui attendent d'etre repris
        self.verrou = threading.RLock()         # ces listes et le fichier ; jamais tenu pendant une demande au reseau
        self.session = 0                # change a chaque deconnexion : ce qui attendait ne part plus
        self.fichier = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")), "arrets.json")
        self.retrouver()

    # ------------------------------------------------------------------ lecture

    def demarrage(self, v):
        if v and self.reglages.vus[v["genre"]] and (v["ids"] or self.reglages.vus_titre):
            v.update(debut=time.time(), commence=False, a_dire=True, message=32130)
            self.video = v

    def surveiller(self):
        """Boucle du service, toutes les 2 secondes, position deja relevee"""
        v = self.video
        if v and v["a_dire"] and time.time() - v["debut"] >= max(DELAI, 60 * self.reglages.vus_decalage):
            if not v["commence"]:
                if bref(v) and v.get("court") is None:
                    return                        # court metrage ou bande-annonce : courts.py le demande a Trakt
                if bref(v) and not v["court"] or addon_trakt("scrobble", v["genre"]):
                    self.video = None
                    return
                if self.tmdb_helper(v):
                    self.video = None
                    return
                v["commence"] = True
            elif not v["message"]:
                v["message"] = 32240                  # saut : l'add-on Trakt l'annonce aussi
            v["a_dire"] = False
            self.dire("pause" if xbmc.getCondVisibility("Player.Paused") else "start", v)

    def en_pause(self):
        v = self.video
        if v:
            v["pause"] = True
        if v and v["commence"] and relever(self.lecteur, v):
            v["message"], v["a_dire"] = 32219, False        # cet envoi porte deja la position d'un saut qui vient d'avoir lieu
            self.dire("pause", v)

    def reprise(self):
        """Kodi annonce aussi une reprise sans pause, quand Up Next passe a la video suivante et apres une avance rapide"""
        v = self.video
        if v and not v.pop("pause", False):
            quand, position = v.get("envoye") or (0, None)
            if position is not None and relever(self.lecteur, v) and abs(position + time.time() - quand - v["position"]) > ECART:
                self.saut()
            return
        if v and v["commence"] and relever(self.lecteur, v):
            v["message"], v["a_dire"] = 32220, False
            self.dire("start", v)

    def saut(self):
        """La nouvelle position part au prochain passage de la boucle : dix sauts de suite font un seul envoi"""
        v = self.video
        if not v:
            return
        quand, position = v.get("envoye") or (0, 0)
        if v["commence"] and not v["a_dire"] and time.time() - quand < RECUL and abs(position - v["position"]) <= ECART:
            return                      # retour en arriere automatique : la reprise vient de partir
        v["a_dire"] = True

    def fin(self):
        v, self.video = self.video, None
        if v and v["commence"]:
            self.dire("stop", v)

    def fermer(self):
        """Arret de Kodi : trois secondes au plus pour l'envoi en cours. Les arrets sont deja sur le disque"""
        self.fin()
        if self.fil and self.fil.is_alive():
            self.file.put(None)
            self.fil.join(3)

    # ------------------------------------------------------------------ envoi, dans un seul fil pour garder l'ordre

    def dire(self, etat, v):
        """Chaque envoi part avec sa copie de la video : position, message et compte de CE moment"""
        progres = max(0.0, min(100.0, 100.0 * v["position"] / v["duree"])) if v["duree"] else 0.0
        v["envoye"] = (time.time(), v["position"])
        if not v.get("compte"):
            v["compte"] = self.moniteur.listes.trakt.compte_connu()
        e = dict(v, source=v, session=self.session, connexion=self.moniteur.listes.trakt.signal(), progres=round(progres, 2), le=time.time(),
                 envoi=None)
        v["message"] = None
        if etat == "stop":
            with self.verrou:
                self.arrets.append(e)
                self.garder()
        self.file.put((etat, e))
        self.lancer()

    def lancer(self):
        if not self.fil or not self.fil.is_alive():
            self.fil = threading.Thread(target=self.vider, daemon=True)
            self.fil.start()

    def vider(self):
        """A l'arret de Kodi, ce qui est dans la file part encore : fermer() pose le None final"""
        while True:
            lot = [self.suivant()]
            while not self.file.empty():
                lot.append(self.file.get())
            for i, d in enumerate(lot):
                if d is None:
                    return
                suivant = lot[i + 1] if i + 1 < len(lot) else None
                if suivant and suivant[1].get("source") is d[1].get("source") is not None:
                    continue                      # depasse par un envoi plus recent pour la meme video
                try:
                    self.traiter(*d)
                except Exception as e:
                    journal("visionnage : %s : %s" % (type(e).__name__, e), xbmc.LOGERROR)
                    if d[0] in ("stop", "rattrapage"):
                        with self.verrou:
                            self.reporter(d[1])
                self.moniteur.waitForAbort(1)     # Trakt n'accepte qu'un envoi par seconde

    def traiter(self, etat, e):
        if e.get("session", self.session) != self.session:
            return
        if etat == "rattrapage" and self.moniteur.abortRequested():
            return                                # il est sur le disque : le prochain demarrage s'en charge
        arret = etat in ("stop", "rattrapage")
        if arret and time.time() - e["le"] >= AGE_GARDE:
            journal("visionnage : arret abandonne apres sept jours", xbmc.LOGWARNING)
            self.enlever(e)
            return
        try:
            code = self.envoyer(etat, e)
        except Incertain:
            code = 0
        except Exception as x:                    # reponse inattendue : un visionnage n'est pas perdu pour autant
            code = 0
            journal("visionnage : %s : %s" % (type(x).__name__, x), xbmc.LOGERROR)
        with self.verrou:
            if e.get("session", self.session) != self.session:
                return
            if code in (200, 201):
                self.depasser(e)
                self.hater()
            if arret:
                if definitif(code):
                    self.enlever(e)
                else:
                    self.reporter(e)

    def suivant(self):
        """Prochain envoi : un nouveau, ou un arret reporte dont l'heure est venue"""
        while True:
            with self.verrou:
                prochain = min((r[0] for r in self.reportes), default=None)
            try:
                return self.file.get(timeout=None if prochain is None else max(0.1, prochain - time.time()))
            except queue.Empty:
                with self.verrou:                   # la liste a pu etre videe pendant l'attente
                    self.reportes.sort(key=lambda r: r[0])
                    if self.reportes and self.reportes[0][0] <= time.time():
                        return "rattrapage", self.reportes.pop(0)[1]

    # ------------------------------------------------------------------ arrets en attente

    def enlever(self, *ceux):
        with self.verrou:
            self.arrets = [a for a in self.arrets if not any(a is e for e in ceux)]
            self.reportes = [r for r in self.reportes if not any(r[1] is e for e in ceux)]
            self.garder()

    def depassee(self, e):
        """Vrai pour une position dont le titre a, dans la file, un arret plus recent, vu jusqu'au bout ou non. Avec le verrou"""
        return e["progres"] < 80 and any(a["le"] > e["le"] and meme_titre(a, e) for a in self.arrets)

    def depasser(self, e):
        """Trakt connait une position plus recente du meme titre : les positions anterieures ne partiront plus. Un visionnage
        complet, lui, reste un visionnage"""
        self.enlever(*[a for a in self.arrets if a is not e and a["progres"] < 80 and a["le"] <= e["le"] and meme_titre(a, e)])

    def reporter(self, e):
        """Reseau absent ou Trakt en panne : l'arret decide de l'historique, il est repris plus tard"""
        if not any(a is e for a in self.arrets):
            return
        if self.depassee(e):
            self.enlever(e)
            return
        n = e["essais"] = e.get("essais", 0) + 1
        if n == len(ESSAIS) + 1:
            journal("visionnage : Trakt ne repond pas apres %d essais, le suivant dans une heure" % n, xbmc.LOGWARNING)
        self.reportes.append((time.time() + (ESSAIS[n - 1] if n <= len(ESSAIS) else ENSUITE), e))
        self.garder()

    def hater(self):
        """Trakt repond de nouveau : les arrets reportes partent sans attendre leur heure, du plus ancien au plus recent"""
        maintenant, ordre = time.time(), sorted(self.reportes, key=lambda r: r[1]["le"])
        self.reportes = [(min(quand, maintenant + 2 * i), e) for i, (quand, e) in enumerate(ordre, 1)]

    def oublier(self):
        """Compte deconnecte : ses arrets en attente ne partent pas sous le compte suivant, ni la lecture en cours"""
        with self.verrou:
            self.session += 1
            self.video, self.arrets, self.reportes = None, [], []
            self.garder()

    def nommer(self, avant, apres):
        """Trakt nomme enfin le compte connecte : ses arrets portent son empreinte, pour le reconnaitre au prochain demarrage"""
        with self.verrou:
            for e in self.arrets + [self.video or {}]:
                if e.get("compte") == avant:
                    e["compte"] = apres
            self.garder()

    def garder(self):
        """Ecrit les arrets en attente, a cote puis mis en place d'un coup. A appeler avec le verrou"""
        try:
            if self.arrets:
                with open(self.fichier + ".tmp", "w", encoding="utf-8") as f:
                    json.dump([{c: e.get(c) for c in GARDES} for e in self.arrets], f, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(self.fichier + ".tmp", self.fichier)
            elif os.path.isfile(self.fichier):
                os.remove(self.fichier)
        except OSError as e:
            journal("arrets en attente non gardes : %s" % e, xbmc.LOGWARNING)

    def retrouver(self):
        try:
            with open(self.fichier, encoding="utf-8") as f:
                contenu = f.read()
        except (OSError, ValueError):
            return
        try:
            lus = json.loads(contenu)
        except ValueError:
            lus = None
        bons = [valide(v) for v in lus] if isinstance(lus, list) else [None]
        if None in bons:                        # abime : mis de cote, les autres repartent
            journal("arrets en attente : une partie est illisible", xbmc.LOGWARNING)
            try:
                with open(self.fichier + ".illisible", "w", encoding="utf-8") as f:
                    f.write(contenu)
            except OSError:
                pass
        with self.verrou:
            self.arrets = [e for e in bons if e and time.time() - e["le"] < AGE_GARDE]
            for i, e in enumerate(sorted(self.arrets, key=lambda e: e["le"])):     # le reseau et TMDb Helper demarrent en meme temps
                self.reportes.append((time.time() + ESSAIS[1] + 2 * i, e))
            self.garder()
        if self.reportes:
            self.lancer()

    # ------------------------------------------------------------------ demandes a Trakt

    def envoyer(self, etat, e):
        """Code de la reponse de Trakt ; 0 s'il n'a pas repondu, 200 s'il n'y a plus rien a envoyer"""
        if not self.reglages.vus[e["genre"]]:           # eteint pendant la lecture : plus rien ne part
            return 400
        trakt = self.moniteur.listes.trakt
        avant, connecte = trakt.signal(), trakt.compte()       # compte() peut renouveler la connexion, et changer son signal
        if not connecte:                # None : connexion suspendue le temps d'un renouvellement, l'arret sera repris
            return 0 if connecte is None or self.moniteur.abortRequested() else 400
        if e.get("compte") in (None, PERSONNE):
            # personne n'a encore pu dire a qui il est : il ne part que par la connexion sous laquelle il a ete fait
            if etat != "rattrapage" and not e.get("connexion"):
                e["connexion"] = trakt.signal()
            if not e.get("connexion") or e["connexion"] not in (avant, trakt.signal()):
                journal("visionnage : compte jamais nomme, et la connexion a change depuis : pas envoye", xbmc.LOGWARNING)
                return 400
            if not e.get("compte"):
                qui = trakt.proprietaire()
                if qui is None:
                    return 0
                e["compte"] = qui
        if etat == "rattrapage":
            return self.rattraper(trakt, e)
        demande, source = e.get("objets") or (e.get("source") or e).get("objets") or objets(e), e.get("source") or e
        if etat == "stop":
            e["envoi"] = time.time()    # si la reponse se perd, Trakt a pu dater le visionnage de cet instant
            with self.verrou:
                self.garder()
        code, reponse = trakt.visionnage(etat, dict(demande, progress=e["progres"]), e.get("compte"))
        if code == 404 and self.a_chercher(e, source):
            autre = self.resoudre(trakt, e)
            if autre:
                e["objets"] = source["objets"] = autre
                code, reponse = trakt.visionnage(etat, dict(autre, progress=e["progres"]), e.get("compte"))
        journal("visionnage %s %s a %.0f %% : %s" % (etat, e["genre"], e["progres"], code))
        if code not in (200, 201):
            if code == 409 and etat == "stop":   # deja recu : la premiere reponse s'est perdue en route
                self.rafraichir(trakt, e["progres"] >= 80)
            return code
        titre = reponse.get("show") if e["genre"] == "episode" else reponse.get("movie")
        if titre:                           # la note de fin se sert des identifiants que Trakt ajoute
            recus = propres(titre.get("ids") or {})
            if all(recus.get(n, x) == x for n, x in e["ids"].items()):
                e["ids"] = source["ids"] = dict(recus, **e["ids"])
        source["compte"] = e["compte"] = e.get("compte") or trakt.compte_connu()
        message = e.get("message")
        if etat == "stop":
            self.rafraichir(trakt, e["progres"] >= 80)
            # sans l'action, on ne sait pas ce que Trakt a fait : ne rien annoncer
            message = {"scrobble": 32131, "pause": 32241}.get(reponse.get("action"))
        if message and self.reglages.vus_notifier:      # comme l'add-on Trakt. Le message suit SON envoi : rien si Trakt refuse
            self.annoncer(message, e)
        return code

    def rafraichir(self, trakt, vu):
        if not self.moniteur.abortRequested():
            threading.Thread(target=trakt.rafraichir, args=(vu,), daemon=True).start()

    def rattraper(self, trakt, e):
        """Arret reste sans reponse. Vu : ajoute a l'historique a SA date ; sinon la position seulement. Dans les deux cas,
        Trakt a pu prendre le premier envoi sans que sa reponse arrive : l'historique est relu d'abord"""
        def date(quand):
            return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(quand))
        genre = "movies" if e["genre"] == "movie" else "episodes"
        with self.verrou:
            if self.depassee(e):
                return 410                        # rien a envoyer : l'arret plus recent suit
        if e["progres"] < 80:
            # titre fini, ou avance, sur un autre appareil depuis : cette vieille position le ferait revenir dans « reprendre »
            vus = trakt.liste("sync", "history", genre, start_at=date(e["le"]))
            positions = trakt.liste("sync", "playback", genre) if vus is not None else None
            if positions is None:
                return 0
            if any(self.meme_visionnage(h, e) for h in vus) \
                    or any(self.meme_visionnage(p, e) and (p.get("paused_at") or "") >= date(e["le"]) for p in positions):
                self.rafraichir(trakt, any(self.meme_visionnage(h, e) for h in vus))
                return 409
            demande = e.get("objets") or objets(e)
            code = trakt.visionnage("stop", dict(demande, progress=e["progres"]), e.get("compte"))[0]
            if code == 404 and self.a_chercher(e, e):
                autre = self.resoudre(trakt, e)
                if autre:
                    e["objets"] = autre
                    code = trakt.visionnage("stop", dict(autre, progress=e["progres"]), e.get("compte"))[0]
            journal("visionnage repris %s a %.0f %% : %s" % (e["genre"], e["progres"], code))
            if code in (200, 201, 409):
                self.rafraichir(trakt, False)
            return code
        instants = [e["le"], e.get("envoi") or e["le"]]
        deja = trakt.liste("sync", "history", genre, start_at=date(min(instants) - MARGE), end_at=date(max(instants) + MARGE))
        if deja is None:
            return 0
        if any(self.meme_visionnage(h, e) for h in deja):
            self.rafraichir(trakt, True)
            return 409
        fait = self.ajouter(trakt, e, date(e["le"]))
        if fait is False and self.a_chercher(e, e):
            autre = self.resoudre(trakt, e)
            if autre:
                e["objets"] = autre
                fait = self.ajouter(trakt, e, date(e["le"]))
        journal("visionnage repris %s a %.0f %% : %s" % (
            e["genre"], e["progres"], {True: "ajoute", False: "refuse", None: "sans reponse"}[fait]))
        if fait:
            self.rafraichir(trakt, True)
            if self.reglages.vus_notifier:
                self.annoncer(32131, e)
        return 0 if fait is None else 201 if fait else 404

    @staticmethod
    def ajouter(trakt, e, quand):
        o = e.get("objets") or objets(e)
        if e["genre"] == "movie":
            donnees = {"movies": [dict(o["movie"], watched_at=quand)]}
        else:
            donnees = {"shows": [dict(o["show"], seasons=[{"number": e["saison"], "episodes": [
                {"number": e["episode"], "watched_at": quand}]}])]}
        return trakt.envoyer("sync", "history", donnees=donnees, compte=e.get("compte"))

    @staticmethod
    def meme_visionnage(h, e):
        """h : ligne de l'historique ou des positions de Trakt"""
        genre = "movie" if e["genre"] == "movie" else "show"
        titre, numeros = h.get(genre) or {}, h.get("episode") or {}
        if e["genre"] == "episode" and (numeros.get("season"), numeros.get("number")) != (e["saison"], e["episode"]):
            return False
        voulu, ids = (e.get("objets") or objets(e))[genre], titre.get("ids") or {}
        siens = dict(voulu.get("ids") or {}, **e["ids"])
        communs = [n for n in siens if ids.get(n)]
        if communs:
            return any(str(ids[n]) == str(siens[n]) for n in communs)
        annees = voulu.get("year"), titre.get("year")
        return meme_nom(titre.get("title") or "", voulu.get("title") or "") and (not all(annees) or annees[0] == annees[1])

    def a_chercher(self, e, source):
        return e["genre"] == "episode" and not e["ids"] and self.reglages.vus_titre2 and "objets" not in source

    def resoudre(self, trakt, e):
        """Autre titre de la serie : la recherche de Trakt les connait, pas son enregistrement. None s'il n'y en a pas un seul
        possible ; Incertain si une reponse manque : la serie restante pourrait n'etre seule que pour cette raison"""
        trouves = trakt.demander("search", "show", query=quote(e["titre"], safe=""), fields="title,aliases,translations", limit=10,
                                 extended="full")
        if trouves is None:
            raise Incertain
        demande = objets(e)
        annee = demande["show"].get("year")     # deux series du meme nom : l'annee tranche ; a defaut, rien n'est envoye
        series = [t["show"] for t in trouves or () if not annee or t["show"].get("year") == annee]
        series = [s for s in series if self.confirmer(trakt, s, e["titre"])]
        return dict(demande, show={"ids": series[0]["ids"]}) if len(series) == 1 else None

    @staticmethod
    def confirmer(trakt, serie, titre):
        """La recherche rend toujours quelque chose : le titre lu doit etre un des noms connus de la serie"""
        if any(meme_nom(serie.get(n) or "", titre) for n in ("title", "original_title")):
            return True
        noms = trakt.demander("shows", serie["ids"]["trakt"], "aliases")
        if noms is None:
            raise Incertain
        return any(meme_nom(n.get("title") or "", titre) for n in noms or ())

    @staticmethod
    def annoncer(numero, v):
        # plusieurs sauts de suite : seul le dernier message en attente compte ; l'ajout a l'historique s'affiche toujours
        notifier("Trakt", texte(numero), 8000 if len(v["nom"]) > 28 else 5000, v["nom"], remplacable=numero != 32131)

    def tmdb_helper(self, v):
        """Vrai si TMDb Helper a lance cette video et l'envoie lui-meme a Trakt"""
        try:
            d = json.loads(xbmcgui.Window(10000).getProperty(LANCE_PAR_TMDBH) or "{}")
        except ValueError:
            return False
        if not d or not self.moniteur.listes.trakt.tmdb_helper_envoie():
            return False
        if (d.get("tmdb_type") == "movie") != (v["genre"] == "movie"):
            return False
        if v["genre"] == "episode" and (int(d.get("season") or 0), int(d.get("episode") or 0)) != (v["saison"], v["episode"]):
            return False
        if v["genre"] == "episode" and not v["ids"]:
            return True                     # memes numeros et rien de plus : dans le doute, TMDb Helper s'en charge seul
        communs = [n for n in ("tmdb", "imdb", "tvdb") if v["ids"].get(n) and d.get(n + "_id")]
        # l'annonce de TMDb Helper reste apres la lecture : sans identifiant commun, rien ne dit que c'est ce titre
        return bool(communs) and all(str(v["ids"][n]) == str(d[n + "_id"]) for n in communs)
