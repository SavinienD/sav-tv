"""Régénère les témoins de signature Tizen (tests/fixtures/tizen/official/<cas>/) avec le CLI OFFICIEL.

    python scripts/make_tizen_fixtures.py [--cli build/tizen-cli/tools/ide/bin/tizen.bat] [--profile savtvtest]

Pré-requis (poste de développement seulement, jamais en CI) : une copie ISOLÉE du CLI Tizen
(build/tizen-cli, avec son propre profiles.xml) dont le profil « savtvtest » utilise le certificat auteur
de TEST jetable tests/fixtures/tizen/test-author.p12 (mot de passe testpass123) et le distributeur public
« legacy » du SDK. Les tests (tests/test_tizen.py) n'ont besoin QUE des fichiers produits : ils tournent
sans Java ni CLI.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "tizen"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cli", default=str(ROOT / "build" / "tizen-cli" / "tools" / "ide" / "bin" / "tizen.bat"))
    ap.add_argument("--profile", default="savtvtest")
    a = ap.parse_args(argv)
    cli = Path(a.cli)
    if not cli.is_file():
        print(f"CLI Tizen introuvable : {cli}")
        return 2
    for case in sorted(p.name for p in (FIX / "app").iterdir()):
        with tempfile.TemporaryDirectory(prefix="tzfx_") as td:
            work = Path(td) / case
            shutil.copytree(FIX / "app" / case, work)
            r = subprocess.run(["cmd", "/c", str(cli), "package", "-t", "wgt", "-s", a.profile, "--", str(work)],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
            out = r.stdout.decode("utf-8", "replace")
            wgts = list(work.glob("*.wgt"))
            if r.returncode or not wgts:
                print(f"{case} : échec du CLI\n{out[-1500:]}")
                return 1
            dst = FIX / "official" / case
            dst.mkdir(parents=True, exist_ok=True)
            for f in ("author-signature.xml", "signature1.xml"):
                shutil.copyfile(work / f, dst / f)
            shutil.copyfile(wgts[0], dst / "cli.wgt")
            print(f"{case} : ok ({wgts[0].stat().st_size // 1024} Ko)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
