"""Installation de Sav TV sur Android TV / Google TV / Fire TV / boîtiers Android, par adb (réseau).

Flux de :func:`install` (chaque étape est idempotente, on peut relancer autant de fois qu'il faut) :

1. serveur adb à nous (port 5039, voir ``adb.py``) ;
2. connexion à la télé : ``adb connect IP:5555`` (« Débogage USB » / « Débogage ADB » ouvre ce port sur la
   plupart des télés) ; sinon « Débogage sans fil » (Android 11+) : ``adb pair`` avec le code à 6 chiffres
   puis ``adb connect`` sur le port de connexion (trouvés en mDNS quand c'est possible) ;
   fenêtre « Autoriser le débogage » sur la télé -> on attend puis ``NeedUser`` ;
3. lecture de la télé (getprop : marque, modèle, version d'Android, est-ce une télé) ;
4. ``adb install -r`` seulement si la version installée est plus ancienne (mise à jour sans perdre les
   réglages) ; autre signature -> ``NeedUser(confirm_uninstall)`` ;
5. lancement avec l'adresse du PC : ``am start -n fr.savinien.savtv/.MainActivity --es server URL`` ;
   si l'APK ne connaît pas encore cet extra et affiche l'écran « Sav TV — réglages », on remplit le champ
   (uiautomator + input) ;
6. vérification : processus vivant, version installée, appli au premier plan, écran de réglages absent.

Paramètres reconnus (``**params``, réponses de l'utilisateur ou options de l'appli PC) :
- ``pairing_code`` : code à 6 chiffres du « Débogage sans fil » ; la chaîne peut aussi contenir l'adresse
  d'association « IP:port » (ex. ``"482913 192.168.1.50:37123"``) ;
- ``pair_port`` : port d'association (si non trouvé en mDNS ni dans ``pairing_code``) ;
- ``connect_port`` : port de connexion (« Adresse IP et port » du Débogage sans fil, ou autre que 5555) ;
- ``confirm_uninstall`` : True pour désinstaller une ancienne Sav TV signée autrement ;
- ``apk`` : chemin d'un APK précis ; ``force`` : réinstaller même si la version est identique ;
- ``launch`` (défaut True) ; ``auth_wait`` : secondes d'attente de la fenêtre « Autoriser » (défaut 25) ;
- ``keep_connected`` (défaut False) : ne pas faire ``adb disconnect`` à la fin.

Autres fonctions : :func:`update` (= install), :func:`discover` (appareils qui annoncent adb en mDNS, lecture
passive), :func:`shutdown` (arrête notre serveur adb en quittant l'appli PC),
``adb.firewall_rule_cmd()`` (règle de pare-feu à créer par l'installeur Windows, en administrateur).
Testé de bout en bout sur un émulateur Android TV 14 (voir tests/test_android.py, classe TestEmulator).
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Optional

from .. import common
from ..common import ANDROID_PACKAGE, BUILD_DIR, WEBAPP_SRC, InstallError, NeedUser
from .adb import Adb
from .apk import apk_info

PLATFORM = "android"
ACTIVITY = ANDROID_PACKAGE + "/.MainActivity"
DEFAULT_PORT = 5555
SETUP_MARKERS = ("Enregistrer et ouvrir", "Sav TV — réglages")

__all__ = ["install", "update", "find_apk", "probe", "discover", "shutdown", "parse_pairing", "PLATFORM"]


# --------------------------------------------------------------------------- APK

def _apk_candidates() -> list:
    """APK « public » seulement (sans adresse de PC gravée) : SAVTV_APK, <DATA>\\apk (DATA = parent du
    dossier de données tvsetup), <ProgramData>\\SavTV\\apk,
    build/, puis tv-iptv/android/SavTV-androidtv-public-*.apk (poste de développement)."""
    import os
    c = []
    env = os.environ.get("SAVTV_APK")
    if env:
        c.append(Path(env))
    dirs = [common.data_dir().parent / "apk"]          # <DATA>\apk (mise à jour : APK de la Release)
    pd = common._programdata()
    if pd and pd / "apk" not in dirs:
        dirs.append(pd / "apk")
    for d in dirs:
        c += sorted(d.glob("SavTV*.apk"))
    c += sorted(BUILD_DIR.glob("SavTV_*.apk"))
    c += sorted((WEBAPP_SRC / "android").glob("SavTV-androidtv-public-*.apk"))
    return [p for p in c if p.is_file()]


def find_apk(path: Optional[str] = None) -> tuple:
    """(chemin, infos) de l'APK à installer : ``path`` sinon le plus haut versionCode trouvé
    (build/SavTV_*.apk puis tv-iptv/android/SavTV-androidtv-*.apk)."""
    if path:
        p = Path(path)
        if not p.is_file():
            raise InstallError("Fichier de l'appli introuvable.", detail=str(p))
        info = apk_info(p)
    else:
        best = None
        for p in _apk_candidates():
            try:
                info = apk_info(p)
            except Exception:
                continue
            if info.get("package") != ANDROID_PACKAGE:
                continue
            key = (info.get("versionCode") or 0, p.stat().st_mtime)
            if best is None or key > best[0]:
                best = (key, p, info)
        if best is None:
            raise InstallError("L'appli Sav TV pour Android est introuvable sur ce PC.",
                               hint="Reconstruire avec scripts/build_android.py.")
        _, p, info = best
    if info.get("package") != ANDROID_PACKAGE:
        raise InstallError("Ce fichier n'est pas l'appli Sav TV.", detail=f"{p} : {info.get('package')}")
    return p, info


# --------------------------------------------------------------------------- consignes (NeedUser)

def _is_fire(tv: dict) -> bool:
    s = " ".join(str(tv.get(k) or "") for k in ("brand", "model", "name", "os", "manufacturer")).lower()
    return any(w in s for w in ("amazon", "fire tv", "firetv", "fire os", "aft"))


def steps_enable_debug(tv: dict) -> list:
    if _is_fire(tv):
        return [
            "Sur la télé, ouvrez Paramètres (la roue dentée, tout à droite de l'accueil).",
            "Allez dans « Ma Fire TV » puis « À propos ».",
            "Placez-vous sur le nom de l'appareil (première ligne, ex. « Fire TV Stick ») et appuyez 7 fois "
            "sur le bouton rond du milieu de la télécommande, jusqu'au message « Vous êtes déjà développeur ».",
            "Revenez en arrière (flèche retour) : une ligne « Options pour les développeurs » est apparue. Ouvrez-la.",
            "Mettez « Débogage ADB » sur ACTIVÉ (confirmez si on vous le demande).",
            "Mettez aussi « Applications de sources inconnues » sur ACTIVÉ.",
            "Laissez la télé allumée sur l'accueil, puis cliquez sur « Réessayer » sur le PC.",
        ]
    return [
        "Sur la télé, ouvrez Paramètres (la roue dentée en haut à droite de l'accueil).",
        "Allez dans « Système » puis « À propos » (sur certaines télés : « Préférences de l'appareil » > « À propos »).",
        "Descendez jusqu'à la ligne « Build » (ou « Build de l'OS Android TV », « Version du système ») et "
        "appuyez 7 fois sur OK, jusqu'au message « Vous êtes maintenant un développeur ». Tapez le code de "
        "la télé si elle le demande.",
        "Revenez en arrière : ouvrez « Options pour les développeurs » (dans « Système » ou « Préférences de l'appareil »).",
        "Activez « Débogage USB » (confirmez par OK).",
        "Si vous voyez aussi « Débogage sans fil » : activez-le, entrez dedans, choisissez « Associer l'appareil "
        "avec un code d'association » et laissez cet écran ouvert : le PC vous demandera le code affiché.",
        "Cliquez sur « Réessayer » sur le PC.",
    ]


def need_enable_debug(tv: dict) -> NeedUser:
    return NeedUser(None, "Il faut d'abord autoriser le PC à installer des applis sur la télé (à faire une seule fois).",
                    steps_enable_debug(tv), image="android_options_dev.png" if not _is_fire(tv) else "firetv_options_dev.png")


def need_authorize() -> NeedUser:
    return NeedUser(None, "Regardez la télé : une fenêtre « Autoriser le débogage ? » est affichée. Acceptez-la.",
                    ["Avec la télécommande, cochez « Toujours autoriser depuis cet ordinateur ».",
                     "Choisissez « OK » (ou « Autoriser »).",
                     "Si aucune fenêtre n'est visible : éteignez puis rallumez « Débogage USB » dans les options "
                     "pour les développeurs, puis réessayez.",
                     "Si vous avez choisi « Annuler » par erreur : options pour les développeurs > « Révoquer les "
                     "autorisations de débogage USB », puis réessayez.",
                     "Cliquez sur « Réessayer » sur le PC."],
                    image="android_autoriser.png")


def need_pairing(ask_port: bool = False) -> NeedUser:
    msg = ("Tapez le code à 6 chiffres affiché sur la télé" +
           (", suivi de l'adresse affichée dessous (ex. 482913 192.168.1.50:37123)." if ask_port else "."))
    return NeedUser("pairing_code", msg,
                    ["Sur la télé : Paramètres > Système > Options pour les développeurs > « Débogage sans fil ».",
                     "Choisissez « Associer l'appareil avec un code d'association ».",
                     "Une fenêtre montre un code à 6 chiffres" +
                     (" et une adresse « IP et port »." if ask_port else "."),
                     "Recopiez " + ("le code et l'adresse" if ask_port else "le code") +
                     " ici, sans fermer la fenêtre de la télé."],
                    image="android_sans_fil.png", kind="adb_pair")


def need_connect_port(ip: str) -> NeedUser:
    return NeedUser("connect_port",
                    "Tapez le numéro qui suit les deux-points dans « Adresse IP et port » (écran Débogage sans fil).",
                    ["Sur la télé, revenez à l'écran « Débogage sans fil » (fermez la fenêtre du code).",
                     f"Sous « Adresse IP et port », on lit par exemple {ip}:41235.",
                     "Tapez seulement le nombre après les deux-points (ici 41235)."],
                    image="android_sans_fil.png", kind="port")


# --------------------------------------------------------------------------- connexion

def parse_pairing(text: str, default_host: str = "") -> tuple:
    """« 482913 192.168.1.50:37123 » -> ("482913", "192.168.1.50", 37123) ; parties absentes -> None."""
    t = str(text or "")
    host, port = default_host or None, None
    m = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})\s*:\s*(\d{2,5})", t)
    if m:
        host, port = m.group(1), int(m.group(2))
        t = t[:m.start()] + " " + t[m.end():]
    else:
        m = re.search(r"(?:port\s*|:\s*)(\d{4,5})\b", t, re.I)
        if m:
            port = int(m.group(1))
            t = t[:m.start()] + " " + t[m.end():]
    code = None
    m = re.search(r"(?<!\d)(\d{3})\s?(\d{3})(?!\d)", t)
    if m:
        code = m.group(1) + m.group(2)
    return code, host, port


def _mdns_for(adb: Adb, ip: str, kind: str) -> Optional[int]:
    for s in adb.mdns_services():
        if s["host"] == ip and s["type"] == kind:
            return s["port"]
    return None


def _wait_mdns(adb: Adb, ip: str, kind: str, timeout: float) -> Optional[int]:
    end = time.time() + timeout
    while True:
        p = _mdns_for(adb, ip, kind)
        if p or time.time() >= end:
            return p
        time.sleep(1)


def _try_connect(adb: Adb, ip: str, port: int, report, auth_wait: float) -> Optional[str]:
    """Rend le serial si la télé est prête ; None si rien n'écoute ; NeedUser si autorisation refusée."""
    serial = f"{ip}:{port}"
    verdict, text = adb.connect(ip, port)
    if verdict in ("refused", "timeout", "failed"):
        return None
    st = adb.wait_state(serial, "device", timeout=4)
    if st == "offline":                              # connexion restée d'avant (télé redémarrée)
        adb.disconnect(serial)
        adb.connect(ip, port)
        st = adb.wait_state(serial, "device", timeout=4)
    if st == "device":
        return serial
    if st in ("unauthorized", "authorizing") or verdict == "unauthorized":
        report({"step": "connect", "status": "warn",
                "msg": "Regardez la télé : acceptez « Autoriser le débogage » (cochez « Toujours autoriser »)."})
        st = adb.wait_state(serial, "device", timeout=auth_wait)
        if st == "device":
            return serial
        raise need_authorize()
    return None


def connect(adb: Adb, tv: dict, report, params: dict) -> str:
    ip = tv["ip"]
    auth_wait = float(params.get("auth_wait", 25))
    known = (common.load_state().get((tv.get("mac") or ip).lower()) or {})

    # a) association « Débogage sans fil » demandée par l'utilisateur
    if params.get("pairing_code"):
        code, host, pport = parse_pairing(params["pairing_code"], ip)
        pport = int(params.get("pair_port") or 0) or pport or _wait_mdns(adb, ip, "adb-tls-pairing", 4)
        if not code:
            raise need_pairing(ask_port=not pport)
        if not pport:
            raise need_pairing(ask_port=True)
        report({"step": "pair", "status": "run", "msg": "Association du PC avec la télé…"})
        ok, text = adb.pair(host or ip, pport, code)
        if not ok:
            low = text.lower()
            if "wrong password" in low or "failed" in low and "connect" not in low:
                raise NeedUser("pairing_code", "Le code n'a pas été accepté. Vérifiez-le (il change à chaque fois) "
                               "et retapez-le.", need_pairing().steps, image="android_sans_fil.png", kind="adb_pair")
            raise NeedUser("pairing_code", "La télé ne répond pas à l'association : la fenêtre du code est peut-être "
                           "fermée. Rouvrez-la et retapez le nouveau code.", need_pairing(True).steps,
                           image="android_sans_fil.png", kind="adb_pair")
        report({"step": "pair", "status": "ok", "msg": "PC associé à la télé."})
        cport = int(params.get("connect_port") or 0) or _wait_mdns(adb, ip, "adb-tls-connect", 8)
        if not cport:
            raise need_connect_port(ip)
        serial = _try_connect(adb, ip, cport, report, auth_wait)
        if serial:
            return serial
        raise need_connect_port(ip)

    # b) ports connus : donné par l'utilisateur, mémorisé, 5555 ; puis débogage sans fil déjà associé (mDNS)
    ports = []
    for p in (params.get("connect_port"), known.get("adb_port"), DEFAULT_PORT):
        if p and int(p) not in ports:
            ports.append(int(p))
    report({"step": "connect", "status": "run", "msg": f"Connexion à la télé {ip}…"})
    for p in ports:
        if not common.tcp_open(ip, p, 1.5):
            continue
        serial = _try_connect(adb, ip, p, report, auth_wait)
        if serial:
            return serial
    p = _mdns_for(adb, ip, "adb-tls-connect") or _mdns_for(adb, ip, "adb")
    if p and p not in ports:
        serial = _try_connect(adb, ip, p, report, auth_wait)
        if serial:
            return serial
    if _mdns_for(adb, ip, "adb-tls-pairing"):        # écran « code d'association » ouvert sur la télé
        raise need_pairing(ask_port=False)
    raise need_enable_debug(tv)


# --------------------------------------------------------------------------- lecture de la télé

def probe(adb: Adb, serial: str) -> dict:
    pr = adb.getprops(serial)
    feats = adb.shell(serial, "pm list features", timeout=20).out
    chars = pr.get("ro.build.characteristics", "")
    manu = pr.get("ro.product.manufacturer", "")
    d = {
        "manufacturer": manu,
        "brand": pr.get("ro.product.brand", ""),
        "model": pr.get("ro.product.model", ""),
        "device": pr.get("ro.product.device", ""),
        "android": pr.get("ro.build.version.release", ""),
        "sdk": int(pr.get("ro.build.version.sdk") or 0),
        "abi": pr.get("ro.product.cpu.abi", ""),
        "characteristics": chars,
        "fire_os": manu.lower() == "amazon" or bool(pr.get("ro.build.mktg.fireos")),
        "fire_os_version": pr.get("ro.build.mktg.fireos", ""),
    }
    d["is_tv"] = ("tv" in chars.split(",")) or ("android.software.leanback" in feats) or \
        ("android.hardware.type.television" in feats)
    return d


def installed_version(adb: Adb, serial: str) -> Optional[dict]:
    out = adb.shell(serial, f"dumpsys package {ANDROID_PACKAGE}", timeout=30).out
    m = re.search(r"versionCode=(\d+)", out)
    if not m or f"Package [{ANDROID_PACKAGE}]" not in out:
        return None
    n = re.search(r"versionName=(\S+)", out)
    return {"versionCode": int(m.group(1)), "versionName": n.group(1) if n else ""}


# --------------------------------------------------------------------------- installation

_FAIL = re.compile(r"(INSTALL_[A-Z_]+|DELETE_FAILED_[A-Z_]+)")


def _adb_install(adb: Adb, serial: str, apk: Path, extra: tuple = ()) -> tuple:
    r = adb.run("install", "-r", *extra, str(apk), serial=serial, timeout=600)
    if r.timed_out:
        return "TIMEOUT", r.out
    if re.search(r"^\s*Success\s*$", r.out, re.M):
        return "Success", r.out
    m = _FAIL.search(r.out)
    return (m.group(1) if m else "UNKNOWN"), r.out


def install_apk(adb: Adb, serial: str, apk: Path, info: dict, report, params: dict) -> None:
    report({"step": "install", "status": "run", "pct": 50,
            "msg": "Envoi de l'appli à la télé (1 à 2 minutes). Si la télé affiche « Play Protect », "
                   "choisissez « Installer quand même »."})
    code, out = _adb_install(adb, serial, apk)
    if code in ("INSTALL_FAILED_UPDATE_INCOMPATIBLE", "INSTALL_FAILED_SHARED_USER_INCOMPATIBLE") or \
            "signatures do not match" in out.lower():
        if not params.get("confirm_uninstall"):
            raise NeedUser("confirm_uninstall",
                           "Une autre version de Sav TV est déjà sur la télé et ne peut pas être mise à jour. "
                           "Faut-il la remplacer ? Ses réglages seront effacés (la nouvelle les retrouve toute seule).",
                           ["Cliquez sur « Oui » pour la remplacer, ou « Annuler » pour ne rien changer."],
                           kind="confirm")
        report({"step": "install", "status": "warn", "msg": "Désinstallation de l'ancienne Sav TV…"})
        adb.run("uninstall", ANDROID_PACKAGE, serial=serial, timeout=120)
        code, out = _adb_install(adb, serial, apk)
    if code == "INSTALL_FAILED_VERSION_DOWNGRADE":
        code, out = _adb_install(adb, serial, apk, ("-d",))
    if code == "Success":
        return
    if code in ("INSTALL_FAILED_VERIFICATION_FAILURE", "INSTALL_FAILED_ABORTED", "INSTALL_FAILED_USER_RESTRICTED",
                "TIMEOUT") or "canceled by user" in out.lower():
        raise NeedUser(None, "La télé a bloqué l'installation. Regardez l'écran de la télé.",
                       ["Si un message « Play Protect » ou « Installer ? » est affiché : choisissez "
                        "« Installer quand même » (ou « Plus de détails » puis « Installer quand même »).",
                        "Sur les télés Xiaomi : Options pour les développeurs > activez aussi « Installer via USB ».",
                        "Sur Fire TV : Options pour les développeurs > « Applications de sources inconnues » sur ACTIVÉ.",
                        "Puis cliquez sur « Réessayer » sur le PC."],
                       image="android_play_protect.png")
    if code == "INSTALL_FAILED_INSUFFICIENT_STORAGE":
        raise InstallError("La télé n'a plus assez de place pour Sav TV.", detail=out,
                           hint="Désinstallez une appli inutile sur la télé puis réessayez.")
    if code == "INSTALL_FAILED_OLDER_SDK":
        raise InstallError("Cette télé est trop ancienne pour Sav TV (Android 5 minimum).", detail=out)
    if code == "INSTALL_FAILED_NO_MATCHING_ABIS":
        raise InstallError("Sav TV ne fonctionne pas sur ce processeur.", detail=out)
    raise InstallError("L'installation de Sav TV sur la télé a échoué.", detail=out, hint=code)


# --------------------------------------------------------------------------- lancement et vérification

def _check_server(server: str) -> str:
    s = server.strip().rstrip("/")
    if not re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:\d{1,5})?", s):
        raise InstallError("Adresse du PC invalide.", detail=server)
    return s


def ui_dump(adb: Adb, serial: str) -> str:
    """Arbre de l'écran (uiautomator) ; '' si indisponible."""
    adb.shell(serial, "uiautomator dump /sdcard/savtv_ui.xml", timeout=30)
    out = adb.shell(serial, "cat /sdcard/savtv_ui.xml; rm -f /sdcard/savtv_ui.xml", timeout=20).out
    i = out.find("<?xml")
    return out[i:] if i >= 0 else ""


def _bounds(node: str) -> Optional[tuple]:
    m = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
    if not m:
        return None
    x1, y1, x2, y2 = map(int, m.groups())
    return (x1 + x2) // 2, (y1 + y2) // 2


def _nodes(xml: str) -> list:
    return re.findall(r"<node [^>]*?/?>", xml)


def _node_with_text(nodes: list, text: str) -> Optional[str]:
    """Nœud dont le texte vaut ``text`` sans tenir compte de la casse (les boutons Android sont en MAJUSCULES)."""
    want = text.casefold()
    for n in nodes:
        m = re.search(r' text="([^"]*)"', n)
        if m and m.group(1).casefold() == want:
            return n
    return None


def fill_setup_screen(adb: Adb, serial: str, server: str, xml: str) -> bool:
    """Repli pour un APK sans extra « server » : remplit l'écran « Sav TV — réglages ».

    Champ adresse : tap (focus) -> effacement -> saisie -> ENTRÉE (action « Terminé » : le focus passe sur
    « Enregistrer et ouvrir » et le clavier se ferme) -> OK sur le bouton. Jamais RETOUR : sur cet écran,
    RETOUR quitte l'appli."""
    addr = re.sub(r"^https?://", "", server)
    nodes = _nodes(xml)
    edit = next((n for n in nodes if 'class="android.widget.EditText"' in n and 'package="' + ANDROID_PACKAGE in n), None)
    save = _node_with_text(nodes, "Enregistrer et ouvrir")
    if not edit or not save:
        return False
    xy = _bounds(edit)
    adb.shell(serial, f"input tap {xy[0]} {xy[1]}")
    adb.shell(serial, "input keyevent KEYCODE_MOVE_END")
    adb.shell(serial, "input keyevent " + " ".join(["KEYCODE_DEL"] * 60))
    adb.shell(serial, f"input text {addr}")
    adb.shell(serial, "input keyevent KEYCODE_ENTER")
    time.sleep(1)
    xml2 = ui_dump(adb, serial)
    save2 = _node_with_text(_nodes(xml2), "Enregistrer et ouvrir") if xml2 else None
    if save2 and 'focused="true"' in save2:
        adb.shell(serial, "input keyevent KEYCODE_DPAD_CENTER")
    elif save2:
        xy = _bounds(save2)
        adb.shell(serial, f"input tap {xy[0]} {xy[1]}")
    elif xml2 and not any(s.casefold() in xml2.casefold() for s in SETUP_MARKERS):
        return True                                   # l'écran s'est déjà fermé (ENTRÉE a suffi)
    else:
        xy = _bounds(save)
        adb.shell(serial, f"input tap {xy[0]} {xy[1]}")
    return True


def launch(adb: Adb, serial: str, server: str, report) -> None:
    adb.shell(serial, f"am force-stop {ANDROID_PACKAGE}")
    r = adb.shell(serial, f"am start -n {ACTIVITY} -a android.intent.action.MAIN --es server {server}", timeout=30)
    if "Error" in r.out or "Exception" in r.out:
        raise InstallError("Sav TV est installée mais ne démarre pas.", detail=r.out)


def verify(adb: Adb, serial: str, server: str, report, wait: float = 15, fill: bool = True) -> dict:
    """Vérifie que Sav TV tourne, au premier plan, sans l'écran de réglages ; remplit l'écran si besoin."""
    res = {"running": False, "foreground": False, "setup_screen": False, "server_unreachable": False,
           "filled_setup": False}
    end = time.time() + wait
    while time.time() < end:
        if adb.shell(serial, f"pidof {ANDROID_PACKAGE}", timeout=10).out.strip():
            res["running"] = True
            break
        time.sleep(1)
    if not res["running"]:
        return res
    time.sleep(3)                                     # laisse l'appli joindre le serveur ou afficher ses réglages
    for attempt in range(2):
        xml = ui_dump(adb, serial)
        res["setup_screen"] = any(s.casefold() in xml.casefold() for s in SETUP_MARKERS)
        res["server_unreachable"] = res["setup_screen"] and "injoignable" in xml
        if not res["setup_screen"] or not fill or attempt == 1:
            break
        report({"step": "launch", "status": "warn", "msg": "Saisie de l'adresse du PC dans les réglages de Sav TV…"})
        res["filled_setup"] = fill_setup_screen(adb, serial, server, xml)
        time.sleep(6)
    for _ in range(3):                               # un écran système peut passer devant une seconde
        act = adb.shell(serial, "dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity'",
                        timeout=20).out
        res["foreground"] = ANDROID_PACKAGE in act
        if res["foreground"]:
            break
        time.sleep(1.5)
    return res


# --------------------------------------------------------------------------- point d'entrée

def install(tv: dict, server: str, report=None, **params) -> dict:
    report = report or common.null_reporter
    if not tv.get("ip"):
        raise InstallError("Adresse de la télé inconnue.")
    server = _check_server(server)
    apk, info = find_apk(params.get("apk"))
    notes = []
    adb = Adb()
    try:
        adb.start_server()
    except Exception as e:  # noqa: BLE001
        raise InstallError("Impossible de démarrer l'outil Android (adb).", detail=str(e))
    report({"step": "adb", "status": "ok", "pct": 5, "msg": "Outil Android prêt."})

    serial = connect(adb, tv, report, params)
    report({"step": "connect", "status": "ok", "pct": 20, "msg": "Télé connectée."})
    try:
        dev = probe(adb, serial)
        report({"step": "probe", "status": "ok", "pct": 30,
                "msg": f"{dev['manufacturer']} {dev['model']} (Android {dev['android']})"})
        if dev["sdk"] and info.get("minSdk") and dev["sdk"] < int(info["minSdk"]):
            raise InstallError("Cette télé est trop ancienne pour Sav TV (Android 5 minimum).",
                               detail=f"sdk {dev['sdk']}")
        if not dev["is_tv"]:
            notes.append("L'appareil ne se déclare pas comme une télé : Sav TV est installée quand même.")

        cur = installed_version(adb, serial)
        want = int(info.get("versionCode") or 0)
        if cur and cur["versionCode"] >= want and not params.get("force"):
            msg = f"Sav TV {cur['versionName']} est déjà installée."
            if cur["versionCode"] > want:
                msg = f"Une version plus récente de Sav TV ({cur['versionName']}) est déjà installée."
            report({"step": "install", "status": "ok", "pct": 80, "msg": msg})
        else:
            install_apk(adb, serial, apk, info, report, params)
            cur = installed_version(adb, serial)
            if not cur:
                raise InstallError("L'installation semblait réussie mais Sav TV est absente de la télé.")
            report({"step": "install", "status": "ok", "pct": 80, "msg": f"Sav TV {cur['versionName']} installée."})

        check = {}
        if params.get("launch", True):
            report({"step": "launch", "status": "run", "pct": 85, "msg": "Ouverture de Sav TV sur la télé…"})
            launch(adb, serial, server, report)
            check = verify(adb, serial, server, report)
            if not check["running"]:
                raise InstallError("Sav TV est installée mais ne reste pas ouverte sur la télé.", detail=str(check))
            if check["setup_screen"] and check["server_unreachable"]:
                notes.append("La télé n'arrive pas à joindre le PC : vérifiez que le PC est allumé, sur le même "
                             "réseau, et que le pare-feu Windows laisse passer Sav TV (port 8899).")
                report({"step": "verify", "status": "warn", "pct": 95, "msg": notes[-1]})
            elif check["setup_screen"]:
                notes.append("Sav TV affiche ses réglages : choisissez « Enregistrer et ouvrir » sur la télé.")
                report({"step": "verify", "status": "warn", "pct": 95, "msg": notes[-1]})
            else:
                report({"step": "verify", "status": "ok", "pct": 100, "msg": "Sav TV est ouverte sur la télé."})

        port = int(serial.rsplit(":", 1)[1])
        common.remember_tv(dict(tv, platform=PLATFORM, brand=tv.get("brand") or dev["manufacturer"],
                                model=tv.get("model") or dev["model"], os=f"Android {dev['android']}"),
                           adb_port=port, app_version=cur["versionName"], app_version_code=cur["versionCode"],
                           server=server)
        return {"ok": True, "platform": PLATFORM, "app_id": ANDROID_PACKAGE, "version": cur["versionName"],
                "version_code": cur["versionCode"], "serial": serial, "device": dev, "check": check, "notes": notes}
    finally:
        if not params.get("keep_connected"):
            adb.disconnect(serial)


def discover(timeout: float = 3.0) -> list:
    """Appareils Android qui annoncent adb en mDNS (lecture passive, aucune connexion) :
    [{"ip", "adb_port", "service"}]. « adb » = débogage réseau classique (5555) ;
    « adb-tls-connect » = débogage sans fil déjà actif ; « adb-tls-pairing » = écran du code ouvert."""
    adb = Adb()
    adb.start_server()
    end, seen = time.time() + timeout, {}
    while True:
        for s in adb.mdns_services():
            seen[(s["host"], s["type"])] = {"ip": s["host"], "adb_port": s["port"], "service": s["type"]}
        if time.time() >= end:
            return list(seen.values())
        time.sleep(0.5)


def update(tv: dict, server: str, report=None, **params) -> dict:
    """Mise à jour = même flux (install -r seulement si l'APK du PC est plus récent)."""
    return install(tv, server, report, **params)


def shutdown() -> None:
    """À appeler en quittant l'appli PC : arrête NOTRE serveur adb (port 5039)."""
    try:
        Adb().kill_server()
    except Exception:  # noqa: BLE001
        pass
