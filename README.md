# Bingie Plus (beta)

**[Français plus bas](#français)**

A modified version of [Bingie](https://github.com/matke-84/skin.bingie), the Netflix-style Kodi skin by **matke**. All credit for the original skin and its helper add-ons goes to him. This is an independent version: please do not report its problems to matke.

> **Beta.** It runs on the author's two devices, but the Trakt part was rewritten very recently. Back up your Kodi before trying it.

![Home screen](images/home.jpg)

## What is different

- **Original TMDb Helper.** The skin works with the unmodified TMDb Helper by jurialmunkey instead of a separate copy.
- **One Trakt connection.** Watched titles and ratings go through TMDb Helper's own connection. The Trakt add-on is not required; if it is active and connected, Bingie Plus leaves the job to it. Nothing is sent to Trakt before you say yes to the question asked once.
- **Playback companion.** Audio and subtitle languages remembered for each show, a short rewind after a long pause, a pause menu, an episode list during playback. Each feature has its own switch.
- **Trakt insights** on the info pages, including your personal match score (see below).
- **Info pages.** Release date for your country, filler episodes of anime.
- **Its own identifier.** It installs next to matke's Bingie without replacing it, and can copy your home screen and settings on first start.
- **Many bug fixes** in the skin and in the three helper add-ons.

## Trakt insights

Movies and shows have a “Trakt VIP” screen on their info page. Seasons and episodes show the insights of their show. A connected Trakt account is needed.

**For Trakt VIP members: your personal score**

- **Match:** how well a released title fits your taste, in percent and on five levels, from “Not for you” to “Top pick”.
- **Hype:** the same for a title that is not out yet, from “Not for you” to “Can't wait”.
- **Fits your taste:** the genres and themes you share with the title.
- The score replaces the public “% Match” on the home screen and on the info page.

**For every connected account: what Trakt members think**

- What they liked and disliked, as summed up by Trakt.
- How the ratings are spread, and comments from members.
- The number of viewers, lists and favorites.

The screen, the match line and the personal “% Match” can each be turned off in the skin settings. Trakt does not document the personal score for other apps: it may stop working one day, and the rest would stay. The “Because you liked” titles and the community summary of trakt.tv are not available to other apps.

## Installation

**Kodi 22**

Everything is done from Kodi:

1. Settings > System > Add-ons: turn on **Unknown sources**.
2. Settings > File manager > **Add source**. Enter `https://gr33zy93.github.io/bingie-plus/` and name it `Bingie Plus`.
3. Add-ons > **Install from zip file** > Bingie Plus > `repository.bingie.plus-1.0.0.zip`.
4. **Install from repository** > Bingie Plus Repository > Look and feel > Skin > **Bingie Plus**.

You can also [download the zip file](https://github.com/GR33ZY93/bingie-plus/raw/main/repository.bingie.plus-1.0.0.zip) and skip step 2.

**Kodi 21**

The official Kodi 21 repository only has an older TMDb Helper. Before step 4, set Settings > System > Add-ons > **Update official add-ons from** to **Any repositories**. You can set it back once the skin is installed.

## Known limits

- Sending watched titles to Trakt is new. Check your Trakt history from time to time.
- Live TV and files holding several episodes are not sent to Trakt.
- Thai and Indic scripts are not displayed with the default font.
- The Spanish and Chinese texts added in this version have not been proofread.

## Fonts

The default font is [Inter](https://github.com/rsms/inter), under the SIL Open Font License. Netflix Sans is a proprietary font and **is not included**. Its entry remains in Settings > Interface > Skin > Fonts for people who already have the right to use the files: they go into the `media/Fonts` folder of your Kodi data, named `netflix-sans-bold.ttf`, `netflix-sans-medium.ttf` and `netflix-sans-light.ttf`.

## Licences

- Skin, Bingie Toolbox, Bingie Widgets: GPL v2, original work by matke and the earlier authors named in each add-on.
- Bingie Helper: GPL v3.
- Bingie Playback Companion: GPL v3 or later.
- Studio logos: CC BY-SA 3.0 US. The logos remain trademarks of their owners.

The files in this repository were modified by GR33ZY in December 2026. The complete source of each add-on is in its folder.

Not affiliated with, or endorsed by, Netflix, Trakt, TMDb, Team Kodi, matke or jurialmunkey. This skin provides no video.

---

## Français

Version modifiée de [Bingie](https://github.com/matke-84/skin.bingie), l'habillage Kodi à la présentation Netflix de **matke**. Tout le mérite du skin d'origine et de ses extensions lui revient. Cette version est indépendante : merci de ne pas lui signaler ses défauts.

> **Bêta.** Elle tourne sur les deux appareils de l'auteur, mais la partie Trakt vient d'être réécrite. Sauvegardez votre Kodi avant de l'essayer.

### Ce qui change

- **TMDb Helper d'origine**, non modifié, à la place d'une copie séparée.
- **Une seule connexion Trakt.** Les visionnages et les notes passent par celle de TMDb Helper. L'extension Trakt n'est pas nécessaire ; si elle est active et connectée, Bingie Plus lui laisse ce travail. Rien n'est envoyé à Trakt avant votre accord, demandé une fois.
- **Pendant la lecture :** langues retenues pour chaque série, petit retour en arrière après une longue pause, menu de pause, liste des épisodes. Chaque fonction a son interrupteur.
- **Analyses Trakt** sur les fiches, avec votre score personnel (voir plus bas).
- **Fiches :** date de sortie dans votre pays, épisodes hors histoire des animes.
- **Son propre identifiant :** il s'installe à côté du Bingie de matke sans le remplacer, et peut reprendre votre accueil et vos réglages au premier démarrage.
- **De nombreuses corrections** dans le skin et ses trois extensions.

### Analyses Trakt

Les films et les séries ont un écran « Trakt VIP » sur leur fiche. Les saisons et les épisodes montrent les analyses de leur série. Il faut un compte Trakt connecté.

**Pour les membres VIP de Trakt : votre score personnel**

- **Match :** à quel point un titre sorti correspond à vos goûts, en pourcentage et sur cinq niveaux.
- **Hype :** la même chose pour un titre à venir.
- **Dans tes goûts :** les genres et les thèmes que vous partagez avec le titre.
- Ce score remplace le « % Match » du public sur l'accueil et sur la fiche.

**Pour tous les comptes connectés : l'avis des membres**

- Ce qu'ils ont aimé et moins aimé, résumé par Trakt.
- La répartition des notes et des commentaires de membres.
- Le nombre de spectateurs, de listes et de favoris.

L'écran, la ligne de correspondance et le « % Match » personnel se coupent séparément dans les réglages du skin. Trakt ne documente pas le score personnel pour les autres applications : il peut cesser de marcher un jour, le reste resterait. Les titres « Parce que vous avez aimé » et le résumé de la communauté de trakt.tv ne sont pas accessibles aux autres applications.

### Installation

**Kodi 22**

Tout se fait depuis Kodi :

1. Paramètres > Système > Extensions : activez **Sources inconnues**.
2. Paramètres > Gestionnaire de fichiers > **Ajouter une source**. Saisissez `https://gr33zy93.github.io/bingie-plus/` et nommez-la `Bingie Plus`.
3. Extensions > **Installer depuis un fichier zip** > Bingie Plus > `repository.bingie.plus-1.0.0.zip`.
4. **Installer depuis un dépôt** > Bingie Plus Repository > Apparence > Habillage > **Bingie Plus**.

Vous pouvez aussi [télécharger le fichier zip](https://github.com/GR33ZY93/bingie-plus/raw/main/repository.bingie.plus-1.0.0.zip) et sauter l'étape 2.

**Kodi 21**

Le dépôt officiel de Kodi 21 n'a qu'un TMDb Helper plus ancien. Avant l'étape 4, réglez la mise à jour des extensions officielles sur **N'importe quel dépôt** (Paramètres > Système > Extensions). Vous pourrez revenir en arrière une fois le skin installé.

### Limites connues

- L'envoi des visionnages à Trakt est récent : vérifiez votre historique de temps en temps.
- La télévision en direct et les fichiers à plusieurs épisodes ne sont pas envoyés à Trakt.
- Le thaï et les écritures indiennes ne s'affichent pas avec la police par défaut.
- Les textes espagnols et chinois ajoutés n'ont pas été relus.

### Polices

La police par défaut est Inter, sous licence libre. Netflix Sans est une police protégée : elle **n'est pas fournie**. Son choix reste dans les réglages pour ceux qui ont déjà le droit d'utiliser les fichiers, à placer dans le dossier `media/Fonts` des données de Kodi.
