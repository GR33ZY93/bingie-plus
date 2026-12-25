# -*- coding: utf-8 -*-
"""Trakt, par TMDb Helper (2026-12-23 : un seul TMDb Helper, l'original, jamais modifie).

TMDb Helper ouvre aux autres add-ons un acces public, tmdbhelper_lib.sync.providers.interface (6.21.3 et
suivantes). Il donne le module Trakt, deja connecte : ce service ne garde ni jeton ni identifiant. Si une mise a
jour change cet acces, chaque demande echoue sans bruit et l'ecran garde ce que TMDb Helper affiche seul.

Le compte connecte se reconnait a une empreinte (proprietaire) : ce qui est ecrit pour l'un ne part jamais chez l'autre.
"""
import hashlib
import os
import re
import threading
import time

REESSAI = 300            # secondes avant de retenter apres un echec d'acces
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


class Trakt:
    PAGE, PAGES_MAX = 100, 30

    def __init__(self):
        self.connu = None                # (signal de connexion, empreinte du compte)
        self.abonne = None               # compte VIP : vrai, faux, ou None tant que Trakt ne l'a pas dit
        self.dernier = self.lire_compte()
        self.au_changement = []          # fonctions a appeler quand un autre compte est connecte
        self.verrou = threading.Lock()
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
                except Exception as e:
                    self.signaler("acces a TMDb Helper", e)
            return self.module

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
        n'est pas un compte absent : tant qu'il en garde un, la reponse reste en suspens."""
        import xbmc
        import xbmcgui
        if not xbmc.getCondVisibility("System.HasAddon(%s)" % MODULE):
            self.module = None
            return False
        etat = self.etat()
        if etat is False and (xbmcgui.Window(10000).getProperty(DELAI) or self.connexion_gardee()):
            return None
        return etat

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

    def proprietaire(self):
        """Empreinte du compte connecte ; None si Trakt ne repond pas. Une demande par connexion ou renouvellement"""
        import xbmcgui
        signal = xbmcgui.Window(10000).getProperty(SIGNAL)
        connu = self.connu
        if signal and connu and connu[0] == signal:
            return connu[1]
        ident = self.nom_du_compte()
        if not ident:
            return None
        empreinte, avant = hashlib.sha256(("bingie:%s" % ident).encode()).hexdigest()[:16], self.dernier
        self.connu = (xbmcgui.Window(10000).getProperty(SIGNAL), empreinte)
        if empreinte != avant:
            if avant:                    # l'un s'est deconnecte et l'autre connecte entre deux passages, ou Kodi ferme
                for fonction in self.au_changement:
                    fonction()
            self.dernier = empreinte
            self.connu = (xbmcgui.Window(10000).getProperty(SIGNAL), empreinte)
            try:
                with open(self.fichier_compte(), "w", encoding="utf-8") as f:
                    f.write(empreinte)
            except OSError:
                pass
        return empreinte

    def nom_du_compte(self):
        """None si Trakt ne repond pas. S'il refuse de le dire a cette application, « inconnu » : les envois partent quand meme"""
        try:
            f = self.fournisseur()
            # la demande brute : get_response rend None pour tout refus, sans dire lequel
            reponse = f and f.api.get_simple_api_request(f.api.get_request_url("users", "settings"), headers=f.api.headers)
            code = getattr(reponse, "status_code", 0)
            if code != 200:
                refus = 400 <= code < 500 and code not in (401, 408, 429)
                self.abonne = False if refus else self.abonne
                return "inconnu" if refus else None
            compte = reponse.json().get("user") or {}
            self.abonne = any(compte.get(n) is True for n in ("vip", "vip_ep", "director"))      # comme trakt.tv
            ids = compte.get("ids") or {}
            return ids.get("uuid") or ids.get("slug") or compte.get("username") or "inconnu"
        except (ValueError, AttributeError):
            return None
        except Exception as e:
            self.signaler("compte Trakt", e)

    def vip(self):
        """Vrai si le compte connecte est VIP, faux s'il ne l'est pas, None si Trakt ne repond pas"""
        return self.abonne if self.proprietaire() else None

    def oublier_compte(self):
        self.connu = self.dernier = self.abonne = None
        try:
            os.remove(self.fichier_compte())
        except OSError:
            pass

    def poster(self, f, *chemin, donnees, compte=None):
        """Envoi lie a un compte. Apres un refus 401, le module Trakt renouvelle la connexion et renvoie la meme chose, meme si
        un autre compte vient de se connecter : ce renvoi est retenu, une simple lecture renouvelle, et le compte est revu"""
        for essai in (1, 2):
            actuel = self.proprietaire()
            if actuel is None:
                return None
            if compte and actuel != compte:
                raise AutreCompte
            compte, etat = actuel, getattr(f.api, "request_state", None)
            avant = getattr(etat, "active", False)
            if etat is not None:
                etat.active = True
            try:
                reponse = f.api.post_response(*chemin, postdata=donnees)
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

    def demander(self, *chemin, **options):
        """Reponse JSON ; {} si elle est vide, None si la demande a echoue"""
        try:
            f = self.fournisseur()
            reponse = f and f.api.get_response(*chemin, **options)
            if not reponse:
                return None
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
        """Apres un arret recu par Trakt : « a suivre », vus et positions relus, puis rangees rechargees. TMDb Helper le fait
        apres ses propres envois ; ici, par le meme chemin. S'il a change, les rangees sont au moins rechargees"""
        try:
            f = self.fournisseur()               # rend aussi les modules de TMDb Helper accessibles
            from tmdbhelper.lib.monitor.playback_refresh import PlaybackRefreshFactory
            from tmdbhelper.lib.sync.datasync import SyncData
            # le registre de ce service, donc son client Trakt : un autre ecrirait les en-tetes au journal, jeton compris
            PlaybackRefreshFactory(f, SyncData(registry=self.registre)).refresh(sync=vu)
        except Exception as e:
            import xbmcgui
            self.signaler("mise a jour des rangees", e)
            xbmcgui.Window(10000).setProperty("TMDbHelper.Widgets.Reload", str(time.time()))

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
