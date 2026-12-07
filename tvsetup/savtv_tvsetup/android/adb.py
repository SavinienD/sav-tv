"""Petit pilote adb pour Sav TV : serveur adb À PART (port 5039), jamais celui de l'utilisateur.

Pourquoi un serveur séparé : un autre outil du PC peut déjà utiliser le serveur adb par défaut
(port 5037, ex. un émulateur). On ne le relance ni ne l'arrête jamais. Notre serveur :
- ``ANDROID_ADB_SERVER_PORT=5039`` (modifiable par ``SAVTV_ADB_PORT``) ;
- ``ADB_EMU=0`` : ne balaie pas les émulateurs locaux (sinon il se brancherait aussi sur eux) ;
- ``ADB_MDNS_AUTO_CONNECT=0`` : ne se connecte tout seul à aucun appareil ; on vise toujours
  une télé précise avec ``-s IP:port``.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..common import TOOLS_DIR

ADB_SERVER_PORT = int(os.environ.get("SAVTV_ADB_PORT") or 5039)
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def firewall_rule_cmd(exe: Optional[str] = None) -> list:
    """Commande (à lancer en administrateur par l'installeur Windows) qui autorise adb.exe en entrée.

    Sans elle, Windows affiche « Autoriser l'accès » au premier démarrage de adb (écoute mDNS) ; si
    l'utilisateur refuse, seule la découverte mDNS (débogage sans fil) est perdue : adb connect marche."""
    exe = exe or find_adb()
    return ["netsh", "advfirewall", "firewall", "add", "rule", "name=Sav TV - adb", "dir=in", "action=allow",
            f"program={exe}", "enable=yes", "profile=private,domain"]


def find_adb() -> str:
    """adb.exe embarqué (tools/adb) d'abord, puis le SDK Android, puis le PATH."""
    cands = [os.environ.get("SAVTV_ADB"), TOOLS_DIR / "adb" / "adb.exe", TOOLS_DIR / "adb" / "adb"]
    la = os.environ.get("LOCALAPPDATA")
    if la:
        cands.append(Path(la) / "Android" / "Sdk" / "platform-tools" / "adb.exe")
    for c in cands:
        if c and Path(c).is_file():
            return str(c)
    w = shutil.which("adb")
    if w:
        return w
    raise FileNotFoundError("adb introuvable (attendu dans tools/adb/adb.exe)")


@dataclass
class Result:
    code: int
    out: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.code == 0 and not self.timed_out


class Adb:
    def __init__(self, exe: Optional[str] = None, port: int = ADB_SERVER_PORT):
        self.exe = exe or find_adb()
        self.port = port
        self.env = dict(os.environ)
        self.env.update(ANDROID_ADB_SERVER_PORT=str(port), ADB_EMU="0", ADB_MDNS_AUTO_CONNECT="0")
        self.env.pop("ANDROID_SERIAL", None)

    # -- bas niveau
    def run(self, *args: str, serial: Optional[str] = None, timeout: float = 30) -> Result:
        cmd = [self.exe, "-P", str(self.port)]
        if serial:
            cmd += ["-s", serial]
        cmd += [str(a) for a in args]
        try:
            p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               env=self.env, timeout=timeout, creationflags=_NO_WINDOW)
            return Result(p.returncode, p.stdout.decode("utf-8", "replace").replace("\r\n", "\n"))
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            return Result(-1, out, True)

    def start_server(self) -> None:
        r = self.run("start-server", timeout=30)
        if not r.ok:
            raise RuntimeError("adb start-server : " + r.out.strip())

    def kill_server(self) -> None:
        """Arrête NOTRE serveur (port 5039). Jamais celui de 5037."""
        if self.port == 5037:
            raise RuntimeError("refus : le serveur adb par défaut (5037) ne nous appartient pas")
        self.run("kill-server", timeout=15)

    # -- appareils
    def devices(self) -> dict:
        """{serial: état} ; état = device | unauthorized | offline | authorizing | ..."""
        r = self.run("devices", timeout=15)
        out = {}
        for line in r.out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and not line.startswith("*"):
                out[parts[0]] = parts[1]
        return out

    def state(self, serial: str) -> str:
        return self.devices().get(serial, "absent")

    def connect(self, host: str, port: int, timeout: float = 15) -> tuple[str, str]:
        """Retour (verdict, texte) ; verdict = connected | refused | timeout | unauthorized | failed."""
        r = self.run("connect", f"{host}:{port}", timeout=timeout)
        t = r.out.strip()
        low = t.lower()
        if r.timed_out:
            return "timeout", t
        if "unauthorized" in low or "failed to authenticate" in low:
            return "unauthorized", t
        if "connected to" in low:          # « connected to » et « already connected to »
            return "connected", t
        if "refused" in low or "10061" in low:
            return "refused", t
        if "timed out" in low or "10060" in low:
            return "timeout", t
        return "failed", t

    def disconnect(self, serial: str) -> None:
        self.run("disconnect", serial, timeout=10)

    def pair(self, host: str, port: int, code: str, timeout: float = 30) -> tuple[bool, str]:
        r = self.run("pair", f"{host}:{port}", code, timeout=timeout)
        t = r.out.strip()
        return ("successfully paired" in t.lower()), t

    def mdns_services(self) -> list[dict]:
        """Services adb annoncés en mDNS : [{name, type, host, port}] (type adb-tls-pairing / adb-tls-connect / adb)."""
        r = self.run("mdns", "services", timeout=10)
        out = []
        for line in r.out.splitlines():
            m = re.match(r"\s*(\S+)\s+_?(adb[\w-]*)\._tcp\.?\s+(\d{1,3}(?:\.\d{1,3}){3}):(\d+)", line)
            if m:
                out.append({"name": m.group(1), "type": m.group(2), "host": m.group(3), "port": int(m.group(4))})
        return out

    # -- shell
    def shell(self, serial: str, cmd: str, timeout: float = 30) -> Result:
        return self.run("shell", cmd, serial=serial, timeout=timeout)

    def getprops(self, serial: str) -> dict:
        r = self.shell(serial, "getprop", timeout=20)
        props = {}
        for m in re.finditer(r"^\[([^\]]+)\]: \[(.*)\]$", r.out, re.M):
            props[m.group(1)] = m.group(2)
        return props

    def wait_state(self, serial: str, want: str = "device", timeout: float = 20, step: float = 1.0) -> str:
        end = time.time() + timeout
        st = self.state(serial)
        while st != want and time.time() < end:
            time.sleep(step)
            st = self.state(serial)
        return st
