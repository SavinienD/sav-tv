"""Ré-émet un certificat AUTEUR Tizen avec la MÊME clé privée, signé par la « Tizen Developers CA »
du SDK (nouvelle chaîne, valable jusqu'en 2041), dans un NOUVEAU fichier .p12.

Pourquoi : l'ancienne Tizen Developers CA et les certificats auteur faits avec elle expirent le
01/01/2027. Garder la même clé (et le même nom) est la meilleure chance que la télé accepte la mise à
jour de l'appli déjà installée sans désinstallation : À VÉRIFIER sur la télé avant l'échéance.

    set SAVTV_P12_PASSWORD=...        (mot de passe de l'ancien .p12, jamais en argument ni affiché)
    python scripts/tizen_reissue_author.py --in ancien.p12 --out nouveau.p12
Le nouveau .p12 a le même mot de passe (ou celui de --out-password-env). L'ancien n'est jamais modifié.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from savtv_tvsetup.tizen import certs  # noqa: E402


def spki(cert_or_key) -> bytes:
    pub = cert_or_key.public_key()
    return pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", dest="dst", required=True)
    ap.add_argument("--password-env", default="SAVTV_P12_PASSWORD")
    ap.add_argument("--out-password-env", default=None, help="variable du mot de passe du nouveau .p12 (défaut : le même)")
    ap.add_argument("--cn", default=None, help="nom de l'auteur (défaut : celui de l'ancien certificat)")
    a = ap.parse_args(argv)
    src, dst = Path(a.src), Path(a.dst)
    if dst.exists():
        print(f"refus : {dst} existe déjà (rien n'est écrasé)")
        return 2
    pw = os.environ.get(a.password_env)
    if not pw:
        print(f"variable {a.password_env} absente")
        return 2
    out_pw = os.environ.get(a.out_password_env) if a.out_password_env else pw
    if not out_pw:
        print(f"variable {a.out_password_env} absente")
        return 2
    key, old, _cas = pkcs12.load_key_and_certificates(src.read_bytes(), pw.encode())
    if key is None or old is None:
        print("le .p12 ne contient pas de clé + certificat")
        return 2
    cn = a.cn or old.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value
    new = certs.make_author_cert(key, common_name=cn)
    ca = certs.developer_ca("new")
    # contrôles : même clé, signé par la CA, valide maintenant et après 2027
    ca.public_key().verify(new.signature, new.tbs_certificate_bytes, padding.PKCS1v15(), new.signature_hash_algorithm)
    assert spki(new) == spki(old) == spki(key), "clé différente"
    assert new.issuer == ca.subject
    now = dt.datetime.now(dt.timezone.utc)
    assert new.not_valid_before_utc <= now <= new.not_valid_after_utc
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    tmp.write_bytes(certs._p12(key, new, [ca], out_pw))
    k2, c2, cas2 = pkcs12.load_key_and_certificates(tmp.read_bytes(), out_pw.encode())
    assert spki(c2) == spki(old) and c2.serial_number == new.serial_number and len(cas2) == 1
    tmp.replace(dst)
    fp = lambda c: c.fingerprint(hashes.SHA256()).hex()[:16]  # noqa: E731
    print(f"ancien : CN={cn} du {old.not_valid_before_utc:%Y-%m-%d} au {old.not_valid_after_utc:%Y-%m-%d}, "
          f"émetteur {old.issuer.rfc4514_string()} ({fp(old)})")
    print(f"nouveau : CN={cn} du {new.not_valid_before_utc:%Y-%m-%d} au {new.not_valid_after_utc:%Y-%m-%d}, "
          f"émetteur {new.issuer.rfc4514_string()} (CA jusqu'au {ca.not_valid_after_utc:%Y-%m-%d}) ({fp(new)})")
    print(f"même clé publique : oui ({spki(key).hex()[-16:]}) ; écrit : {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
