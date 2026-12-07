"""Client sdb (Smart Development Bridge) en Python pur : pas besoin de sdb.exe ni de Tizen Studio.

Protocole (comme adb) : trames de 24 octets little-endian
``cmd, arg0, arg1, len, sum32(payload), cmd ^ 0xFFFFFFFF`` suivies du payload.
CNXN (poignée de main) -> OPEN "service\0" -> OKAY / WRTE (chaque WRTE est acquitté par OKAY) -> CLSE.
Services utilisés sur une télé Samsung (mode développeur, port 26101) :
- ``capability:``            -> platform_version, sdk_toolpath…
- ``shell:0 getduid``         -> DUID de la télé (pour le certificat Samsung)
- ``sync:`` SEND/DATA/DONE    -> copie du .wgt dans sdk_toolpath
- ``shell:0 vd_appinstall <appId> <chemin>`` -> installation (lire la sortie : le code retour ment)
- ``shell:0 vd_appuninstall <appId>``, ``shell:0 rmfile`` (vide le dossier de dépôt)
Le sdbd de Samsung ne sert qu'UN hôte à la fois : fermer Tizen Studio / sdb.exe s'il tourne.
Référence : PatrickSt1991/tizen-sdb (C#, SdbTcpDevice / TizenInstaller).
"""
from __future__ import annotations

import base64
import getpass
import os
import re
import socket
import struct
import time
from pathlib import Path
from typing import Callable, Optional

A_CNXN = 0x4E584E43
A_AUTH = 0x48545541
A_OPEN = 0x4E45504F
A_OKAY = 0x59414B4F
A_WRTE = 0x45545257
A_CLSE = 0x45534C43
CLIENT_VERSION = 0x01000000
AUTH_TOKEN, AUTH_SIGNATURE, AUTH_RSAPUBLICKEY = 1, 2, 3
SYNC_DATA_MAX = 64 * 1024
DEFAULT_TOOLPATH = "/home/owner/share/tmp/sdk_tools"
DUID_RE = re.compile(r"^[A-Za-z0-9]{10,64}$")


class SdbError(Exception):
    pass


def pack_frame(cmd: int, arg0: int, arg1: int, payload: bytes = b"") -> bytes:
    return struct.pack("<6I", cmd, arg0, arg1, len(payload), sum(payload) & 0xFFFFFFFF,
                       cmd ^ 0xFFFFFFFF) + payload


def parse_header(h: bytes) -> tuple:
    cmd, a0, a1, ln, chk, magic = struct.unpack("<6I", h)
    if magic != cmd ^ 0xFFFFFFFF:
        raise SdbError(f"trame invalide (magic) cmd={cmd:08X}")
    return cmd, a0, a1, ln, chk


def parse_capability(payload: bytes) -> dict:
    """Réponse de ``capability:`` -> dict. Robuste au préfixe de longueur en tête."""
    text = payload.decode("utf-8", "replace")
    out = {}
    for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*):([^\n\r]*)", text):
        out.setdefault(m.group(1), m.group(2).strip())
    return out


def duid_from_output(out: str) -> str:
    for line in (out or "").replace("\r", "\n").split("\n"):
        line = line.strip()
        if DUID_RE.match(line):
            return line
    return ""


def _adb_pubkey(key) -> bytes:
    """Clé publique RSA-2048 au format « mincrypt » d'Android (attendu par AUTH_RSAPUBLICKEY)."""
    nums = key.public_key().public_numbers()
    n, e = nums.n, nums.e
    words = 64
    r32 = 1 << 32
    n0inv = (-pow(n % r32, -1, r32)) % r32
    rr = pow(2, 2048 * 2, n)
    def le_words(x):
        return b"".join(struct.pack("<I", (x >> (32 * i)) & 0xFFFFFFFF) for i in range(words))
    return struct.pack("<II", words, n0inv) + le_words(n) + le_words(rr) + struct.pack("<I", e)


class SdbDevice:
    """Connexion sdb à une télé (une seule opération à la fois, synchrone)."""

    def __init__(self, ip: str, port: int = 26101, timeout: float = 10.0, key_path: Optional[Path] = None):
        self.ip, self.port, self.timeout = ip, port, timeout
        self.sock: Optional[socket.socket] = None
        self.max_data = 4096
        self.banner = ""
        self._next_id = 0x61
        self.key_path = key_path

    # --- bas niveau ---
    def _send(self, cmd, a0, a1, payload=b""):
        self.sock.sendall(pack_frame(cmd, a0, a1, payload))

    def _recv_exact(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise SdbError("la télé a fermé la connexion sdb")
            buf += chunk
        return bytes(buf)

    def _recv(self) -> tuple:
        cmd, a0, a1, ln, chk = parse_header(self._recv_exact(24))
        payload = self._recv_exact(ln) if ln else b""
        if (sum(payload) & 0xFFFFFFFF) != chk:
            raise SdbError("somme de contrôle sdb invalide")
        return cmd, a0, a1, payload

    def _key(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        p = self.key_path
        if p and p.exists():
            return serialization.load_pem_private_key(p.read_bytes(), None)
        k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        if p:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
        return k

    # --- connexion ---
    def connect(self, attempts: int = 3) -> "SdbDevice":
        last = None
        for i in range(attempts):
            try:
                self._connect_once()
                return self
            except (OSError, SdbError) as e:
                last = e
                self.close()
                time.sleep(0.4)
        raise SdbError(f"connexion sdb impossible à {self.ip}:{self.port} ({last})")

    def _connect_once(self):
        self.sock = socket.create_connection((self.ip, self.port), timeout=self.timeout)
        self.sock.settimeout(self.timeout)
        self._send(A_CNXN, CLIENT_VERSION, self.max_data, b"host::sdb-net-client")
        key = None
        sent_sig = False
        while True:
            cmd, a0, a1, payload = self._recv()
            if cmd == A_CNXN:
                if a1:
                    self.max_data = min(self.max_data, a1)
                self.banner = payload.decode("utf-8", "replace").rstrip("\0")
                return
            if cmd != A_AUTH:
                raise SdbError(f"réponse inattendue à CNXN : {cmd:08X}")
            key = key or self._key()
            if a0 == AUTH_TOKEN and not sent_sig:
                from cryptography.hazmat.primitives import hashes
                from cryptography.hazmat.primitives.asymmetric import padding, utils
                sig = key.sign(payload, padding.PKCS1v15(), utils.Prehashed(hashes.SHA1())) \
                    if len(payload) == 20 else key.sign(payload, padding.PKCS1v15(), hashes.SHA1())
                self._send(A_AUTH, AUTH_SIGNATURE, 0, sig)
                sent_sig = True
            else:
                user = f" {getpass.getuser()}@{socket.gethostname()}"
                self._send(A_AUTH, AUTH_RSAPUBLICKEY, 0,
                           base64.b64encode(_adb_pubkey(key)) + user.encode("ascii", "replace") + b"\0")
                self.sock.settimeout(60)  # la télé peut demander d'accepter la clé à l'écran

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def __enter__(self):
        return self if self.sock else self.connect()

    def __exit__(self, *exc):
        self.close()

    # --- canaux ---
    def _open(self, service: str) -> tuple:
        local = self._next_id
        self._next_id += 1
        self._send(A_OPEN, local, 0, service.encode("utf-8") + b"\0")
        early = []
        while True:
            cmd, a0, a1, payload = self._recv()
            if cmd == A_OKAY and a1 == local:
                return local, a0, early
            if cmd == A_WRTE and a1 == local:
                early.append(payload)
                self._send(A_OKAY, local, a0)
                continue
            if cmd == A_CLSE and a1 == local:
                raise SdbError(f"la télé a refusé le service « {service.split(':')[0]} »")

    def _read_all(self, service: str, on_chunk: Optional[Callable[[bytes], None]] = None,
                  timeout: Optional[float] = None) -> bytes:
        local, remote, early = self._open(service)
        out = bytearray()
        for c in early:
            out += c
            if on_chunk:
                on_chunk(c)
        if timeout:
            self.sock.settimeout(timeout)
        try:
            while True:
                cmd, a0, a1, payload = self._recv()
                if a1 != local:
                    continue
                if cmd == A_WRTE:
                    out += payload
                    if on_chunk:
                        on_chunk(payload)
                    self._send(A_OKAY, local, a0)
                elif cmd == A_CLSE:
                    self._send(A_CLSE, local, a0)
                    break
        finally:
            self.sock.settimeout(self.timeout)
        return bytes(out)

    def shell(self, command: str, on_chunk=None, timeout: Optional[float] = None) -> str:
        return self._read_all("shell:" + command, on_chunk, timeout).decode("utf-8", "replace")

    def capability(self) -> dict:
        return parse_capability(self._read_all("capability:"))

    def duid(self) -> str:
        return duid_from_output(self.shell("0 getduid"))

    def push(self, data: bytes, remote_path: str, mode: int = 0o100644,
             progress: Optional[Callable[[float], None]] = None) -> None:
        local, remote, _ = self._open("sync:")

        def write(chunk: bytes):
            for i in range(0, len(chunk), self.max_data):
                self._send(A_WRTE, local, remote, chunk[i:i + self.max_data])
                while True:
                    cmd, a0, a1, payload = self._recv()
                    if a1 != local:
                        continue
                    if cmd == A_OKAY:
                        break
                    if cmd == A_CLSE:
                        raise SdbError("la télé a fermé la copie (sync)")
                    if cmd == A_WRTE:  # réponse anticipée (FAIL)
                        self._send(A_OKAY, local, a0)
                        raise SdbError("copie refusée : " + payload[8:].decode("utf-8", "replace"))

        path = f"{remote_path},{mode}".encode("utf-8")
        write(b"SEND" + struct.pack("<I", len(path)) + path)
        total = len(data)
        for i in range(0, total, SYNC_DATA_MAX):
            part = data[i:i + SYNC_DATA_MAX]
            write(b"DATA" + struct.pack("<I", len(part)) + part)
            if progress:
                progress(min(100.0, (i + len(part)) * 100.0 / max(total, 1)))
        write(b"DONE" + struct.pack("<I", int(time.time())))
        buf = bytearray()
        while len(buf) < 8:
            cmd, a0, a1, payload = self._recv()
            if a1 != local:
                continue
            if cmd == A_WRTE:
                buf += payload
                self._send(A_OKAY, local, a0)
            elif cmd == A_CLSE:
                break
        rid = bytes(buf[:4])
        if rid == b"FAIL":
            ln = struct.unpack("<I", bytes(buf[4:8]))[0] if len(buf) >= 8 else 0
            raise SdbError("copie refusée par la télé : " + bytes(buf[8:8 + ln]).decode("utf-8", "replace"))
        if rid != b"OKAY":
            raise SdbError(f"réponse de copie inattendue : {bytes(buf[:16])!r}")
        self._send(A_CLSE, local, remote)


# --- interprétation de la sortie de vd_appinstall (cf. Apps2Samsung TizenInstallDiagnostics) ---

def install_verdict(output: str) -> dict:
    """Classe la sortie de ``0 vd_appinstall``. Le code retour vaut 0 même en cas d'échec."""
    o = (output or "").lower()
    res = {"ok": False, "kind": "unknown", "reason": ""}
    m = re.search(r"check certificate error[^\n]*", o)
    reason = m.group(0) if m else ""
    if "transport" in o and "lost" in o or "connection reset" in o:
        res.update(kind="transport")
    elif "[116]" in o:
        res.update(kind="no_space")
    elif re.search(r"install failed\[118(012|011|, ?-1[12])\]", o):
        if "same id and different certificate" in o or not reason:
            res.update(kind="cert_mismatch")
        elif "not valid yet" in o:
            res.update(kind="cert_not_yet_valid")
        elif "expired" in o:
            res.update(kind="cert_expired")
        else:
            res.update(kind="cert_rejected")
    elif re.search(r"install failed\[118(, ?-22|022)\]", o):
        res.update(kind="id_blocked")
    elif re.search(r"install failed\[118(, ?-4)\]", o):
        res.update(kind="not_allowed")
    elif re.search(r"install failed\[118(, ?-19|019)\]", o):
        res.update(kind="parse_error")
    elif "install failed[" in o or "val[fail]" in o:
        res.update(kind="failed")
    elif "install completed" in o or "installing[100]" in o:
        res.update(ok=True, kind="ok")
    res["reason"] = reason
    return res
