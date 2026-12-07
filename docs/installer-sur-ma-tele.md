# Installer Sav TV sur ma télé

Cette page explique ce qu'il faut faire **une seule fois** sur la télé. Tout le reste se fait depuis le PC.

## Avant de commencer

- Sav TV est installé sur le PC (voir le [README](../README.md)) et le PC est **allumé**.
- La télé et le PC sont branchés sur **la même box** (Wi-Fi ou câble, pas le Wi-Fi « invité »).
- Vous avez la télécommande, et 10 à 15 minutes la première fois.

![La télé et le PC sur la même box](../tvsetup/savtv_tvsetup/guides/img/samsung_reseau.png)

Sur le PC, ouvrez la page **Sav TV** (raccourci du menu Démarrer), carte **« Installer Sav TV sur une télé »** :

1. Cliquez sur **« Chercher les télés »**. Si votre télé n'apparaît pas, allumez-la (pas en veille) puis cliquez sur **« Recherche approfondie »**.
2. À côté de votre télé, cliquez sur **« Installer Sav TV »** (ou **« Voir comment faire »** pour les télés sans appli).
3. Le PC affiche les étapes à faire sur la télé, avec des images. Faites-les, puis cliquez sur **« C'est fait, continuer »** (ou **« Continuer »**).

Les mêmes étapes sont détaillées ci-dessous, marque par marque.

| Votre télé | Ce que vous faites une fois | Section |
|---|---|---|
| Samsung (2017 et plus) | Mode développeur : Applications → 1 2 3 4 5 → ON → adresse du PC → redémarrer | [Samsung](#samsung) |
| LG (webOS) | Appli « Developer Mode » + compte LG Developer gratuit | [LG](#lg) |
| Android TV, Google TV (Sony, TCL, Philips Android, Xiaomi, Hisense Google TV…) | Options pour les développeurs → Débogage USB, puis « Autoriser » | [Android, Google TV, Fire TV](#android-tv-google-tv-et-fire-tv) |
| Fire TV (Stick, Cube…) | Options pour les développeurs → Débogage ADB | [Android, Google TV, Fire TV](#android-tv-google-tv-et-fire-tv) |
| Philips (hors Android), Hisense VIDAA, Panasonic, Samsung d'avant 2016… | Navigateur de la télé | [Autres marques](#autres-marques) |

---

## Samsung

Pour les Samsung de **2017 et plus récentes** (système Tizen). Environ 10 minutes.

### 1. Activer le mode développeur

La page Sav TV du PC affiche **l'adresse du PC** à taper (4 nombres séparés par des points, par exemple `192.168.1.20`). Gardez-la sous les yeux.

![Activer le mode développeur Samsung](../tvsetup/savtv_tvsetup/guides/img/samsung_devmode.png)

1. Bouton **Maison** (Home) de la télécommande → **Applications** (ou « Applis »).
2. Sur l'écran Applications, tapez **1 2 3 4 5** (avec les chiffres de la télécommande, ou le bouton **123** qui affiche un pavé à l'écran). Une fenêtre **« Developer mode »** s'ouvre. *Rien ne s'ouvre ? Retapez plus lentement.*
3. Mettez **Developer mode** sur **ON**.
4. Dans **Host PC IP**, effacez ce qui est écrit et tapez **exactement** l'adresse donnée par le PC.
5. Choisissez **OK**.

### 2. Redémarrer vraiment la télé

Le bouton marche seul ne suffit pas (la télé se met juste en veille).

![Redémarrer la télé Samsung](../tvsetup/savtv_tvsetup/guides/img/samsung_redemarrer.png)

1. **Débranchez la prise** de la télé, attendez **30 secondes**, rebranchez et rallumez. *Autre façon : maintenez le bouton marche de la télécommande jusqu'au logo Samsung.*
2. En haut de l'écran Applications, la mention **« Developer mode »** s'affiche.

### 3. Sur le PC : « Continuer »

Le PC prépare Sav TV pour votre télé, la signe, l'envoie et l'installe (environ 1 minute). Sur la télé, rien ne s'affiche pendant ce temps : c'est normal.

### 4. Seulement pour les télés de 2023 et plus : compte Samsung

Ces télés n'acceptent que les applis signées par Samsung. Si votre télé est concernée, le PC vous le dit et ouvre la page **Samsung Account** (bouton **« Ouvrir la page Samsung »**).

![Se connecter au compte Samsung](../tvsetup/savtv_tvsetup/guides/img/samsung_compte.png)

1. Connectez-vous avec l'e-mail et le mot de passe de votre compte Samsung (gratuit ; **Créer un compte** sur la même page si besoin). Évitez « Continuer avec Google ».
2. La page affiche « Connexion Samsung réussie ». Revenez sur la page Sav TV du PC et cliquez sur **Continuer**.

### Trouver Sav TV sur la télé

Bouton **Maison** → **Applications** : **Sav TV** est dans la liste (souvent tout en bas). Pour l'avoir sur l'accueil : placez-vous dessus, appuyez sur **bas** (ou maintenez **OK**) → **Ajouter à l'accueil**.

Guide complet avec les messages d'erreur : [samsung.md](../tvsetup/savtv_tvsetup/guides/samsung.md).

---

## LG

Pour les télés LG avec **webOS** (le magasin s'appelle LG Content Store, LG Store ou Applis). Environ 15 minutes.

LG n'accepte que les applis de son magasin, sauf en **mode développeur** : un réglage officiel de LG qui demande un compte développeur gratuit.

![Les 4 étapes LG](../tvsetup/savtv_tvsetup/guides/img/lg_devmode.png)

### 1. Créer un compte LG Developer (sur le PC)

1. Ouvrez le site **webostv.developer.lge.com** → **Sign In** → **Create Account**.
2. Remplissez l'e-mail et le mot de passe, acceptez les conditions, puis cliquez sur le lien de confirmation reçu par e-mail.
3. **Notez l'e-mail et le mot de passe** : vous les taperez sur la télé.

> **Une télé = un compte.** Un même compte LG Developer ne marche que sur une télé à la fois. Deux télés LG = deux comptes.

### 2. Installer l'appli « Developer Mode » sur la télé

Bouton **Accueil** → **LG Content Store** → **loupe** → tapez **Developer Mode** → appli de LG Electronics → **Installer**.

### 3. Activer le mode développeur

1. Ouvrez **Developer Mode**, connectez-vous avec le compte de l'étape 1.
2. Mettez **« Dev Mode Status »** sur **ON**. La télé redémarre toute seule (environ 1 minute).
3. Rouvrez **Developer Mode** : « Dev Mode Status » est sur ON.

### 4. Mettre « Key Server » sur ON

![Key Server sur ON](../tvsetup/savtv_tvsetup/guides/img/lg_keyserver.png)

Dans Developer Mode, mettez **« Key Server »** sur **ON** et **laissez cet écran affiché**.

### 5. Sur le PC : installer et recopier la phrase de passe

![La phrase de passe](../tvsetup/savtv_tvsetup/guides/img/lg_passphrase.png)

1. Sur la page Sav TV du PC, cliquez sur **« Installer Sav TV »** à côté de la télé LG.
2. Le PC demande la **phrase de passe** : sur la télé, en bas à gauche de Developer Mode, **« Passphrase »** suivie de 6 lettres et chiffres. Recopiez-la **en respectant les majuscules** (attention à 0/O et 1/I), puis **Continuer**.
3. Le PC installe Sav TV et l'ouvre sur la télé. Vous pouvez ensuite remettre Key Server sur OFF (facultatif).

**Important :** le mode développeur LG s'arrête au bout d'environ 1000 heures (environ 6 semaines) si personne ne le prolonge, et LG retire alors Sav TV. **Le PC le prolonge tout seul chaque jour** (il lui faut Internet ; la télé peut être éteinte). Voir [Dépannage](depannage.md#lg--sav-tv-a-disparu-de-la-télé-environ-42-jours).

![Le compteur du mode développeur LG](../tvsetup/savtv_tvsetup/guides/img/lg_session.png)

Guide complet : [lg.md](../tvsetup/savtv_tvsetup/guides/lg.md).

---

## Android TV, Google TV et Fire TV

Pour TCL, Sony Bravia, Philips Android / Google TV, Xiaomi, Hisense Google TV, Chromecast avec Google TV, Nvidia Shield et Amazon Fire TV. Environ 10 minutes.

### 1. Faire apparaître les « Options pour les développeurs »

![Android TV / Google TV : devenir développeur](../tvsetup/savtv_tvsetup/guides/img/android_options_dev.png)

**Google TV / Android TV :**

1. **Paramètres** (roue dentée) → **Système** → **À propos** (parfois **Préférences de l'appareil** → **À propos**).
2. Descendez sur la ligne **« Build »** (ou « Build de l'OS Android TV », « Version du système »).
3. Appuyez **7 fois** sur **OK** jusqu'au message **« Vous êtes maintenant un développeur »** (la télé peut demander son code).

![Fire TV : devenir développeur](../tvsetup/savtv_tvsetup/guides/img/firetv_options_dev.png)

**Fire TV :**

1. **Paramètres** (roue dentée) → **Ma Fire TV** → **À propos**.
2. Sur la première ligne (nom de l'appareil), appuyez **7 fois** sur le bouton du milieu.

### 2. Autoriser le PC

Ouvrez **Options pour les développeurs** :

- **Google TV / Android TV :** activez **« Débogage USB »** (il marche aussi par le Wi-Fi, sans câble). S'il existe aussi **« Débogage sans fil »**, activez-le.
- **Fire TV :** **« Débogage ADB »** sur **ACTIVÉ** et **« Applications de sources inconnues »** sur **ACTIVÉ**.

### 3. Sur le PC : « Installer Sav TV »

Deux cas possibles :

**A. La télé affiche « Autoriser le débogage USB ? »** (le plus courant) : cochez **« Toujours autoriser depuis cet ordinateur »** puis **OK**. Si la fenêtre a disparu, cliquez sur **Réessayer** sur le PC.

![La fenêtre à accepter](../tvsetup/savtv_tvsetup/guides/img/android_autoriser.png)

**B. Le PC demande un « code d'association »** : sur la télé, **Débogage sans fil** → **« Associer l'appareil avec un code d'association »**, puis tapez sur le PC le code à 6 chiffres (et l'adresse affichée dessous si le PC la demande).

![Le code à recopier](../tvsetup/savtv_tvsetup/guides/img/android_sans_fil.png)

Si la télé affiche **« Bloquée par Play Protect »** ou **« Installer cette appli ? »**, choisissez **« Installer quand même »** (parfois après « Plus de détails »).

![Play Protect](../tvsetup/savtv_tvsetup/guides/img/android_play_protect.png)

Sav TV s'ouvre ensuite toute seule. Pour la retrouver : rangée **« Vos applis »** (Google TV / Android TV) ou **Applications** (Fire TV).

Guide complet : [android.md](../tvsetup/savtv_tvsetup/guides/android.md).

---

## Autres marques

Pour les télés sans appli Sav TV (Philips hors Android, Hisense VIDAA, Panasonic, Samsung d'avant 2016…), Sav TV s'ouvre dans le **navigateur de la télé** :

![Taper l'adresse du PC](../tvsetup/savtv_tvsetup/guides/img/navigateur.png)

1. Ouvrez le navigateur de la télé (Philips : « Navigateur Internet » ; Hisense VIDAA : « Browser » ; Panasonic : « Applis » → « Navigateur Web » ; Samsung ancienne : « Internet »).
2. Tapez **l'adresse affichée par la page Sav TV du PC**, par exemple `192.168.1.20:8899` (avec les deux-points avant 8899), puis **OK**.
3. Ajoutez la page aux **favoris**.

Dans un navigateur, la vidéo peut être moins fluide et certaines touches (couleurs, chaînes +/−) peuvent ne pas répondre.

**Roku, Chromecast simple** (sans navigateur) : affichez l'écran du PC sur la télé (**Windows + K** pour la Roku ; Chrome → menu **⋮** → **Caster…** → **Caster l'onglet** pour le Chromecast).

**Apple TV** : pas de navigateur ni d'appli hors App Store ; utilisez une des solutions ci-dessus.

**La solution la plus confortable** sur une télé ancienne ou d'une autre marque : un boîtier **Google TV** ou **Fire TV Stick** branché en HDMI ; Sav TV s'y installe depuis le PC comme sur une télé Android.

Guide complet : [autres.md](../tvsetup/savtv_tvsetup/guides/autres.md).
