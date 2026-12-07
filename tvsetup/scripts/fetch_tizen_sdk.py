"""Télécharge les fichiers PUBLICS du SDK Tizen nécessaires à savtv_tvsetup/tizen (signature .wgt) et les
vérifie par SHA-256, au lieu de les versionner.

    python scripts/fetch_tizen_sdk.py                 # télécharge et écrit savtv_tvsetup/tizen/sdk/
    python scripts/fetch_tizen_sdk.py --check         # vérifie seulement les fichiers présents
    python scripts/fetch_tizen_sdk.py --zip DOSSIER/certificate-generator_0.1.5_windows-64.zip   (zip déjà téléchargé)

Sources figées (toute différence d'octet = arrêt, code 1) :
- zip OFFICIEL Tizen « certificate-generator » 0.1.5 (download.tizen.org) : CA développeur 2041 + sa clé,
  distributeurs publics (ancien et nouveau) ;
- dépôt Apps2Samsung (PatrickSt1991/Samsung-Jellyfin-Installer) au commit figé ci-dessous : ancienne CA
  développeur (2012-2027, absente des zips Tizen actuels ; le fichier source contient un dump texte
  OpenSSL avant le bloc PEM : on ne garde que le bloc) et les 3 CA Samsung « VD » (certificat Samsung).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "savtv_tvsetup" / "tizen" / "sdk"

ZIP_URL = "https://download.tizen.org/sdk/tizenstudio/official/binary/certificate-generator_0.1.5_windows-64.zip"
ZIP_SHA = "17ceb2ff0f1ce3d0d6519f7d043fa0ce3d3ea5f832a731dc19877b7910d5c395"
ZIP_BASE = "data/tools/certificate-generator/certificates/"
A2S_COMMIT = "efdb392095657ba41ae64e3bb37e09e3fd36ff41"
A2S = f"https://raw.githubusercontent.com/PatrickSt1991/Samsung-Jellyfin-Installer/{A2S_COMMIT}/"

# nom écrit -> (source, chemin, sha256 de la source, transformation, sha256 du fichier écrit)
FILES = {
    "tizen-developer-ca.cer": ("zip", ZIP_BASE + "developer/tizen-developer-ca.cer", None, None,
                               "9abd48faddd8352f9ba8bde7d526f7c5dfb07a83d8962b991897f4255c6cf8a1"),
    "tizen-developer-ca-privatekey.pem": ("zip", ZIP_BASE + "developer/tizen-developer-ca-privatekey.pem", None, None,
                                          "646943360f771b9d5538a8a5c9b5f33fe65fd37ac6bea4b2b0f7f6e4ee83976b"),
    "tizen-distributor-signer-public-legacy.p12": ("zip", ZIP_BASE + "distributor/sdk-public/tizen-distributor-signer.p12", None, None,
                                                   "16bd01646a08c294cd52b4ab2280357fd6b203da19dbe1774c81aedb690d6c84"),
    "tizen-distributor-signer-public.p12": ("zip", ZIP_BASE + "distributor/sdk-public/tizen-distributor-signer-new.p12", None, None,
                                            "dea0991fd22cf81c99e77b94b6e4d655ef0eaefdf6efe68ba76ba5eb0888691a"),
    "tizen-developer-ca-legacy.cer": ("url", A2S + "Apps2Samsung.Core/Certificate/TizenSdk/tizen-developer-ca.cer",
                                      "be3da0dadc05abe9f7495c52215ef9960f035e16ba6a8e1405679d8b36ff3558", "pem_only",
                                      "40cb71030cc9ed6274129a88ad39fccda582b14b66ca1b35afb782675c0bb64b"),
    "vd_tizen_dev_author_ca.cer": ("url", A2S + "Apps2Samsung.Desktop/Assets/TizenProfile/ca/vd_tizen_dev_author_ca.cer", None, None,
                                   "cdb3fe1ec045513d86fa9257c27b18871f2dd5bdc2a0d65c0c8fdacfa63f44f3"),
    "vd_tizen_dev_partner2.crt": ("url", A2S + "Apps2Samsung.Desktop/Assets/TizenProfile/ca/vd_tizen_dev_partner2.crt", None, None,
                                  "fd06245dd2899c4a85ea55d22bf182a70f46878054ba1005e70450a9966d4a7f"),
    "vd_tizen_dev_public2.crt": ("url", A2S + "Apps2Samsung.Desktop/Assets/TizenProfile/ca/vd_tizen_dev_public2.crt", None, None,
                                 "64a9295e8676f902253cc00112b51d58fa099aa5f33d33b2050bb55b0caeedbd"),
}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def download(url: str, timeout: float = 120, tries: int = 3) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "savtv-build"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"téléchargement impossible : {url} ({last})")


def pem_only(b: bytes) -> bytes:
    m = re.search(rb"-----BEGIN CERTIFICATE-----\r?\n.*?-----END CERTIFICATE-----\r?\n?", b, re.S)
    if not m:
        raise ValueError("bloc PEM absent")
    out = m.group(0)
    return out if out.endswith(b"\n") else out + b"\n"


def check(dest: Path) -> list:
    bad = []
    for name, spec in FILES.items():
        p = dest / name
        if not p.is_file() or sha(p.read_bytes()) != spec[4]:
            bad.append(name)
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dest", default=str(DEST))
    ap.add_argument("--zip", help="zip certificate-generator déjà téléchargé (vérifié par SHA-256)")
    ap.add_argument("--check", action="store_true", help="vérifier seulement")
    a = ap.parse_args(argv)
    dest = Path(a.dest)
    if a.check:
        bad = check(dest)
        print("OK : 8 fichiers conformes" if not bad else "NON CONFORMES : " + ", ".join(bad))
        return 1 if bad else 0
    zbytes = Path(a.zip).read_bytes() if a.zip else download(ZIP_URL, timeout=600)
    if sha(zbytes) != ZIP_SHA:
        print(f"zip Tizen inattendu (sha256 {sha(zbytes)}), arrêt")
        return 1
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    out = {}
    for name, (kind, where, src_sha, tf, out_sha) in FILES.items():
        data = z.read(where) if kind == "zip" else download(where)
        if src_sha and sha(data) != src_sha:
            print(f"{name} : source inattendue (sha256 {sha(data)}), arrêt")
            return 1
        if tf == "pem_only":
            data = pem_only(data)
        if sha(data) != out_sha:
            print(f"{name} : contenu inattendu (sha256 {sha(data)}), arrêt")
            return 1
        out[name] = data
    dest.mkdir(parents=True, exist_ok=True)
    for name, data in out.items():
        tmp = dest / (name + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(dest / name)
        print(f"{name} : ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
