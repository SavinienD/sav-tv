"""Sav TV sur télé Samsung (Tizen, modèles 2017 et plus) : paquet, signature, installation.

    from savtv_tvsetup import tizen
    tizen.install({"ip": "192.168.1.30", "platform": "samsung"}, "http://192.168.1.20:8899", report)

Étapes (toutes idempotentes, on peut relancer ``install`` autant de fois qu'on veut) :
1. lecture de la télé (http://IP:8001/api/v2/ : modèle, année -> Tizen, mode développeur, IP du PC, DUID) ;
2. port sdb 26101 ouvert ? sinon NeedUser : activer le mode développeur / corriger l'IP / redémarrer ;
3. sdb en Python pur : capability (version de Tizen, dossier de dépôt), DUID ;
4. certificat : « Tizen » local (Tizen < 7) ou « Samsung » (Tizen >= 7 ou refus de la télé ;
   NeedUser kind="samsung_login" : connexion au compte Samsung dans le navigateur) ;
5. lanceur (appbuild.stage) + config.xml + signature Python (identique au CLI Tizen) -> .wgt ;
6. copie + ``0 vd_appinstall`` ; lecture de la sortie (le code retour ment) puis CONTRÔLE de la version
   installée via /api/v2/applications/<id> (vd_appinstall peut dire « completed » sans rien changer).
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
import time
import webbrowser
from pathlib import Path
from typing import Optional

from .. import common
from ..common import InstallError, NeedUser
from . import certs, sdb as sdbmod, signing, tvinfo

APP_ID = common.TIZEN_APP_ID            # SavTVlive1.savtv
PACKAGE_ID = common.TIZEN_PACKAGE_ID    # SavTVlive1
WIDGET_ID = "http://savinien/savtv"
PRIVILEGES = [                          # = tv-iptv/config.xml
    "http://tizen.org/privilege/internet",
    "http://tizen.org/privilege/tv.inputdevice",
    "http://tizen.org/privilege/application.launch",
    "http://tizen.org/privilege/application.info",
    "http://tizen.org/privilege/tv.audio",
    "http://tizen.org/privilege/system",
]
REMOTE_NAME = "savtv.wgt"
VERIFY_TIMEOUT = 15.0                   # attente de la nouvelle version après « install completed »


# ------------------------------------------------------------------ paquet

def config_xml(version: str) -> str:
    privs = "\n".join(f'<tizen:privilege name="{p}"/>' for p in PRIVILEGES)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<widget xmlns="http://www.w3.org/ns/widgets" xmlns:tizen="http://tizen.org/ns/widgets" '
            f'id="{WIDGET_ID}" version="{version}" viewmodes="maximized">\n'
            f'<tizen:application id="{APP_ID}" package="{PACKAGE_ID}" required_version="3.0"/>\n'
            f'<content src="index.html"/><name>{common.APP_NAME}</name><icon src="icon.png"/>\n'
            '<access origin="*" subdomains="true"/>\n'
            f'{privs}\n'
            '<tizen:profile name="tv-samsung"/>\n'
            '<tizen:setting screen-orientation="landscape" context-menu="disable" background-support="disable" '
            'encryption="disable" install-location="auto" hwkey-event="enable"/>\n'
            '</widget>\n')


def bump_version(*versions: Optional[str]) -> str:
    """Version du paquet : au-dessus de toutes celles données (lanceur, version déjà installée), pour
    que la télé prenne bien la mise à jour (x.y.z, z <= 65535)."""
    best = (1, 0, 0)
    for v in versions:
        t = tvinfo.version_tuple(v)
        if len(t) == 3 and t > best:
            best = t
    a, b, c = best
    return f"{a}.{b}.{c + 1}" if c < 65535 else f"{a}.{b + 1}.0"


def stage_app(dest: Path, server: str, version: str, src: Optional[Path] = None) -> Path:
    """Dossier de l'appli à empaqueter : lanceur commun (appbuild) + config.xml Tizen."""
    dest = Path(dest)
    if src:
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(signing.AUTHOR_SIG, signing.DIST_SIG,
                                                                  "signature*.xml", ".*"))
    else:
        from .. import appbuild
        appbuild.stage(dest, server=server, platform="tizen", hostnames=appbuild.pc_hostnames() if server else [])
    (dest / "config.xml").write_text(config_xml(version), "utf-8")
    if not (dest / "icon.png").exists():
        from .. import appbuild
        shutil.copyfile(appbuild.icon_source(), dest / "icon.png")
    return dest


def build_package(out_wgt: Path, server: str, profile: "certs.Profile", version: str,
                  src: Optional[Path] = None) -> Path:
    with tempfile.TemporaryDirectory(prefix="savtv_tizen_") as td:
        app = stage_app(Path(td) / "app", server, version, src)
        signing.sign_dir(app, profile.author, profile.distributor)
        return signing.pack_dir(app, out_wgt)


# ------------------------------------------------------------------ consignes (NeedUser)

def _steps_devmode(pc_ip: str) -> list:
    return [
        "Allumez la télé Samsung et appuyez sur le bouton « Home » (maison) de la télécommande.",
        "Allez dans « Applications » (Apps).",
        "Sur l'écran Applications, tapez 1 2 3 4 5 sur la télécommande (pavé numérique, ou le pavé "
        "affiché à l'écran avec le bouton « 123 »). Une fenêtre « Developer mode » s'ouvre.",
        "Mettez « Developer mode » sur ON.",
        f"Dans « Host PC IP », écrivez exactement : {pc_ip}   puis validez « OK ».",
        "Éteignez complètement la télé : débranchez-la 30 secondes (ou maintenez le bouton marche de la "
        "télécommande jusqu'au logo Samsung), puis rallumez-la.",
        "Revenez ici et cliquez sur « Continuer ».",
    ]


def _need_devmode(info: Optional[dict], pc_ip: str):
    if info and info.get("developer_mode") and info.get("developer_ip") and info["developer_ip"] != pc_ip:
        raise NeedUser(None, f"La télé attend un autre ordinateur. Remettez l'adresse de CE PC ({pc_ip}) "
                             "dans le mode développeur de la télé.",
                       _steps_devmode(pc_ip), image="samsung_devmode.png", kind="action")
    if info and info.get("developer_mode"):
        raise NeedUser(None, "Le mode développeur est activé, mais la télé doit être redémarrée "
                             "(débranchée 30 secondes) pour l'appliquer.",
                       ["Débranchez la prise de la télé 30 secondes (ou maintenez le bouton marche de la "
                        "télécommande jusqu'au logo Samsung).", "Rallumez-la, attendez l'écran d'accueil.",
                        "Revenez ici et cliquez sur « Continuer »."],
                       image="samsung_redemarrer.png", kind="action")
    raise NeedUser(None, f"Activez le mode développeur de la télé (une seule fois) avec l'adresse de ce PC : {pc_ip}",
                   _steps_devmode(pc_ip), image="samsung_devmode.png", kind="action")


def _need_samsung_login(open_browser: bool = True):
    login = certs.SamsungLogin.current()
    if login is None:
        try:
            login = certs.SamsungLogin().start()
        except OSError as e:
            raise InstallError("Impossible d'attendre la connexion Samsung (port 4794 occupé).",
                               detail=str(e), hint="Fermez les autres outils Samsung/Tizen puis réessayez.")
        if open_browser:
            try:
                webbrowser.open(login.url)
            except Exception:  # noqa: BLE001
                pass
    raise NeedUser(None, "Cette télé exige un certificat Samsung : connectez-vous à votre compte Samsung "
                         "dans la page qui vient de s'ouvrir.",
                   ["Une page « Samsung Account » s'est ouverte dans le navigateur.",
                    "Connectez-vous avec votre adresse e-mail et votre mot de passe Samsung (le compte "
                    "utilisé sur la télé ou le téléphone ; sinon créez-en un gratuitement).",
                    "Quand la page affiche « Connexion Samsung réussie », revenez ici et cliquez sur « Continuer ».",
                    "Si la page ne s'est pas ouverte, copiez cette adresse dans le navigateur : " + login.url],
                   image="samsung_compte.png", kind="samsung_login", url=login.url)


# ------------------------------------------------------------------ installation

def _state_file() -> Path:
    return certs.store() / "tvs.json"


def _load() -> dict:
    try:
        return json.loads(_state_file().read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _tv_state(ip: str) -> dict:
    st = _load().get(ip, {})
    return st if isinstance(st, dict) else {}


def _save_tv_state(ip: str, **kv) -> None:
    st = _load()
    cur = st.get(ip, {}) if isinstance(st.get(ip), dict) else {}
    cur.update(kv)
    cur["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    st[ip] = cur
    tmp = _state_file().with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(_state_file())


def _auth_from_params(params: dict) -> Optional[dict]:
    a = params.get("samsung_auth")
    if isinstance(a, str) and a.strip():
        try:
            a = json.loads(a)
        except ValueError:
            a = None
    if isinstance(a, dict) and a.get("access_token"):
        return a
    login = certs.SamsungLogin.current()
    if login and login.result:
        return login.result
    return None


def choose_profile(tizen_version: Optional[str], duid: str, ip: str, params: dict) -> "certs.Profile":
    """Certificat à utiliser pour cette télé (voir certs.py pour la règle)."""
    st = _tv_state(ip)
    forced = params.get("certificate") or st.get("certificate")
    vt = tvinfo.version_tuple(tizen_version)
    need_samsung = forced == "samsung" or (vt and vt >= certs.SAMSUNG_CERT_REQUIRED_FROM)
    if not need_samsung:
        return certs.tizen_profile(params.get("author_chain") or st.get("author_chain"))
    prof = certs.samsung_profile(duid or None)
    if prof:
        return prof
    if not duid:
        raise InstallError("Impossible de lire l'identifiant (DUID) de la télé, nécessaire au certificat Samsung.",
                           hint="Redémarrez la télé puis relancez.")
    auth = _auth_from_params(params)
    if not auth:
        _need_samsung_login(params.get("open_browser", True))
    old = certs.samsung_profile()
    duids = set(old.duids if old else ()) | {duid}
    return certs.create_samsung_profile(auth, duids, params.get("privilege_level", "public"))


def install(tv: dict, server: str, report=common.null_reporter, **params) -> dict:
    ip = tv["ip"]
    notes = []

    def rep(step, status, msg, pct=None):
        ev = {"step": step, "status": status, "msg": msg}
        if pct is not None:
            ev["pct"] = pct
        report(ev)

    rep("tv", "run", "Lecture de la télé Samsung…", 5)
    info = tvinfo.read_device(ip)
    pc_ip = common.local_ip_for(ip)
    if info is None and not common.tcp_open(ip, tvinfo.SDB_PORT, 1.5):
        raise NeedUser(None, "La télé ne répond pas. Allumez-la (pas en veille) et vérifiez qu'elle est sur le "
                             "même réseau (même box) que ce PC.",
                       ["Allumez la télé avec la télécommande.",
                        "Vérifiez dans Paramètres > Général > Réseau qu'elle est connectée à la même box que ce PC.",
                        "Cliquez sur « Continuer »."], image="samsung_reseau.png", kind="action")
    tizen_guess = (info or {}).get("tizen_guess")
    if info:
        rep("tv", "ok", f"{info.get('model_name') or info.get('name')} (Tizen ~{tizen_guess or '?'})", 8)

    if not common.tcp_open(ip, tvinfo.SDB_PORT, 2.0):
        _need_devmode(info, pc_ip)

    rep("sdb", "run", "Connexion au mode développeur de la télé…", 12)
    dev = sdbmod.SdbDevice(ip, port=tvinfo.SDB_PORT, key_path=certs.store() / "sdb-key.pem")
    try:
        try:
            dev.connect()
        except sdbmod.SdbError as e:
            if info and info.get("developer_ip") and info["developer_ip"] != pc_ip:
                _need_devmode(info, pc_ip)
            raise NeedUser(None, "La télé refuse la connexion. Si un message s'affiche sur la télé, choisissez "
                                 "« Autoriser ». Sinon redémarrez la télé.",
                           ["Regardez l'écran de la télé : s'il demande d'autoriser ce PC, choisissez « Autoriser ».",
                            "Fermez Tizen Studio ou tout autre outil Samsung ouvert sur ce PC.",
                            "Sinon débranchez la télé 30 secondes et rallumez-la.",
                            "Cliquez sur « Continuer »."], image="samsung_redemarrer.png", kind="action") from e
        cap = {}
        try:
            cap = dev.capability()
        except sdbmod.SdbError:
            dev.close()
            dev.connect()
        tizen_version = cap.get("platform_version") or tizen_guess or ""
        toolpath = cap.get("sdk_toolpath") or sdbmod.DEFAULT_TOOLPATH
        duid = (info or {}).get("duid") or ""
        if not duid:
            for _ in range(3):
                try:
                    duid = dev.duid()
                except sdbmod.SdbError:
                    dev.close()
                    dev.connect()
                if duid:
                    break
        rep("sdb", "ok", f"Tizen {tizen_version or '?'}", 18)

        installed = tvinfo.read_app(ip, APP_ID)
        version = bump_version(_boot_version(), (installed or {}).get("version"),
                               _tv_state(ip).get("version"))

        silent = 0
        for attempt in range(4):
            prof = choose_profile(tizen_version, duid, ip, params)
            chain = prof.chain
            rep("package", "run", f"Préparation du paquet Sav TV {version} (certificat {prof.kind})…", 25)
            out_wgt = certs.store() / "build" / f"SavTV-{ip.replace('.', '-')}.wgt"
            build_package(out_wgt, server, prof, version, Path(params["app_src"]) if params.get("app_src") else None)
            rep("package", "ok", "Paquet signé.", 35)

            vt = tvinfo.version_tuple(tizen_version)
            if prof.kind == "samsung" and prof.device_profile and vt and vt <= certs.PUSH_DEVICE_PROFILE_UPTO:
                target = "/home/developer" if vt < (3, 0) else toolpath
                rep("install", "run", "Envoi de l'autorisation Samsung (device-profile.xml)…", 40)
                dev.push(prof.device_profile.read_bytes(), f"{target}/device-profile.xml")

            rep("install", "run", "Copie de Sav TV sur la télé…", 45)
            remote = f"{toolpath}/{REMOTE_NAME}"
            dev.push(out_wgt.read_bytes(), remote,
                     progress=lambda p: rep("install", "run", f"Copie… {p:.0f} %", 45 + int(p * 0.25)))
            rep("install", "run", "Installation sur la télé (jusqu'à 1 minute)…", 72)
            output = dev.shell(f"0 vd_appinstall {APP_ID} {remote}", timeout=240)
            verdict = sdbmod.install_verdict(output)
            try:
                dev.shell("0 rmfile", timeout=20)
            except sdbmod.SdbError:
                pass

            if verdict["ok"]:
                got = _wait_version(ip, version)
                if got == version:
                    _save_tv_state(ip, version=version, certificate=prof.kind, author_chain=chain,
                                   author=prof.author_fingerprint, tizen=tizen_version)
                    rep("install", "ok", f"Sav TV {version} est installée.", 100)
                    if params.get("launch"):
                        try:
                            dev.shell(f"0 was_execute {APP_ID}", timeout=20)
                        except sdbmod.SdbError:
                            notes.append("Lancement automatique impossible : ouvrez Sav TV depuis Applications.")
                    notes.append("Sav TV est dans « Applications » de la télé (à épingler sur l'accueil si besoin).")
                    return {"ok": True, "platform": "tizen", "app_id": APP_ID, "version": version,
                            "certificate": prof.kind, "tizen": tizen_version, "notes": notes}
                # « install completed » mais la version n'a pas changé : on désinstalle puis on recommence (1 fois).
                silent += 1
                if silent > 1:
                    raise InstallError("La télé dit avoir installé Sav TV mais la version n'a pas changé.",
                                       detail=output, hint="Sur la télé, supprimez Sav TV (Applications), redémarrez "
                                                           "la télé, puis relancez.")
                notes.append(f"La télé a répondu « terminé » mais garde la version {got or '?'} : réinstallation.")
                _uninstall(dev, ip)
                version = bump_version(version)
                continue

            kind = verdict["kind"]
            if kind == "cert_mismatch":
                if not params.get("allow_uninstall"):
                    raise NeedUser("allow_uninstall",
                                   "Une autre version de Sav TV (signée autrement) est déjà sur la télé. Il faut la "
                                   "supprimer avant d'installer celle-ci (les réglages de Sav TV sur la télé seront "
                                   "réinitialisés). On continue ?",
                                   ["Cliquez sur « Oui » : l'ancienne Sav TV est supprimée puis la nouvelle installée."],
                                   kind="confirm")
                _uninstall(dev, ip)
                continue
            if kind in ("cert_rejected", "cert_expired") and prof.kind == "tizen":
                if chain == "legacy" and not _tv_state(ip).get("tried_new_chain"):
                    _save_tv_state(ip, author_chain="new", tried_new_chain=True)
                    notes.append("Chaîne de certificat ancienne refusée : essai avec la nouvelle.")
                    continue
                _save_tv_state(ip, certificate="samsung")
                notes.append("Certificat Tizen refusé par la télé : passage au certificat Samsung.")
                continue
            if kind == "cert_not_yet_valid":
                raise InstallError("La télé n'est pas à la bonne date/heure, elle refuse le certificat.",
                                   detail=output, hint="Réglez la date et l'heure de la télé (Paramètres > Général > "
                                                       "Gestionnaire système > Heure > Horloge : Auto) puis relancez.")
            if kind == "id_blocked":
                raise InstallError("La télé bloque l'identifiant de Sav TV (reste d'une ancienne installation).",
                                   detail=output, hint="Sur la télé : Applications > Paramètres (roue) > Sav TV > "
                                                       "Supprimer, puis redémarrez la télé et relancez.")
            if kind == "no_space":
                raise InstallError("Plus assez de place sur la télé.", detail=output,
                                   hint="Supprimez une appli inutilisée sur la télé puis relancez.")
            if kind == "transport":
                raise InstallError("La connexion avec la télé a été coupée pendant l'installation.", detail=output,
                                   hint="Rapprochez la télé de la box / vérifiez le Wi-Fi, puis relancez.")
            raise InstallError("La télé a refusé l'installation de Sav TV.", detail=output,
                               hint="Redémarrez la télé (débranchée 30 s) puis relancez. "
                                    "Si ça recommence, envoyez ce détail à Savinien.")
        raise InstallError("L'installation n'a pas abouti après plusieurs essais.",
                           hint="Redémarrez la télé puis relancez.")
    finally:
        dev.close()


def _boot_version() -> str:
    try:
        from .. import appbuild
        return appbuild.BOOT_VERSION
    except Exception:  # noqa: BLE001
        return "1.0.0"


def _wait_version(ip: str, expected: str, timeout: Optional[float] = None) -> Optional[str]:
    end = time.time() + (VERIFY_TIMEOUT if timeout is None else timeout)
    got = None
    while time.time() < end:
        app = tvinfo.read_app(ip, APP_ID)
        got = (app or {}).get("version")
        if got == expected:
            return got
        time.sleep(1.0)
    return got


def _uninstall(dev: "sdbmod.SdbDevice", ip: str) -> str:
    out = dev.shell(f"0 vd_appuninstall {APP_ID}", timeout=120)
    for _ in range(20):
        if tvinfo.read_app(ip, APP_ID) is None:
            break
        time.sleep(0.5)
    return out


def status(tv: dict) -> dict:
    """État sans rien modifier : mode développeur, port sdb, version installée."""
    ip = tv["ip"]
    info = tvinfo.read_device(ip) or {}
    app = tvinfo.read_app(ip, APP_ID)
    return {"ip": ip, "model": info.get("model_name"), "tizen": info.get("tizen_guess"),
            "developer_mode": info.get("developer_mode"), "developer_ip_ok":
                (info.get("developer_ip") == common.local_ip_for(ip)) if info.get("developer_ip") else None,
            "sdb_open": common.tcp_open(ip, tvinfo.SDB_PORT, 1.0),
            "installed_version": (app or {}).get("version"),
            "needs_samsung_certificate": bool(tvinfo.version_tuple(info.get("tizen_guess"))
                                              >= certs.SAMSUNG_CERT_REQUIRED_FROM)}
