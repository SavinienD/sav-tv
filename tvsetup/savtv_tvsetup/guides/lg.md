# Installer Sav TV sur une télé LG (webOS)

Ce guide vaut pour les **télés LG avec webOS** (à peu près toutes les LG « Smart TV » depuis 2016 :
l'accueil montre une rangée d'applis en bas de l'écran et le magasin s'appelle **LG Content Store**,
**LG Store** ou **Applis**).

L'installation prend environ 15 minutes, une seule fois. Ensuite Sav TV se met à jour toute seule par le PC.

> **Ce qu'il vous faut**
> - la télé allumée, **connectée à internet**, et sa télécommande ;
> - le PC allumé, avec l'appli **Sav TV** ouverte ;
> - la télé et le PC branchés sur **la même box** (Wi-Fi ou câble) ;
> - un **compte LG Developer** (gratuit) : une adresse e-mail et un mot de passe. On le crée à l'étape 1.

**Pourquoi tout ça ?** LG n'accepte sur ses télés que les applis de son magasin, sauf en
**mode développeur** : un réglage officiel de LG, prévu pour essayer ses propres applis. Pour l'activer,
LG demande un compte « développeur » gratuit. C'est ce mode qui permet au PC d'installer Sav TV.

![Les 4 étapes sur la télé](img/lg_devmode.png)

---

## Étape 1 — Créer le compte LG Developer (sur le PC, une seule fois)

1. Sur le PC, ouvrez le site **webostv.developer.lge.com**.
2. En haut à droite, cliquez sur **« Sign In »**, puis sur **« Create Account »** (créer un compte).
3. Remplissez l'adresse e-mail et choisissez un mot de passe. Acceptez les conditions, puis validez.
4. Ouvrez votre boîte mail : LG envoie un message. Cliquez sur le lien du message pour **confirmer** le compte.
5. **Notez l'e-mail et le mot de passe** sur un papier : vous allez les taper sur la télé à l'étape 3,
   et ils resserviront si un jour il faut refaire le mode développeur.

> **Une télé = un compte.** Un même compte LG Developer ne marche que sur **une** télé à la fois :
> s'il sert sur une autre télé, la première perd son mode développeur (et Sav TV).
> Deux télés LG dans la maison = deux comptes (deux adresses e-mail).

---

## Étape 2 — Installer l'appli « Developer Mode » sur la télé

1. Appuyez sur le bouton **Accueil** (la petite maison) de la télécommande.
2. Ouvrez **LG Content Store** (parfois appelé **LG Store** ou **Applis**).
3. Choisissez la **loupe** (Rechercher) et tapez **Developer Mode** avec les flèches et OK.
4. Choisissez l'appli **Developer Mode** (éditeur : LG Electronics), puis **Installer**.
5. Attendez la fin du téléchargement.

---

## Étape 3 — Activer le mode développeur

1. Ouvrez l'appli **Developer Mode** (elle est au bout de la rangée d'applis, en bas de l'accueil).
2. Elle demande de se connecter : tapez l'**e-mail** puis le **mot de passe** du compte LG Developer
   (étape 1), puis **Sign In**.
3. Sur l'écran qui s'affiche, mettez **« Dev Mode Status »** sur **ON**.
   La télé prévient qu'elle va redémarrer : acceptez. **Elle s'éteint et se rallume toute seule**
   (environ 1 minute).
4. Après le redémarrage, rouvrez l'appli **Developer Mode**. « Dev Mode Status » est sur **ON**.

---

## Étape 4 — Ouvrir la porte au PC : « Key Server »

![Key Server sur ON](img/lg_keyserver.png)

1. Toujours dans l'appli **Developer Mode**, mettez **« Key Server »** sur **ON**.
2. **Laissez cet écran affiché** sur la télé : le PC va venir y chercher une clé.

---

## Étape 5 — Lancer l'installation depuis le PC

1. Dans l'appli Sav TV du PC, choisissez votre télé LG dans la liste, puis cliquez sur **Installer**.
2. Le PC récupère la clé de la télé, puis vous demande la **phrase de passe** :

   ![La phrase de passe](img/lg_passphrase.png)

   - Sur la télé, en **bas à gauche** de l'appli Developer Mode, il y a **« Passphrase »** suivi de
     **6 lettres et chiffres** (par exemple `A1B2C3`).
   - Recopiez-les dans l'appli Sav TV du PC, **en respectant les majuscules**, puis **Continuer**.
   - Attention aux confusions : **0** (zéro) et **O** (lettre), **1** (un) et **I** (i majuscule).
3. Le PC envoie Sav TV sur la télé (quelques secondes) puis **l'ouvre** : l'écran Sav TV apparaît,
   « Connexion au PC Sav TV… », puis l'accueil de Sav TV.
4. C'est fini. Vous pouvez remettre **Key Server** sur OFF si vous voulez (ce n'est pas obligatoire).

**Où est Sav TV ensuite ?** Bouton **Accueil** : l'icône **Sav TV** est au bout de la rangée d'applis.
Pour la rapprocher : restez appuyé sur OK sur l'icône (ou choisissez « Modifier »), puis déplacez-la.

---

## Pourquoi le PC doit être allumé régulièrement

![Le compteur du mode développeur](img/lg_session.png)

Le mode développeur de LG a un **compteur d'environ 1000 heures** (à peu près **6 semaines**).
Si le compteur arrive à zéro et que la télé redémarre, LG **coupe le mode développeur et retire Sav TV**
de la télé.

**Le PC s'en occupe tout seul** : chaque jour, l'appli Sav TV du PC remet ce compteur au maximum
(comme le bouton **EXTEND** de l'appli Developer Mode). Il lui faut seulement **internet** ; la télé
peut être éteinte.

Ce qu'il faut retenir :

- laissez l'appli Sav TV **démarrer avec Windows** (réglage par défaut) ;
- si le PC reste éteint plus de 5 semaines (vacances…), l'appli Sav TV du PC vous prévient au
  rallumage si le compteur est bas ; vous pouvez aussi appuyer vous-même sur **EXTEND** dans
  l'appli Developer Mode de la télé ;
- si Sav TV a disparu de la télé : refaites l'**étape 3** (se reconnecter, Dev Mode Status sur ON),
  l'**étape 4** (Key Server sur ON), puis **Installer** sur le PC. La phrase de passe aura changé :
  recopiez la nouvelle. Comptez 5 minutes ; vos réglages Sav TV sont sur le PC, rien n'est perdu.

---

## La télécommande dans Sav TV

| Bouton LG | Dans Sav TV |
|---|---|
| Flèches et **OK** (molette) | Se déplacer, choisir |
| **Retour** (flèche arrondie) | Revenir en arrière ; sur l'accueil de Sav TV, quitter Sav TV |
| Touches de **couleur** (rouge, vert, jaune, bleu) | Les mêmes raccourcis que sur la télé Samsung |
| **CH +** / **CH −** | Chaînes (comme sur la Samsung) |
| Lecture, Pause, Stop | Lecture des vidéos |

Avec la **Magic Remote** (télécommande avec pointeur) : un pointeur apparaît quand on la bouge ;
utilisez plutôt les **flèches** et **OK**, Sav TV est fait pour ça. Le pointeur disparaît tout seul.

---

## En cas de problème

| Ce que vous voyez | Que faire |
|---|---|
| Le PC dit « **Activez le mode développeur** » | Étape 3 : dans l'appli Developer Mode, « Dev Mode Status » doit être sur **ON**. La télé et le PC doivent être sur la même box. |
| Le PC dit « **mettez Key Server sur ON** » | Étape 4 : ouvrez Developer Mode, Key Server sur **ON**, laissez l'écran affiché, puis **Continuer**. |
| Le PC dit « **Cette phrase ne correspond pas** » | Recopiez les 6 caractères en bas à gauche de Developer Mode, majuscules comprises (0/O, 1/I). |
| L'appli Developer Mode refuse le compte | Vérifiez l'e-mail et le mot de passe sur le PC (site de l'étape 1) ; le compte doit avoir été **confirmé** par le lien reçu par e-mail. La télé doit avoir internet. |
| Sav TV a **disparu** de la télé | Compteur épuisé, ou compte utilisé sur une autre télé : refaites les étapes 3, 4 et 5. |
| La télé affiche « **Le PC Sav TV ne répond pas** » | Le PC est-il allumé (pas en veille), Sav TV lancé, sur la même box ? L'appli réessaie toute seule ; **OK** pour réessayer tout de suite. |
| Après une **mise à jour de la télé**, plus de Sav TV | Ouvrez Developer Mode : si « Dev Mode Status » est sur OFF, refaites les étapes 3, 4 et 5. |

Bon à savoir (règles de LG) : le mode développeur se coupe aussi si la télé est **redémarrée 10 fois
sans être connectée** au réseau. Laissez la télé branchée à la box.

---

## Ce que le PC garde (pour les curieux)

Dans le dossier de Sav TV du PC (`%ProgramData%\SavTV\tvsetup\webos\`), pour chaque télé LG :
la **clé** donnée par la télé (elle-même protégée par la phrase de passe), la **phrase de passe** et le
**jeton** du compteur, ces deux derniers **chiffrés par Windows** pour ce PC : un autre PC ne peut pas
les lire. Rien n'est envoyé ailleurs, sauf la remise à zéro du
compteur chez LG.

### Comment le PC installe Sav TV (détails techniques)

1. Clé : `http://<télé>:9991/webos_rsa` (servie quand « Key Server » est sur ON), déchiffrée avec la phrase de passe.
2. Connexion SSH : `prisoner@<télé>`, port **9922** (le canal du mode développeur).
3. Copie du paquet `fr.savinien.savtv_<version>_all.ipk` dans `/media/developer/temp`, installation par
   `luna-send-pub … com.webos.appInstallService/dev/install`, puis ouverture par
   `com.webos.applicationManager/launch`.
4. Compteur : le jeton de la télé (`/var/luna/preferences/devmode_enabled`) est envoyé chaque jour à
   `developer.lge.com/secure/ResetDevModeSession.dev` ; le temps restant se lit avec `CheckDevModeSession.dev`.

Le paquet de la télé n'est qu'un **lanceur** : il retrouve le PC et charge Sav TV depuis le PC à chaque
démarrage. Les mises à jour de Sav TV arrivent donc **sans réinstaller** l'appli de la télé.
