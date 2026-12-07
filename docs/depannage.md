# Dépannage

Quatre situations courantes, et quoi faire. Les guides détaillés par marque sont dans [Installer Sav TV sur ma télé](installer-sur-ma-tele.md).

**Où regarder sur le PC :** la page **Sav TV** (raccourci du menu Démarrer). Elle montre l'adresse du PC pour la télé (carte « Sur la télé »), les télés qui utilisent Sav TV, l'état des mises à jour et, en bas, **« Diagnostic »** → **« Afficher le journal »**.

---

## La télé ne trouve pas le PC

Ce que vous pouvez voir sur la télé :

| Télé | Message |
|---|---|
| Samsung, LG | « Recherche du PC Sav TV sur le réseau… » puis « Le PC Sav TV ne répond pas » |
| Android TV, Google TV, Fire TV | écran « Sav TV — réglages » avec « Serveur injoignable » |
| Dans Sav TV | « Serveur injoignable — réessai… » |

![Le PC Sav TV ne répond pas](../tvsetup/savtv_tvsetup/guides/img/lanceur_pc_absent.png)

À vérifier, dans l'ordre :

1. **Le PC est-il allumé**, et pas en veille ? (Voir la section suivante.)
2. **La télé et le PC sont-ils sur la même box ?** Pas de Wi-Fi « invité », pas de répéteur qui crée un autre réseau. Sur la télé, l'état du réseau doit montrer la même box que le PC.
3. **Attendez quelques secondes** : la télé réessaie toute seule. Sur Samsung et LG, **OK** réessaie tout de suite (**Retour** quitte). Sur Android TV / Fire TV, choisissez **« Enregistrer et ouvrir »**.
4. **L'adresse du PC a changé** (après une coupure de la box, par exemple) : rien à faire, l'appli de la télé balaie le réseau et retrouve le PC toute seule. Pour que l'adresse ne change plus, réservez-la dans la box (« bail DHCP statique »).
5. **La télé demande « Adresse du serveur Sav TV »** : tapez l'adresse affichée par la page Sav TV du PC (carte « Sur la télé »), puis **OK**.
6. **Toujours rien ?** Le pare-feu de Windows bloque peut-être Sav TV : relancez l'installeur `SavTV-Setup-<version>.exe` (il recrée les règles du pare-feu ; vos réglages sont gardés).

Dans le navigateur d'une télé (Philips, Hisense VIDAA, Panasonic…), « Page introuvable » ou « Impossible de se connecter » veut dire la même chose : vérifiez les points 1, 2 et l'adresse tapée (avec `:8899` à la fin).

---

## Le PC est éteint ou en veille

La télé reçoit tout par le PC : **PC éteint ou en veille = pas de Sav TV**. L'appli de la télé attend et réessaie toute seule ; dès que le PC est rallumé, elle repart.

- **Au démarrage du PC**, Sav TV démarre tout seul (c'est un service Windows) : pas besoin d'ouvrir de session ni d'ouvrir la page Sav TV.
- **La veille** : pendant qu'une télé utilise Sav TV (dans les 10 dernières minutes), le PC ne se met pas en veille tout seul. Pour éviter toute coupure, cliquez sur **« Ne jamais mettre le PC en veille (sur secteur) »** dans la page Sav TV du PC (le bouton n'apparaît que si la veille est réglée).
- L'écran du PC peut s'éteindre : ça ne gêne pas.
- **La page Sav TV du PC affiche « Sav TV ne répond pas »** : juste après l'installation, patientez une minute. Sinon redémarrez le PC. Si ça continue, réinstallez Sav TV avec le même fichier : vos réglages sont gardés.

---

## Une mise à jour a raté : retour à la version d'avant

Normalement, il n'y a **rien à faire** : le PC s'en occupe.

Comment ça marche :

1. Le PC télécharge la nouvelle version publiée et vérifie le fichier (somme SHA-256 et taille). Un fichier abîmé ou incomplet est refusé : **rien n'est changé**.
2. Avant de remplacer quoi que ce soit, le PC garde une **copie de la version en place**.
3. Après la mise à jour, il attend que le serveur Sav TV réponde (jusqu'à 6 minutes). **S'il ne répond pas, la copie revient toute seule** et la version fautive est mise de côté : elle ne sera plus installée automatiquement.
4. Si le PC est coupé **en pleine mise à jour**, il vérifie au redémarrage suivant et revient à l'ancienne version si besoin.

Ce que vous pouvez faire :

- Voir ce qui s'est passé : page Sav TV du PC, carte **« Mises à jour »** → **« Journal »** (même contenu que le fichier `C:\ProgramData\SavTV\updates\update.log`).
- Réessayer : bouton **« Mettre à jour »**. Il retente aussi une version mise de côté.
- Pas d'Internet au moment de la vérification : le bouton répond « Impossible de vérifier pour le moment (Internet ?) ». La vérification automatique recommence au prochain démarrage du PC et chaque jour.
- Une télé était éteinte pendant la mise à jour : la carte indique « en attente (nouvel essai à la prochaine vérification) ». Sur Samsung et LG, l'appli de la télé charge de toute façon Sav TV depuis le PC à chaque démarrage.

**Pour un technicien — revenir à la main à la version d'avant** (seulement si une copie existe, c'est-à-dire après une mise à jour). Dans un terminal **administrateur** :

```bat
cd /d C:\ProgramData\SavTV\pc
"C:\Program Files\Sav TV\python\python.exe" -m savtv_update retour
```

La version en cours est alors mise de côté. Autre solution : télécharger l'ancien `SavTV-Setup-<version>.exe` dans la [page des versions](../../../releases) et le lancer ; les réglages sont gardés. Attention : la vérification automatique suivante réinstallera la dernière version, sauf si elle a été mise de côté (commande ci-dessus).

---

## LG : Sav TV a disparu de la télé (environ 42 jours)

Sur les télés LG, Sav TV passe par le **mode développeur** de LG. Ce mode a un **compteur d'environ 1000 heures** (à peu près 42 jours, 6 semaines). Si personne ne le remet à zéro, LG coupe le mode développeur au redémarrage suivant de la télé et **supprime Sav TV**.

![Le compteur du mode développeur LG](../tvsetup/savtv_tvsetup/guides/img/lg_session.png)

**Le PC s'en occupe tout seul** : une fois par jour (et quelques minutes après son démarrage), il remet le compteur au maximum chez LG. Il lui faut seulement **Internet** ; la télé peut être éteinte. Donc :

- laissez le PC allumé régulièrement : un PC éteint plus de 5 à 6 semaines (vacances…) ne peut plus prolonger ;
- avant un long départ, vous pouvez aussi appuyer sur **EXTEND** dans l'appli **Developer Mode** de la télé ;
- un compte LG Developer ne sert qu'à **une** télé : s'il est utilisé sur une autre télé LG, la première perd le mode développeur (et Sav TV) ;
- règle de LG : le mode développeur se coupe aussi si la télé est redémarrée **10 fois sans être connectée** au réseau.

**Sav TV a disparu ? Réinstallation en 5 minutes :**

1. Sur la télé, ouvrez **Developer Mode** (si l'appli a disparu aussi, réinstallez-la depuis LG Content Store).
2. Connectez-vous avec le compte LG Developer, mettez **« Dev Mode Status »** sur **ON** (la télé redémarre).
3. Rouvrez Developer Mode, mettez **« Key Server »** sur **ON** et laissez l'écran affiché.
4. Sur la page Sav TV du PC : **« Chercher les télés »** → **« Installer Sav TV »** à côté de la télé LG.
5. Recopiez la **nouvelle** phrase de passe (en bas à gauche de Developer Mode).

Vos réglages Sav TV sont sur le PC : rien n'est perdu.

---

## Autres soucis connus

- **Samsung : le mode développeur a disparu** (après une mise à jour de la télé) : refaites les étapes 1 et 2 de la partie Samsung, puis « Installer Sav TV » sur le PC.
- **Samsung : erreur 118** (« Une autre version de Sav TV est déjà sur la télé ») : répondez **Oui**, le PC supprime l'ancienne Sav TV puis installe la nouvelle. Les messages Samsung sont tous dans [samsung.md](../tvsetup/savtv_tvsetup/guides/samsung.md#problèmes-fréquents).
- **Android TV : aucune fenêtre « Autoriser »** : dans Options pour les développeurs, désactivez puis réactivez **Débogage USB**, puis **Réessayer** sur le PC. Les autres cas : [android.md](../tvsetup/savtv_tvsetup/guides/android.md#en-cas-de-souci).
