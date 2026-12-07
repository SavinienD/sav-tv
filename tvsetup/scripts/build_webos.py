"""Construit le paquet LG webOS générique : build/SavTV_<version>_all.ipk.

    python scripts/build_webos.py                       # sans adresse gravée : le lanceur balaie le réseau
    python scripts/build_webos.py --server http://192.168.1.20:8899 --out build

Installation à la main (développeur) : ares-install build/SavTV_<version>_all.ipk, ou Dev Manager.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from savtv_tvsetup import common  # noqa: E402
from savtv_tvsetup import webos  # noqa: E402
from savtv_tvsetup.webos import ipk as ipkmod  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", default=None, help="adresse du PC gravée dans le lanceur (facultatif)")
    ap.add_argument("--out", default=str(common.BUILD_DIR), help="dossier de sortie (défaut build/)")
    a = ap.parse_args()
    out = webos.build(Path(a.out), server=a.server, report=common.make_reporter())
    info = ipkmod.inspect_ipk(out)
    print(f"{out}  ({out.stat().st_size // 1024} Ko, version {info['control']['Version']}, "
          f"{sum(1 for v in info['data'].values() if v[0] == 'f')} fichiers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
