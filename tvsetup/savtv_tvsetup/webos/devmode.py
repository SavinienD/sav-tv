"""Mode développeur LG webOS : clé SSH, session SSH (paramiko), luna-send, jeton et prolongation.

Faits vérifiés dans les sources de @webos-tools/cli (ares) et de webOS Dev Manager (webosbrew) :
- clé privée : GET http://<télé>:9991/webos_rsa quand « Key Server » est sur ON ; elle est chiffrée
  par la phrase de 6 caractères affichée en bas à gauche de l'appli Developer Mode ;
- SSH : port 9922, utilisateur « prisoner » ; vieux serveurs = ssh-rsa (SHA-1) seulement, d'où
  paramiko 3.x (la 4+ a retiré ssh-rsa) ;
- installation (ares-install) : copie dans /media/developer/temp puis
  ``luna-send-pub -i luna://com.webos.appInstallService/dev/install {"id","ipkUrl","subscribe":true}``
  jusqu'à details.state = « installed » (échec : état contenant FAILED) ;
- jeton de session : fichier /var/luna/preferences/devmode_enabled (lisible par prisoner) ;
  temps restant : https://developer.lge.com/secure/CheckDevModeSession.dev?sessionToken=… -> errorMsg « HHH:MM:SS » ;
  prolongation : …/ResetDevModeSession.dev?sessionToken=… -> {"result": "success"} (marche télé éteinte).
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import shlex
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from .. import common

KEY_PORT = 9991
SSH_PORT = 9922
SSH_USER = "prisoner"
TEMP_DIR = "/media/developer/temp"
TOKEN_FILE = "/var/luna/preferences/devmode_enabled"
LUNA_SEND = "/usr/bin/luna-send-pub"
LG_API = "https://developer.lge.com/secure/"      # remplaçable dans les tests
CHECK_PATH = "CheckDevModeSession.dev"
RESET_PATH = "ResetDevModeSession.dev"
TOKEN_RE = re.compile(r"^[0-9A-Za-z]+$")


class KeyServerOff(Exception):
    """Le serveur de clé (port 9991) ne répond pas : « Key Server » est sur OFF."""


class BadPassphrase(Exception):
    """La phrase de passe ne déchiffre pas la clé."""


class AuthFailed(Exception):
    """La télé refuse la clé (mode développeur réactivé : nouvelle clé)."""


class SshUnreachable(Exception):
    """Port SSH fermé ou injoignable."""


# ---------------------------------------------------------------- clé

def fetch_key(ip: str, port: int = KEY_PORT, timeout: float = 6.0) -> bytes:
    url = f"http://{ip}:{port}/webos_rsa"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            data = r.read(64 * 1024)
    except (urllib.error.URLError, OSError) as e:
        raise KeyServerOff(str(e)) from e
    if b"PRIVATE KEY" not in data:
        raise KeyServerOff("réponse inattendue du serveur de clé")
    return data


def normalize_passphrase(p: str) -> str:
    return re.sub(r"\s+", "", str(p or ""))


def load_key(pem: bytes, passphrase: Optional[str]):
    """Déchiffre la clé (PEM traditionnel/PKCS#8 ou format OpenSSH) -> clé paramiko."""
    import paramiko
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa

    pw = normalize_passphrase(passphrase)
    tries = ([pw] + ([pw.upper()] if pw.upper() != pw else [])) if pw else [None]
    last: Optional[Exception] = None
    for p in tries:
        b = p.encode() if p else None
        for loader in (serialization.load_pem_private_key, serialization.load_ssh_private_key):
            key, err = _try_load(loader, pem, b)
            if key is None:
                last = err
                continue
            if isinstance(key, rsa.RSAPrivateKey):
                return paramiko.RSAKey(key=key)
            if isinstance(key, ec.EllipticCurvePrivateKey):
                return paramiko.ECDSAKey(vals=(key, key.public_key()))
            if isinstance(key, ed25519.Ed25519PrivateKey):
                raw = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                                        serialization.NoEncryption())
                return paramiko.Ed25519Key(file_obj=io.StringIO(raw.decode()))
            raise BadPassphrase(f"type de clé non géré : {type(key).__name__}")
    raise BadPassphrase(str(last) if last else "phrase absente")


def _try_load(loader, pem: bytes, pw: Optional[bytes]):
    try:
        return loader(pem, password=pw), None
    except TypeError as e:              # clé en clair + phrase donnée -> on réessaie sans phrase
        if pw is not None and "not encrypted" in str(e).lower():
            try:
                return loader(pem, password=None), None
            except Exception as e2:     # noqa: BLE001
                return None, e2
        return None, e
    except Exception as e:              # noqa: BLE001 (mauvaise phrase, mauvais format)
        return None, e


# ---------------------------------------------------------------- secrets (DPAPI Windows)

def protect(data: bytes) -> bytes:
    """Chiffre avec DPAPI « machine » (CRYPTPROTECT_LOCAL_MACHINE) : lisible par le service Windows
    (LocalSystem) comme par l'utilisateur, jamais hors de ce PC. Ailleurs : simple base64 (tests)."""
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return b"B64:" + base64.b64encode(data)
    if not hasattr(ctypes, "windll"):
        return b"B64:" + base64.b64encode(data)

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    inb = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(inb), "SavTV", None, None, None, 0x1 | 0x4, ctypes.byref(out)):
        raise OSError("CryptProtectData a échoué")
    try:
        return b"DPAPI:" + ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def unprotect(blob: bytes) -> bytes:
    if blob.startswith(b"B64:"):
        return base64.b64decode(blob[4:])
    if not blob.startswith(b"DPAPI:"):
        raise ValueError("format de secret inconnu")
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    data = blob[6:]
    buf = ctypes.create_string_buffer(data, len(data))
    inb = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(inb), None, None, None, None, 0x1, ctypes.byref(out)):
        raise OSError("CryptUnprotectData a échoué")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


class TvStore:
    """Données persistantes d'UNE télé LG : data_dir()/webos/<mac ou ip>/
    - webos_rsa    : clé telle que donnée par la télé (chiffrée par la phrase) ;
    - secrets.bin  : {"passphrase", "token"} chiffrés DPAPI (jamais en clair sur le disque) ;
    - state.json   : infos non secrètes (empreinte SSH, dernière prolongation, temps restant…)."""

    def __init__(self, tv: dict, root: Optional[Path] = None):
        key = (tv.get("mac") or tv.get("ip") or "tv").lower()
        safe = re.sub(r"[^0-9a-z._-]+", "_", key)
        self.dir = Path(root or (common.data_dir() / "webos")) / safe
        self.dir.mkdir(parents=True, exist_ok=True)

    # clé
    def key(self) -> Optional[bytes]:
        p = self.dir / "webos_rsa"
        return p.read_bytes() if p.is_file() else None

    def save_key(self, pem: bytes) -> None:
        (self.dir / "webos_rsa").write_bytes(pem)

    def drop_key(self) -> None:
        for n in ("webos_rsa",):
            try:
                (self.dir / n).unlink()
            except FileNotFoundError:
                pass
        self.set_secret("passphrase", None)

    # secrets
    def secrets(self) -> dict:
        p = self.dir / "secrets.bin"
        try:
            return json.loads(unprotect(p.read_bytes()).decode())
        except Exception:
            return {}

    def secret(self, name: str) -> Optional[str]:
        return self.secrets().get(name)

    def set_secret(self, name: str, value: Optional[str]) -> None:
        s = self.secrets()
        if value is None:
            s.pop(name, None)
        else:
            s[name] = value
        (self.dir / "secrets.bin").write_bytes(protect(json.dumps(s).encode()))

    # état
    def state(self) -> dict:
        try:
            return json.loads((self.dir / "state.json").read_text("utf-8"))
        except Exception:
            return {}

    def update(self, **kw) -> dict:
        st = self.state()
        st.update(kw)
        (self.dir / "state.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), "utf-8")
        return st


# ---------------------------------------------------------------- SSH

class Session:
    """Connexion SSH prisoner@télé:9922 (paramiko). ``run`` = commande, ``put`` = copie par « cat > ».

    Comme ares (novacom « streamPut ») : pas de SFTP, la prison « prisoner » n'en a pas toujours."""

    def __init__(self, ip: str, pkey, port: int = SSH_PORT, user: str = SSH_USER, timeout: float = 10.0):
        import paramiko

        self.ip, self.port = ip, port
        last = None
        # 1er essai : algorithmes par défaut ; 2e : ssh-rsa (SHA-1) seul, pour les vieux serveurs
        for disabled in (None, {"pubkeys": ["rsa-sha2-512", "rsa-sha2-256"]}):
            try:
                sock = socket.create_connection((ip, port), timeout=timeout)
            except OSError as e:
                raise SshUnreachable(str(e)) from e
            t = paramiko.Transport(sock, disabled_algorithms=disabled or {})
            t.banner_timeout = timeout
            try:
                t.start_client(timeout=timeout)
                t.auth_publickey(user, pkey)
                if not t.is_authenticated():
                    raise paramiko.AuthenticationException("non authentifié")
                self.transport = t
                hk = t.get_remote_server_key()
                self.host_key = f"{hk.get_name()} SHA256:{base64.b64encode(hashlib.sha256(hk.asbytes()).digest()).decode().rstrip('=')}"
                return
            except paramiko.AuthenticationException as e:
                last = e
                t.close()
                continue
            except (paramiko.SSHException, OSError, EOFError) as e:
                t.close()
                raise SshUnreachable(str(e)) from e
        raise AuthFailed(str(last))

    def run(self, cmd: str, data: Optional[bytes] = None, timeout: float = 60.0,
            until: Optional[Callable[[str], bool]] = None) -> tuple:
        """Lance ``cmd`` ; ``data`` va sur stdin. ``until(ligne)`` vrai -> on coupe (luna-send -i).
        Rend (code de sortie ou None si coupé, stdout, stderr)."""
        ch = self.transport.open_session(timeout=timeout)
        ch.settimeout(1.0)
        ch.exec_command(cmd)
        if data is not None:
            view = memoryview(data)
            ch.settimeout(timeout)
            for i in range(0, len(view), 32768):
                ch.sendall(view[i:i + 32768])
            ch.settimeout(1.0)
        if data is not None or until is None:
            ch.shutdown_write()
        out, err, buf = bytearray(), bytearray(), b""
        deadline = time.time() + timeout
        stopped = False
        while True:
            if time.time() > deadline:
                ch.close()
                raise TimeoutError(f"commande trop longue : {cmd[:80]}")
            got = False
            while ch.recv_stderr_ready():
                err += ch.recv_stderr(65536)
                got = True
            if ch.recv_ready():
                chunk = ch.recv(65536)
                got = True
                out += chunk
                if until:
                    buf += chunk
                    *lines, buf = buf.split(b"\n")
                    if any(until(l.decode("utf-8", "replace")) for l in lines):
                        stopped = True
                        break
            elif ch.exit_status_ready() and not ch.recv_ready():
                break
            if not got:
                time.sleep(0.02)
        if stopped:
            ch.close()
            return None, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
        while ch.recv_stderr_ready():
            err += ch.recv_stderr(65536)
        code = ch.recv_exit_status()
        ch.close()
        return code, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")

    def put(self, data: bytes, remote: str, timeout: float = 120.0) -> None:
        q = shlex.quote(remote)
        code, _, err = self.run(f"/bin/cat > {q}", data=data, timeout=timeout)
        if code not in (0, None):
            raise common.InstallError("Copie du paquet sur la télé impossible.", detail=err)
        code, out, err = self.run(f"/usr/bin/md5sum {q}", timeout=30)
        got = out.split()[0] if out.split() else ""
        if got != hashlib.md5(data).hexdigest():
            raise common.InstallError("Le paquet copié sur la télé est abîmé (somme MD5 différente).",
                                      detail=f"{got} != {hashlib.md5(data).hexdigest()} {err}")

    def close(self) -> None:
        try:
            self.transport.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _json_lines(text: str) -> list:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def luna(sess: Session, uri: str, params: dict, timeout: float = 30.0) -> dict:
    """Un appel luna (-n 1) ; rend la réponse JSON."""
    cmd = f"{LUNA_SEND} -n 1 {shlex.quote(uri)} {shlex.quote(json.dumps(params, separators=(',', ':')))}"
    code, out, err = sess.run(cmd, timeout=timeout)
    rs = _json_lines(out)
    if not rs:
        raise common.InstallError("La télé n'a pas répondu à la commande.", detail=f"{uri} {code} {out} {err}")
    return rs[-1]


def _install_state(o: dict) -> str:
    d = o.get("details") or {}
    return str(d.get("state") or o.get("state") or "")


def install_ipk(sess: Session, ipk_path: Path, app_id: str = common.WEBOS_APP_ID, timeout: float = 180.0,
                report: Callable = common.null_reporter) -> dict:
    """Copie + installation (comme ares-install). Rend la dernière réponse d'appInstallService."""
    data = Path(ipk_path).read_bytes()
    remote = f"{TEMP_DIR}/{Path(ipk_path).name}"
    sess.run(f"/usr/bin/test -d {TEMP_DIR} || /bin/mkdir -p {TEMP_DIR}", timeout=20)
    report({"step": "webos.copy", "status": "run", "msg": f"Copie du paquet ({len(data) // 1024} Ko) sur la télé…"})
    sess.put(data, remote)
    report({"step": "webos.copy", "status": "ok", "msg": "Paquet copié"})
    params = {"id": "com.ares.defaultName", "ipkUrl": remote, "subscribe": True}
    cmd = (f"{LUNA_SEND} -i luna://com.webos.appInstallService/dev/install "
           f"{shlex.quote(json.dumps(params, separators=(',', ':')))}")
    last: dict = {}
    verdict: dict = {}

    def done(line: str) -> bool:
        for o in _json_lines(line):
            last.clear()
            last.update(o)
            if o.get("returnValue") is False:
                verdict["fail"] = o.get("errorText") or o.get("errorMessage") or "refus"
                return True
            s = _install_state(o)
            if s:
                report({"step": "webos.install", "status": "run", "msg": f"Installation : {s}"})
            if re.search(r"failed", s, re.I):
                verdict["fail"] = (o.get("details") or {}).get("reason") or s
                return True
            if re.search(r"installed|^success", s, re.I):
                verdict["ok"] = s
                return True
        return False

    report({"step": "webos.install", "status": "run", "msg": "Installation sur la télé…"})
    code, out, err = sess.run(cmd, timeout=timeout, until=done)
    sess.run(f"/bin/rm -f {shlex.quote(remote)}", timeout=20)
    if "fail" in verdict:
        raise common.InstallError("La télé a refusé l'installation de Sav TV.", detail=f"{verdict['fail']} {out[-800:]} {err[-400:]}",
                                  hint="Vérifiez que le mode développeur est toujours actif (appli Developer Mode).")
    if "ok" not in verdict:
        raise common.InstallError("Installation inachevée (pas de confirmation de la télé).", detail=f"{code} {out[-800:]} {err[-400:]}")
    return dict(last)


def launch(sess: Session, app_id: str = common.WEBOS_APP_ID, params: Optional[dict] = None) -> dict:
    r = luna(sess, "luna://com.webos.applicationManager/launch", {"id": app_id, **({"params": params} if params else {})})
    if r.get("returnValue") is False:
        raise common.InstallError("Sav TV est installée mais ne démarre pas.", detail=json.dumps(r))
    return r


def list_dev_apps(sess: Session) -> list:
    r = luna(sess, "luna://com.webos.applicationManager/dev/listApps", {})
    return [a.get("id") for a in (r.get("apps") or []) if isinstance(a, dict)]


def read_token(sess: Session) -> Optional[str]:
    code, out, _ = sess.run(f"/bin/cat {TOKEN_FILE}", timeout=15)
    tok = out.strip()
    return tok if code == 0 and TOKEN_RE.match(tok or "") else None


# ---------------------------------------------------------------- session LG (internet)

def _lg_get(path: str, token: str, timeout: float = 8.0) -> dict:
    if not TOKEN_RE.match(token or ""):
        raise ValueError("jeton de session invalide")
    url = LG_API + path + "?" + urllib.parse.urlencode({"sessionToken": token})
    req = urllib.request.Request(url, headers={"User-Agent": "SavTV-tvsetup"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(65536).decode("utf-8", "replace"))


def parse_remaining(s: Optional[str]) -> Optional[int]:
    """« 999:59:30 » -> secondes (format du champ errorMsg de CheckDevModeSession)."""
    m = re.match(r"^\s*(\d+):(\d{1,2}):(\d{1,2})\s*$", s or "")
    if not m:
        return None
    h, mi, se = (int(x) for x in m.groups())
    return h * 3600 + mi * 60 + se


def check_session(token: str) -> dict:
    """{"ok": bool, "remaining_s": int|None, "raw": {...}} ; ok False = session épuisée ou jeton refusé."""
    raw = _lg_get(CHECK_PATH, token)
    ok = raw.get("result") == "success"
    return {"ok": ok, "remaining_s": parse_remaining(raw.get("errorMsg")) if ok else None,
            "raw": {k: raw.get(k) for k in ("result", "errorCode", "errorMsg")}}


def reset_session(token: str) -> bool:
    """Remet le compteur du mode développeur au maximum (comme le bouton EXTEND de l'appli)."""
    raw = _lg_get(RESET_PATH, token)
    return raw.get("result") == "success"
