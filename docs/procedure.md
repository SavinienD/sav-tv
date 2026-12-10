# Sav TV : la procédure de bout en bout


---

## 1. Comment ça marche, en une image

```
  Appli Windows « Films & séries »  ── choisir un film / une série, VF ou VO
            │
            ▼
  Radarr (films) / Sonarr (séries)   ── savent QUOI télécharger
            │   demandent à
            ▼
  Prowlarr                           ── cherche sur les sites de torrents
            │   envoie le torrent choisi à
            ▼
  qBittorrent                        ── télécharge
            │   une fois fini, Radarr/Sonarr rangent le fichier dans
            ▼
  Jellyfin (vidéothèque)             ── « Ma vidéothèque »
            │   lu par
            ▼
  Relais Sav TV (PC, port 8899)      ── sert les films à la télé
            │
            ▼
  Sav TV sur la télé                 ── lecteur façon Netflix
```

Tout tourne sur **le PC**. Le PC doit être **allumé** et sur **la même box** que les télés.

---

## 2. Installer Sav TV (une seule fois)

### 2.1 Sur le PC
1. Télécharger l'installeur : https://github.com/SavinienD/sav-tv/releases/latest (fichier `SavTV-Setup-x.y.z.exe`).
2. L'ouvrir et suivre l'assistant.

### 2.2 Sur chaque télé
Sur le PC : page **Sav TV** (menu Démarrer) → carte **« Installer Sav TV sur une télé »** → **Chercher les télés** → **Installer Sav TV** à côté de la télé. Le PC affiche les étapes avec des images puis installe tout seul.

À faire une seule fois sur la télé :

| Télé | À faire sur la télé |
|---|---|
| Samsung (2017 et plus) | Maison → Applications → taper **1 2 3 4 5** → Developer mode **ON** → taper l'adresse du PC affichée par la page Sav TV → OK → **débrancher la prise 30 s**, rebrancher → « Continuer » sur le PC. Télés de 2023 et plus : se connecter une fois au compte Samsung (le PC ouvre la page). |
| LG (webOS) | Compte gratuit sur webostv.developer.lge.com → appli **Developer Mode** (LG Store) → s'y connecter → **Dev Mode Status ON** puis **Key Server ON**. Une télé LG = un compte. |
| Android TV / Google TV | Paramètres → À propos → 7 clics sur « Build » → Options pour les développeurs → **Débogage USB** → accepter « Autoriser ». |
| Fire TV | Options pour les développeurs → **Débogage ADB** → accepter « Autoriser ». |
| Autres (Hisense, Panasonic…) | Ouvrir Sav TV dans le **navigateur** de la télé, à l'adresse donnée par la page du PC. |

Retrouver l'appli sur la télé : Maison → Applications → **Sav TV** (souvent en bas). Pour l'accueil : se placer dessus → bas (ou OK maintenu) → « Ajouter à l'accueil ».

Guide détaillé avec images : https://github.com/SavinienD/sav-tv/blob/main/docs/installer-sur-ma-tele.md

### 2.3 Mises à jour
Automatiques. Quand le PC se met à jour, il remet à niveau les télés déjà installées. Si une télé est éteinte, il réessaie le lendemain.

---

## 3. Au quotidien : l'appli Windows « Films & séries »

Raccourci **« Sav TV - Films & séries »** sur le Bureau.

### 3.1 Choisir la télé
- À l'ouverture, la fenêtre **« Sur quelle télé ? »** liste toutes les Sav TV ouvertes (nom de la télé, marque, allumée ou en veille).
- Plusieurs Sav TV sur la même télé : **Montrer** affiche le code à 4 chiffres sur l'écran concerné, pour savoir laquelle est laquelle.
- **Renommer** : « Salon », « Chambre »…
- **Choisir** : tous les « Lire sur la télé » partent vers cette Sav TV.
- Changer plus tard : clic sur le bouton de la télé en haut de l'appli.
- Une télé manque : l'allumer et ouvrir Sav TV dessus. Elle apparaît en quelques secondes.

### 3.2 Télécharger un film ou une série
1. Ouvrir la fiche (recherche en haut, ou un clic sur une affiche).
2. **Télécharger** :
   - **Série** : toute la série, **une saison**, ou **un épisode** ;
   - **Langue** : **VF**, **VO** (sous-titres FR si possible) ou **Peu importe** (le plus rapide).
3. Sav TV prend la version **la mieux partagée** dans la langue demandée. **MULTi** = VF et VO dans le même fichier : on choisit la langue sur la télé.
4. Un message dit le résultat : « lancé », « aucune version en VF bien partagée : réessaie avec Peu importe », ou « encore au cinéma : se téléchargera tout seul dès qu'une version existe ».

### 3.3 Suivre les téléchargements
Barre en bas de l'appli → **Gérer** (ou bouton « Téléchargements » en bas à droite) :
- affiche, titre, **saison et épisodes**, progression, vitesse, temps restant ;
- **⏸ / ▶** : pause, reprise ;
- **✕** : supprimer (confirmation). **Tout supprimer** par section ou pour tout le panneau ;
- après une suppression, Sav TV **vérifie sur le disque** que les fichiers sont effacés et l'affiche (« 2,4 Go effacés du PC, vérifié »). Le titre n'est plus surveillé : il ne revient pas tout seul.

### 3.4 Regarder
Quand un téléchargement est fini, le titre arrive dans **Ma vidéothèque** (appli Windows et télé), en général en quelques minutes.
- Depuis le PC : fiche → **Lire sur la télé**.
- Depuis la télé : Sav TV → Films et séries → Mes films / Mes séries.

---

## 4. Le lecteur sur la télé

| Touche | Effet |
|---|---|
| N'importe quelle touche | affiche le calque : titre en haut, barre et boutons en bas (disparaît après 4 s) |
| ◀ ▶ (calque masqué) | −10 s / +10 s ; maintenir = plus vite (30 s, 60 s, 180 s) |
| ▲ | se placer sur la barre pour avancer dans le film |
| OK, Lecture/Pause | pause / reprise |
| RETOUR | ferme le panneau ouvert, sinon quitte le lecteur |

Boutons : Lecture/Pause, −10 s, +10 s, **Audio et sous-titres** (piste audio, sous-titres, taille, fond), **Luminosité** (et contraste), **Vitesse**, **Épisode suivant**, **Épisodes**, **Infos**. Les réglages sont retenus.
Pendant le générique d'un épisode : carte **« Épisode suivant »** avec compte à rebours (OK = lancer, RETOUR = ignorer).

Limites connues sur Samsung : la luminosité **au-dessus** de 100 % et la vitesse peuvent être ignorées par la télé. Changer de piste audio fait travailler le PC (conversion de la vidéo en direct).

---

## 5. Problèmes fréquents

| Problème | Cause probable | Que faire |
|---|---|---|
| « Aucune version trouvée » | Film encore au cinéma, ou très peu partagé | Attendre (il est surveillé, il viendra seul), ou essayer « Peu importe » |
| Téléchargement très lent | Peu de sources pour ce torrent | Le supprimer et relancer : Sav TV choisira une autre version. Les torrents de moins de 5 sources sont refusés |
| Appli Windows « hors ligne » | L'appli est fermée | Relancer le raccourci du Bureau |
| Télé absente de « Sur quelle télé ? » | Télé en veille ou Sav TV fermé sur la télé | Allumer la télé, ouvrir Sav TV |
| Film fini mais absent de la télé | Jellyfin n'a pas encore rangé le fichier | Attendre quelques minutes |
| Plus rien ne se télécharge | Disque presque plein, ou conteneurs arrêtés | Libérer de la place (panneau Téléchargements → Tout supprimer), puis voir §6 |

---

## 6. Les téléchargements : ce qu'il faut sur le PC

Le bouton **Télécharger** de l'appli « Films & séries » s'appuie sur des logiciels à installer à part sur le même PC (Docker) :

| Service | Rôle | Port par défaut |
|---|---|---|
| Radarr | films | 7878 |
| Sonarr | séries | 8989 |
| Prowlarr | sites de torrents (relié à Radarr et Sonarr) | 9696 |
| qBittorrent | téléchargement | 8085 |
| Jellyfin | vidéothèque (installé avec Sav TV) | 8096 |

Leurs adresses et clés se mettent dans `dl_keys.json`, à côté du relais Sav TV (jamais dans le dépôt) :

```json
{
 "radarr": {"url": "http://127.0.0.1:7878", "key": "…", "profile": 4, "root": "/media/movies"},
 "sonarr": {"url": "http://127.0.0.1:8989", "key": "…", "profile": 4, "root": "/media/tv"},
 "qbittorrent": {"url": "http://127.0.0.1:8085", "user": "…", "pass": "…"}
}
```

Sans ces services, Sav TV marche normalement (chaînes, YouTube, replay, Ma vidéothèque) ; seul le bouton « Télécharger » ne fait rien.
