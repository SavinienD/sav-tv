"""Construction d'un paquet webOS (.ipk) en Python pur, sans ares-cli.

Format (vérifié contre ``ares-package`` de @webos-tools/cli, voir tests/test_webos.py) :

    ipk = archive ``ar`` :  debian-binary ("2.0\n") | control.tar.gz | data.tar.gz
    control.tar.gz : ``control`` (champs Debian + webOS-Package-Format-Version: 2)
    data.tar.gz    : usr/palm/applications/<id>/...            (l'appli web, appinfo.json compris)
                     usr/palm/packages/<id>/packageinfo.json   ({"id", "version", "app"})

Le paquet n'est PAS signé : le mode développeur de la télé n'en demande pas.
"""
from __future__ import annotations

import gzip
import io
import json
import os
import re
import shutil
import tarfile
import time
from pathlib import Path
from typing import Optional

from .. import common

ID_RE = re.compile(r"^[a-z0-9.+-]+$")
VERSION_RE = re.compile(r"^([1-9]\d{0,8}|\d)\.([1-9]\d{0,8}|\d)\.([1-9]\d{0,8}|\d)$")
BG_COLOR = "#0e0e14"                     # fond de l'appli (index.html de Sav TV)
ICON_SRC = Path(os.environ.get("SAVTV_ICON") or (common.ASSETS_DIR / "icon.png"))
# Fichiers jamais copiés dans le paquet (comme ares-package : .ipk, traces d'éditeur…).
EXCLUDE = re.compile(r"(^|/)(\.git|\.svn|\.DS_Store|Thumbs\.db|desktop\.ini|__pycache__)(/|$)|\.(ipk|wgt|bak|tmp)$", re.I)


def normalize_version(v: Optional[str]) -> str:
    """Version webOS = X.Y.Z (sans zéro en tête). '2026.12.07-3' -> '2026.12.7'."""
    if not v:
        return "1.0.0"
    parts = [str(int(p)) for p in re.findall(r"\d+", str(v))[:3]]
    while len(parts) < 3:
        parts.append("0")
    out = ".".join(parts)
    if not VERSION_RE.match(out):
        raise ValueError(f"version webOS invalide : {v!r}")
    return out


def make_appinfo(version: str = "1.0.0", main: str = "index.html", app_id: str = common.WEBOS_APP_ID,
                 title: str = common.APP_NAME, **extra) -> dict:
    """appinfo.json de Sav TV (schéma ApplicationDescription de LG)."""
    info = {
        "id": app_id,
        "version": normalize_version(version),
        "vendor": "Sav TV",
        "type": "web",
        "main": main,
        "title": title,
        "icon": "icon_80.png",               # 80x80, rangée d'applis (icon.png = logo du lanceur)
        "largeIcon": "icon_130.png",          # 130x130
        "bgImage": "bgImage.jpg",            # 1920x1080, fond de la tuile agrandie
        "splashBackground": "splash.jpg",    # 1920x1080, écran de démarrage
        "bgColor": BG_COLOR,
        "iconColor": BG_COLOR,
        "resolution": "1920x1080",
        "disableBackHistoryAPI": True,       # RETOUR (461) arrive à la page au lieu de history.back()
        "handlesRelaunch": False,
    }
    info.update(extra)
    if not ID_RE.match(info["id"]):
        raise ValueError(f"identifiant webOS invalide : {info['id']!r}")
    return info


def _font(size: int):
    from PIL import ImageFont
    for f in ("arialbd.ttf", "seguisb.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def make_images(dest: Path, src_png: Path = ICON_SRC, logo: Optional[Path] = None) -> list:
    """icon_80.png et icon_130.png (icône recadrée au carré), splash.jpg et bgImage.jpg
    1920x1080 (logo + « Sav TV » sur le fond de l'appli, comme l'écran de démarrage Tizen)."""
    from PIL import Image, ImageDraw, ImageOps

    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    src = Image.open(src_png).convert("RGBA") if Path(src_png).is_file() else Image.new("RGBA", (512, 512), "#FF4F6E")
    logo = Path(logo) if logo else Path(src_png)
    big = Image.open(logo).convert("RGBA") if logo.is_file() else src
    made = []
    for name, side in (("icon_80.png", 80), ("icon_130.png", 130)):
        ImageOps.fit(src, (side, side), Image.LANCZOS).save(dest / name, optimize=True)
        made.append(name)
    bg = tuple(int(BG_COLOR[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
    for name, h in (("splash.jpg", 529), ("bgImage.jpg", 420)):
        canvas = Image.new("RGBA", (1920, 1080), bg)
        lg = ImageOps.contain(big, (int(h * 1.6), h), Image.LANCZOS)
        mask = Image.new("L", lg.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, lg.size[0] - 1, lg.size[1] - 1), radius=36, fill=255)
        y = 200 if name == "splash.jpg" else 230
        canvas.paste(lg, ((1920 - lg.size[0]) // 2, y), mask)
        d = ImageDraw.Draw(canvas)
        f = _font(64)
        w = d.textlength(common.APP_NAME, font=f)
        d.text(((1920 - w) / 2, y + lg.size[1] + 50), common.APP_NAME, font=f, fill="#ffffff")
        canvas.convert("RGB").save(dest / name, quality=88, optimize=True)
        made.append(name)
    return made


def prepare_app_dir(app_dir: Path, version: str = "1.0.0", main: Optional[str] = None,
                    overwrite_appinfo: bool = True, **extra) -> dict:
    """Ajoute appinfo.json et les images webOS à un dossier d'appli web déjà préparé."""
    app_dir = Path(app_dir)
    if main is None:
        main = "index.html" if (app_dir / "index.html").is_file() else "boot.html"
    if not (app_dir / main).is_file():
        raise common.InstallError("Appli web incomplète (page de démarrage absente).", detail=str(app_dir / main))
    info = make_appinfo(version, main=main, **extra)
    ai = app_dir / "appinfo.json"
    if overwrite_appinfo or not ai.is_file():
        ai.write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", "utf-8")
    else:
        info = json.loads(ai.read_text("utf-8-sig"))
    missing = [k for k in ("icon", "largeIcon", "bgImage", "splashBackground") if info.get(k) and not (app_dir / info[k]).is_file()]
    if missing:
        make_images(app_dir)
    return info


# ---------------------------------------------------------------- archives

def _ar_member(name: str, data: bytes, mtime: int) -> bytes:
    if len(name) > 16:
        raise ValueError(name)
    hdr = (name.ljust(16) + str(mtime).ljust(12) + "0".ljust(6) + "0".ljust(6) + "100644".ljust(8)
           + str(len(data)).ljust(10) + "`\n").encode("ascii")
    assert len(hdr) == 60
    return hdr + data + (b"\n" if len(data) % 2 else b"")


def _tgz(entries: list, mtime: int) -> bytes:
    """entries : [(arcname, bytes|None pour un dossier)] -> tar.gz ustar, uid/gid 0, modes 755/644."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for name, data in entries:
            ti = tarfile.TarInfo(name + ("/" if data is None and not name.endswith("/") else ""))
            ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = mtime, 0, 0, "", ""
            if data is None:
                ti.type, ti.mode = tarfile.DIRTYPE, 0o755
                tf.addfile(ti)
            else:
                ti.mode, ti.size = 0o644, len(data)
                tf.addfile(ti, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=mtime, compresslevel=9, filename="") as gz:
        gz.write(raw.getvalue())
    return out.getvalue()


def _walk(app_dir: Path) -> list:
    """Fichiers de l'appli (chemins relatifs, '/'), dossiers d'abord, ordre stable."""
    out = []
    for root, dirs, files in os.walk(app_dir):
        dirs.sort()
        rel = Path(root).relative_to(app_dir).as_posix()
        rel = "" if rel == "." else rel
        if rel and EXCLUDE.search(rel + "/"):
            dirs[:] = []
            continue
        if rel:
            out.append((rel, None))
        for f in sorted(files):
            r = f"{rel}/{f}" if rel else f
            if EXCLUDE.search(r):
                continue
            if any(ord(c) > 127 for c in r):   # opkg ne gère pas les noms non ASCII (comme ares-package)
                raise common.InstallError("Nom de fichier non ASCII dans l'appli : " + r)
            out.append((r, (Path(root) / f).read_bytes()))
    return out


def build_ipk(app_dir: Path, out_dir: Optional[Path] = None, mtime: Optional[int] = None,
              name: Optional[str] = None) -> Path:
    """Construit ``name`` (défaut <id>_<version>_all.ipk, comme ares-package) depuis un dossier
    contenant appinfo.json. Rend le chemin."""
    app_dir = Path(app_dir)
    info = json.loads((app_dir / "appinfo.json").read_text("utf-8-sig"))
    app_id, version = info.get("id", ""), info.get("version", "")
    if not ID_RE.match(app_id):
        raise common.InstallError("Identifiant d'appli webOS invalide.", detail=app_id)
    if not VERSION_RE.match(version):
        raise common.InstallError("Version d'appli webOS invalide (X.Y.Z attendu).", detail=version)
    if not (app_dir / info.get("main", "index.html")).is_file():
        raise common.InstallError("Page de démarrage absente du paquet.", detail=info.get("main", ""))
    mtime = int(time.time()) if mtime is None else int(mtime)

    files = _walk(app_dir)
    app_root = f"usr/palm/applications/{app_id}"
    pkg_root = f"usr/palm/packages/{app_id}"
    pkginfo = (json.dumps({"id": app_id, "version": version, "app": app_id}, indent=2) + "\n").encode()
    data_entries = [("usr", None), ("usr/palm", None), ("usr/palm/applications", None), (app_root, None)]
    data_entries += [(f"{app_root}/{r}", d) for r, d in files]
    data_entries += [("usr/palm/packages", None), (pkg_root, None), (f"{pkg_root}/packageinfo.json", pkginfo)]
    installed = sum(len(d) for _, d in data_entries if d is not None)
    control = "\n".join([
        f"Package: {app_id}",
        f"Version: {version}",
        "Section: misc",
        "Priority: optional",
        "Architecture: all",
        f"Installed-Size: {installed}",
        "Maintainer: N/A <nobody@example.com>",
        "Description: This is a webOS application.",
        "webOS-Package-Format-Version: 2",
        "webOS-Packager-Version: x.y.x",
        "",
    ]).encode()
    ipk = (b"!<arch>\n" + _ar_member("debian-binary", b"2.0\n", mtime)
           + _ar_member("control.tar.gz", _tgz([("control", control)], mtime), mtime)
           + _ar_member("data.tar.gz", _tgz(data_entries, mtime), mtime))
    out_dir = Path(out_dir) if out_dir else common.BUILD_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / (name or f"{app_id}_{version}_all.ipk")
    tmp = out.with_suffix(".ipk.tmp")
    tmp.write_bytes(ipk)
    os.replace(tmp, out)
    return out


# ---------------------------------------------------------------- lecture (tests, contrôle)

def read_ar(blob: bytes) -> list:
    """[(nom, octets)] d'une archive ar (format commun / GNU, noms courts)."""
    if not blob.startswith(b"!<arch>\n"):
        raise ValueError("pas une archive ar")
    pos, out = 8, []
    while pos + 60 <= len(blob):
        hdr = blob[pos:pos + 60]
        if hdr[58:60] != b"`\n":
            raise ValueError(f"en-tête ar invalide à {pos}")
        name = hdr[:16].decode().rstrip().rstrip("/")
        size = int(hdr[48:58].decode().strip())
        out.append((name, blob[pos + 60:pos + 60 + size]))
        pos += 60 + size + (size % 2)
    return out


def inspect_ipk(path: Path) -> dict:
    """Contenu d'un .ipk : membres ar, control (dict), fichiers de data (nom -> (type, mode, taille))."""
    return inspect_ipk_bytes(Path(path).read_bytes())


def inspect_ipk_bytes(blob: bytes) -> dict:
    members = read_ar(blob)
    res = {"members": [m for m, _ in members], "control": {}, "control_files": [], "data": {}}
    for name, blob in members:
        if name == "debian-binary":
            res["debian_binary"] = blob.decode()
        elif name.endswith(".tar.gz"):
            with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
                for ti in tf.getmembers():
                    n = ti.name[2:] if ti.name.startswith("./") else ti.name
                    n = n.rstrip("/")
                    if name.startswith("control"):
                        res["control_files"].append(n)
                        if n == "control":
                            txt = tf.extractfile(ti).read().decode()
                            res["control_raw"] = txt
                            res["control"] = dict(l.split(": ", 1) for l in txt.splitlines() if ": " in l)
                    else:
                        res["data"][n] = ("d" if ti.isdir() else "f", ti.mode & 0o7777, ti.size)
                        if n.endswith("/appinfo.json") or n.endswith("/packageinfo.json"):
                            res[Path(n).name] = json.loads(tf.extractfile(ti).read().decode("utf-8-sig"))
    return res
