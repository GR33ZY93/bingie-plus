# -*- coding: utf-8 -*-
"""Trakt, par TMDb Helper (2026-12-23 : un seul TMDb Helper, l'original, jamais modifie).

TMDb Helper ouvre aux autres add-ons un acces public, tmdbhelper_lib.sync.providers.interface (6.21.3 et
suivantes). Il donne le module Trakt, deja connecte : ce service ne garde ni jeton ni identifiant. Si une mise a
jour change cet acces, chaque demande echoue sans bruit et l'ecran garde ce que TMDb Helper affiche seul.

Le compte connecte se reconnait a une empreinte (proprietaire) : ce qui est ecrit pour l'un ne part jamais chez l'autre.
"""
import hashlib
import json
import os
import re
import threading
import time

REESSAI = 300            # secondes avant de retenter apres un echec d'acces
ABSENCE = 60             # secondes sans le module Trakt : en dessous, Kodi est sans doute en train de le mettre a jour
PRESSE = 2               # secondes laissees a Trakt pour repondre quand Kodi se ferme
INCONNU = "inconnu"      # compte que Trakt refuse de nommer
MODULE = "script.module.tmdbhelper.sync.trakt"
DELAI = "TMDbHelper.TraktRefreshTimeStamp"       # posee par le module apres un renouvellement manque
SIGNAL = "TMDbHelper.TraktIsAuth"                # posee par le module a la connexion, retiree a la deconnexion


def masquer(message):
    """Le module reseau de TMDb Helper (0.2.39) ecrit les en-tetes d'une demande refusee au journal, jeton compris"""
    if isinstance(message, (list, tuple)):
        return [masquer(m) for m in message if "headers:" not in str(m).lower()]
    return re.sub(r"(?i)(bearer\s+|token\W+|api[-_]key\W+)[\w.~+/=-]{8,}", r"\1***", str(message))


class AutreCompte(Exception):
    """Un autre compte est connecte : cet envoi ne le concerne pas"""


def empreinte_de(ident):
    return hashlib.sha256(("bingie:%s" % ident).encode()).hexdigest()[:16]


PERSONNE = empreinte_de(INCONNU)


class Trakt:
    PAGE, PAGES_MAX = 100, 30
    recu = threading.local()             # code de la derniere reponse, dans ce fil

    def __init__(self):
        self.connu = None                # (empreinte du jeton, empreinte du compte)
        self.abonne = None               # compte VIP : vrai, faux, ou None tant que Trakt ne l'a pas dit
        self.dernier = self.lire_compte()
        self.au_changement = []          # fonctions a appeler quand un autre compte est connecte
        self.au_nom = []                 # fonctions a appeler quand Trakt nomme enfin un compte « inconnu » : (avant, apres)
        self.refus = None                # empreinte du jeton du compte « inconnu »
        self.nomme = None                # empreinte du compte qui a d'abord ete « inconnu »
        self.absent = None               # depuis quand le module Trakt manque
        self.presse = False              # Kodi se ferme
        self.verrou = threading.Lock()
        self.identite = threading.RLock()    # publication du compte connecte, jamais tenu pendant une demande a Trakt
        self.module = None
        self.registre = None
        self.echec = 0

    def fournisseur(self):
        with self.verrou:
            if self.module is None and time.time() - self.echec > REESSAI:
                try:
                    from tmdbhelper_lib.sync.providers.interface import SyncProviderRegistry
                    self.registre = SyncProviderRegistry()
                    self.module = self.registre.find_provider("trakt")
                    if self.module is None:
                        raise LookupError("module Trakt de TMDb Helper absent")
                    api = self.module.api             # objet propre a ce service : TMDb Helper garde le sien
                    ecrire = api.kodi_log
                    api.kodi_log = lambda message, niveau=0: ecrire(masquer(message), niveau)
                    self.ecouter(api)
                except Exception as e:
                    self.signaler("acces a TMDb Helper", e)
            return self.module

    def ecouter(self, api):
        """Chaque demande passe ici : son code est retenu, et rien d'inutile ne part quand Kodi se ferme"""
        demande = api.get_simple_api_request

        def demander(request=None, postdata=None, headers=None, method=None):
            if self.presse:
                if method != "post":         # lecture, ou renouvellement : le jeton ne sert qu'une fois, sa reponse ne doit pas se perdre
                    return None
                api.timeout = PRESSE
            reponse = demande(request, postdata, headers, method)
            self.recu.code = getattr(reponse, "status_code", 0)
            return reponse
        api.get_simple_api_request = demander

    def presser(self):
        """Kodi se ferme, et attend tous les fils. Seuls les envois partent encore, sans attendre longtemps : un arret est deja sur
        le disque (visionnages.py), et l'historique est relu avant de le renvoyer"""
        self.presse = True

    def signaler(self, quoi, e):
        from .commun import journal
        if self.module is None:              # seul l'acces manque attend avant un nouvel essai
            self.echec = time.time()
        journal("%s : %s %s" % (quoi, type(e).__name__, str(e)[:120] if isinstance(e, (LookupError, ImportError)) else ""))

    def etat(self):
        """Vrai ou faux selon la connexion a Trakt ; None si TMDb Helper n'a pas pu repondre"""
        try:
            f = self.fournisseur()
            return bool(f.is_authorized()) if f else None
        except Exception as e:
            self.signaler("connexion Trakt", e)

    def connecte(self):
        return bool(self.etat())

    def compte(self):
        """Pour l'accueil : vrai si un compte est connecte, faux s'il n'y en a pas, None dans le doute.

        Un jeton que TMDb Helper n'a pas pu renouveler (reseau absent, Kodi qui se ferme, autre renouvellement en cours)
        n'est pas un compte absent : tant qu'il en garde un, la reponse reste en suspens. Un module absent non plus : Kodi le
        retire quelques secondes pour le mettre a jour. Le compte deja vu garde alors ce qui est a lui ; un autre l'effacera."""
        import xbmcgui
        if not self.present():
            self.module = None
            return None if self.dernier or not self.parti() else False
        etat = self.etat()
        if etat is False and (xbmcgui.Window(10000).getProperty(DELAI) or self.connexion_gardee() or not self.present()):
            return None
        return etat

    def present(self):
        """Vrai si le module Trakt est installe"""
        import xbmc
        la = bool(xbmc.getCondVisibility("System.HasAddon(%s)" % MODULE))
        if la:
            self.absent = None
        elif self.absent is None:
            self.absent = time.monotonic()
        return la

    def parti(self):
        """Vrai si le module Trakt manque depuis trop longtemps pour une mise a jour"""
        depuis = self.absent
        return depuis is not None and time.monotonic() - depuis >= ABSENCE

    def connexion_gardee(self):
        """Vrai si TMDb Helper garde de quoi se reconnecter. Seule la presence est regardee, jamais la valeur"""
        try:
            garde = self.fournisseur().api.authenticator.trakt_stored_access_token
            return bool(garde.access_token or garde.refresh_token)
        except Exception:
            return False

    # ------------------------------------------------------------------ quel compte

    @staticmethod
    def fichier_compte():
        import xbmcaddon
        import xbmcvfs
        from .commun import ID
        return os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile")), "compte")

    def lire_compte(self):
        try:
            with open(self.fichier_compte(), encoding="utf-8") as f:
                return f.read(64) or None
        except (OSError, ValueError):
            return None

    def compte_connu(self):
        """Empreinte du dernier compte vu, sans rien demander ; None s'il n'y en a jamais eu"""
        return self.dernier

    def signal(self):
        """Connexion du moment, telle que le module Trakt l'annonce ; change a chaque connexion et a chaque renouvellement"""
        import xbmcgui
        return xbmcgui.Window(10000).getProperty(SIGNAL)

    def connexion(self):
        """(en-tetes, empreinte du jeton) de la connexion du moment ; sans jeton, l'empreinte vaut None. En memoire seulement : ni le
        jeton ni son empreinte ne vont sur le disque ou au journal"""
        try:
            f = self.fournisseur()
            entetes = dict(f.api.headers) if f else {}
        except Exception as e:
            self.signaler("connexion Trakt", e)
            entetes = {}
        jeton = entetes.get("Authorization")
        return entetes, hashlib.sha256(jeton.encode()).hexdigest()[:16] if jeton else None

    def proprietaire(self):
        """Empreinte du compte connecte ; None si Trakt ne repond pas. Une demande par connexion ou renouvellement.

        Refus de Trakt : un compte deja vu le reste, dans le doute rien ne part ni ne s'efface. Jamais vu : « inconnu », le temps
        que Trakt le nomme, redemande a chaque fois. Nomme pendant la meme connexion, il garde ce qui etait a l'« inconnu »."""
        return self.identifier()[0]

    def identifier(self):
        """(empreinte du compte, en-tetes de SA connexion). La reponse ne vaut que pour la connexion qui l'a demandee : si une autre a pris
        sa place entre-temps (autre compte, ou jeton renouvele par cette demande), la question est reposee (2026-12-29)"""
        for _ in range(3):
            entetes, jeton = self.connexion()
            if not jeton:
                return None, None
            connu = self.connu
            if connu and connu[0] == jeton:
                return connu[1], entetes
            ident, abonne = self.nom_du_compte(entetes)
            with self.identite:
                if self.connexion()[1] != jeton:
                    continue
                return self.publier(ident, abonne, jeton), entetes
        return None, None

    def publier(self, ident, abonne, jeton):
        """Avec le verrou : un seul compte a la fois devient celui de ce service"""
        if not ident:
            return None
        empreinte, avant = empreinte_de(ident), self.dernier
        if empreinte == PERSONNE:
            if avant not in (None, PERSONNE):
                return None
            self.refus = jeton if avant is None or self.refus == jeton else None      # autre connexion : peut-etre quelqu'un d'autre
        if empreinte != avant:
            if avant == PERSONNE and jeton == self.refus:
                self.nomme = empreinte
                for fonction in self.au_nom:
                    fonction(avant, empreinte)
            elif avant:                  # l'un s'est deconnecte et l'autre connecte entre deux passages, ou Kodi ferme
                for fonction in self.au_changement:
                    fonction()           # oublier_compte() en fait partie : ce qui suit vaut pour le nouveau
            self.dernier = empreinte
            try:
                with open(self.fichier_compte(), "w", encoding="utf-8") as f:
                    f.write(empreinte)
            except OSError:
                pass
        self.abonne = abonne
        if empreinte != PERSONNE:
            self.connu = (jeton, empreinte)
        return empreinte

    def nom_du_compte(self, entetes):
        """(nom, abonne) ; nom : None si Trakt ne repond pas, « inconnu » s'il refuse de le dire"""
        try:
            f = self.fournisseur()
            # la demande brute : get_response rend None pour tout refus, sans dire lequel
            reponse = f and f.api.get_simple_api_request(f.api.get_request_url("users", "settings"), headers=entetes)
            code = getattr(reponse, "status_code", 0)
            if code != 200:
                return INCONNU if 400 <= code < 500 and code not in (401, 408, 429) else None, False
            compte = reponse.json().get("user") or {}
            ids = compte.get("ids") or {}
            return (ids.get("uuid") or ids.get("slug") or compte.get("username") or INCONNU,
                    any(compte.get(n) is True for n in ("vip", "vip_ep", "director")))      # comme trakt.tv
        except (ValueError, AttributeError):
            return None, None
        except Exception as e:
            self.signaler("compte Trakt", e)
            return None, None

    def vip(self):
        """Vrai si le compte connecte est VIP, faux s'il ne l'est pas, None si Trakt ne repond pas"""
        return self.abonne if self.proprietaire() else None

    def oublier_compte(self):
        with self.identite:
            self.connu = self.dernier = self.abonne = self.refus = self.nomme = None
            try:
                os.remove(self.fichier_compte())
            except OSError:
                pass

    def poster(self, f, *chemin, donnees, compte=None):
        """Envoi lie a un compte : il part avec les en-tetes dont le compte vient d'etre verifie, meme si un autre se connecte a cet
        instant. Apres un refus 401, le module Trakt renouvelle la connexion et renvoie la meme chose : ce renvoi est retenu, une
        simple lecture renouvelle, et le compte est revu"""
        for essai in (1, 2):
            actuel, entetes = self.identifier()
            if actuel is None:
                return None
            if compte and actuel != compte and not (compte == PERSONNE and actuel == self.nomme):
                raise AutreCompte
            compte, etat = actuel, getattr(f.api, "request_state", None)
            avant = getattr(etat, "active", False)
            if etat is not None:
                etat.active = True
            try:
                reponse = f.api.get_simple_api_request(f.api.get_request_url(*chemin), postdata=json.dumps(donnees) if donnees else None,
                                                       headers=entetes, method="post")
            finally:
                if etat is not None:
                    etat.active = avant
            if getattr(reponse, "status_code", 0) != 401 or essai == 2:
                return reponse
            self.connu = None

    def identifiant(self, genre, tmdb):
        """genre : movie ou show -> identifiant Trakt, ou None"""
        try:
            f = self.fournisseur()
            return f and f.identifiers.get_id(int(tmdb), "tmdb", genre, "trakt")
        except Exception as e:
            self.signaler("identifiant Trakt", e)

    def demander(self, *chemin, absent=None, **options):
        """Reponse JSON ; {} si elle est vide, None si la demande a echoue ; absent : ce qu'il faut rendre si Trakt ne connait pas (404)"""
        try:
            f = self.fournisseur()
            self.recu.code = 0
            reponse = f and f.api.get_response(*chemin, **options)
            if not reponse:
                return absent if self.recu.code == 404 else None
            if getattr(reponse, "status_code", 200) == 204 or getattr(reponse, "content", b"x") == b"":
                return {}
            try:
                return reponse.json() or {}
            except ValueError:                  # reponse coupee : une panne, pas une liste vide
                return None
        except Exception as e:
            self.signaler("demande a Trakt", e)

    def tmdb_helper_envoie(self):
        """Vrai si TMDb Helper envoie a Trakt les visionnages des titres qu'il lance"""
        try:
            return bool(self.fournisseur()) and any(
                p.provider_id == "trakt" for p in self.registre.get_selected_providers("scrobbling"))
        except Exception as e:
            self.signaler("reglage de TMDb Helper", e)
            return False

    def liste(self, *chemin, **options):
        """Toutes les pages d'une liste ; None s'il en manque une, ou si une reponse n'est pas une liste"""
        tout, avant = [], None
        for page in range(1, self.PAGES_MAX + 1):
            try:
                f = self.fournisseur()
                reponse = f and f.api.get_response(*chemin, page=page, limit=self.PAGE, **options)
                lot = reponse.json() if reponse and reponse.status_code == 200 else None
            except ValueError:
                lot = None
            except Exception as e:
                self.signaler("demande a Trakt", e)
                lot = None
            if not isinstance(lot, list):
                return None
            if lot == avant:                    # adresse sans pages : tout etait dans la premiere
                return tout
            tout, avant = tout + lot, lot
            if len(lot) < self.PAGE:
                return tout
        return None

    def visionnage(self, etat, donnees, compte=None):
        """etat : start, pause ou stop -> (code de la reponse, contenu)"""
        try:
            f = self.fournisseur()
            reponse = f and self.poster(f, "scrobble", etat, donnees=donnees, compte=compte)
            code = getattr(reponse, "status_code", 0)
            try:
                contenu = reponse.json() if code in (200, 201) else {}
            except ValueError:
                contenu = {}
            return code, contenu if isinstance(contenu, dict) else {}
        except AutreCompte:
            return 400, {}
        except Exception as e:
            self.signaler("visionnage", e)
            return 0, {}

    def rafraichir(self, vu):
        """Apres un arret recu par Trakt : ce qu'il a change est relu, puis les rangees sont rechargees. TMDb Helper le fait apres
        ses propres envois ; ici, par le meme chemin, sauf qu'il n'est jamais prie d'effacer d'abord (sync=False) : une rangee
        qui se recharge a cet instant calcule « a suivre » sur du vide, et TMDb Helper garde ce vide dix minutes (26/12/2026).
        Video arretee en route : seule sa position a change. S'il a change, les rangees sont au moins rechargees"""
        import xbmcgui
        try:
            f = self.fournisseur()               # rend aussi les modules de TMDb Helper accessibles
            from tmdbhelper.lib.sync.datasync import SyncData
            # le registre de ce service, donc son client Trakt : un autre ecrirait les en-tetes au journal, jeton compris
            donnees = SyncData(registry=self.registre)
            if vu:
                from tmdbhelper.lib.monitor.playback_refresh import PlaybackRefreshFactory
                PlaybackRefreshFactory(f, donnees).refresh(sync=True)
                return
            from tmdbhelper.lib.sync.activity import SyncLastActivities
            for genre in ("movie", "episode"):
                donnees.invalidate_activity("%s.%s.playback" % (genre, f.provider_id))
            SyncLastActivities(donnees, f).clear()
            for genre in ("movie", "show"):
                donnees.sync(genre, ("playback_progress",))
        except Exception as e:
            self.signaler("mise a jour des rangees", e)
        xbmcgui.Window(10000).setProperty("TMDbHelper.Widgets.Reload", str(int(time.time())))

    def envoyer(self, *chemin, donnees, compte=None):
        """Vrai si Trakt a accepte, et reconnu le titre : il repond 201 meme quand il ne le connait pas (« not_found »).
        Faux s'il a refuse ; None sans reponse certaine"""
        try:
            f = self.fournisseur()
            reponse = f and self.poster(f, *chemin, donnees=donnees, compte=compte)
            code = getattr(reponse, "status_code", 0)
            if code == 204:
                return True
            if code not in (200, 201):
                return None if code in (0, 401, 408, 429) or code >= 500 else False
            try:
                return not any((reponse.json().get("not_found") or {}).values())
            except (ValueError, AttributeError):        # reponse coupee : rien ne dit ce qui a ete fait
                return None
        except AutreCompte:
            return False
        except Exception as e:
            self.signaler("envoi a Trakt", e)
            return None
