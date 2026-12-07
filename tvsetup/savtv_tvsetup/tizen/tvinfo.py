"""Lecture de l'état d'une télé Samsung par son API REST locale (port 8001, sans authentification).

Uniquement des GET de lecture : aucune action sur la télé.
- ``/api/v2/``                     : modèle, année (« 17_KANTM_UHD »), developerMode, developerIP, duid…
- ``/api/v2/applications/<appId>`` : appli installée ? version ? (404 si absente)
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Optional

API_PORT = 8001
SDB_PORT = 26101

# Année du modèle (2 premiers chiffres de device.model, ex. « 17_KANTM_UHD ») -> version de Tizen.
YEAR_TO_TIZEN = {15: "2.3", 16: "2.4", 17: "3.0", 18: "4.0", 19: "5.0", 20: "5.5",
                 21: "6.0", 22: "6.5", 23: "7.0", 24: "8.0", 25: "9.0", 26: "10.0"}


def _get(url: str, timeout: float = 4.0):
    req = urllib.request.Request(url, headers={"User-Agent": "SavTV-setup"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001 - télé éteinte, autre appareil, délai...
        return None, ""


def model_year(model: str) -> Optional[int]:
    m = re.match(r"^(\d{2})_", model or "")
    return int(m.group(1)) if m else None


def tizen_from_year(year: Optional[int]) -> Optional[str]:
    if year is None:
        return None
    if year in YEAR_TO_TIZEN:
        return YEAR_TO_TIZEN[year]
    return YEAR_TO_TIZEN[max(YEAR_TO_TIZEN)] if year > max(YEAR_TO_TIZEN) else None


def version_tuple(v: Optional[str]) -> tuple:
    try:
        return tuple(int(x) for x in str(v).strip().split(".")[:3])
    except (TypeError, ValueError):
        return ()


def parse_device_info(body: str) -> Optional[dict]:
    """Réponse JSON de /api/v2/ -> dict normalisé (None si ce n'est pas une télé Samsung)."""
    t = (body or "").lstrip()
    if not t.startswith("{"):
        return None
    try:
        j = json.loads(t)
    except ValueError:
        return None
    d = j.get("device")
    if not isinstance(d, dict):
        return None
    year = model_year(d.get("model", ""))
    return {
        "name": d.get("name") or j.get("name") or "",
        "model": d.get("model", ""),
        "model_name": d.get("modelName", ""),
        "year": year,
        "tizen_guess": tizen_from_year(year),
        "os": d.get("OS", ""),
        "developer_mode": str(d.get("developerMode", "")) == "1",
        "developer_ip": d.get("developerIP", "") or "",
        "duid": d.get("duid", "") or "",
        "mac": d.get("wifiMac", "") or "",
        "ip": d.get("ip", "") or "",
        "network": d.get("networkType", ""),
        "token_auth": str(d.get("TokenAuthSupport", "")).lower() == "true",
    }


def read_device(ip: str, timeout: float = 4.0) -> Optional[dict]:
    """État de la télé via http://IP:8001/api/v2/ (None si elle ne répond pas)."""
    status, body = _get(f"http://{ip}:{API_PORT}/api/v2/", timeout)
    if status != 200:
        return None
    return parse_device_info(body)


def read_app(ip: str, app_id: str, timeout: float = 4.0) -> Optional[dict]:
    """{"id","name","running","version","visible"} si l'appli est installée, None sinon/inconnu."""
    status, body = _get(f"http://{ip}:{API_PORT}/api/v2/applications/{app_id}", timeout)
    if status != 200:
        return None
    try:
        j = json.loads(body)
    except ValueError:
        return None
    return j if isinstance(j, dict) and j.get("id") else None
