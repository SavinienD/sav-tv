"""CLI : python -m savtv_tvsetup <commande> [--json]

  scan [--deep] [--all]                     télés du réseau
  identify --ip IP                          une télé précise
  install --ip IP [--platform P] [--server URL] [--web] [--param clé=valeur ...]
  status --ip IP
  keepalive                                 entretien quotidien (LG : session développeur)
  redeploy [--app DIR] [--data DIR] [--force] après une mise à jour du PC : remet à niveau les télés installées
  build [--platform tizen,webos,android] [--server URL]
  guide --platform P                        chemin du guide
Avec --json : événements de progression en lignes JSON {"step",...} puis une ligne {"result": ...}.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import common, installer, scan as _scan


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="savtv_tvsetup", description="Installer Sav TV sur la télé")
    ap.add_argument("cmd", choices=["scan", "identify", "install", "status", "keepalive", "redeploy", "build", "guide"])
    ap.add_argument("--ip")
    ap.add_argument("--platform")
    ap.add_argument("--server")
    ap.add_argument("--deep", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--web", action="store_true", help="forcer la solution navigateur")
    ap.add_argument("--param", action="append", default=[], help="réponse utilisateur clé=valeur")
    ap.add_argument("--app", help="redeploy : dossier de l'appli web mise à jour (SAVTV_WEBAPP_SRC)")
    ap.add_argument("--data", help="dossier de données Sav TV (<ProgramData>\\SavTV) : tvsetup y est rangé")
    ap.add_argument("--force", action="store_true", help="redeploy : réinstaller même si à jour")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.data:
        import os
        os.environ.setdefault("SAVTV_TVSETUP_DATA", os.path.join(a.data, "tvsetup"))
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    rep = common.make_reporter(json_lines=a.json)
    params = dict(p.split("=", 1) for p in a.param if "=" in p)

    if a.cmd == "scan":
        res = installer.scan(deep=a.deep, include_unknown=a.all, report=rep)
        if not a.json:
            for tv in res:
                print(" -", _scan.describe(tv))
    elif a.cmd == "identify":
        res = _scan.identify(a.ip)
        if not a.json:
            print(_scan.describe(res))
    elif a.cmd == "install":
        if not a.ip:
            ap.error("--ip requis")
        res = installer.install(a.ip, server=a.server, report=rep, platform=a.platform, web_only=a.web, **params)
        if not a.json:
            print(f"\n=> {res.get('status')} : {res.get('msg') or res.get('title') or ''}")
            for i, s in enumerate(res.get("steps") or [], 1):
                print(f"   {i}. {s}")
    elif a.cmd == "status":
        res = installer.status(a.ip)
    elif a.cmd == "redeploy":
        res = installer.redeploy(app=a.app, report=rep, force=a.force)
    elif a.cmd == "keepalive":
        res = installer.keepalive_all(report=rep)
    elif a.cmd == "build":
        plats = tuple((a.platform or "tizen,webos,android").split(","))
        res = installer.build(plats, server=a.server, report=rep)
    else:
        res = {"guide": installer.guide_path(a.platform or "autres")}
    if a.json:
        print(json.dumps({"result": res}, ensure_ascii=False, default=str))
    elif a.cmd not in ("scan", "identify", "install"):
        print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    if isinstance(res, dict) and res.get("status") == "error":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
