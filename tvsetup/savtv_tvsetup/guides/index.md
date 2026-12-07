# Installer Sav TV sur la télé

Sav TV, c'est **le PC** (qui prépare les chaînes, YouTube, Twitch, vos vidéos…) et **une appli sur la télé**
qui affiche tout ça avec la télécommande. Le PC doit rester **allumé** quand on regarde la télé.

![Principe](img/principe.png)

## Ce qu'il faut

- Le PC avec Sav TV installé (icône Sav TV près de l'horloge).
- La télé et le PC branchés sur **la même box** (Wi-Fi ou câble ; pas le Wi-Fi « invité »).
- La télécommande de la télé, et 10 à 15 minutes la première fois.

## Comment ça se passe

1. Dans l'appli Sav TV du PC, ouvrez **« Télés »** puis **« Chercher les télés »**.
   Le PC trouve les télés de la maison et affiche leur marque et leur modèle.
2. Cliquez sur votre télé puis **« Installer Sav TV »**.
3. Le PC vous dit quoi faire **sur la télé** (une seule fois : activer un mode spécial
   avec la télécommande), avec des images. Ensuite tout est automatique.
4. L'appli **Sav TV** apparaît dans la liste des applis de la télé. Elle trouve le PC toute seule.

| Votre télé | Guide | Ce que vous faites une fois |
|---|---|---|
| Samsung (2017 et plus) | [Samsung](samsung.md) | Mode développeur : Applis → 1 2 3 4 5 → ON → adresse du PC → redémarrer la télé |
| LG (webOS) | [LG](lg.md) | Appli « Developer Mode » + compte LG gratuit ; le PC entretient ensuite la session |
| Android TV / Google TV (Sony, TCL, Philips Android, Hisense Android, Xiaomi…) | [Android](android.md) | Options pour les développeurs → Débogage, puis « Autoriser » sur la télé |
| Fire TV Stick | [Android](android.md) | Options pour les développeurs → Débogage ADB |
| Philips, Hisense VIDAA, Panasonic, Roku, Chromecast… | [Autres](autres.md) | Navigateur de la télé, ou écran du PC envoyé sur la télé |

![Quelle solution pour quelle télé](img/arbre_choix.png)

## Les mises à jour

L'appli de la télé est un **lanceur** : elle va chercher Sav TV **sur le PC** à chaque démarrage.
Quand le PC se met à jour, la télé a la nouvelle version **sans rien réinstaller**.

## Si la télé affiche « Le PC Sav TV ne répond pas »

![PC absent](img/lanceur_pc_absent.png)

- Le PC est-il **allumé** (pas en veille) et Sav TV lancé ?
- La télé et le PC sont-ils sur la **même box** ?
- L'appli réessaie toute seule ; vous pouvez aussi appuyer sur **OK** pour réessayer tout de suite.
- Si le PC a changé d'adresse, l'appli le retrouve toute seule sur le réseau (quelques secondes).

## Ce qui reste chez vous

Rien n'est envoyé ailleurs : la télé parle seulement au PC de la maison. Les comptes (YouTube, Twitch…)
et les vidéos restent sur **votre** PC.
