"""Construit tous les paquets génériques Sav TV + les guides HTML.

    python scripts/build_all.py [--server http://IP:8899]

Sorties dans build/ : .wgt Samsung (signé avec un certificat de DÉMO : chez l'utilisateur, l'appli PC
re-signe avec SON certificat), .ipk LG, .apk Android, guides/ (HTML). Un fichier build/MANIFEST.json
liste chaque paquet avec sa taille et son SHA-256.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from savtv_tvsetup import appbuild, common, installer  # noqa: E402
from savtv_tvsetup.guides import render  # noqa: E402


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default=None, help="adresse du PC gravée dans le lanceur (sinon : balayage du réseau)")
    ap.add_argument("--platform", default="tizen,webos,android")
    a = ap.parse_args()
    rep = common.make_reporter()
    res = installer.build(tuple(a.platform.split(",")), server=a.server, report=rep)
    man = {"built": time.strftime("%Y-%m-%d %H:%M:%S"), "launcher": appbuild.BOOT_VERSION, "packages": {}}
    for plat, r in res.items():
        p = Path(r.get("path") or "")
        if r.get("status") == "ok" and p.is_file():
            man["packages"][plat] = {"file": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
        else:
            man["packages"][plat] = r
    man["guides"] = str(render.render(common.BUILD_DIR / "guides"))
    (common.BUILD_DIR / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(man, ensure_ascii=False, indent=1))
    return 0 if all(isinstance(v, dict) and v.get("sha256") for v in man["packages"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
