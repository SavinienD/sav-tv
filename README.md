# Sav TV

![Sav TV](branding/banniere_couple.png)

Sav TV, c'est la télé de la maison sur un seul écran : les chaînes gratuites avec le guide des programmes, YouTube, Twitch, la musique, des films et séries gratuits, et **vos propres vidéos** (films et séries rangés sur le PC).

Le principe est simple : **le PC de la maison prépare tout**, la télé affiche avec sa télécommande.
Le PC doit donc rester **allumé** quand on regarde (son écran, lui, peut être éteint).

![Le PC prépare, la télé affiche](tvsetup/savtv_tvsetup/guides/img/principe.png)

Télés prises en charge :

| Votre télé | Ce qui se passe |
|---|---|
| Samsung (2017 et plus) | L'appli Sav TV est installée depuis le PC (mode développeur à activer une fois) |
| LG (webOS) | L'appli Sav TV est installée depuis le PC (mode développeur à activer une fois) |
| Android TV, Google TV, Fire TV | L'appli Sav TV est installée depuis le PC (débogage à autoriser une fois) |
| Autres (Philips, Hisense VIDAA, Panasonic…) | Sav TV s'ouvre dans le navigateur de la télé |

![Quelle solution pour quelle télé](tvsetup/savtv_tvsetup/guides/img/arbre_choix.png)

## Installer en 5 étapes

Il faut un PC sous **Windows 10 ou 11 (64 bits)**, branché sur la même box que la télé (Wi-Fi ou câble, pas le Wi-Fi « invité »).

1. **Télécharger** le fichier `SavTV-Setup-<version>.exe` dans la dernière [version publiée](../../releases/latest) (rubrique « Assets »).
2. **Lancer le fichier** et répondre **Oui** quand Windows demande l'autorisation. Si Windows affiche « Windows a protégé votre ordinateur », cliquez sur **Informations complémentaires** puis **Exécuter quand même**. Suivez l'installation jusqu'au bout en laissant cochée la case « Ouvrir Sav TV maintenant » : la page Sav TV s'ouvre sur le PC. Sav TV démarrera ensuite tout seul avec Windows.
3. **Dans la page Sav TV du PC** : carte **« Mes vidéos »** → **« Ajouter un dossier… »** pour vos films et séries, puis carte **« Comptes Twitch et YouTube »** pour les chaînes que la maison aime suivre.
4. **Toujours sur le PC**, carte **« Installer Sav TV sur une télé »** → **« Chercher les télés »**, puis **« Installer Sav TV »** à côté de votre télé. Le PC explique, avec des images, ce qu'il faut faire une seule fois sur la télé. Le détail par marque : [Installer Sav TV sur ma télé](docs/installer-sur-ma-tele.md).
5. **Sur la télé**, ouvrez l'appli **Sav TV** : elle trouve le PC toute seule. Pour éviter les coupures, si la page Sav TV du PC propose le bouton **« Ne jamais mettre le PC en veille (sur secteur) »**, cliquez dessus.

La page Sav TV du PC se rouvre avec le raccourci **Sav TV** du menu Démarrer (ou du bureau).

## Les mises à jour

Elles arrivent **toutes seules**, sans rien faire :

- le PC vérifie au démarrage, puis une fois par jour, s'il existe une nouvelle version publiée (jamais les versions « bêta ») ;
- il vérifie le fichier téléchargé (somme SHA-256), garde une copie de la version en place, puis installe la nouvelle ;
- si la nouvelle version ne démarre pas, **l'ancienne revient toute seule** ;
- les télés suivent : l'appli de la télé charge Sav TV depuis le PC à chaque démarrage, et le PC remet à niveau les télés déjà installées.

Le bouton **« Mettre à jour »** (carte « Mises à jour » de la page du PC) lance la vérification tout de suite.

## En cas de souci

- [Installer Sav TV sur ma télé](docs/installer-sur-ma-tele.md) : Samsung, LG, Android TV / Google TV / Fire TV, autres marques.
- [Dépannage](docs/depannage.md) : la télé ne trouve pas le PC, PC éteint, mise à jour ratée, appli disparue d'une télé LG.
- [Vie privée](docs/vie-privee.md) : ce qui reste sur le PC, ce qui sort sur Internet.

## Mode d'emploi complet

De l'installation aux téléchargements et au lecteur : [docs/procedure.md](docs/procedure.md).

## Logo personnel

Le logo de Sav TV est la photo de Savinien et Oriane (`branding/logo_couple.png`, décliné par `python tools/brand.py`). Pour un autre logo chez vous, posez les fichiers dans `C:\ProgramData\SavTV\branding_local\` (même arborescence, par exemple `tv-iptv\icon.png`) : ils sont recopiés après chaque mise à jour.

## Pour les développeurs

Dossiers :

- `app/` appli télé (web, empaquetée en .wgt pour Samsung et .ipk pour LG)
- `android/` appli Android TV (WebView + lecteur natif)
- `webos/` emballage LG webOS
- `server/` serveur local (relais vidéo, guide, catalogue)
- `pc/` appli PC : mises à jour
- `installer/` installeur Windows et page Sav TV du PC
- `tvsetup/` installation de l'appli sur les télés (Samsung, LG, Android)
- `tools/` scripts de construction et de contrôle

La CI GitHub Actions (Windows) construit tout à chaque tag `v*` et publie la Release. En local : `python tools/build.py` puis `dist/`.
