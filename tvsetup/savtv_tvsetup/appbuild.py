"""Construction du LANCEUR Sav TV commun à Tizen et webOS.

Le paquet télé ne contient pas l'appli : seulement un lanceur (boot/index.html + boot.js)
qui trouve le PC Sav TV puis charge <serveur>/app/ dans son propre document (balise
<base>), si bien que l'appli garde l'accès aux API de la télé et se met à jour avec le PC.

    from savtv_tvsetup import appbuild
    appbuild.stage(dest, server="http://192.168.1.20:8899", platform="tizen")
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import time
from pathlib import Path
from typing import Iterable, Optional

from . import common

BOOT_VERSION = "1.0.0"          # version du lanceur = version des paquets .wgt / .ipk
BOOT_DIR = common.PKG_DIR / "boot"
SHIMS = {
    "tizen": None,                                        # API tizen natives
    "webos": common.PKG_DIR / "webos" / "shim-webos.js",  # fourni par le module webos
    "web": None,
}


def icon_source() -> Path:
    """Logo des paquets télé : SAVTV_ICON (PNG ~512x423) sinon le logo neutre du module."""
    env = os.environ.get("SAVTV_ICON")
    if env and Path(env).is_file():
        return Path(env)
    return common.ASSETS_DIR / "icon.png"


def boot_config(server: Optional[str], platform: str, hostnames: Optional[Iterable[str]] = None,
                servers: Optional[Iterable[str]] = None) -> dict:
    cfg = {
        "version": BOOT_VERSION,
        "platform": platform,
        "port": common.SERVER_PORT,
        "server": server or "",
        "servers": [s for s in (servers or []) if s],
        "hostnames": [h for h in (hostnames or []) if h],
        "built": time.strftime("%Y-%m-%d %H:%M"),
    }
    return cfg


def stage(dest, server: Optional[str] = None, platform: str = "tizen",
          hostnames: Optional[Iterable[str]] = None, servers: Optional[Iterable[str]] = None,
          icon: Optional[Path] = None) -> Path:
    """Écrit le lanceur dans ``dest`` (vidé d'abord) et renvoie ``dest``.

    server    : adresse du PC vue de la télé (ex. http://192.168.1.20:8899) ; None = balayage seul.
    hostnames : noms du PC essayés aussi (nom, nom.local, nom.lan, nom.home) si l'IP change.
    """
    if platform not in SHIMS:
        raise ValueError(f"plateforme inconnue : {platform}")
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copyfile(BOOT_DIR / "index.html", dest / "index.html")
    shutil.copyfile(BOOT_DIR / "boot.js", dest / "boot.js")
    src_icon = Path(icon or icon_source())
    write_logo(src_icon, dest / "logo.jpg")
    if platform == "tizen":                       # icône du lanceur Samsung : 512x423 recommandé
        shutil.copyfile(src_icon, dest / "icon.png")
    cfg = boot_config(server, platform, hostnames, servers)
    (dest / "boot-config.js").write_text(
        "/* Généré par savtv_tvsetup.appbuild : adresse du PC Sav TV. */\nwindow.SAVTV_BOOT=" +
        json.dumps(cfg, ensure_ascii=True) + ";\n", "utf-8")
    shim = SHIMS[platform]
    if shim is not None and Path(shim).is_file():
        shutil.copyfile(shim, dest / "shim.js")
    else:
        (dest / "shim.js").write_text("/* pas d'adaptateur pour cette plateforme */\nwindow.SAVTV_SHIM=window.SAVTV_SHIM||{};\n", "utf-8")
    return dest


def write_logo(src: Path, dst: Path, size=(300, 248)) -> None:
    """Logo de l'écran d'attente du lanceur (JPEG léger ~300x248)."""
    try:
        from PIL import Image
        im = Image.open(src).convert("RGBA")
        im.thumbnail(size, Image.LANCZOS)
        bg = Image.new("RGB", im.size, (14, 14, 20))
        bg.paste(im, mask=im.split()[3])
        bg.save(dst, "JPEG", quality=88, optimize=True)
    except Exception:
        shutil.copyfile(src, dst)


def pc_hostnames() -> list:
    """Nom réseau du PC (pour retrouver le PC si son IP change)."""
    try:
        h = socket.gethostname().split(".")[0]
        return [h] if h else []
    except Exception:
        return []
