"""Outils communs du module savtv_tvsetup (installation de Sav TV sur la télé).

Contrat de chaque plateforme (tizen, webos, android, fallback) :

    install(tv: dict, server: str, report: Reporter, **params) -> dict

- ``tv`` : un élément rendu par ``scan.scan()`` (au minimum ``{"ip": ..., "platform": ...}``).
- ``server`` : adresse du PC Sav TV vue depuis la télé, ex. ``http://192.168.1.20:8899``.
- ``report`` : rappel de progression (voir :class:`Reporter`), jamais bloquant.
- ``params`` : réponses de l'utilisateur déjà connues (code d'appairage, phrase de passe LG,
  connexion Samsung…). S'il en manque une : ``raise NeedUser(...)`` ; l'appli PC affiche la
  consigne et rappelle ``install`` avec le paramètre en plus. Les étapes déjà faites sont
  idempotentes (on peut relancer ``install`` autant de fois qu'on veut).
- Retour : ``{"ok": True, "platform": ..., "app_id": ..., "version": ..., "notes": [...]}``.
"""
from __future__ import annotations

import json
import os
import socket
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional

PKG_DIR = Path(__file__).resolve().parent
ROOT_DIR = PKG_DIR.parent                      # dossier qui contient le paquet (dépôt ou installation)
BUILD_DIR = ROOT_DIR / "build"                 # paquets construits (.wgt/.ipk/.apk)
TOOLS_DIR = ROOT_DIR / "tools"                 # binaires embarqués (adb.exe, sdb.exe...) si besoin

ASSETS_DIR = PKG_DIR / "assets"                # logo neutre du lanceur (icon.png)


def _programdata() -> Optional[Path]:
    p = os.environ.get("ProgramData") or os.environ.get("PROGRAMDATA")
    return Path(p) / "SavTV" if (os.name == "nt" and p) else None


def _webapp_src() -> Path:
    """Appli web servie par le PC : SAVTV_WEBAPP_SRC, sinon %ProgramData%\\SavTV\\tv-iptv (installation),
    sinon ~/tv-iptv (poste de développement). Ne sert qu'aux tests et à la recherche de l'APK."""
    env = os.environ.get("SAVTV_WEBAPP_SRC")
    if env:
        return Path(env)
    pd = _programdata()
    for c in ([pd / "tv-iptv"] if pd else []) + [Path.home() / "tv-iptv"]:
        if (c / "index.html").is_file():
            return c
    return Path(pd / "tv-iptv") if pd else Path.home() / "tv-iptv"


WEBAPP_SRC = _webapp_src()

APP_NAME = "Sav TV"
TIZEN_APP_ID = "SavTVlive1.savtv"              # même id que chez Savinien (sys.js / relais l'utilisent)
TIZEN_PACKAGE_ID = "SavTVlive1"
WEBOS_APP_ID = "fr.savinien.savtv"
ANDROID_PACKAGE = "fr.savinien.savtv"
SERVER_PORT = 8899


def data_dir() -> Path:
    """Données persistantes (certificats à GARDER pour les mises à jour, état des télés).

    SAVTV_TVSETUP_DATA, sinon %ProgramData%\\SavTV\\tvsetup : le même dossier pour le service Windows
    (LocalSystem) et pour l'utilisateur, sinon ~/.savtv/tvsetup (hors Windows)."""
    env = os.environ.get("SAVTV_TVSETUP_DATA")
    pd = _programdata()
    d = Path(env) if env else (pd / "tvsetup" if pd else Path.home() / ".savtv" / "tvsetup")
    d.mkdir(parents=True, exist_ok=True)
    return d


class NeedUser(Exception):
    """Il faut une action ou une réponse de l'utilisateur pour continuer.

    field   : nom du paramètre attendu au prochain appel (ex. "pairing_code"), ou None si
              l'utilisateur doit seulement agir sur la télé puis relancer.
    message : consigne courte en français, affichée telle quelle.
    steps   : liste d'étapes détaillées (texte), affichées en liste numérotée.
    image   : nom d'un schéma du guide (guides/img/...) à afficher, facultatif.
    url     : page à ouvrir dans le navigateur de l'utilisateur (ex. connexion Samsung) : le service
              Windows ne peut pas ouvrir de fenêtre lui-même, la page admin l'ouvre.
    """

    def __init__(self, field: Optional[str], message: str, steps: Optional[list] = None,
                 image: Optional[str] = None, kind: str = "text", url: Optional[str] = None):
        super().__init__(message)
        self.field, self.message, self.steps, self.image, self.kind = field, message, steps or [], image, kind
        self.url = url

    def to_dict(self) -> dict:
        d = {"status": "need_user", "field": self.field, "kind": self.kind, "msg": self.message,
             "steps": self.steps, "image": self.image}
        if self.url:
            d["url"] = self.url
        return d


class InstallError(Exception):
    """Échec non récupérable automatiquement ; message en français pour l'utilisateur."""

    def __init__(self, message: str, detail: str = "", hint: str = ""):
        super().__init__(message)
        self.message, self.detail, self.hint = message, detail, hint

    def to_dict(self) -> dict:
        return {"status": "error", "msg": self.message, "detail": self.detail[-2000:], "hint": self.hint}


Reporter = Callable[[dict], None]


def make_reporter(json_lines: bool = False, stream=None) -> Reporter:
    """Rappel de progression : dict {step, status: run|ok|warn|fail, msg, pct?}."""
    stream = stream or sys.stdout

    def report(ev: dict) -> None:
        ev = dict(ev)
        ev.setdefault("t", round(time.time(), 3))
        if json_lines:
            stream.write(json.dumps(ev, ensure_ascii=False) + "\n")
        else:
            stream.write(f"[{ev.get('status', '')}] {ev.get('step', '')}: {ev.get('msg', '')}\n")
        stream.flush()

    return report


def null_reporter(ev: dict) -> None:  # noqa: D401
    pass


def local_ip_for(target_ip: str) -> str:
    """IP locale du PC utilisée pour joindre ``target_ip`` (la bonne carte réseau)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((target_ip, 9))
        return s.getsockname()[0]
    finally:
        s.close()


def default_server_for(tv_ip: str) -> str:
    return f"http://{local_ip_for(tv_ip)}:{SERVER_PORT}"


def tcp_open(ip: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def load_state() -> dict:
    p = data_dir() / "tvs.json"
    try:
        return json.loads(p.read_text("utf-8"))
    except Exception:
        return {}


def save_state(state: dict) -> None:
    p = data_dir() / "tvs.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, p)


def remember_tv(tv: dict, **extra: Any) -> None:
    """Mémorise une télé installée (clé = MAC si connue, sinon IP)."""
    st = load_state()
    key = (tv.get("mac") or tv.get("ip") or "?").lower()
    cur = st.get(key, {})
    cur.update({k: v for k, v in tv.items() if k in ("ip", "mac", "platform", "brand", "model", "name", "os")})
    cur.update(extra)
    cur["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    st[key] = cur
    save_state(st)


def is_protected(tv: dict) -> bool:
    """Télés à ne jamais toucher sur CE PC (fichier local data_dir()/protected.json, hors dépôt) :
    {"macs": ["aa:bb:..."], "ips": ["192.168.x.y"]}."""
    try:
        p = json.loads((data_dir() / "protected.json").read_text("utf-8"))
    except Exception:
        return False
    mac = (tv.get("mac") or "").lower()
    return (mac and mac in [m.lower() for m in p.get("macs", [])]) or tv.get("ip") in p.get("ips", [])
