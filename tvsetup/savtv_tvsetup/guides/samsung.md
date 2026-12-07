# Installer Sav TV sur une télé Samsung

Ce guide vaut pour les **télés Samsung de 2017 et plus récentes** (système « Tizen » : l'écran d'accueil
avec le bandeau d'applis en bas). Pour une Samsung plus ancienne, voir [Autres télés](autres.md).

La préparation se fait **une seule fois** et prend environ 10 minutes. Ensuite Sav TV se met à jour
toute seule par le PC : on ne refait rien.

> **Ce qu'il vous faut**
> - la télé allumée et sa télécommande ;
> - le PC allumé, avec l'appli **Sav TV** ouverte (onglet « Télés ») ;
> - la télé et le PC branchés sur **la même box** (Wi-Fi ou câble, pas le Wi-Fi « invité »).

![La télé et le PC sur la même box](img/samsung_reseau.png)

---

## Étape 1 — Activer le « mode développeur » de la télé (une seule fois)

C'est un réglage caché qui autorise le PC à déposer Sav TV sur la télé.
L'appli Sav TV du PC vous affiche **l'adresse à taper** (4 nombres séparés par des points, par exemple
`192.168.1.20`). Gardez-la sous les yeux.

![Activer le mode développeur](img/samsung_devmode.png)

1. Appuyez sur le bouton **Maison** (Home) de la télécommande.
2. Allez sur **Applications** (ou « Applis ») dans le bandeau du bas, et validez.
3. Sur l'écran **Applications**, tapez **1 2 3 4 5** :
   - avec les chiffres de la télécommande s'il y en a ;
   - sinon avec le bouton **123** (ou « … ») de la télécommande, qui affiche un pavé de chiffres à l'écran.

   **À l'écran :** une fenêtre **« Developer mode »** s'ouvre.
   *Rien ne s'ouvre ? Retapez 1 2 3 4 5 un peu plus lentement, bien sur l'écran Applications.*
4. Mettez **Developer mode** sur **ON**.
5. Dans **Host PC IP**, effacez ce qui est écrit et tapez **exactement** l'adresse donnée par l'appli du PC.
6. Choisissez **OK**.
   **À l'écran :** un message demande de redémarrer la télé. Passez à l'étape 2.

## Étape 2 — Redémarrer vraiment la télé

Le bouton marche seul ne suffit pas (la télé se met juste en veille).

![Redémarrer la télé](img/samsung_redemarrer.png)

1. **Débranchez la prise** de la télé, attendez **30 secondes**, rebranchez-la et rallumez-la.
   *Autre façon : maintenez le bouton marche de la télécommande jusqu'à voir le logo Samsung.*
2. Attendez que l'écran d'accueil s'affiche.

**À l'écran :** en haut de l'écran Applications, la mention **« Developer mode »** est maintenant affichée.

## Étape 3 — Sur le PC : « Continuer »

Cliquez sur **Continuer** dans l'appli Sav TV du PC. Tout le reste est automatique :

- le PC prépare Sav TV pour **votre** télé et la signe (environ 10 secondes) ;
- il la copie sur la télé puis l'installe (environ 1 minute) ;
- il vérifie que la télé a bien la bonne version.

**À l'écran du PC :** « Sav TV … est installée ».
**Sur la télé :** rien de spécial ne s'affiche pendant l'installation, c'est normal.

## Étape 4 — Seulement pour les télés récentes (2023 et plus) : compte Samsung

Les Samsung récentes n'acceptent que les applis signées par Samsung. L'appli du PC s'en charge, mais il
faut se connecter **une fois** à un compte Samsung (gratuit). Si votre télé est concernée, l'appli du PC
vous le dit et ouvre la page toute seule.

![Se connecter au compte Samsung](img/samsung_compte.png)

1. Une page **Samsung Account** s'ouvre dans le navigateur du PC.
2. Connectez-vous avec l'**adresse e-mail et le mot de passe** de votre compte Samsung (celui de la télé
   ou du téléphone). Pas de compte ? Choisissez **Créer un compte** sur la même page.
   *Évitez le bouton « Continuer avec Google » : il ne marche pas toujours pour ça.*
3. **À l'écran :** « Connexion Samsung réussie. Vous pouvez fermer cette page ».
4. Revenez à l'appli Sav TV et cliquez sur **Continuer**.

## Trouver Sav TV sur la télé

1. Bouton **Maison** > **Applications** : **Sav TV** est dans la liste (souvent tout en bas).
2. Pour l'avoir sur l'accueil : placez-vous sur **Sav TV**, appuyez sur **bas** (ou maintenez **OK**)
   et choisissez **Ajouter à l'accueil**.
3. Au premier lancement, Sav TV affiche « Recherche du PC Sav TV sur le réseau… » quelques secondes :
   le PC doit être **allumé**.

---

## Bon à savoir

- **Les mises à jour arrivent par le PC** : l'appli de la télé est un petit « lanceur » qui va chercher
  Sav TV sur le PC à chaque démarrage. On ne réinstalle presque jamais.
- **Le mode développeur peut rester activé** : il ne gêne pas la télé au quotidien.
- **L'adresse du PC peut changer** (après une coupure de la box, par exemple). Pour **regarder** Sav TV,
  ce n'est pas grave : le lanceur retrouve le PC tout seul. Ça ne compte que pour une **réinstallation** :
  l'appli du PC dira alors « La télé attend un autre ordinateur » → refaites l'étape 1 avec la nouvelle
  adresse, puis l'étape 2.
- **Le PC garde un « certificat »** (une sorte de signature) dans son dossier Sav TV. Il sert à mettre à
  jour Sav TV sur la télé : ne supprimez pas le dossier `%ProgramData%\SavTV\tvsetup\tizen`. S'il est perdu,
  il faudra supprimer Sav TV de la télé avant de la réinstaller (l'appli du PC le propose).

## Problèmes fréquents

| Ce que dit l'appli du PC | Ce qu'il faut faire |
|---|---|
| « La télé ne répond pas » | Allumez la télé (pas en veille). Vérifiez qu'elle est sur la même box que le PC : Paramètres > Général > Réseau > État du réseau. |
| « Activez le mode développeur… » | Faites l'étape 1, puis l'étape 2. |
| « Le mode développeur est activé, mais la télé doit être redémarrée » | Débranchez la télé 30 secondes (étape 2). Le bouton marche seul ne suffit pas. |
| « La télé attend un autre ordinateur » | L'adresse tapée à l'étape 1 n'est plus celle du PC. Refaites l'étape 1 avec l'adresse affichée par l'appli, puis l'étape 2. |
| « La télé refuse la connexion » | Si la télé affiche une question, choisissez **Autoriser**. Fermez Tizen Studio s'il est ouvert sur un PC de la maison (la télé n'accepte qu'un ordinateur à la fois). Sinon débranchez la télé 30 secondes. |
| « Une autre version de Sav TV (signée autrement) est déjà sur la télé » (erreur **118**) | Répondez **Oui** : l'appli supprime l'ancienne Sav TV puis installe la nouvelle. Les réglages de Sav TV sur la télé repartent de zéro. |
| « La télé bloque l'identifiant de Sav TV » (erreur **118, -22**) | Supprimez Sav TV à la main (image ci-dessous), redémarrez la télé (étape 2), puis « Continuer ». |
| « La télé n'est pas à la bonne date/heure » | Paramètres > Général > Gestionnaire système > Heure > Horloge : **Auto**. Puis « Continuer ». |
| « Plus assez de place sur la télé » (erreur **116**) | Supprimez une appli que vous n'utilisez pas (même méthode que ci-dessous), puis « Continuer ». |
| « Cette télé exige un certificat Samsung » | Faites l'étape 4 (compte Samsung). |
| La page Samsung ne s'ouvre pas | Copiez l'adresse affichée par l'appli du PC dans le navigateur (Chrome, Edge…). |
| Le mode développeur a disparu (après une mise à jour de la télé) | Refaites l'étape 1 et l'étape 2. |
| Sav TV affiche « Recherche du PC Sav TV sur le réseau… » ou « Le PC Sav TV ne répond pas » | Allumez le PC et ouvrez l'appli Sav TV. Vérifiez que la télé et le PC sont sur la même box. |

### Supprimer Sav TV de la télé (seulement si on vous le demande)

![Supprimer une ancienne Sav TV](img/samsung_supprimer.png)

1. Bouton **Maison** > **Applications**.
2. **Roue dentée** (Paramètres) en haut à droite.
3. Choisissez **Sav TV**, puis **Supprimer**, et confirmez.
4. Revenez au PC et cliquez sur **Continuer**.

## Si rien ne marche

Utilisez le **navigateur de la télé** (appli « Internet ») en attendant : l'appli du PC affiche l'adresse
à taper (voir [Autres télés](autres.md)). Et ouvrez une issue sur la page GitHub de Sav TV avec le message affiché par l'appli du PC
(bouton « Détails »).
