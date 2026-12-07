"""LG webOS : paquet .ipk, installation par le mode développeur, prolongation de la session.

Contrat (voir common.py) : ``install(tv, server, report, **params) -> dict`` ; ``NeedUser`` quand il faut
agir sur la télé ou recopier la phrase de passe ; ``keepalive(tv, report)`` une fois par jour ;
``status(tv)`` ; ``build(out_dir, server=None)`` -> .ipk générique.

Paramètres reconnus par ``install`` :
- ``passphrase``  : les 6 caractères affichés en bas à gauche de l'appli Developer Mode ;
- ``refetch_key`` : True = reprendre la clé sur la télé (après réactivation du mode développeur) ;
- ``launch``      : False = ne pas ouvrir Sav TV à la fin (défaut True) ;
- ``ipk``         : chemin d'un .ipk déjà construit (tests).

Dépendance : paramiko 3.x (3.5.1 testée ; PAS la 4+ qui n'a plus ssh-rsa).
"""
from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path
from typing import Optional

from .. import common
from ..common import InstallError, NeedUser
from . import devmode as dm
from . import ipk as ipkmod

PLATFORM = "lg"
APP_ID = common.WEBOS_APP_ID
SHIM_PATH = Path(__file__).resolve().parent / "shim-webos.js"
WARN_BELOW_S = 7 * 24 * 3600            # « bientôt expirée » : moins de 7 jours
GUIDE = "lg.md"

STEPS_DEVMODE = [
    "Sur la télé LG, ouvrez « LG Content Store » (ou « Applications »), cherchez « Developer Mode » et installez-la.",
    "Ouvrez l'appli Developer Mode et connectez-vous avec le compte LG Developer (adresse e-mail + mot de passe).",
    "Mettez « Dev Mode Status » sur ON : la télé redémarre toute seule (1 minute).",
    "Rouvrez l'appli Developer Mode et mettez « Key Server » sur ON.",
    "Laissez l'appli Developer Mode ouverte à l'écran, puis cliquez sur « Continuer » ici.",
]
STEPS_KEYSERVER = [
    "Sur la télé, ouvrez l'appli « Developer Mode ».",
    "Vérifiez que « Dev Mode Status » est sur ON.",
    "Mettez « Key Server » sur ON (le bouton passe en couleur).",
    "Laissez cet écran affiché, puis cliquez sur « Continuer » ici.",
]
STEPS_PASSPHRASE = [
    "Sur la télé, l'appli « Developer Mode » est ouverte.",
    "En bas à gauche de l'écran, repérez « Passphrase » : 6 lettres et chiffres (ex. A1B2C3).",
    "Recopiez-les ici, en respectant les MAJUSCULES.",
]


def _report(report, step, status, msg, **kw):
    try:
        report({"step": step, "status": status, "msg": msg, **kw})
    except Exception:
        pass


# ---------------------------------------------------------------- construction

def build_package(server: Optional[str], out_dir: Optional[Path] = None, name: Optional[str] = None,
                  hostnames=None, report=common.null_reporter) -> Path:
    """Lanceur Sav TV (appbuild.stage, plateforme webos) + appinfo.json + images -> .ipk."""
    from .. import appbuild

    if not SHIM_PATH.is_file():
        raise InstallError("Adaptateur webOS absent (shim-webos.js).", detail=str(SHIM_PATH))
    work = Path(tempfile.mkdtemp(prefix="savtv_webos_"))
    try:
        app = work / "app"
        if hostnames is None:
            hostnames = appbuild.pc_hostnames()
        appbuild.stage(app, server=server, platform="webos", hostnames=hostnames)
        version = ipkmod.normalize_version(getattr(appbuild, "BOOT_VERSION", "1.0.0"))
        ipkmod.prepare_app_dir(app, version)
        out = ipkmod.build_ipk(app, out_dir or common.BUILD_DIR, name=name)
        _report(report, "webos.build", "ok", f"Paquet LG prêt ({out.stat().st_size // 1024} Ko)", path=str(out))
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def build(out_dir: Optional[Path] = None, server: Optional[str] = None, report=common.null_reporter) -> Path:
    """Paquet générique build/SavTV_<version>_all.ipk : sans adresse ni nom de PC gravés si server=None
    (le lanceur balaie le réseau) ; rien de propre au PC de construction n'entre dans le paquet."""
    from .. import appbuild

    v = ipkmod.normalize_version(getattr(appbuild, "BOOT_VERSION", "1.0.0"))
    return build_package(server, out_dir or common.BUILD_DIR, name=f"SavTV_{v}_all.ipk", hostnames=[], report=report)


# ---------------------------------------------------------------- installation

def _need_devmode(tv: dict) -> NeedUser:
    return NeedUser(None, "Activez le mode développeur de la télé LG (une seule fois).",
                    STEPS_DEVMODE, image="lg_devmode.png")


def _get_key(tv: dict, store: dm.TvStore, report, refetch: bool) -> bytes:
    pem = None if refetch else store.key()
    if pem:
        return pem
    _report(report, "webos.key", "run", "Récupération de la clé de la télé…")
    try:
        pem = dm.fetch_key(tv["ip"], int(tv.get("key_port") or dm.KEY_PORT))
    except dm.KeyServerOff:
        raise NeedUser(None, "Sur la télé, mettez « Key Server » sur ON dans l'appli Developer Mode.",
                       STEPS_KEYSERVER, image="lg_keyserver.png")
    store.save_key(pem)
    store.set_secret("passphrase", None)    # nouvelle clé -> la phrase sera redemandée
    _report(report, "webos.key", "ok", "Clé récupérée")
    return pem


def _connect(tv: dict, store: dm.TvStore, report, params: dict) -> dm.Session:
    ip = tv["ip"]
    ssh_port = int(tv.get("ssh_port") or dm.SSH_PORT)
    if not common.tcp_open(ip, ssh_port, timeout=2.0):
        raise _need_devmode(tv)
    refetch = bool(params.get("refetch_key"))
    for attempt in (1, 2):
        pem = _get_key(tv, store, report, refetch)
        phrase = params.get("passphrase") or store.secret("passphrase")
        if not phrase:
            raise NeedUser("passphrase", "Recopiez la phrase de passe affichée sur la télé (6 caractères).",
                           STEPS_PASSPHRASE, image="lg_passphrase.png")
        try:
            pkey = dm.load_key(pem, phrase)
        except dm.BadPassphrase:
            store.set_secret("passphrase", None)
            raise NeedUser("passphrase", "Cette phrase ne correspond pas : recopiez les 6 caractères affichés "
                                         "en bas à gauche de l'appli Developer Mode (MAJUSCULES comprises).",
                           STEPS_PASSPHRASE, image="lg_passphrase.png")
        _report(report, "webos.ssh", "run", "Connexion à la télé…")
        try:
            sess = dm.Session(ip, pkey, port=ssh_port)
        except dm.AuthFailed:
            # Clé périmée (mode développeur réactivé) : on la reprend une fois sur la télé.
            store.drop_key()
            if attempt == 1:
                refetch = True
                params = {k: v for k, v in params.items() if k != "passphrase"}
                continue
            raise NeedUser(None, "La télé refuse la clé : dans l'appli Developer Mode, mettez « Key Server » "
                                 "sur ON puis cliquez sur « Continuer ».", STEPS_KEYSERVER, image="lg_keyserver.png")
        except dm.SshUnreachable as e:
            raise InstallError("La télé LG ne répond pas sur le port du mode développeur.", detail=str(e),
                               hint="Vérifiez que la télé est allumée et que « Dev Mode Status » est sur ON.")
        store.set_secret("passphrase", dm.normalize_passphrase(phrase))
        store.update(host_key=sess.host_key, ip=ip)
        _report(report, "webos.ssh", "ok", "Connecté à la télé")
        return sess
    raise AssertionError("inaccessible")


def _session_info(token: Optional[str], extend: bool, report) -> dict:
    """Prolonge (si extend) puis lit le temps restant. Jamais bloquant (internet coupé -> warn)."""
    info = {"token_known": bool(token)}
    if not token:
        return info
    try:
        if extend:
            info["extended"] = dm.reset_session(token)
        chk = dm.check_session(token)
        info["session_ok"] = chk["ok"]
        if chk["remaining_s"] is not None:
            info["remaining_s"] = chk["remaining_s"]
            info["remaining_h"] = round(chk["remaining_s"] / 3600, 1)
            info["expires_at"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + chk["remaining_s"]))
            info["expiring_soon"] = chk["remaining_s"] < WARN_BELOW_S
        info["checked"] = time.strftime("%Y-%m-%d %H:%M:%S")
    except Exception as e:  # réseau, serveur LG
        info["error"] = str(e)[:200]
        _report(report, "webos.session", "warn", "Serveur LG injoignable : prolongation remise à plus tard")
    return info


def _guard(tv: dict) -> None:
    """Télés protégées sur ce PC (protected.json) : aucune action SSH/installation."""
    if common.is_protected(tv):
        raise InstallError("Télé protégée sur ce PC (protected.json) : aucune installation.")


def install(tv: dict, server: str, report=common.null_reporter, **params) -> dict:
    _guard(tv)
    store = dm.TvStore(tv)
    notes = []
    _report(report, "webos.check", "run", "Vérification du mode développeur de la télé LG…")
    sess = _connect(tv, store, report, params)
    try:
        token = dm.read_token(sess)
        if token:
            store.set_secret("token", token)
        else:
            notes.append("Jeton du mode développeur illisible : prolongation automatique impossible.")
        if params.get("ipk"):
            pkg = Path(params["ipk"])
        else:
            _report(report, "webos.build", "run", "Préparation du paquet Sav TV pour LG…")
            pkg = build_package(server, Path(tempfile.mkdtemp(prefix="savtv_ipk_")), report=report)
        info = ipkmod.inspect_ipk(pkg)
        version = info["control"].get("Version", "?")
        dm.install_ipk(sess, pkg, APP_ID, report=report)
        _report(report, "webos.install", "ok", "Sav TV installée sur la télé")
        if params.get("launch", True):
            try:
                dm.launch(sess, APP_ID)
                _report(report, "webos.launch", "ok", "Sav TV s'ouvre sur la télé")
            except InstallError as e:
                notes.append(e.message)
    finally:
        sess.close()
    sinfo = _session_info(token, extend=True, report=report)
    store.update(app_id=APP_ID, version=version, server=server, installed=time.strftime("%Y-%m-%d %H:%M:%S"),
                 session=sinfo)
    common.remember_tv(tv, platform=PLATFORM, webos_dir=str(store.dir))
    if sinfo.get("remaining_h") is not None:
        notes.append(f"Mode développeur prolongé : {sinfo['remaining_h']:.0f} h restantes (jusqu'au {sinfo['expires_at']}).")
    notes.append("Le PC prolonge le mode développeur tout seul chaque jour : laissez Sav TV (PC) démarrer avec Windows.")
    return {"ok": True, "platform": PLATFORM, "app_id": APP_ID, "version": version, "notes": notes,
            "session": {k: v for k, v in sinfo.items() if k != "token_known"}}


# ---------------------------------------------------------------- entretien quotidien

def keepalive(tv: dict, report=common.null_reporter) -> dict:
    """Prolonge la session du mode développeur (à appeler 1 fois/jour ; marche télé éteinte).
    Si la télé répond, relit d'abord le jeton (il change quand le mode développeur est réactivé)."""
    if common.is_protected(tv):
        return {"status": "skipped", "msg": "Télé protégée sur ce PC : rien à faire."}
    store = dm.TvStore(tv)
    token = store.secret("token")
    if tv.get("ip") and common.tcp_open(tv["ip"], int(tv.get("ssh_port") or dm.SSH_PORT), timeout=1.0):
        try:
            phrase, pem = store.secret("passphrase"), store.key()
            if phrase and pem:
                with dm.Session(tv["ip"], dm.load_key(pem, phrase), port=int(tv.get("ssh_port") or dm.SSH_PORT)) as s:
                    t2 = dm.read_token(s)
                if t2 and t2 != token:
                    store.set_secret("token", t2)
                    token = t2
        except Exception as e:  # jeton en cache = suffisant
            _report(report, "webos.keepalive", "warn", f"Télé non relue ({str(e)[:80]}) : jeton en mémoire utilisé")
    if not token:
        return {"status": "error", "msg": "Jeton du mode développeur inconnu : relancez l'installation sur la télé LG."}
    info = _session_info(token, extend=True, report=report)
    store.update(session=info, last_keepalive=time.strftime("%Y-%m-%d %H:%M:%S"))
    if "error" in info:
        return {"status": "warn", "msg": "Prolongation remise à plus tard (internet ou serveur LG indisponible).", **info}
    if not info.get("session_ok"):
        return {"status": "expired", "msg": "Le mode développeur de la télé LG a expiré : rouvrez l'appli Developer Mode "
                "sur la télé, reconnectez-vous, puis relancez l'installation.", **info}
    _report(report, "webos.keepalive", "ok", f"Mode développeur prolongé ({info.get('remaining_h', '?')} h)")
    return {"status": "ok", **info}


def status(tv: dict) -> dict:
    """État sans rien modifier : télé joignable, mode développeur ouvert, temps restant (sans prolonger)."""
    store = dm.TvStore(tv)
    st = {"platform": PLATFORM, "app_id": APP_ID, **{k: v for k, v in store.state().items() if k != "session"}}
    ip = tv.get("ip")
    st["dev_mode_port"] = bool(ip and common.tcp_open(ip, int(tv.get("ssh_port") or dm.SSH_PORT), timeout=1.0))
    st["key_server"] = bool(ip and common.tcp_open(ip, int(tv.get("key_port") or dm.KEY_PORT), timeout=1.0))
    st["session"] = _session_info(store.secret("token"), extend=False, report=common.null_reporter)
    return st
