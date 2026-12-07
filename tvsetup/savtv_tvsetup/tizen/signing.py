"""Signature des paquets Tizen (.wgt) en Python pur.

Reproduit octet pour octet ce qu'écrit le CLI officiel (``tizen package -t wgt -s <profil>``) :
``author-signature.xml`` puis ``signature1.xml`` (XML-DSig, RSA-SHA512 PKCS#1 v1.5, SHA-512,
base64 coupé à 76 colonnes comme Apache Santuario). RSA PKCS#1 v1.5 est déterministe : même
dossier + même certificat = mêmes octets (vérifié par tests/test_tizen.py contre le CLI).

Pourquoi deux signatures : Tizen veut une signature « auteur » (identité de l'appli : une mise à
jour doit porter le MÊME certificat auteur, sinon install failed[118]) et une signature
« distributeur » (niveau de privilèges : public/partner), qui couvre aussi author-signature.xml.
"""
from __future__ import annotations

import base64
import hashlib
import io
import os
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional, Sequence, Union

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import pkcs12

DSIG_NS = "http://www.w3.org/2000/09/xmldsig#"
EXC_C14N = "http://www.w3.org/2001/10/xml-exc-c14n#"
C14N11 = "http://www.w3.org/2006/12/xml-c14n11"
RSA_SHA512 = "http://www.w3.org/2001/04/xmldsig-more#rsa-sha512"
SHA512 = "http://www.w3.org/2001/04/xmlenc#sha512"

AUTHOR_SIG = "author-signature.xml"
DIST_SIG = "signature1.xml"
# Fichiers jamais signés ni empaquetés (comme le CLI : « Excludes File Pattern »).
EXCLUDED_NAMES = {".manifest.tmp", ".delta.lst"}

# Caractères laissés tels quels dans les URI des Reference (mesuré contre le CLI Tizen : « ( ) , »
# restent ; « ~ + & = ; @ # $ % [ ] { } ^ ` espace / é » sont encodés en %XX de l'UTF-8).
_URL_SAFE = set(b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-*_(),")


def java_urlencode(rel_path: str) -> str:
    """URI d'une Reference : URLEncoder.encode(chemin, UTF-8) avec l'espace en %20 (et '/' en %2F)."""
    out = []
    for b in rel_path.encode("utf-8"):
        out.append(chr(b) if b in _URL_SAFE else "%%%02X" % b)
    return "".join(out)


def b64_76(data: bytes) -> str:
    """Base64 coupé à 76 caractères par ligne, séparateur \\n (format Santuario)."""
    s = base64.b64encode(data).decode("ascii")
    return "\n".join(s[i:i + 76] for i in range(0, len(s), 76))


def _xml_attr(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
            .replace("\t", "&#x9;").replace("\n", "&#xA;").replace("\r", "&#xD;"))


@dataclass
class Signer:
    """Une clé privée et sa chaîne (feuille d'abord), telle que lue dans un .p12."""
    key: object
    certs: list = field(default_factory=list)

    @classmethod
    def from_p12(cls, data: Union[bytes, str, Path], password: Union[str, bytes]) -> "Signer":
        if isinstance(data, (str, Path)):
            data = Path(data).read_bytes()
        pw = password.encode("utf-8") if isinstance(password, str) else password
        key, cert, extra = pkcs12.load_key_and_certificates(data, pw)
        if key is None or cert is None:
            raise ValueError("Le fichier .p12 n'a pas de clé privée ou de certificat.")
        chain = [cert]
        for c in extra or []:
            if c != cert and c not in chain:
                chain.append(c)
        return cls(key, chain)

    @property
    def leaf(self) -> x509.Certificate:
        return self.certs[0]


def collect_files(src_dir: Union[str, Path]) -> list:
    """Fichiers à signer : chemins relatifs « a/b.js » triés comme le CLI (ordre des chaînes Java)."""
    src = Path(src_dir)
    rels = []
    for root, dirs, names in os.walk(src):
        for n in names:
            p = Path(root) / n
            rel = p.relative_to(src).as_posix()
            if rel in (AUTHOR_SIG,) or (("/" not in rel) and rel.startswith("signature") and rel.endswith(".xml")):
                continue
            if n in EXCLUDED_NAMES:
                continue
            rels.append(rel)
    rels.sort(key=java_sort_key)
    return rels


def java_sort_key(s: str):
    """String.compareTo de Java : ordre des unités UTF-16 (ordre des Reference)."""
    return s.encode("utf-16-be")


def zip_sort_key(s: str):
    """Ordre des entrées du zip du CLI : sans tenir compte de la casse."""
    return s.upper().lower().encode("utf-16-be"), s.encode("utf-16-be")


def _prop_object(sig_id: str, role: str) -> str:
    return ('<Object Id="prop"><SignatureProperties xmlns:dsp="http://www.w3.org/2009/xmldsig-properties">'
            f'<SignatureProperty Id="profile" Target="#{sig_id}"><dsp:Profile URI="http://www.w3.org/ns/widgets-digsig#profile"></dsp:Profile></SignatureProperty>'
            f'<SignatureProperty Id="role" Target="#{sig_id}"><dsp:Role URI="http://www.w3.org/ns/widgets-digsig#role-{role}"></dsp:Role></SignatureProperty>'
            f'<SignatureProperty Id="identifier" Target="#{sig_id}"><dsp:Identifier></dsp:Identifier></SignatureProperty>'
            '</SignatureProperties></Object>')


def build_signature_xml(sig_id: str, role: str, entries: Sequence, signer: Signer) -> bytes:
    """Construit un fichier de signature Tizen.

    entries : liste de (chemin_relatif, octets) dans l'ordre voulu.
    sig_id  : "AuthorSignature" ou "DistributorSignature" ; role : "author" ou "distributor".
    """
    refs = []
    for rel, data in entries:
        refs.append(f'<Reference URI="{_xml_attr(java_urlencode(rel))}">\n'
                    f'<DigestMethod Algorithm="{SHA512}"></DigestMethod>\n'
                    f'<DigestValue>{b64_76(hashlib.sha512(data).digest())}</DigestValue>\n'
                    '</Reference>\n')
    obj = _prop_object(sig_id, role)
    # C14N 1.1 (inclusif) de l'Object : seule la déclaration xmlns par défaut héritée apparaît.
    obj_c14n = obj.replace('<Object Id="prop">', f'<Object xmlns="{DSIG_NS}" Id="prop">', 1)
    refs.append('<Reference URI="#prop">\n<Transforms>\n'
                f'<Transform Algorithm="{C14N11}"></Transform>\n</Transforms>\n'
                f'<DigestMethod Algorithm="{SHA512}"></DigestMethod>\n'
                f'<DigestValue>{b64_76(hashlib.sha512(obj_c14n.encode("utf-8")).digest())}</DigestValue>\n'
                '</Reference>\n')
    inner = ("\n" f'<CanonicalizationMethod Algorithm="{EXC_C14N}"></CanonicalizationMethod>\n'
             f'<SignatureMethod Algorithm="{RSA_SHA512}"></SignatureMethod>\n' + "".join(refs))
    signed_info = "<SignedInfo>" + inner + "</SignedInfo>"
    # C14N exclusive de SignedInfo : le xmlns par défaut (utilisé) est rendu sur SignedInfo.
    si_c14n = f'<SignedInfo xmlns="{DSIG_NS}">' + inner + "</SignedInfo>"
    sig = signer.key.sign(si_c14n.encode("utf-8"), padding.PKCS1v15(), hashes.SHA512())
    certs = "".join("<X509Certificate>\n" + b64_76(c.public_bytes(serialization.Encoding.DER)) + "\n</X509Certificate>\n"
                    for c in signer.certs)
    xml = (f'<Signature xmlns="{DSIG_NS}" Id="{sig_id}">\n' + signed_info + "\n"
           "<SignatureValue>\n" + b64_76(sig) + "\n</SignatureValue>\n"
           "<KeyInfo>\n<X509Data>\n" + certs + "</X509Data>\n</KeyInfo>\n" + obj + "\n</Signature>")
    return xml.encode("utf-8")


def sign_entries(entries: Sequence, author: Signer, distributor: Signer) -> tuple:
    """Signe une liste (chemin, octets) déjà triée ; rend (author-signature.xml, signature1.xml)."""
    a = build_signature_xml("AuthorSignature", "author", entries, author)
    d_entries = sorted([(AUTHOR_SIG, a)] + list(entries), key=lambda e: java_sort_key(e[0]))
    d = build_signature_xml("DistributorSignature", "distributor", d_entries, distributor)
    return a, d


def sign_dir(src_dir: Union[str, Path], author: Signer, distributor: Signer) -> tuple:
    """Écrit author-signature.xml et signature1.xml dans ``src_dir`` (remplace les anciens)."""
    src = Path(src_dir)
    entries = [(rel, (src / rel).read_bytes()) for rel in collect_files(src)]
    a, d = sign_entries(entries, author, distributor)
    (src / AUTHOR_SIG).write_bytes(a)
    (src / DIST_SIG).write_bytes(d)
    return a, d


def pack_dir(src_dir: Union[str, Path], out_wgt: Union[str, Path], date_time: Optional[tuple] = None) -> Path:
    """Zippe le dossier signé (entrées triées, deflate, sans entrées de dossier), comme le CLI."""
    src, out = Path(src_dir), Path(out_wgt)
    out.parent.mkdir(parents=True, exist_ok=True)
    rels = collect_files(src) + [AUTHOR_SIG, DIST_SIG]
    rels.sort(key=zip_sort_key)
    dt = date_time or time.localtime()[:6]
    tmp = out.with_name(out.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in rels:
            zi = zipfile.ZipInfo(rel, date_time=dt)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 0
            z.writestr(zi, (src / rel).read_bytes())
    os.replace(tmp, out)
    return out


def build_wgt(src_dir: Union[str, Path], out_wgt: Union[str, Path], author: Signer, distributor: Signer) -> Path:
    """Signe une COPIE de ``src_dir`` et écrit le .wgt (le dossier source n'est pas modifié)."""
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory(prefix="savtv_wgt_") as td:
        work = Path(td) / "app"
        shutil.copytree(src_dir, work, ignore=shutil.ignore_patterns(AUTHOR_SIG, DIST_SIG, *EXCLUDED_NAMES))
        sign_dir(work, author, distributor)
        return pack_dir(work, out_wgt)


def read_wgt(wgt: Union[str, Path, bytes]) -> dict:
    """Contenu d'un .wgt : {chemin: octets} (entrées de dossier ignorées)."""
    data = wgt if isinstance(wgt, bytes) else Path(wgt).read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {i.filename: z.read(i) for i in z.infolist() if not i.filename.endswith("/")}


def resign_wgt(wgt_in: Union[str, Path], wgt_out: Union[str, Path], author: Signer, distributor: Signer) -> Path:
    """Re-signe un .wgt existant (anciennes signatures retirées)."""
    files = read_wgt(wgt_in)
    entries = sorted([(k, v) for k, v in files.items()
                      if k != AUTHOR_SIG and not (k.startswith("signature") and k.endswith(".xml") and "/" not in k)
                      and k.rsplit("/", 1)[-1] not in EXCLUDED_NAMES], key=lambda e: java_sort_key(e[0]))
    a, d = sign_entries(entries, author, distributor)
    allf = sorted(entries + [(AUTHOR_SIG, a), (DIST_SIG, d)], key=lambda e: zip_sort_key(e[0]))
    out = Path(wgt_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dt = time.localtime()[:6]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, data in allf:
            zi = zipfile.ZipInfo(rel, date_time=dt)
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)
    return out


def verify_signature_xml(xml: bytes, files: dict) -> dict:
    """Contrôle une signature : empreintes de chaque Reference + valeur RSA (via lxml, C14N réel).

    files : {chemin_relatif: octets}. Rend {"ok": bool, "errors": [...], "subject": ...}.
    """
    from urllib.parse import unquote
    from lxml import etree
    ns = {"ds": DSIG_NS}
    root = etree.fromstring(xml)
    errors = []
    for ref in root.findall(".//ds:SignedInfo/ds:Reference", ns):
        uri = ref.get("URI")
        dv = base64.b64decode("".join(ref.findtext("ds:DigestValue", namespaces=ns).split()))
        if uri == "#prop":
            obj = root.find("ds:Object", ns)
            # re-parse : libxml2 ajoute des xmlns="" en C14N d'un sous-arbre (bogue connu)
            data = etree.tostring(etree.fromstring(etree.tostring(obj)), method="c14n", exclusive=False)
        else:
            rel = unquote(uri)
            if rel not in files:
                errors.append(f"absent: {rel}")
                continue
            data = files[rel]
        if hashlib.sha512(data).digest() != dv:
            errors.append(f"empreinte: {uri}")
    si = root.find("ds:SignedInfo", ns)
    si_c14n = etree.tostring(etree.fromstring(etree.tostring(si)), method="c14n", exclusive=True)
    sv = base64.b64decode("".join(root.findtext("ds:SignatureValue", namespaces=ns).split()))
    certs = [x509.load_der_x509_certificate(base64.b64decode("".join(c.text.split())))
             for c in root.findall(".//ds:X509Certificate", ns)]
    try:
        certs[0].public_key().verify(sv, si_c14n, padding.PKCS1v15(), hashes.SHA512())
    except Exception as e:  # noqa: BLE001
        errors.append(f"signature RSA invalide: {e!r}")
    return {"ok": not errors, "errors": errors, "subject": certs[0].subject.rfc4514_string() if certs else None}
