# Journal des versions

## 2.0.0 (brouillon)

Première version complète à installer chez soi.

- Installeur Windows (Windows 10 et 11) : serveur Sav TV en service Windows, Jellyfin pour vos vidéos, page « Sav TV » sur le PC.
- Installation de l'appli sur la télé depuis le PC : Samsung, LG, Android TV / Google TV / Fire TV, ou le navigateur de la télé.
- Après une mise à jour du PC, les télés Samsung et LG sont à jour toutes seules ; l'appli Android TV est réinstallée si besoin.

## 1.9.1

Version de test de la chaîne de construction et des mises à jour.

- Nouveau logo Sav TV (écran + nom) sur toutes les télés, l'installeur et la page du PC.
- Appli télé : Samsung (`.wgt` signé sur le PC au moment de l'installation), LG webOS (`.ipk`), Android TV / Google TV (`.apk`), paquet web pour le navigateur de la télé ; touche Retour des télés LG ; écran « Adresse du serveur » si la télé ne trouve pas le PC.
- Comptes de la maison (« Mon foyer ») : Twitch, YouTube et musique propres à chaque foyer.
- Mises à jour du PC : vérification au démarrage puis chaque jour, bouton « Mettre à jour » dans la page Sav TV du PC, somme SHA-256 contrôlée, retour automatique à la version précédente si le serveur ne répond plus.
