"""Certificats de signature Tizen pour Sav TV.

Deux cas (règle reprise d'Apps2Samsung, Constants.TizenVersions) :

1. Certificat « Tizen » LOCAL (télés Tizen < 7.0, ex. Q7 2017 en Tizen 3) : rien à demander à
   personne. Un certificat AUTEUR est créé une fois sur ce PC et signé par la « Tizen Developers
   CA » du SDK (clé publique du SDK) ; le DISTRIBUTEUR est le « Tizen Public Distributor Signer »
   du SDK (même fichier sur tous les PC). C'est ce qu'utilise Tizen Studio / le profil de Savinien.
2. Certificat « Samsung » (OBLIGATOIRE à partir de Tizen 7.0, ou si la télé refuse le cas 1) :
   connexion au compte Samsung de l'utilisateur (navigateur + retour sur http://localhost:4794),
   puis Samsung signe un auteur et un distributeur qui liste le DUID de LEUR télé.
   Pour Tizen <= 4.0, ce certificat exige aussi de pousser device-profile.xml sur la télé.

À GARDER : le certificat auteur (identité de l'appli). Une mise à jour signée avec un autre
auteur est refusée (install failed[118, -12] « same id and different certificate ») : il faut
alors désinstaller Sav TV de la télé avant de réinstaller.

Fichiers : ``data_dir()/tizen/tizen-cert/`` (auteur local) et ``data_dir()/tizen/samsung/``.
Les deux mots de passe ci-dessous sont des constantes publiques du SDK Tizen (conf.ini et
certificate-generator), pas des secrets.
"""
from __future__ import annotations

import datetime as _dt
import json
import secrets
import socket
import threading
import time
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from .. import common
from .signing import Signer

SDK_DIR = Path(__file__).resolve().parent / "sdk"
DEV_CA_KEY_PASSWORD = b"tizencertificatefordevelopercaroqkfwk"   # SDK : certificates/developer/conf.ini
DIST_P12_PASSWORD = b"tizenpkcs12passfordsigner"                 # SDK : signers distributeurs
AUTHOR_CN = "SavTV"

# Seuils (Apps2Samsung Constants.TizenVersions)
SAMSUNG_CERT_REQUIRED_FROM = (7, 0)   # Tizen >= 7.0 : certificat Samsung obligatoire
PUSH_DEVICE_PROFILE_UPTO = (4, 0)     # Tizen <= 4.0 + certificat Samsung : pousser device-profile.xml

# Connexion compte Samsung (mêmes valeurs que l'extension Tizen / Apps2Samsung)
SIGNIN_GATE = "https://account.samsung.com/accounts/be1dce529476c1a6d407c4c7578c31bd/signInGate"
CLIENT_ID = "v285zxnl3h"
CALLBACK_PORT = 4794
CALLBACK_PATH = "/signin/callback"
AUTHOR_URL = "https://svdca.samsungqbe.com/apis/v3/authors"
DIST_V1_URL = "https://svdca.samsungqbe.com/apis/v1/distributors"
DIST_V3_URL = "https://svdca.samsungqbe.com/apis/v3/distributors"


def store() -> Path:
    d = common.data_dir() / "tizen"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_cert(path: Path) -> x509.Certificate:
    b = path.read_bytes()
    i = b.find(b"-----BEGIN CERTIFICATE-----")
    return x509.load_pem_x509_certificate(b[i:]) if i >= 0 else x509.load_der_x509_certificate(b)


def _p12(key, cert, cas, password: str) -> bytes:
    """PKCS#12 lisible partout (3DES, comme Apps2Samsung) ; alias « usercertificate »."""
    enc = (serialization.PrivateFormat.PKCS12.encryption_builder().kdf_rounds(2048)
           .key_cert_algorithm(pkcs12.PBES.PBESv1SHA1And3KeyTripleDESCBC).hmac_hash(hashes.SHA1())
           .build(password.encode()))
    return pkcs12.serialize_key_and_certificates(b"usercertificate", key, cert, list(cas) or None, enc)


@dataclass
class Profile:
    kind: str                       # "tizen" ou "samsung"
    author: Signer
    distributor: Signer
    device_profile: Optional[Path] = None
    duids: tuple = ()
    chain: Optional[str] = None     # profil tizen : "legacy" ou "new"

    @property
    def author_fingerprint(self) -> str:
        return self.author.leaf.fingerprint(hashes.SHA256()).hex()[:16]


# ---------------------------------------------------------------- certificat Tizen local

def developer_ca(chain: str = "legacy") -> x509.Certificate:
    """CA « Tizen Developers CA » : ``legacy`` (2012-2027, racine « Tizen Developers Root », celle qui
    marche sur la Q7 de Savinien) ou ``new`` (2026-2041, racine « Tizen Developers Root Class »).
    Même clé et même nom : un certificat auteur signé une fois se présente avec l'une ou l'autre."""
    name = "tizen-developer-ca-legacy.cer" if chain == "legacy" else "tizen-developer-ca.cer"
    return _load_cert(SDK_DIR / name)


def pick_chain(now: Optional[_dt.datetime] = None) -> str:
    """Chaîne par défaut : l'ancienne tant qu'elle est valide (éprouvée), sinon la nouvelle."""
    now = now or _dt.datetime.now(_dt.timezone.utc)
    return "legacy" if now < developer_ca("legacy").not_valid_after_utc - _dt.timedelta(days=1) else "new"


def make_author_cert(key, common_name: str = AUTHOR_CN, serial: Optional[int] = None) -> x509.Certificate:
    """Certificat auteur signé par la Tizen Developers CA du SDK (comme Tizen Studio)."""
    ca_key = serialization.load_pem_private_key((SDK_DIR / "tizen-developer-ca-privatekey.pem").read_bytes(),
                                                DEV_CA_KEY_PASSWORD)
    ca = developer_ca("new")
    # Validité large : début fixe dans le passé (télé sans heure réseau), fin lointaine.
    nb = _dt.datetime(2020, 1, 1, tzinfo=_dt.timezone.utc)
    na = _dt.datetime(2049, 12, 31, tzinfo=_dt.timezone.utc)
    b = (x509.CertificateBuilder()
         .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)]))
         .issuer_name(ca.subject)
         .public_key(key.public_key())
         .serial_number(serial or int(time.time() * 1000))
         .not_valid_before(nb).not_valid_after(na)
         .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=False)
         .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=True,
                                      data_encipherment=False, key_agreement=False, key_cert_sign=False,
                                      crl_sign=False, encipher_only=False, decipher_only=False), critical=False)
         .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH,
                                               ExtendedKeyUsageOID.EMAIL_PROTECTION]), critical=False)
         .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False))
    return b.sign(ca_key, hashes.SHA512())


def ensure_local_author(folder: Optional[Path] = None) -> Path:
    """Crée (une seule fois) l'auteur local : author.p12 + password.txt. Rend le dossier."""
    d = folder or (store() / "tizen-cert")
    d.mkdir(parents=True, exist_ok=True)
    p12, pw = d / "author.p12", d / "password.txt"
    if p12.exists() and pw.exists():
        return d
    password = secrets.token_urlsafe(18)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert = make_author_cert(key)
    tmp = d / "author.p12.tmp"
    tmp.write_bytes(_p12(key, cert, [], password))
    pw.write_text(password, "utf-8")
    tmp.replace(p12)
    return d


def tizen_distributor(chain: str = "legacy") -> Signer:
    name = "tizen-distributor-signer-public-legacy.p12" if chain == "legacy" else "tizen-distributor-signer-public.p12"
    return Signer.from_p12(SDK_DIR / name, DIST_P12_PASSWORD)


def tizen_profile(chain: Optional[str] = None, folder: Optional[Path] = None) -> Profile:
    """Profil « Tizen » : auteur local (+ CA de la chaîne choisie) et distributeur public du SDK."""
    chain = chain or pick_chain()
    d = ensure_local_author(folder)
    s = Signer.from_p12(d / "author.p12", (d / "password.txt").read_text("utf-8").strip())
    s.certs = [s.leaf, developer_ca(chain)]
    return Profile("tizen", s, tizen_distributor(chain), chain=chain)


# ---------------------------------------------------------------- certificat Samsung

def samsung_dir() -> Path:
    d = store() / "samsung"
    d.mkdir(parents=True, exist_ok=True)
    return d


def samsung_profile(duid: Optional[str] = None) -> Optional[Profile]:
    """Profil Samsung déjà créé (et couvrant ``duid`` si donné), sinon None."""
    d = samsung_dir()
    try:
        meta = json.loads((d / "profile.json").read_text("utf-8"))
        pw = (d / "password.txt").read_text("utf-8").strip()
        author = Signer.from_p12(d / "author.p12", pw)
        dist = Signer.from_p12(d / "distributor.p12", pw)
    except (OSError, ValueError):
        return None
    duids = tuple(meta.get("duids", []))
    if duid and duid not in duids:
        return None
    dp = d / "device-profile.xml"
    return Profile("samsung", author, dist, dp if dp.exists() else None, duids)


def authorize_url(state: str, port: int = CALLBACK_PORT) -> str:
    redirect = f"http://localhost:{port}{CALLBACK_PATH}"
    return (f"{SIGNIN_GATE}?locale=&clientId={CLIENT_ID}&redirect_uri={urllib.parse.quote(redirect, safe='')}"
            f"&state={urllib.parse.quote(state, safe='')}&tokenType=TOKEN")


def parse_callback_body(body: str, expected_state: str) -> Optional[dict]:
    """Corps POST de SignInGate : ``state=...&code=<JSON url-encodé>`` -> dict du jeton (ou None)."""
    state = code = None
    for part in body.split("&"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k == "state":
            state = urllib.parse.unquote_plus(v)
        elif k == "code":
            code = urllib.parse.unquote(v)
    if not state or not secrets.compare_digest(state.encode(), expected_state.encode()) or not code:
        return None
    try:
        auth = json.loads(code)
    except ValueError:
        return None
    return auth if isinstance(auth, dict) and auth.get("access_token") and auth.get("userId") else None


class SamsungLogin:
    """Attend le retour de connexion Samsung sur http://localhost:4794/signin/callback (boucle locale
    seulement, 127.0.0.1 et ::1). Tourne dans un fil ; ``result`` est rempli à l'arrivée."""

    _current: Optional["SamsungLogin"] = None

    def __init__(self, port: Optional[int] = None, timeout: float = 900):
        self.port, self.timeout = port or CALLBACK_PORT, timeout
        self.state = secrets.token_hex(16)
        self.url = authorize_url(self.state, self.port)
        self.result: Optional[dict] = None
        self.error: Optional[str] = None
        self.started = time.time()
        self._socks = []
        self._thread: Optional[threading.Thread] = None

    @classmethod
    def current(cls) -> Optional["SamsungLogin"]:
        c = cls._current
        if c and (c.result or (c.alive and time.time() - c.started < c.timeout)):
            return c
        return None

    @property
    def alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> "SamsungLogin":
        s4 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s4.bind(("127.0.0.1", self.port))
        s4.listen(5)
        self._socks = [s4]
        try:
            s6 = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            s6.bind(("::1", self.port))
            s6.listen(5)
            self._socks.append(s6)
        except OSError:
            pass
        for s in self._socks:
            s.settimeout(0.5)
        self._thread = threading.Thread(target=self._serve, daemon=True, name="savtv-samsung-login")
        self._thread.start()
        SamsungLogin._current = self
        return self

    def stop(self):
        for s in self._socks:
            try:
                s.close()
            except OSError:
                pass
        self._socks = []

    def _serve(self):
        try:
            while self.result is None and time.time() - self.started < self.timeout and self._socks:
                for s in list(self._socks):
                    try:
                        c, _ = s.accept()
                    except (socket.timeout, OSError):
                        continue
                    with c:
                        self._handle(c)
        finally:
            self.stop()

    def _handle(self, c: socket.socket):
        c.settimeout(10)
        raw = b""
        try:
            while b"\r\n\r\n" not in raw:
                chunk = c.recv(65536)
                if not chunk:
                    break
                raw += chunk
            head, _, body = raw.partition(b"\r\n\r\n")
            lines = head.decode("latin-1").split("\r\n")
            method, path = (lines[0].split(" ") + ["", ""])[:2]
            length = 0
            for ln in lines[1:]:
                if ln.lower().startswith("content-length:"):
                    length = int(ln.split(":", 1)[1].strip() or 0)
            while len(body) < length:
                chunk = c.recv(65536)
                if not chunk:
                    break
                body += chunk
            ok = None
            if method == "POST" and path.startswith(CALLBACK_PATH):
                ok = parse_callback_body(body.decode("utf-8", "replace"), self.state)
            if ok:
                self.result = ok
                status, text = "200 OK", ("Connexion Samsung réussie. Vous pouvez fermer cette page "
                                          "et revenir à Sav TV.")
            else:
                status, text = ("400 Bad Request", "Réponse de connexion invalide.") if method == "POST" \
                    else ("404 Not Found", "Introuvable")
            data = text.encode("utf-8")
            c.sendall(f"HTTP/1.1 {status}\r\nContent-Type: text/plain; charset=utf-8\r\n"
                      f"Content-Length: {len(data)}\r\nConnection: close\r\n\r\n".encode() + data)
        except OSError as e:
            self.error = str(e)

    def wait(self, timeout: float) -> Optional[dict]:
        end = time.time() + timeout
        while time.time() < end and self.result is None and self.alive:
            time.sleep(0.2)
        return self.result


def _author_csr(key) -> bytes:
    subj = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, AUTHOR_CN)])
    return x509.CertificateSigningRequestBuilder().subject_name(subj).sign(key, hashes.SHA256()) \
        .public_bytes(serialization.Encoding.PEM)


def _distributor_csr(key, duids: Iterable[str], email: str) -> bytes:
    subj = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "TizenSDK"),
                      x509.NameAttribute(NameOID.EMAIL_ADDRESS, email or "")])
    names = [x509.UniformResourceIdentifier("URN:tizen:packageid=")]
    names += [x509.UniformResourceIdentifier(f"URN:tizen:deviceid={d}") for d in duids]
    return (x509.CertificateSigningRequestBuilder().subject_name(subj)
            .add_extension(x509.SubjectAlternativeName(names), critical=False)
            .sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM))


def _multipart(fields: dict, file_field: str, filename: str, data: bytes) -> tuple:
    boundary = "----savtv" + uuid.uuid4().hex
    out = bytearray()
    for k, v in fields.items():
        out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
    out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{filename}\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode() + data + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={boundary}"


def _post(url: str, fields: dict, filename: str, data: bytes, timeout: float = 60) -> bytes:
    body, ctype = _multipart(fields, "csr", filename, data)
    req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": ctype,
                                                                        "User-Agent": "SavTV-setup"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise common.InstallError("Samsung a refusé la demande de certificat.",
                                  detail=f"HTTP {e.code} {url} {detail}",
                                  hint="Reconnectez-vous au compte Samsung puis relancez.") from e


def create_samsung_profile(auth: dict, duids: Iterable[str], level: str = "public",
                           folder: Optional[Path] = None) -> Profile:
    """Demande à Samsung un auteur + un distributeur couvrant ``duids`` (garde l'auteur s'il existe)."""
    d = folder or samsung_dir()
    d.mkdir(parents=True, exist_ok=True)
    duids = sorted({x for x in duids if x})
    token, user = auth["access_token"], auth["userId"]
    email = auth.get("inputEmailID") or ""
    base = {"access_token": token, "user_id": user}
    pwf, ap12 = d / "password.txt", d / "author.p12"
    author_ca = _load_cert(SDK_DIR / "vd_tizen_dev_author_ca.cer")
    dist_ca = _load_cert(SDK_DIR / ("vd_tizen_dev_partner2.crt" if level == "partner" else "vd_tizen_dev_public2.crt"))
    if ap12.exists() and pwf.exists():
        password = pwf.read_text("utf-8").strip()
        key, _, _ = pkcs12.load_key_and_certificates(ap12.read_bytes(), password.encode())
        author_p12 = None
    else:
        password = secrets.token_urlsafe(18)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        signed_author = _post(AUTHOR_URL, {**base, "platform": "VD"}, "author.csr", _author_csr(key))
        author_p12 = _p12(key, x509.load_pem_x509_certificate(signed_author) if b"BEGIN" in signed_author
                          else x509.load_der_x509_certificate(signed_author), [author_ca], password)
    csr = _distributor_csr(key, duids, email)
    fields = {**base, "privilege_level": level, "developer_type": "Individual", "platform": "VD"}
    profile_xml = _post(DIST_V1_URL, fields, "distributor.csr", csr)
    signed_dist = _post(DIST_V3_URL, fields, "distributor.csr", csr)
    dcert = x509.load_pem_x509_certificate(signed_dist) if b"BEGIN" in signed_dist \
        else x509.load_der_x509_certificate(signed_dist)
    if author_p12 is not None:
        pwf.write_text(password, "utf-8")
        ap12.write_bytes(author_p12)
    (d / "distributor.p12").write_bytes(_p12(key, dcert, [dist_ca], password))
    if profile_xml and profile_xml.lstrip().startswith(b"<"):
        (d / "device-profile.xml").write_bytes(profile_xml)
    (d / "profile.json").write_text(json.dumps({"duids": duids, "level": level,
                                                "created": time.strftime("%Y-%m-%d %H:%M:%S")}), "utf-8")
    prof = samsung_profile()
    if prof is None:
        raise common.InstallError("Le certificat Samsung n'a pas pu être enregistré.")
    return prof
