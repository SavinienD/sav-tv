# Journal des versions

## 1.9.19

- Mises à jour : un PC dont Windows ne connaît pas encore le certificat de GitHub ne reste plus bloqué sur « certificate verify failed » ; Sav TV utilise alors ses propres certificats.

## 1.9.18

- Twitch sur la télé : un serveur Twitch qui ne répond plus ne fait plus sauter l'image à répétition (nouvelle adresse demandée après 2 échecs, au lieu de rejouer la même).
- Le démarrage automatique de Sav TV ne relance plus l'appli pendant un live quand la télé change d'adresse sur le réseau ou se reconnecte.
- Installeur complet par-dessus une installation existante : il ne s'arrête plus à mi-chemin (fichier de service verrouillé) en laissant Python vide.
## 1.9.17

- Sous-titres réglables comme sur Netflix (Réglages › Sous-titres, ou pendant la lecture dans « Audio et sous-titres ») : taille, couleur du texte (blanc, jaune, cyan, vert, rose), fond (aucun, ombré, noir opaque), police grasse, et 4 préréglages dont « Jaune sur noir ». Valable pour les films, séries et YouTube ; le choix est gardé même après une réinstallation.

## 1.9.16

- Après une mise à jour, les télés Android installées reçoivent bien la nouvelle appli (la remise à niveau des télés ne se lançait pas sur un PC installé).

## 1.9.15

- Films & séries : bouton « Supprimer de la vidéothèque » dans la fiche d'un film ou d'une série de Ma vidéothèque. Le fichier est effacé du PC, le titre disparaît de la télé et il n'est pas retéléchargé tout seul.

## 1.9.14

- Mises à jour : elles n'échouent plus quand l'appli Films & séries est ouverte pendant l'installation (le dossier de l'appli restait vide et Sav TV ne démarrait plus).

## 1.9.13

- Mises à jour : Sav TV vérifie toutes les heures (au lieu d'une fois par jour) et réessaie 15 min plus tard si Internet ne répond pas. Il n'installe jamais pendant un film, une vidéo YouTube ou un live Twitch : il attend la fin.
- Sur la télé, l'appli se recharge toute seule après une mise à jour, dès qu'on revient sur les menus (jamais pendant une lecture).
- Films gratuits (Arte, france.tv, YouTube, Internet Archive) : la fiche montre chaque étape (recherche, préparation, téléchargement avec %, vitesse et temps restant, ajout à la vidéothèque) et des erreurs claires.
- Sur la télé, une rangée « Téléchargements en cours » apparaît tout de suite ; on peut regarder le film pendant qu'il se télécharge, puis la lecture continue dans Ma vidéothèque.
- Nouveau raccourci « Installer Sav TV sur une télé » (Bureau et menu Démarrer) : il ouvre la carte télé et cherche les télés tout seul. Version console : « Installer Sav TV sur une télé.cmd » dans le dossier de Sav TV.

## 1.9.12

- Téléchargements : qBittorrent ne peut plus bloquer Sav TV (« adresse IP bannie »). L'accès local se fait sans mot de passe, et la chaîne se répare toute seule si ça arrive quand même ; « Réparer » remet tout au vert.
- Le mot de passe de qBittorrent n'est plus changé pendant qu'il tourne (cause du blocage).

## 1.9.11

- L'installeur pose et configure toute la chaîne de téléchargement d'un coup, sans Docker : Radarr (films), Sonarr (séries), Prowlarr (sites de torrents) et qBittorrent, en services Windows sur le PC (case « Téléchargements », cochée par défaut).
- Configuration automatique : reliés entre eux, rangés dans les bibliothèques Films et Séries de Jellyfin, profil 1080p, 5 sources minimum ; le bouton « Télécharger » de l'appli marche dès l'installation (3 à 8 minutes de préparation au premier démarrage).
- Réglages du serveur : carte « Téléchargements » (état et bouton « Réparer »).

## 1.9.10

- Sur un PC sans Radarr ni Sonarr, « Télécharger » explique que les téléchargements ne sont pas installés sur ce PC (au lieu de « introuvable dans Sonarr »).

## 1.9.9

- Une seule appli : le raccourci « Sav TV » (Bureau et menu Démarrer) ouvre directement films, séries, téléchargements et télé. Les réglages du serveur sont dans sa roue dentée (« Ouvrir les réglages du serveur ») et dans le menu Démarrer (« Sav TV — Réglages »). L'ancien raccourci « Sav TV — Films & séries » est retiré.

## 1.9.8

- « Sav TV — Films & séries » se lance enfin sur un PC installé avec l'installeur : le Python embarqué ne trouvait pas les fichiers de l'appli.

## 1.9.7

- Le raccourci « Sav TV — Films & séries » (catalogue, téléchargements) est toujours posé sur le Bureau, plus seulement dans le menu Démarrer.

## 1.9.6

- Connexion à son compte YouTube, comme l'appli YouTube officielle des télés (code à saisir sur youtube.com/activate) : accueil recommandé, abonnements, historique, À regarder plus tard, « J'aime », playlists, reprise là où on s'était arrêté.
- YouTube Music connecté : accueil personnalisé, bibliothèque (mix dont Ma Supermix, playlists, titres « J'aime », albums, artistes).
- La connexion reste sur le PC (jamais sur la télé) ; « Se déconnecter » dans l'onglet du compte.

## 1.9.5

- YouTube Music complet : recherche, artistes, albums, mix, file de lecture qui continue toute seule ; onglet « YouTube » sur l'accueil et carte « YouTube sans pub ».
- Lecteur sur Samsung : plus d'écran bleu (la luminosité se règle par un voile, de 30 à 100 %) ; la vitesse est retirée (Tizen coupe le son hors de 1x). Android, LG et PC gardent vitesse, contraste et luminosité jusqu'à 150 %.

## 1.9.4

- Nouveau lecteur façon Netflix sur la télé : titre en haut, barre et boutons, audio et sous-titres (taille, fond), luminosité, vitesse, épisode suivant, liste des épisodes, avance rapide.
- Nouvelle appli Windows « Sav TV — Films & séries » (raccourcis Bureau et menu Démarrer) : catalogue, fiches, « Lire sur la télé ».
- Choix de la télé à l'ouverture : toutes les Sav TV ouvertes sont listées, même plusieurs sur la même télé (« Montrer » affiche leur code).
- Téléchargements (avec Radarr, Sonarr, Prowlarr et qBittorrent) : un épisode, une saison ou toute la série, en VF ou en VO ; gestionnaire avec pause, reprise et suppression vérifiée sur le disque.
- Mode d'emploi complet : docs/procedure.md.

## 1.9.3

- Le logo de Sav TV redevient la photo de Savinien et Oriane, sur les télés, l'installeur et la page du PC.

## 1.9.2

- Guide des programmes, télécommande sur le téléphone, replay, et corrections YouTube.
- Installation de Sav TV sur la télé depuis la page du PC : Samsung, LG, Android TV / Google TV / Fire TV, ou le navigateur de la télé.
- Après une mise à jour du PC, les télés déjà installées sont remises à niveau toutes seules (télé éteinte : nouvel essai le lendemain).
- Les réglages du foyer (comptes, goûts, clé Jellyfin) ne sont jamais touchés par une mise à jour.
- Documentation : installation par marque de télé, dépannage, vie privée.

## 1.9.1

Version de test de la chaîne de construction et des mises à jour.

- Nouveau logo Sav TV (écran + nom) sur toutes les télés, l'installeur et la page du PC.
- Appli télé : Samsung (`.wgt` signé sur le PC au moment de l'installation), LG webOS (`.ipk`), Android TV / Google TV (`.apk`), paquet web pour le navigateur de la télé ; touche Retour des télés LG ; écran « Adresse du serveur » si la télé ne trouve pas le PC.
- Comptes de la maison (« Mon foyer ») : Twitch, YouTube et musique propres à chaque foyer.
- Mises à jour du PC : vérification au démarrage puis chaque jour, bouton « Mettre à jour » dans la page Sav TV du PC, somme SHA-256 contrôlée, retour automatique à la version précédente si le serveur ne répond plus.
