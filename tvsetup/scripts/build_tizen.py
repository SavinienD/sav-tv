"""Construit un .wgt Sav TV (lanceur) signé, dans build/.

    python scripts/build_tizen.py                      # certificat de DÉMO (build/tizen-demo-cert)
    python scripts/build_tizen.py --server http://192.168.1.20:8899 --out build/SavTV.wgt

Le paquet livré chez l'utilisateur est re-signé sur SON PC avec SON certificat (tizen.install) :
ce .wgt de démo sert à vérifier le contenu et la signature, pas à être distribué.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from savtv_tvsetup import common  # noqa: E402
from savtv_tvsetup import tizen  # noqa: E402
from savtv_tvsetup.tizen import certs, signing  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", default=None, help="adresse du PC Sav TV gravée dans le lanceur (sinon balayage)")
    ap.add_argument("--out", default=str(common.BUILD_DIR / "SavTV-tizen-demo.wgt"))
    ap.add_argument("--cert-dir", default=str(common.BUILD_DIR / "tizen-demo-cert"),
                    help="dossier du certificat auteur de démo (créé s'il manque)")
    ap.add_argument("--chain", choices=["legacy", "new"], default=None)
    ap.add_argument("--version", default=None)
    a = ap.parse_args(argv)

    prof = certs.tizen_profile(a.chain, Path(a.cert_dir))
    version = a.version or tizen.bump_version(tizen._boot_version())
    out = tizen.build_package(Path(a.out), a.server or "", prof, version)

    files = signing.read_wgt(out)
    ra = signing.verify_signature_xml(files["author-signature.xml"], files)
    rd = signing.verify_signature_xml(files["signature1.xml"], files)
    names = [i.filename for i in zipfile.ZipFile(out).infolist()]
    print(f"paquet   : {out} ({out.stat().st_size // 1024} Ko, {len(names)} fichiers)")
    print(f"version  : {version}  id : {tizen.APP_ID}  chaîne : {prof.chain}")
    print(f"auteur   : {prof.author.leaf.subject.rfc4514_string()} (empreinte {prof.author_fingerprint})")
    print(f"signature auteur : {'OK' if ra['ok'] else ra['errors']}  distributeur : {'OK' if rd['ok'] else rd['errors']}")
    print("contenu  : " + ", ".join(names))
    return 0 if ra["ok"] and rd["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
