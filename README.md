# Sav TV

La télé de la maison sur un seul écran : chaînes gratuites avec le guide, YouTube, Twitch, musique, films et séries gratuits, et vos propres vidéos (Jellyfin).

Le PC sert de serveur : il doit rester allumé quand on regarde. La télé affiche l'appli Sav TV (Samsung, LG, Android TV / Google TV, ou n'importe quel navigateur de télé).

## Installer

1. Télécharger `SavTV-Setup-<version>.exe` dans la dernière [Release](../../releases/latest) et le lancer (Windows 10 ou 11).
2. Suivre l'assistant : dossier de vidéos, comptes YouTube et Twitch de la maison, puis la télé.
3. Sur la télé, ouvrir Sav TV.

Les mises à jour arrivent toutes seules (seulement les versions publiées, jamais les « bêta ») : l'appli PC regarde les Releases au démarrage puis une fois par jour, vérifie le fichier (SHA-256), met à jour le serveur et les télés déjà installées. Le bouton « Mettre à jour » force la vérification. Si la nouvelle version ne démarre pas, l'ancienne revient automatiquement.

Le logo de ce dépôt est neutre. Pour un logo perso, poser les fichiers dans `C:\ProgramData\SavTV\branding_local\` (même arborescence, par exemple `tv-iptv\icon.png`) : ils sont recopiés après chaque mise à jour.

## Dossiers

- `app/` appli télé (web, empaquetée en .wgt pour Samsung et .ipk pour LG)
- `android/` appli Android TV (WebView + lecteur natif)
- `webos/` emballage LG webOS
- `server/` serveur local (relais vidéo, guide, catalogue)
- `pc/` appli PC : mises à jour, installation sur les télés
- `installer/` installeur Windows
- `tools/` scripts de construction et de contrôle

## Construire

La CI GitHub Actions (Windows) construit tout à chaque tag `v*` et publie la Release. En local : `python tools/build.py` puis `dist/`.
