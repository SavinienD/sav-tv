# Installer Sav TV sur une télé Android (Google TV, Android TV, Fire TV)

Ce guide vaut pour les télés et boîtiers qui fonctionnent sous Android :
**TCL, Sony Bravia, Philips (Android TV / Google TV), Xiaomi (Mi TV, Mi Box, TV Stick), Hisense Google TV,
Chromecast avec Google TV, Nvidia Shield, Amazon Fire TV (Stick, Cube, télés « Fire TV Edition »)**.

L'installation prend environ 10 minutes, une seule fois. Ensuite Sav TV se met à jour toute seule par le PC.

> **Ce qu'il vous faut**
> - la télé allumée et sa télécommande ;
> - le PC allumé, avec l'appli **Sav TV** ouverte ;
> - la télé et le PC branchés sur **la même box** (Wi-Fi ou câble).

---

## Étape 1 — Débloquer les « options pour les développeurs » (une seule fois)

C'est un réglage caché de la télé. On le fait apparaître en appuyant 7 fois de suite sur une ligne.

![Devenir développeur sur Android TV / Google TV](img/android_options_dev.png)

### Google TV et Android TV (TCL, Sony, Philips, Xiaomi, Hisense, Chromecast…)

1. Sur l'accueil de la télé, ouvrez **Paramètres** : la **roue dentée** en haut à droite.
2. Ouvrez **Système**, puis **À propos**.
   *Sur certaines télés, c'est **Préférences de l'appareil** puis **À propos**.*
3. Descendez jusqu'à la ligne **« Build »**. Elle peut aussi s'appeler **« Build de l'OS Android TV »** ou
   **« Version du système »**.
4. Appuyez **7 fois** sur le bouton **OK** (le bouton rond au centre des flèches).
   - Après quelques appuis, un petit message compte : « Plus que 3 étapes… ».
   - À la fin, le message **« Vous êtes maintenant un développeur »** s'affiche.
   - Si la télé demande un code, tapez le code de la télé (souvent celui du contrôle parental).
5. Appuyez sur **Retour**. Une nouvelle ligne **« Options pour les développeurs »** est apparue dans
   **Système** (ou dans **Préférences de l'appareil**).

### Amazon Fire TV

![Devenir développeur sur Fire TV](img/firetv_options_dev.png)

1. Sur l'accueil, allez tout à droite sur la **roue dentée** (Paramètres).
2. Ouvrez **Ma Fire TV**, puis **À propos**.
3. Placez-vous sur la **première ligne**, celle du nom de l'appareil (par exemple « Fire TV Stick 4K »).
4. Appuyez **7 fois** sur le bouton rond du milieu. Le message « Vous êtes déjà développeur » s'affiche.
5. Appuyez sur **Retour** : la ligne **« Options pour les développeurs »** est apparue dans **Ma Fire TV**.

---

## Étape 2 — Autoriser le PC à installer Sav TV

Ouvrez **Options pour les développeurs** (dans **Système**, **Préférences de l'appareil** ou **Ma Fire TV**).

### Google TV et Android TV

1. Activez **« Débogage USB »**. Confirmez par **OK**.
   *Ce réglage sert aussi par le Wi-Fi : aucun câble n'est nécessaire.*
2. **S'il existe aussi une ligne « Débogage sans fil »** (télés récentes, Google TV) :
   activez-la. Le PC vous dira s'il en a besoin (voir l'étape 3, cas B).

### Fire TV

1. Mettez **« Débogage ADB »** sur **ACTIVÉ**.
2. Mettez **« Applications de sources inconnues »** sur **ACTIVÉ**. Si la télé demande pour quelle appli,
   choisissez celle proposée ou « Toutes ».

Laissez ensuite la télé allumée sur son accueil.

---

## Étape 3 — Lancer l'installation depuis le PC

1. Dans l'appli Sav TV du PC, choisissez votre télé dans la liste, puis cliquez sur **Installer**.
2. Le PC se connecte à la télé. Selon la télé, deux cas sont possibles.

### Cas A — la télé affiche « Autoriser le débogage USB ? » (le plus courant)

![La fenêtre à accepter](img/android_autoriser.png)

1. Avec les flèches de la télécommande, **cochez « Toujours autoriser depuis cet ordinateur »**.
2. Choisissez **OK**.
3. Si la fenêtre a disparu trop vite, cliquez sur **Réessayer** sur le PC : elle revient.

### Cas B — le PC demande un « code d'association » (débogage sans fil)

![Le code à recopier](img/android_sans_fil.png)

1. Sur la télé : **Options pour les développeurs** > **Débogage sans fil** > activez-le si besoin, puis
   ouvrez la ligne **« Associer l'appareil avec un code d'association »**.
2. Une fenêtre affiche un **code à 6 chiffres** (et une adresse en dessous). **Ne la fermez pas.**
3. Sur le PC, tapez le code. Si le PC le demande, tapez aussi l'adresse affichée sous le code
   (par exemple `482913 192.168.1.50:37123`).
4. Si le PC demande ensuite le **port** : fermez la fenêtre du code. Sur l'écran « Débogage sans fil »,
   la ligne **« Adresse IP et port »** se termine par deux-points et un nombre (ex. `:41235`).
   Tapez ce nombre sur le PC.

L'association ne se fait qu'**une seule fois** : les fois suivantes, le PC retrouve la télé tout seul.

### Pendant l'envoi de l'appli (1 à 2 minutes)

Si la télé affiche **« Bloquée par Play Protect »** ou **« Installer cette appli ? »** :

![Play Protect](img/android_play_protect.png)

- choisissez **« Installer quand même »** (parfois après **« Plus de détails »**), pas « OK ».

---

## Étape 4 — C'est prêt

- Sav TV s'ouvre toute seule sur la télé et se connecte au PC.
- Pour la retrouver plus tard :
  - **Google TV / Android TV** : sur l'accueil, rangée **« Vos applis »** (ou **Applications** > **Voir tout**).
    Restez appuyé sur OK sur l'icône pour la déplacer en premier.
  - **Fire TV** : bouton **Accueil** maintenu > **Applications**, puis **Menu** (☰) > **Déplacer** pour
    la mettre dans la première ligne.
- **Le PC doit être allumé** pour regarder Sav TV : la télé reçoit les chaînes par lui.

---

## Mises à jour

- Les nouveautés de Sav TV arrivent **toutes seules** par le PC. Il n'y a rien à faire sur la télé.
- Rarement, le PC proposera de **mettre à jour l'appli de la télé**. Cliquez sur **Installer** comme la
  première fois. Les réglages sont conservés. Il faut seulement que le **Débogage USB** (ou **Débogage ADB**
  sur Fire TV) soit encore activé.
- Vous pouvez désactiver le débogage après l'installation : Sav TV continue de marcher. Il faudra le
  réactiver avant une mise à jour de l'appli de la télé.

---

## En cas de souci

| Ce que vous voyez | Que faire |
|---|---|
| Le PC dit « Il faut d'abord autoriser le PC… » | Refaites les étapes 1 et 2. Vérifiez que la télé et le PC sont sur la même box. |
| Aucune fenêtre « Autoriser » n'apparaît sur la télé | Dans les options pour les développeurs, désactivez puis réactivez **Débogage USB**, puis **Réessayer** sur le PC. |
| Vous avez choisi « Annuler » par erreur | Options pour les développeurs > **Révoquer les autorisations de débogage USB**, puis **Réessayer** : la fenêtre revient. |
| « Le code n'a pas été accepté » | Le code change à chaque ouverture de la fenêtre. Rouvrez « Associer l'appareil avec un code » et tapez le nouveau. |
| « La télé a bloqué l'installation » | Regardez la télé : choisissez **Installer quand même**. Sur Fire TV, vérifiez **Applications de sources inconnues**. Sur Xiaomi, activez aussi **Installer via USB** s'il existe. |
| « Une autre version de Sav TV est déjà sur la télé » | Le PC propose de la remplacer : répondez **Oui**. |
| Sav TV affiche « Sav TV — réglages » et « Serveur injoignable » | Le PC est éteint, endormi ou sur un autre réseau. Rallumez le PC, puis sur la télé choisissez **Enregistrer et ouvrir**. Si ça persiste, le pare-feu de Windows bloque Sav TV : relancez l'installeur du PC. |
| La télé n'apparaît pas dans la liste du PC | Allumez-la complètement (pas en veille), puis **Rechercher** à nouveau sur le PC. |

---

## Pour le technicien : ce que fait l'appli PC

1. Démarre son **propre serveur adb** (port 5039, `tools/adb/adb.exe`), séparé de tout autre outil Android du PC.
2. `adb connect IP:5555`. Sinon débogage sans fil : `adb pair IP:port code`, puis `adb connect` sur le port
   de connexion. Les ports sont trouvés en mDNS (`_adb-tls-pairing`, `_adb-tls-connect`, `_adb`) quand c'est possible.
3. Lit la télé (`getprop` : marque, modèle, version d'Android, télé ou non).
4. `adb install -r SavTV_<version>.apk` seulement si la télé a une version plus ancienne. Les réglages sont conservés.
   Si la signature est différente, le PC demande l'accord avant de désinstaller.
5. `am start -n fr.savinien.savtv/.MainActivity --es server http://<IP du PC>:8899` donne l'adresse du PC à l'appli.
   Avec un APK plus ancien qui ignore cet extra, l'écran « Sav TV — réglages » est rempli automatiquement.
6. Vérifie que l'appli tourne au premier plan et que l'écran de réglages ne s'affiche pas. Mémorise le port
   adb de la télé (`tvs.json`), puis `adb disconnect`.
