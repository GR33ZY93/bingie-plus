# Bingie Plus (beta)

**[Français plus bas](#français)**

A modified version of [Bingie](https://github.com/matke-84/skin.bingie), the Netflix-style Kodi skin by **matke**. It is based on version 2.0.2 (January 2026). It also builds on the work of several other people: see [Credits and thanks](#credits-and-thanks). This is an independent version: please do not report its problems to matke or to them.

> **Beta.** It runs on the author's two devices, but the Trakt part was rewritten very recently. Back up your Kodi before trying it.

**Tested on Kodi 21 and Kodi 22:**

| | Android TV | LibreELEC | macOS |
|---|---|---|---|
| Kodi 21.3 | everyday use | not tested | installation and update |
| Kodi 22.0 RC2 | not tested | everyday use | installation and update |

Not tested on Windows. Kodi 20 and older are not supported.

**Made with AI assistance:** an AI assistant (Claude) writes most of the code of this version, and ChatGPT reviewed it to find defects. The author decides what goes in and uses the result on their own devices.

![Home screen](images/home.jpg)

## What is different

- **Original TMDb Helper.** The skin works with the unmodified TMDb Helper by jurialmunkey instead of a separate copy.
- **One Trakt connection is enough.** Trakt limits how many apps a free account can connect. Here, lists, watched titles and ratings all go through TMDb Helper's own connection, so the skin takes one connection instead of two. Other add-ons with their own Trakt connection still count separately. The Trakt add-on is not required; if it is active and connected, Bingie Plus leaves to it each type (movies, episodes) that it is set to send, and asks before taking over. Nothing you watch is added to your history or progress before you say yes to the question asked once. Trakt can still see which titles you open or play: Bingie Plus looks them up there for ratings, insights, short films and end-credits scenes, whatever your answer. Ratings are sent when you give them. **The companion service of Bingie Plus also accesses your Trakt account:** it reads which account is connected and whether it is VIP, your lists, ratings and personal scores, your history and playback positions, and sends what you watch and rate once you have agreed.
- **Bingie Plus Features**, a companion add-on. Audio and subtitle languages remembered for each show, a short rewind after a long pause, a pause menu, a notice when a film has a scene after the credits, an episode list during playback. All its settings are on one page of the skin settings, “Bingie Plus features”. Each feature can be turned off there, except the episode list.
- **Trakt insights on the info pages.** For Trakt VIP members, a personal score calculated by Trakt; for every connected account, what Trakt members liked and disliked. See [Trakt insights](#trakt-insights).
- **Info pages.** Release date for your country, in the date format of your Kodi region, in red when a film is not yet in cinemas or a series has not started, a number of seasons that leaves out those only announced, filler episodes of anime, a list of seasons next to the episodes, the IMDb rating of each episode, season and series premieres and finales. If you wish, where to watch a title instead of its studio. To flag filler episodes, the anime you watch is looked up on Tenrai and, if needed, animefillerlist.com (on by default, can be turned off).
- **Skip intro (off by default).** A button to skip intros and recaps, or a skip without asking, with timings from [TheIntroDB](https://theintrodb.org). When you turn it on, the show, season, episode number and length of the video are sent to theintrodb.org.
- **Its own identifier.** It installs next to matke's Bingie without replacing it, and can copy your home screen, your skin settings, and the settings and players of TMDb Bingie Helper on first start. Keep the old skin and TMDb Bingie Helper installed until then. What you have already set in TMDb Helper is kept. Not copied: API keys, accounts, and the automatic library update. Remember to enter your keys in TMDb Helper.
- **Faster start on slow devices (off by default, experimental).** See [Experimental: faster start](#experimental-faster-start).
- **Many bug fixes** in the skin and in the three helper add-ons.

## Experimental: faster start

On a slow device, the home screen can stay empty for a long time while Kodi loads every row. With “Show the rows of last time at startup”, Bingie Plus first shows the rows as they were last time, then replaces them with the up-to-date ones.

On a Mac slowed down to imitate a slow box, with ten rows, the first row appeared after about 10 seconds instead of about 40. The up-to-date rows do not arrive sooner: you only wait less in front of an empty screen.

- Bingie Plus offers it once after the installation, and once more after three slow starts in a row. You can turn it on or off on the “Bingie Plus features” page.
- Until the up-to-date rows arrive, something you have just watched may still be there, and titles open slowly.
- The first start after turning it on is not faster: the copies have to be made first.
- It covers the spotlight and the home rows that come from TMDb Helper, except random lists.
- The copies stay on your device and are deleted when you turn the option off.

It is not useful on a fast device. If you try it on a slow one, please say in an issue which device it is and whether it helps.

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

**Later updates of TMDb Helper**

On Kodi 22 too, **Any repositories** lets you receive the newest TMDb Helper (6.22.8 or later) from jurialmunkey's own repository.

**“The dependency on resource.images.studios.coloured… could not be satisfied”**

Kodi has not loaded its own repository yet. In Add-ons > Install from repository, open the context menu of **Kodi Add-on repository**, choose **Check for updates**, wait a minute, then try step 4 again.

## Known limits

- Sending watched titles to Trakt is new. Check your Trakt history from time to time.
- Made for a TV and a remote control: it is hard to use on a touch screen.
- Live TV and recordings are not sent to Trakt. For a file holding several episodes, only the episode you started is sent.
- If you installed an earlier beta while the Trakt add-on was present without an account, sending to Trakt may have been turned on without asking you. Please check “Bingie Plus features” in the skin settings.
- Thai and Indic scripts are not displayed with the default font.
- The Spanish, Chinese, Italian and Portuguese texts added in this version have not been proofread. The texts of the Bingie Plus Features add-on exist only in English and French.

## Fonts

The default font, Bingie Sans, is a modified version of [Onest](https://github.com/simpals/onest), completed with [Inter](https://github.com/rsms/inter), both under the SIL Open Font License. Its Chinese, Japanese and Korean characters come from Droid Sans Fallback (Apache License 2.0), and many symbols from [DejaVu Sans](https://dejavu-fonts.github.io) (free license), the two fonts behind Kodi's own.

Netflix Sans is a proprietary font and **is not included**. If you already have the right to use its files, put them into the `media/Fonts` folder of your Kodi data, named `netflix-sans-bold.ttf`, `netflix-sans-medium.ttf` and `netflix-sans-light.ttf`. If the skin still uses its default font, Bingie Plus then selects it once, at the next start; otherwise, choose “Netflix Sans” yourself. You can change the font at any time in Settings > Interface > Skin > Fonts.

## Credits and thanks

This skin exists thanks to the work of many people.

**Code and ideas reused here**

- **cartman.dos**: creator of the original [BINGIE](https://github.com/cartmandos/BINGIE) skin (2018) and of [Bingie Helper](https://github.com/cartmandos/script.bingie.helper).
- **marcelveldt**: [Titan](https://github.com/kodi-community-addons/skin.titan), the skin BINGIE was built on, and the [Skin Helper Service](https://github.com/kodi-community-addons/script.skin.helper.service) and [Skin Helper Widgets](https://github.com/kodi-community-addons/script.skin.helper.widgets), where most of the code of Bingie Toolbox and Bingie Widgets comes from.
- **matke**: today's [Bingie](https://github.com/matke-84/skin.bingie), Bingie Toolbox and Bingie Widgets, the direct base of this version.
- **wabisabi926** (Simplified Chinese), **ArteInverso** (Spanish), **Haagel-FR** (French), **rgponce** (Brazilian Portuguese) and **MrMerlino** (Italian): translations of Bingie.
- **Unrefundable**: Deflix, for the large rank numbers in “Top” rows and the “Episodes” button on episode pages. Also for the idea of a skip intro button, shared with **im85288**, author of Up Next.
- **MoBluey**: [their version of Titan Bingie Mod](https://github.com/MoBluey/skin.titan.bingie.mod), for the delayed search and the images loaded in the background. **AchillesPunks**: the original [Titan Bingie Mod](https://github.com/AchillesPunks/skin.titan.bingie.mod).
- **glasgowm148**: [their version of Bingie](https://github.com/glasgowm148/skin.bingie), for many condition fixes and the audio badges of Kodi 22. Also for the recent searches and the list of seasons.
- **lynxstrike** and **Team Kodi**: the coloured studio icons.
- **rsms** ([Inter](https://github.com/rsms/inter)), and the authors of **Onest**, **DejaVu Sans** and **Droid Sans Fallback**: the fonts behind Bingie Sans.
- **Team Kodi**: [Estuary](https://github.com/xbmc/xbmc/tree/master/addons/skin.estuary), for the structure of the game menu, player controls, radio text and TV provider windows.

**Add-ons this skin relies on**

- **jurialmunkey** and contributors: [TMDb Helper](https://github.com/jurialmunkey/plugin.video.themoviedb.helper) and its Trakt and MDBList modules. Lists, artwork, ratings and the Trakt connection all come from there. Also for the season finale label.
- **MikeSiLVO** and the earlier authors: [Skin Shortcuts](https://github.com/MikeSiLVO/script.skinshortcuts). Also for the idea of announcing a scene after the credits.
- **phil65**, **sualfred**, **xulek** and **finkleandeinhorn**: AutoCompletion.
- **Razzeee** and **Trakt**: the [Trakt add-on](https://github.com/razzeee/script.trakt), the model for how watched titles and ratings are handled here. Its code is not included.

**Data**

- [Trakt](https://trakt.tv), [TMDb](https://www.themoviedb.org), [MDBList](https://mdblist.com), [JustWatch](https://www.justwatch.com) (where to watch, through TMDb), [Anime Filler List](https://www.animefillerlist.com), [TheIntroDB](https://theintrodb.org) and its contributors, Tenrai and [Fribb's anime lists](https://github.com/Fribb/anime-lists).

And **Team Kodi**, for Kodi itself. If someone is missing from this list, please open an issue: it will be corrected.

## Licences

- Skin, Bingie Toolbox, Bingie Widgets: GPL v2, original work by matke and the earlier authors named in each add-on.
- Bingie Helper: GPL v3.
- Bingie Plus Features: GPL v3 or later.
- Parts adapted from Kodi's Estuary skin: CC BY-SA 4.0 and GPL v2.
- Studio logos: CC BY-SA 3.0 US. The logos remain trademarks of their owners.

The files in this repository were modified by GR33ZY in December 2026. The complete source of each add-on is in its folder.

Not affiliated with, or endorsed by, Netflix, Trakt, TMDb, Team Kodi, matke or jurialmunkey. This skin provides no video.

---

## Français

Version modifiée de [Bingie](https://github.com/matke-84/skin.bingie), l'habillage Kodi à la présentation Netflix de **matke**. Elle part de la version 2.0.2 (janvier 2026). Elle s'appuie aussi sur le travail de plusieurs autres personnes : voir [Remerciements](#remerciements). Cette version est indépendante : merci de ne leur signaler aucun de ses défauts.

> **Bêta.** Elle tourne sur les deux appareils de l'auteur, mais la partie Trakt vient d'être réécrite. Sauvegardez votre Kodi avant de l'essayer.

**Testé sur Kodi 21 et Kodi 22 :**

| | Android TV | LibreELEC | macOS |
|---|---|---|---|
| Kodi 21.3 | usage quotidien | pas testé | installation et mise à jour |
| Kodi 22.0 RC2 | pas testé | usage quotidien | installation et mise à jour |

Pas testé sous Windows. Kodi 20 et les versions plus anciennes ne sont pas prises en charge.

**Fait avec l'aide de l'IA :** un assistant IA (Claude) écrit la plus grande partie du code de cette version, et ChatGPT l'a relu pour y trouver des défauts. L'auteur décide de ce qui y entre et l'utilise sur ses propres appareils.

### Ce qui change

- **TMDb Helper d'origine**, non modifié, à la place d'une copie séparée.
- **Une seule connexion Trakt suffit.** Trakt limite le nombre d'applications qu'un compte gratuit peut relier. Ici, les listes, les visionnages et les notes passent tous par la connexion de TMDb Helper : le skin prend donc une connexion au lieu de deux. Les autres extensions qui ont leur propre connexion Trakt comptent toujours à part. L'extension Trakt n'est pas nécessaire ; si elle est active et connectée, Bingie Plus lui laisse les genres (films, épisodes) qu'elle est réglée pour envoyer, et demande avant de prendre le relais. Rien de ce que vous regardez n'entre dans votre historique ni votre progression avant votre accord, demandé une fois. Trakt peut quand même voir les titres que vous ouvrez ou lancez : Bingie Plus les y cherche pour les notes, les analyses, les courts métrages et les scènes de fin, quelle que soit votre réponse. Les notes partent quand vous les donnez. **Le service de Bingie Plus accède aussi à votre compte Trakt :** il lit quel compte est connecté et s'il est VIP, vos listes, vos notes et vos scores personnels, votre historique et vos positions de lecture, et envoie ce que vous regardez et notez une fois votre accord donné.
- **Bingie Plus Features**, une extension compagnon : langues retenues pour chaque série, petit retour en arrière après une longue pause, menu de pause, annonce d'une scène après le générique, liste des épisodes pendant la lecture. Tous ses réglages sont sur une page des réglages du skin, « Bingie Plus features ». Chaque fonction peut y être éteinte, sauf la liste des épisodes.
- **Analyses Trakt sur les fiches.** Pour les membres Trakt VIP, un score personnel calculé par Trakt ; pour tout compte connecté, ce que les membres de Trakt ont aimé ou non. Voir [Analyses Trakt](#analyses-trakt).
- **Fiches :** date de sortie dans votre pays, au format de date de votre région Kodi, en rouge quand un film n'est pas encore en salles ou qu'une série n'a pas commencé, un nombre de saisons sans celles qui sont seulement annoncées, épisodes hors histoire des animes, liste des saisons à côté des épisodes, note IMDb de chaque épisode, débuts et fins de saison ou de série. Si vous le souhaitez, où regarder un titre au lieu de son studio. Pour signaler les épisodes hors histoire, l'anime que vous regardez est recherché sur Tenrai et, au besoin, sur animefillerlist.com (allumé d'origine, peut être éteint).
- **Passer l'intro (éteint d'origine) :** un bouton pour passer les génériques de début et les résumés, ou un saut sans demander, avec les minutages de [TheIntroDB](https://theintrodb.org). Si vous l'allumez, la série, la saison, le numéro de l'épisode et la durée de la vidéo sont envoyés à theintrodb.org.
- **Son propre identifiant :** il s'installe à côté du Bingie de matke sans le remplacer, et peut reprendre au premier démarrage votre accueil, les réglages du skin, ainsi que les réglages et les lecteurs de TMDb Bingie Helper. Gardez l'ancien skin et TMDb Bingie Helper installés jusque-là. Ce que vous avez déjà réglé dans TMDb Helper est gardé. Ne sont pas copiés : les clés API, les comptes et la mise à jour automatique de la bibliothèque. Pensez à saisir vos clés dans TMDb Helper.
- **Démarrage plus rapide sur les appareils lents (éteint d'origine, expérimental) :** voir [Expérimental : démarrage plus rapide](#expérimental--démarrage-plus-rapide).
- **De nombreuses corrections** dans le skin et ses trois extensions.

### Expérimental : démarrage plus rapide

Sur un appareil lent, l'accueil peut rester vide longtemps pendant que Kodi charge chaque rangée. Avec « Montrer les rangées de la dernière fois au démarrage », Bingie Plus montre d'abord les rangées telles qu'elles étaient la dernière fois, puis les remplace par celles à jour.

Sur un Mac ralenti pour imiter une box lente, avec dix rangées, la première rangée est apparue au bout d'environ 10 secondes au lieu d'environ 40. Les rangées à jour n'arrivent pas plus tôt : on attend seulement moins devant un écran vide.

- Bingie Plus le propose une fois après l'installation, puis une dernière fois après trois démarrages lents de suite. L'option s'allume et s'éteint sur la page « Bingie Plus features ».
- Jusqu'à l'arrivée des rangées à jour, un titre tout juste vu peut encore être là, et les fiches s'ouvrent lentement.
- Le premier démarrage après l'avoir allumée n'est pas plus rapide : il faut d'abord faire les copies.
- Elle concerne le bandeau et les rangées de l'accueil qui viennent de TMDb Helper, sauf les listes tirées au hasard.
- Les copies restent sur votre appareil et sont effacées quand vous éteignez l'option.

Elle ne sert à rien sur un appareil rapide. Si vous l'essayez sur un appareil lent, dites dans un ticket lequel et si cela aide.

### Analyses Trakt

Les films et les séries ont un écran « Trakt VIP » sur leur fiche. Les saisons et les épisodes montrent les analyses de leur série. Il faut un compte Trakt connecté.

**Pour les membres VIP de Trakt : votre score personnel**

- **Match :** à quel point un titre sorti correspond à vos goûts, en pourcentage et sur cinq niveaux.
- **Hype :** la même chose pour un titre à venir.
- **Dans vos goûts :** les genres et les thèmes que vous partagez avec le titre.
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

**Mises à jour suivantes de TMDb Helper**

Sous Kodi 22 aussi, **N'importe quel dépôt** permet de recevoir la dernière version de TMDb Helper (6.22.8 ou plus) depuis le dépôt de jurialmunkey.

**« The dependency on resource.images.studios.coloured… could not be satisfied »**

Kodi n'a pas encore chargé son propre dépôt. Dans Extensions > Installer depuis un dépôt, ouvrez le menu contextuel de **Kodi Add-on repository**, choisissez la recherche de mises à jour, attendez une minute, puis refaites l'étape 4.

### Limites connues

- L'envoi des visionnages à Trakt est récent : vérifiez votre historique de temps en temps.
- Fait pour une télévision et une télécommande : peu pratique sur un écran tactile.
- La télévision en direct et les enregistrements ne sont pas envoyés à Trakt. Pour un fichier à plusieurs épisodes, seul l'épisode lancé est envoyé.
- Si vous avez installé une bêta précédente alors que l'extension Trakt était présente sans compte, l'envoi à Trakt a pu s'allumer sans vous le demander. Vérifiez « Bingie Plus features » dans les réglages du skin.
- Le thaï et les écritures indiennes ne s'affichent pas avec la police par défaut.
- Les textes espagnols, chinois, italiens et portugais ajoutés n'ont pas été relus. Les textes de l'extension Bingie Plus Features n'existent qu'en anglais et en français.

### Remerciements

Ce skin existe grâce au travail de beaucoup de monde.

**Code et idées repris ici**

- **cartman.dos** : créateur du skin [BINGIE](https://github.com/cartmandos/BINGIE) d'origine (2018) et de Bingie Helper.
- **marcelveldt** : [Titan](https://github.com/kodi-community-addons/skin.titan), le skin dont BINGIE est parti, ainsi que [Skin Helper Service](https://github.com/kodi-community-addons/script.skin.helper.service) et [Skin Helper Widgets](https://github.com/kodi-community-addons/script.skin.helper.widgets), d'où vient l'essentiel du code de Bingie Toolbox et de Bingie Widgets.
- **matke** : le [Bingie](https://github.com/matke-84/skin.bingie) d'aujourd'hui, Bingie Toolbox et Bingie Widgets, la base directe de cette version.
- **wabisabi926** (chinois simplifié), **ArteInverso** (espagnol), **Haagel-FR** (français), **rgponce** (portugais du Brésil) et **MrMerlino** (italien) : traductions de Bingie.
- **Unrefundable** : Deflix, pour les grands numéros des rangées « Top » et le bouton « Episodes » des fiches d'épisode. Aussi pour l'idée du bouton qui passe l'intro, partagée avec **im85288**, auteur d'Up Next.
- **MoBluey** : [sa version de Titan Bingie Mod](https://github.com/MoBluey/skin.titan.bingie.mod), pour la recherche différée et les images chargées en arrière-plan. **AchillesPunks** : le [Titan Bingie Mod](https://github.com/AchillesPunks/skin.titan.bingie.mod) d'origine.
- **glasgowm148** : [sa version de Bingie](https://github.com/glasgowm148/skin.bingie), pour de nombreuses conditions réparées et les badges audio de Kodi 22. Aussi pour les recherches récentes et la liste des saisons.
- **lynxstrike** et **Team Kodi** : les logos de studios en couleur.
- **rsms** (Inter) et les auteurs d'**Onest**, de **DejaVu Sans** et de **Droid Sans Fallback** : les polices à l'origine de Bingie Sans.
- **Team Kodi** : Estuary, pour la structure des fenêtres du menu de jeu, des commandes de lecture, du texte radio et des fournisseurs TV.

**Extensions dont ce skin dépend**

- **jurialmunkey** et ses contributeurs : [TMDb Helper](https://github.com/jurialmunkey/plugin.video.themoviedb.helper) et ses modules Trakt et MDBList. Les listes, les images, les notes et la connexion Trakt viennent de là. Aussi pour l'étiquette de fin de saison.
- **MikeSiLVO** et les auteurs précédents : Skin Shortcuts. Aussi pour l'idée de signaler une scène après le générique.
- **phil65**, **sualfred**, **xulek** et **finkleandeinhorn** : AutoCompletion.
- **Razzeee** et **Trakt** : l'extension Trakt, modèle suivi ici pour les visionnages et les notes. Son code n'est pas inclus.

**Données :** Trakt, TMDb, MDBList, JustWatch (où regarder, par TMDb), Anime Filler List, [TheIntroDB](https://theintrodb.org) et ses contributeurs, Tenrai et les listes d'animes de Fribb.

Et **Team Kodi**, pour Kodi lui-même. S'il manque quelqu'un, ouvrez un ticket : ce sera corrigé.

### Polices

La police par défaut, Bingie Sans, est une version modifiée d'Onest, complétée par Inter. Ses caractères chinois, japonais et coréens viennent de Droid Sans Fallback, et beaucoup de symboles de DejaVu Sans, les deux polices de celle de Kodi. Toutes sont sous licence libre.

Netflix Sans est une police protégée : elle **n'est pas fournie**. Si vous avez déjà le droit d'utiliser ses fichiers, placez-les dans le dossier `media/Fonts` des données de Kodi, sous les noms `netflix-sans-bold.ttf`, `netflix-sans-medium.ttf` et `netflix-sans-light.ttf`. Si le skin utilise encore sa police par défaut, Bingie Plus la choisit alors une fois, au démarrage suivant ; sinon, choisissez « Netflix Sans » vous-même. La police se change à tout moment dans Paramètres > Interface > Habillage > Polices.
