# savtv-tvsetup : installer Sav TV sur la télé

Module Python appelé par l'appli PC Sav TV : il **détecte les télés** du réseau et **installe Sav TV**
dessus selon la marque, ou donne la solution de repli.

| Télé | Paquet | Comment | Ce que l'utilisateur fait une fois |
|---|---|---|---|
| Samsung Tizen 2017+ | `.wgt` signé **sur le PC de l'utilisateur** | client sdb en Python pur (port 26101) | mode développeur (Applis → 12345 → ON → IP du PC → redémarrage) ; compte Samsung si Tizen ≥ 7 (2023+) |
| LG webOS | `.ipk` (Python pur) | SSH mode développeur (9922, `prisoner`), `luna-send …/dev/install` | appli « Developer Mode » + compte LG Developer, Key Server ON, phrase de passe |
| Android TV / Google TV / Fire TV | `.apk` (savtv_android) | `tools/adb/adb.exe` sur un serveur adb **séparé (5039)** | options développeur → débogage (USB/réseau ou sans fil) → « Autoriser » |
| Philips Saphi, Hisense VIDAA, Panasonic, vieille Samsung | — | navigateur de la télé : `IP_DU_PC:8899` | taper l'adresse une fois, favori |
| Roku, Chromecast simple | — | Windows + K (Miracast) / Chrome « Caster l'onglet » | — |

## Le lanceur (commun Tizen / webOS)

Le paquet télé ne contient **pas** l'appli : `savtv_tvsetup/boot/` (index.html + boot.js, ES5) trouve le PC
(`localStorage.savtv_server` → adresse gravée à l'installation → noms du PC → balayage du /24 sur
`:8899/ping`), puis charge `<serveur>/app/index.html` **dans son propre document** (`<base href>`, scripts
rejoués dans l'ordre). Conséquences : l'appli garde les API de la télé (`tizen`, webOS), et **une mise à
jour du PC met à jour la télé** sans réinstaller. Sans PC : écran « Le PC Sav TV ne répond pas », nouvel
essai automatique, OK = réessayer, Retour = quitter. Adaptateur webOS : `webos/shim-webos.js`
(461 → 10009, CH±, objet `tizen` minimal, sortie).

## Utilisation

```python
import sys; sys.path.insert(0, r"C:\…\savtv-tvsetup")
from savtv_tvsetup import installer as I
tvs = I.scan()                          # ~4 s, lecture seule (SSDP, mDNS, GET d'info, ports)
r = I.install(tvs[0], report=print)     # {"status": "ok" | "need_user" | "error", ...}
# need_user : afficher r["msg"], r["steps"], r["image"] (guides/img), demander r["field"] s'il existe,
#             puis I.install(tv, **{r["field"]: valeur})   (field None = « C'est fait, continuer »)
I.keepalive_all()                       # 1 fois par jour : session développeur LG (sinon appli supprimée ~42 j)
```

CLI : `python -m savtv_tvsetup scan|identify|install|status|keepalive|build|guide [--json]`.

Paquets génériques : `python scripts/build_all.py` → `build/` (`SavTV-tizen-demo.wgt` signé avec un
certificat de démo, `SavTV_<v>_all.ipk`, `SavTV_<v>.apk`, `guides/` HTML, `MANIFEST.json` avec SHA-256).
Guides : `savtv_tvsetup/guides/*.md` (+ `python -m savtv_tvsetup.guides.render`), captures :
`python scripts/capture_guides.py`.

## Page admin de l'appli PC (savtv-pc)

Extension « tv » : `savtv-pc/pc/plugins/tv.py` (API `/api/pc/tv/state|scan|install|job/<id>|guide/<marque>|img/<nom>|keepalive|redeploy`,
installations en tâche de fond, entretien LG quotidien via `start(ctx)`) et `savtv-pc/pc/admin/plugins/tv.js` (carte « Installer
Sav TV sur une télé » : recherche, installation pas à pas avec schémas, champs à remplir, guide intégré). Le module est cherché
dans `SAVTV_TVSETUP_SRC`, `<pc>/tvdeploy`, `<data>/pc/tvdeploy`, `~/savtv-tvsetup`. Banc : `python tests/test_admin_tv.py [--real-scan]`
(vrai admin.py sur un port libre, télés fictives 10.255.255.x).

## Tests (sans télé)

`python tests/run_all.py` : détection (classement), Tizen (signature identique octet pour octet au CLI
officiel, faux sdbd), webOS (ipk comparé à un paquet ares-package, faux SSH, prolongation), Android
(fausse télé + émulateur Android TV si `SAVTV_TEST_ADB_TARGET`), lanceur dans Chrome headless (appli
chargée depuis un serveur de test, balayage, PC absent, adaptateur webOS), ES5.

## À savoir

- Données à **garder** : `%ProgramData%\SavTV\tvsetup` (ou `SAVTV_TVSETUP_DATA`) (certificat auteur Tizen : perdu = erreur 118 et
  désinstallation obligatoire ; clés LG chiffrées DPAPI « machine » : lisibles par le service et par l'utilisateur de CE PC seulement).
- Garde-fou de développement : `<données>\protected.json` (local, hors dépôt) liste des
  télés à ne jamais toucher ; `installer.install` et les modules de plateforme refusent.
- Dépendances : `cryptography`, `Pillow`, `paramiko==3.5.1` (+ `pynacl`, `bcrypt`) ; `lxml` pour les
  tests ; binaires `tools/adb/`. Pare-feu : règle entrante pour `adb.exe` (`android.adb.firewall_rule_cmd()`)
  et pour le relais (8899).
- Une seule connexion sdb à la fois sur une Samsung (fermer Tizen Studio).
- Un compte LG Developer = une seule télé LG à la fois.
