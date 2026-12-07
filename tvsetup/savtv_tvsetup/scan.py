"""Détection des télés du réseau local (lecture seule : SSDP, mDNS, quelques GET d'info).

    from savtv_tvsetup import scan
    tvs = scan.scan()            # liste de dicts, triés (télés installables d'abord)

Chaque télé : {ip, mac, platform, brand, model, name, os, os_version, year, dev_mode,
               install: wgt|ipk|apk|web|cast|none, ports, sources, notes}
Plateformes : samsung (Tizen), lg (webOS), android (Android TV / Google TV, Sony, Philips,
TCL, Xiaomi…), firetv, roku, hisense (VIDAA), philips (Saphi/Linux), panasonic, apple, cast, unknown.
Aucune action sur les télés : rien n'est lancé ni installé.
"""
from __future__ import annotations

import concurrent.futures as cf
import ipaddress
import json
import os
import re
import socket
import struct
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from typing import Optional

from . import common

SSDP_ADDR = ("239.255.255.250", 1900)
SSDP_TARGETS = [
    "ssdp:all",
    "urn:dial-multiscreen-org:service:dial:1",
    "urn:samsung.com:device:RemoteControlReceiver:1",
    "urn:lge-com:service:webos-second-screen:1",
    "urn:schemas-upnp-org:device:MediaRenderer:1",
    "urn:schemas-sony-com:service:ScalarWebAPI:1",
    "roku:ecp",
]
MDNS_ADDR = ("224.0.0.251", 5353)
MDNS_SERVICES = ["_googlecast._tcp.local", "_androidtvremote2._tcp.local", "_airplay._tcp.local",
                 "_adb-tls-pairing._tcp.local", "_adb-tls-connect._tcp.local", "_amzn-wplay._tcp.local"]
PROBE_PORTS = {
    8001: "samsung", 8002: "samsung", 26101: "sdb",
    3000: "lg", 3001: "lg", 9922: "lg_devmode",
    5555: "adb", 8008: "cast", 8009: "cast", 6466: "atvremote", 6467: "atvremote",
    8060: "roku", 1925: "philips", 1926: "philips", 36669: "hisense",
    55000: "panasonic", 7000: "airplay",
}
INSTALL_BY_PLATFORM = {"samsung": "wgt", "lg": "ipk", "android": "apk", "firetv": "apk",
                       "roku": "web", "hisense": "web", "philips": "web", "panasonic": "web",
                       "cast": "cast", "apple": "none", "unknown": "web"}
LABEL = {"wgt": "Appli Sav TV Samsung (mode développeur)", "ipk": "Appli Sav TV LG (mode développeur)",
         "apk": "Appli Sav TV Android (débogage ADB)", "web": "Navigateur de la télé (adresse du PC)",
         "cast": "Diffusion depuis un téléphone (Cast)", "none": "Non pris en charge"}
SAMSUNG_TIZEN = {2015: "2.3", 2016: "2.4", 2017: "3.0", 2018: "4.0", 2019: "5.0", 2020: "5.5",
                 2021: "6.0", 2022: "6.5", 2023: "7.0", 2024: "8.0", 2025: "9.0", 2026: "10.0"}


# ---------------------------------------------------------------- utilitaires réseau
def _http(url: str, timeout: float = 2.0, data: Optional[bytes] = None, headers: Optional[dict] = None) -> Optional[bytes]:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "SavTV-setup/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(512 * 1024)
    except Exception:
        return None


def _json(url: str, timeout: float = 2.0) -> Optional[dict]:
    b = _http(url, timeout)
    try:
        return json.loads(b) if b else None
    except Exception:
        return None


def local_ipv4s() -> list:
    """IPv4 privées du PC (une par carte active)."""
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    prim = primary_ipv4()
    rest = sorted(ip for ip in ips if ipaddress.ip_address(ip).is_private and not ip.startswith("127.")
                  and not ip.startswith("169.254.") and ip != prim)
    return ([prim] if prim else []) + rest


def primary_ipv4() -> Optional[str]:
    """IP de la carte qui porte la route par défaut (la box), sans rien envoyer."""
    try:
        ip = common.local_ip_for("8.8.8.8")
        return ip if not ip.startswith(("127.", "0.")) else None
    except Exception:
        return None


def arp_table() -> dict:
    """{ip: mac} : table ARP du système (API Windows GetIpNetTable, /proc/net/arp sous Linux)."""
    out = {}
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class ROW(ctypes.Structure):
                _fields_ = [("dwIndex", wintypes.DWORD), ("dwPhysAddrLen", wintypes.DWORD),
                            ("bPhysAddr", ctypes.c_ubyte * 8), ("dwAddr", wintypes.DWORD), ("dwType", wintypes.DWORD)]
            size = wintypes.ULONG(0)
            iphlp = ctypes.windll.iphlpapi
            iphlp.GetIpNetTable(None, ctypes.byref(size), False)
            buf = ctypes.create_string_buffer(size.value + 4096)
            size = wintypes.ULONG(len(buf))
            if iphlp.GetIpNetTable(buf, ctypes.byref(size), False) == 0:
                n = ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0]
                rows = ctypes.cast(ctypes.addressof(buf) + ctypes.sizeof(wintypes.DWORD), ctypes.POINTER(ROW * n))[0]
                for r in rows:
                    if r.dwType not in (3, 4) or r.dwPhysAddrLen != 6:   # 3 = dynamique, 4 = statique
                        continue
                    ip = socket.inet_ntoa(struct.pack("<I", r.dwAddr))
                    mac = ":".join(f"{b:02x}" for b in r.bPhysAddr[:6])
                    if mac != "ff:ff:ff:ff:ff:ff" and not mac.startswith("01:00:5e") and mac != "00:00:00:00:00:00":
                        out[ip] = mac
                return out
        except Exception:
            pass
    try:
        with open("/proc/net/arp") as f:
            for line in f.read().splitlines()[1:]:
                p = line.split()
                if len(p) >= 4 and p[3] != "00:00:00:00:00:00":
                    out[p[0]] = p[3].lower()
        return out
    except OSError:
        pass
    try:
        txt = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=5,
                             stdin=subprocess.DEVNULL, errors="replace").stdout
    except Exception:
        return out
    for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+(?:\S+\s+)?\(?([0-9a-fA-F]{2}(?:[-:][0-9a-fA-F]{2}){5})", txt):
        ip, mac = m.group(1), m.group(2).replace("-", ":").lower()
        if mac not in ("ff:ff:ff:ff:ff:ff",) and not mac.startswith("01:00:5e"):
            out[ip] = mac
    return out


def _port_open(ip: str, port: int, timeout: float) -> bool:
    return common.tcp_open(ip, port, timeout)


# ---------------------------------------------------------------- SSDP
def ssdp_search(timeout: float = 3.0, iface_ips: Optional[list] = None) -> dict:
    """{ip: {"locations": set, "server": str, "st": set, "usn": set}}"""
    found: dict = {}
    socks = []
    for lip in (iface_ips or local_ipv4s() or ["0.0.0.0"]):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            try:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(lip))
            except OSError:
                pass
            s.bind((lip, 0))
            s.setblocking(False)
            socks.append(s)
        except OSError:
            continue
    for rnd in range(2):
        for s in socks:
            for st in SSDP_TARGETS:
                msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
                       f"MX: 2\r\nST: {st}\r\nUSER-AGENT: Windows/10 UPnP/1.1 SavTV/1.0\r\n\r\n").encode()
                try:
                    s.sendto(msg, SSDP_ADDR)
                except OSError:
                    pass
        t_end = time.time() + (timeout / 2)
        while time.time() < t_end:
            import select
            r, _, _ = select.select(socks, [], [], 0.2)
            for s in r:
                try:
                    data, (ip, _) = s.recvfrom(4096)
                except OSError:
                    continue
                h = {}
                for line in data.decode("utf-8", "replace").split("\r\n")[1:]:
                    if ":" in line:
                        k, v = line.split(":", 1)
                        h[k.strip().lower()] = v.strip()
                d = found.setdefault(ip, {"locations": set(), "server": "", "st": set(), "usn": set()})
                if h.get("location"):
                    d["locations"].add(h["location"])
                if h.get("server"):
                    d["server"] = d["server"] or h["server"]
                for k in ("st", "usn"):
                    if h.get(k):
                        d[k].add(h[k])
    for s in socks:
        s.close()
    return found


def upnp_description(url: str) -> dict:
    b = _http(url, 2.5)
    if not b:
        return {}
    try:
        root = ET.fromstring(b)
    except ET.ParseError:
        return {}
    out = {}
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag in ("friendlyName", "manufacturer", "modelName", "modelNumber", "modelDescription") and el.text:
            out.setdefault(tag, el.text.strip())
    return out


# ---------------------------------------------------------------- mDNS (requête QU, réponses unicast)
def _dns_name(buf: bytes, off: int) -> tuple:
    labels, jumped, end = [], False, off
    for _ in range(64):
        if off >= len(buf):
            break
        n = buf[off]
        if n == 0:
            off += 1
            break
        if n & 0xC0 == 0xC0:
            ptr = ((n & 0x3F) << 8) | buf[off + 1]
            if not jumped:
                end = off + 2
            jumped, off = True, ptr
            continue
        labels.append(buf[off + 1: off + 1 + n].decode("utf-8", "replace"))
        off += 1 + n
    return ".".join(labels), (end if jumped else off)


def _mdns_query(names: list) -> bytes:
    q = struct.pack(">HHHHHH", 0, 0, len(names), 0, 0, 0)
    for nm in names:
        for part in nm.split("."):
            p = part.encode()
            q += bytes([len(p)]) + p
        q += b"\x00" + struct.pack(">HH", 12, 0x8001)  # PTR, classe IN + bit QU
    return q


def mdns_browse(timeout: float = 2.5, services: Optional[list] = None) -> dict:
    """{ip: {"services": {type: {"instance", "port", "txt": {}}}}}"""
    services = services or MDNS_SERVICES
    res: dict = {}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        s.bind(("", 0))
        s.settimeout(0.3)
    except OSError:
        return res
    q = _mdns_query(services)
    t_end = time.time() + timeout
    nxt = 0.0
    while time.time() < t_end:
        if time.time() >= nxt:
            for lip in local_ipv4s() or [None]:
                try:
                    if lip:
                        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(lip))
                    s.sendto(q, MDNS_ADDR)
                except OSError:
                    pass
            nxt = time.time() + 1.0
        try:
            buf, (ip, _) = s.recvfrom(9000)
        except (socket.timeout, OSError):
            continue
        try:
            _parse_mdns(buf, ip, res)
        except Exception:
            continue
    s.close()
    return res


def _parse_mdns(buf: bytes, src_ip: str, res: dict) -> None:
    _id, _fl, qd, an, ns, ar = struct.unpack(">HHHHHH", buf[:12])
    off = 12
    for _ in range(qd):
        _, off = _dns_name(buf, off)
        off += 4
    ptrs, srv, txt, addr = [], {}, {}, {}
    for _ in range(an + ns + ar):
        name, off = _dns_name(buf, off)
        typ, _cls, _ttl, rdl = struct.unpack(">HHIH", buf[off:off + 10])
        off += 10
        rd = buf[off:off + rdl]
        if typ == 12:
            target, _ = _dns_name(buf, off)
            ptrs.append((name, target))
        elif typ == 33:
            _prio, _w, port = struct.unpack(">HHH", rd[:6])
            host, _ = _dns_name(buf, off + 6)
            srv[name] = (host, port)
        elif typ == 16:
            kv, i = {}, 0
            while i < len(rd):
                ln = rd[i]
                item = rd[i + 1:i + 1 + ln].decode("utf-8", "replace")
                if "=" in item:
                    k, v = item.split("=", 1)
                    kv[k] = v
                i += 1 + ln
            txt[name] = kv
        elif typ == 1 and rdl == 4:
            addr[name] = socket.inet_ntoa(rd)
        off += rdl
    for stype, inst in ptrs:
        host_port = srv.get(inst)
        ip = addr.get(host_port[0]) if host_port else None
        ip = ip or src_ip
        d = res.setdefault(ip, {"services": {}})
        d["services"][stype.replace(".local", "")] = {
            "instance": inst.split("._")[0], "port": host_port[1] if host_port else None, "txt": txt.get(inst, {})}


# ---------------------------------------------------------------- sondes par marque
def probe_samsung(ip: str) -> Optional[dict]:
    j = _json(f"http://{ip}:8001/api/v2/", 2.5)
    if not j or "device" not in j:
        return None
    d = j["device"]
    year = None
    m = re.match(r"(\d\d)_", d.get("model", "") or "")
    if m:
        year = 2000 + int(m.group(1))
    os_v = SAMSUNG_TIZEN.get(year) if year else None
    return {
        "platform": "samsung", "brand": "Samsung", "model": d.get("modelName") or d.get("model"),
        "name": d.get("name") or j.get("name"), "os": d.get("OS") or "Tizen", "os_version": os_v, "year": year,
        "dev_mode": str(d.get("developerMode", "")) == "1", "dev_ip": d.get("developerIP") or None,
        "mac": (d.get("wifiMac") or "").lower() or None, "power": d.get("PowerState"),
        "samsung_model_code": d.get("model"), "firmware": d.get("firmwareVersion"),
    }


def probe_roku(ip: str) -> Optional[dict]:
    b = _http(f"http://{ip}:8060/query/device-info", 2.0)
    if not b:
        return None
    try:
        r = ET.fromstring(b)
    except ET.ParseError:
        return None
    g = lambda t: (r.findtext(t) or "").strip() or None  # noqa: E731
    return {"platform": "roku", "brand": g("vendor-name") or "Roku", "model": g("model-name"),
            "name": g("user-device-name") or g("friendly-device-name"), "os": "Roku OS",
            "os_version": g("software-version"), "mac": (g("wifi-mac") or g("ethernet-mac") or "").lower() or None}


def probe_philips(ip: str) -> Optional[dict]:
    for url in (f"http://{ip}:1925/6/system", f"http://{ip}:1925/1/system"):
        j = _json(url, 2.0)
        if j:
            model = j.get("model") or j.get("featuring", {}).get("model")
            os_ = "Android TV" if j.get("os_type", "").lower().startswith("android") or "android" in json.dumps(j).lower() else "Saphi"
            return {"platform": "android" if os_ == "Android TV" else "philips", "brand": "Philips", "model": model,
                    "name": j.get("name"), "os": os_}
    return None


def probe_cast(ip: str) -> Optional[dict]:
    j = _json(f"http://{ip}:8008/setup/eureka_info?params=name,device_info,build_info", 2.0)
    out = {}
    if j:
        di = j.get("device_info", {}) or {}
        out = {"name": j.get("name"), "brand": di.get("manufacturer"), "model": di.get("model_name"),
               "cast_version": (j.get("build_info", {}) or {}).get("cast_build_revision")}
    desc = upnp_description(f"http://{ip}:8008/ssdp/device-desc.xml")
    if desc:
        out.setdefault("name", desc.get("friendlyName"))
        out["brand"] = out.get("brand") or desc.get("manufacturer")
        out["model"] = out.get("model") or desc.get("modelName")
    return out or None


def probe_lg(ip: str, ssdp: dict) -> Optional[dict]:
    server = ssdp.get("server", "") if ssdp else ""
    m = re.search(r"WebOS/([\d.]+)", server, re.I)
    info = {"platform": "lg", "brand": "LG", "os": "webOS", "os_version": m.group(1) if m else None}
    for loc in sorted(ssdp.get("locations", [])) if ssdp else []:
        d = upnp_description(loc)
        if d and "lg" in (d.get("manufacturer", "") + d.get("friendlyName", "")).lower():
            info.update({"model": d.get("modelName") or d.get("modelNumber"), "name": d.get("friendlyName")})
            break
    return info


# ---------------------------------------------------------------- classement
def classify(ip: str, ports: set, ssdp: dict, mdns: dict) -> dict:
    tv = {"ip": ip, "platform": "unknown", "brand": None, "model": None, "name": None, "os": None,
          "os_version": None, "year": None, "dev_mode": None, "ports": sorted(ports), "sources": [], "notes": []}
    server = (ssdp or {}).get("server", "")
    sts = " ".join(sorted((ssdp or {}).get("st", set()) | (ssdp or {}).get("usn", set()))).lower()
    svc = (mdns or {}).get("services", {})
    if ssdp:
        tv["sources"].append("ssdp")
    if svc:
        tv["sources"].append("mdns")

    desc = {}
    for loc in sorted((ssdp or {}).get("locations", []))[:3]:
        d = upnp_description(loc)
        if d.get("manufacturer") or d.get("friendlyName"):
            desc = d
            break
    manu = (desc.get("manufacturer") or "").lower()

    # Samsung Tizen
    if 8001 in ports or "samsung" in sts or "samsung" in manu:
        s = probe_samsung(ip) if 8001 in ports else None
        if s:
            tv.update({k: v for k, v in s.items() if v is not None})
            tv["sources"].append("8001")
            return _finish(tv)
        if "samsung" in manu or "samsung" in sts:
            tv.update({"platform": "samsung", "brand": "Samsung", "model": desc.get("modelName"), "name": desc.get("friendlyName"), "os": "Tizen"})
            if 8001 not in ports:
                tv["notes"].append("Télé Samsung ancienne (avant 2016) ou appareil Samsung sans API 8001 : appli web.")
                tv["platform"] = "samsung_legacy"
            return _finish(tv)
    # LG webOS
    if "webos" in server.lower() or "lge-com" in sts or "lg electronics" in manu or (3000 in ports and 3001 in ports):
        tv.update({k: v for k, v in (probe_lg(ip, ssdp or {}) or {}).items() if v is not None})
        tv["dev_mode"] = 9922 in ports
        return _finish(tv)
    # Roku (TCL/Hisense Roku TV compris)
    if 8060 in ports or "roku" in sts:
        r = probe_roku(ip)
        if r:
            tv.update({k: v for k, v in r.items() if v is not None})
            return _finish(tv)
    # Amazon Fire TV
    if "amazon" in manu or "_amzn-wplay._tcp" in svc:
        tv.update({"platform": "firetv", "brand": "Amazon", "model": desc.get("modelName"),
                   "name": desc.get("friendlyName") or svc.get("_amzn-wplay._tcp", {}).get("instance"), "os": "Fire OS"})
        tv["dev_mode"] = 5555 in ports
        return _finish(tv)
    # Android TV / Google TV (y compris Sony, Philips Android, TCL, Xiaomi…)
    gc = svc.get("_googlecast._tcp", {}).get("txt", {})
    is_atv = 6466 in ports or 6467 in ports or "_androidtvremote2._tcp" in svc or 5555 in ports \
        or "_adb-tls-connect._tcp" in svc or "_adb-tls-pairing._tcp" in svc
    if is_atv or 8008 in ports or 8009 in ports or gc:
        c = probe_cast(ip) if (8008 in ports) else None
        tv.update({k: v for k, v in (c or {}).items() if v})
        if gc:
            tv["name"] = tv.get("name") or gc.get("fn")
            tv["model"] = tv.get("model") or gc.get("md")
        tv["brand"] = tv.get("brand") or desc.get("manufacturer")
        tv["model"] = tv.get("model") or desc.get("modelName")
        tv["name"] = tv.get("name") or desc.get("friendlyName")
        if is_atv:
            tv.update({"platform": "android", "os": "Android TV / Google TV"})
            tv["dev_mode"] = 5555 in ports or "_adb-tls-connect._tcp" in svc
            if "_adb-tls-pairing._tcp" in svc:
                tv["adb_pairing_port"] = svc["_adb-tls-pairing._tcp"].get("port")
            if "_adb-tls-connect._tcp" in svc:
                tv["adb_connect_port"] = svc["_adb-tls-connect._tcp"].get("port")
        else:
            tv.update({"platform": "cast", "os": "Google Cast"})
            tv["notes"].append("Chromecast sans Android (ou débogage désactivé) : diffusion depuis un téléphone.")
        return _finish(tv)
    # Philips (JointSpace)
    if 1925 in ports or 1926 in ports or "philips" in manu:
        p = probe_philips(ip) if 1925 in ports else None
        tv.update({k: v for k, v in (p or {"platform": "philips", "brand": "Philips"}).items() if v is not None})
        return _finish(tv)
    # Sony (BRAVIA récents = Android TV, généralement aussi 8008/6466 : traités plus haut)
    if "sony" in manu or "schemas-sony-com" in sts:
        tv.update({"platform": "android", "brand": "Sony", "model": desc.get("modelName"), "name": desc.get("friendlyName"),
                   "os": "Android TV (BRAVIA)"})
        tv["notes"].append("BRAVIA : si ce n'est pas une Android TV (avant 2015), utiliser le navigateur.")
        return _finish(tv)
    if 36669 in ports or "hisense" in manu:
        tv.update({"platform": "hisense", "brand": "Hisense", "model": desc.get("modelName"), "name": desc.get("friendlyName"), "os": "VIDAA"})
        return _finish(tv)
    if 55000 in ports or "panasonic" in manu:
        tv.update({"platform": "panasonic", "brand": "Panasonic", "model": desc.get("modelName"), "name": desc.get("friendlyName")})
        return _finish(tv)
    if "_airplay._tcp" in svc:
        txt = svc["_airplay._tcp"].get("txt", {})
        if "appletv" in (txt.get("model", "") or "").lower():
            tv.update({"platform": "apple", "brand": "Apple", "model": txt.get("model"), "name": svc["_airplay._tcp"].get("instance"), "os": "tvOS"})
            tv["notes"].append("Apple TV : pas de navigateur ni d'installation possible.")
            return _finish(tv)
    if desc:
        tv.update({"brand": desc.get("manufacturer"), "model": desc.get("modelName"), "name": desc.get("friendlyName")})
    return _finish(tv)


def _finish(tv: dict) -> dict:
    tv["install"] = INSTALL_BY_PLATFORM.get(tv["platform"], "web")
    if tv["platform"] == "samsung_legacy":
        tv["install"] = "web"
    tv["install_label"] = LABEL.get(tv["install"], "")
    tv["is_tv"] = tv["platform"] not in ("unknown",)
    return tv


# ---------------------------------------------------------------- point d'entrée
def _subnet_hosts(ip: str) -> list:
    net = ipaddress.ip_network(ip + "/24", strict=False)
    return [str(h) for h in net.hosts()]


def scan(timeout: float = 3.0, deep: bool = False, include_unknown: bool = False,
         extra_ips: Optional[list] = None, report=None) -> list:
    """Cherche les télés. deep=True : sonde aussi tout le /24 (plus lent, ~10 s)."""
    rep = report or common.null_reporter
    t0 = time.time()
    rep({"step": "scan", "status": "run", "msg": "Recherche des télés sur le réseau…"})
    with cf.ThreadPoolExecutor(2) as ex:
        f_ssdp = ex.submit(ssdp_search, timeout)
        f_mdns = ex.submit(mdns_browse, min(timeout, 2.5))
        ssdp, mdns = f_ssdp.result(), f_mdns.result()
    arp = arp_table()
    mine = set(local_ipv4s())
    cands = set(ssdp) | set(mdns) | set(extra_ips or [])
    prim = primary_ipv4()
    if deep and prim:
        cands |= set(_subnet_hosts(prim))
    else:
        cands |= {ip for ip in arp if any(ip.rsplit(".", 1)[0] == m.rsplit(".", 1)[0] for m in mine)}
    cands -= mine
    cands = {c for c in cands if not c.endswith(".255") and not c.endswith(".0")}
    ports_by_ip: dict = {ip: set() for ip in cands}
    jobs = [(ip, p) for ip in cands for p in PROBE_PORTS]
    with cf.ThreadPoolExecutor(128) as ex:
        for (ip, p), ok in zip(jobs, ex.map(lambda a: _port_open(a[0], a[1], 0.5 if deep else 0.7), jobs)):
            if ok:
                ports_by_ip[ip].add(p)
    interesting = [ip for ip in cands if ports_by_ip[ip] or ip in ssdp or ip in mdns]
    with cf.ThreadPoolExecutor(16) as ex:
        tvs = list(ex.map(lambda ip: classify(ip, ports_by_ip.get(ip, set()), ssdp.get(ip), mdns.get(ip)), interesting))
    arp = arp_table()
    for tv in tvs:
        tv["mac"] = tv.get("mac") or arp.get(tv["ip"])
    if not include_unknown:
        tvs = [t for t in tvs if t["is_tv"]]
    order = {"samsung": 0, "lg": 1, "android": 2, "firetv": 3}
    tvs.sort(key=lambda t: (order.get(t["platform"], 9), t["ip"]))
    rep({"step": "scan", "status": "ok", "msg": f"{len(tvs)} appareil(s) trouvé(s) en {time.time() - t0:.1f} s"})
    return tvs


def identify(ip: str, timeout: float = 2.0) -> dict:
    """Identifie UNE télé dont on connaît l'IP (sondes ciblées, ~2-3 s)."""
    with cf.ThreadPoolExecutor(2) as ex:
        f_ssdp = ex.submit(ssdp_search, timeout)
        f_mdns = ex.submit(mdns_browse, min(timeout, 2.0))
        ports = set()
        with cf.ThreadPoolExecutor(len(PROBE_PORTS)) as ex2:
            for p, ok in zip(PROBE_PORTS, ex2.map(lambda p: _port_open(ip, p, 0.8), PROBE_PORTS)):
                if ok:
                    ports.add(p)
        ssdp, mdns = f_ssdp.result(), f_mdns.result()
    tv = classify(ip, ports, ssdp.get(ip), mdns.get(ip))
    tv["mac"] = tv.get("mac") or arp_table().get(ip)
    return tv


def describe(tv: dict) -> str:
    """Ligne lisible pour l'appli PC."""
    parts = [tv.get("brand") or "?", tv.get("model") or "", f"« {tv['name']} »" if tv.get("name") else "", tv["ip"]]
    os_ = " ".join(x for x in (tv.get("os"), tv.get("os_version")) if x)
    return " ".join(p for p in parts if p) + (f" — {os_}" if os_ else "") + f" — {tv.get('install_label', '')}"
