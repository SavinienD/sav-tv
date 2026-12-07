# Vie privée : ce qui reste chez vous

En bref : **Sav TV n'a pas de compte Sav TV, pas de serveur central, pas de statistiques d'utilisation.** Rien n'est envoyé à l'auteur de Sav TV. Vos réglages, vos comptes et vos vidéos restent sur **votre** PC.

## Ce qui reste sur le PC

Tout est rangé dans `C:\ProgramData\SavTV` (le programme lui-même est dans `C:\Program Files\Sav TV`) :

| Quoi | Où | Remarque |
|---|---|---|
| Réglages du foyer : nom, langue, pays, chaînes YouTube et Twitch suivies, favoris musique | `profil.json` | |
| Connexion Twitch (jeton) | `accounts\jetons.json` | Accès limité au système et aux administrateurs ; jamais envoyé à la télé |
| Vos vidéos | là où vous les avez rangées | Sav TV les lit, ne les déplace pas et **ne les supprime jamais**, même à la désinstallation |
| Bibliothèque de vidéos (Jellyfin) : index, affiches, compte local « savtv » à mot de passe aléatoire | `jellyfin\` | Jellyfin n'écoute que le PC lui-même ; l'accès à distance est coupé |
| Installation sur les télés : certificat Samsung, clés et phrase de passe LG, réglages Android | `tvsetup\` | Les secrets LG sont chiffrés par Windows pour ce PC : un autre PC ne peut pas les lire |
| Télés qui utilisent Sav TV (adresse, type d'appareil, dernière visite) | `tvs_seen.json` | Affiché dans la carte « Télés qui utilisent Sav TV » |
| Journaux (pour le dépannage) | `logs\`, `updates\update.log`, `tv-relais\relay.log` | Restent sur le PC |

Les dossiers de Sav TV sont en lecture seule pour les comptes Windows ordinaires : seuls le système et les administrateurs peuvent les modifier.

À la désinstallation, Windows demande s'il faut **garder les réglages** (dossiers de vidéos, comptes, bibliothèque) pour une future réinstallation. Si vous répondez Non, `C:\ProgramData\SavTV` est supprimé. Vos fichiers vidéo, eux, ne sont jamais touchés.

## Qui peut parler au PC

- **Seulement les appareils de la maison.** L'installeur ouvre le pare-feu de Windows pour le **réseau local uniquement** : le port 8899 (la télé charge l'appli et les vidéos) et la découverte du PC (ports 5353 et 1900, pour que la télé trouve le PC sous le nom `savtv.local`). Depuis Internet, rien n'est ouvert.
- **La page Sav TV du PC** (vidéos, télés, mises à jour) ne répond qu'au PC lui-même, pas à la télé ni aux autres appareils. Les réglages du foyer (comptes, chaînes suivies) sont, eux, aussi modifiables depuis la télé, dans « Mon foyer ».
- Sur le réseau de la maison, le PC se présente comme « Sav TV » et indique son nom de PC et sa version, pour que les télés le reconnaissent.

## Ce qui sort sur Internet (et pourquoi)

Sav TV va chercher sur Internet ce que vous regardez, comme le ferait une appli de télé. Ces échanges partent du PC (ou de la télé) vers les services ci-dessous ; **aucun ne passe par un serveur de Sav TV** :

| Service contacté | Pourquoi |
|---|---|
| YouTube, Twitch | Les vidéos, les directs, les recherches. La télé contacte aussi Twitch directement pour certaines listes. |
| Chaînes gratuites, replay (Arte, France TV…), guide des programmes | Les flux des chaînes et les programmes |
| Deezer, YouTube Music, JustWatch | Les tops musique et le catalogue de films et séries gratuits |
| Open-Meteo | La météo de l'accueil (position fixe, aucune localisation envoyée) |
| Fournisseurs d'informations de films utilisés par Jellyfin | Les affiches et résumés de vos vidéos, retrouvés à partir de leur titre |
| GitHub (page des versions de Sav TV) | Vérifier et télécharger les mises à jour (au démarrage du PC, puis une fois par jour) |
| LG (developer.lge.com) | **Télés LG seulement** : prolonger chaque jour le mode développeur, avec le jeton de la télé |
| Samsung (compte Samsung) | **Samsung de 2023 et plus seulement**, à l'installation : Samsung fournit un certificat pour l'identifiant de **votre** télé, après connexion à votre compte Samsung |

Pour les comptes :

- **Twitch** : la connexion se fait avec un code à taper sur le site de Twitch (`twitch.tv/activate`). Sav TV ne voit jamais votre mot de passe ; le jeton reçu reste sur le PC.
- **YouTube** : pas de connexion à un compte Google. Les chaînes s'ajoutent par leur nom, ou en important le fichier d'abonnements de Google Takeout, lu sur le PC.
- **Samsung, LG** : vous tapez vos identifiants sur la page de Samsung, ou dans l'appli Developer Mode de LG sur la télé, pas dans Sav TV.

## Vérifier par vous-même

Le code de Sav TV est public, dans ce dépôt. Les adresses contactées sont dans `server/` (serveur de la télé), `pc/savtv_update/` (mises à jour) et `tvsetup/` (installation sur les télés).
