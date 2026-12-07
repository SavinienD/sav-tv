"""Point d'entrée haut niveau pour l'appli PC (savtv_installer).

    from savtv_tvsetup import installer as I
    tvs = I.scan()                                   # télés du réseau
    r = I.install(tvs[0], report=print)              # {"status": "ok"|"need_user"|"error", ...}
    # need_user : afficher r["msg"] / r["steps"] / r["image"], demander r["field"] si non nul,
    #             puis rappeler I.install(tv, **{r["field"]: valeur}) (ou sans rien : « J'ai fini, continuer »)
    I.keepalive_all()                                # 1 fois par jour (LG : prolonge le mode développeur)
"""
from __future__ import annotations

import importlib
import os
import traceback
from pathlib import Path
from typing import Optional, Union

from . import common, fallback, scan as _scan
from .common import InstallError, NeedUser

PLATFORM_MODULE = {"samsung": "tizen", "lg": "webos", "android": "android", "firetv": "android"}


def platform_module(platform: str):
    name = PLATFORM_MODULE.get(platform)
    if not name:
        return None
    try:
        return importlib.import_module(f"{__package__}.{name}")
    except ImportError:
        return None


def scan(deep: bool = False, include_unknown: bool = False, report=common.null_reporter) -> list:
    return _scan.scan(deep=deep, include_unknown=include_unknown, report=report)


def _as_tv(tv_or_ip: Union[dict, str], platform: Optional[str] = None) -> dict:
    if isinstance(tv_or_ip, dict):
        tv = dict(tv_or_ip)
    else:
        tv = _scan.identify(tv_or_ip)
    if platform:
        tv["platform"] = platform
    return tv


def install(tv_or_ip: Union[dict, str], server: Optional[str] = None, report=common.null_reporter,
            platform: Optional[str] = None, web_only: bool = False, **params) -> dict:
    """Installe (ou met à jour) Sav TV sur la télé. Ne lève jamais : rend un dict avec "status"."""
    tv = _as_tv(tv_or_ip, platform)
    server = (server or common.default_server_for(tv["ip"])).rstrip("/")
    if common.is_protected(tv) and not params.pop("force_protected", False):
        return {"status": "error", "msg": "Télé protégée sur ce PC (protected.json) : aucune installation.",
                "tv": tv, "server": server}
    mod = None if web_only else platform_module(tv.get("platform", ""))
    try:
        if mod is None or not hasattr(mod, "install"):
            res = fallback.install(tv, server, report, **params)
        else:
            res = mod.install(tv, server, report, **params)
            from . import appbuild
            common.remember_tv(tv, installed=True, server=server, pkg_version=res.get("version"),
                               version_code=res.get("version_code"), app_id=res.get("app_id"),
                               boot=appbuild.BOOT_VERSION if tv.get("platform") in ("samsung", "lg") else None)
        out = {"status": "ok", "tv": tv, "server": server}
        out.update(res)
        return out
    except NeedUser as e:
        d = e.to_dict()
        d.update({"tv": tv, "server": server, "fallback": fallback.instructions(tv, server)})
        return d
    except InstallError as e:
        d = e.to_dict()
        d.update({"tv": tv, "server": server, "fallback": fallback.instructions(tv, server)})
        return d
    except Exception as e:  # bug : on rend quand même la solution de repli
        return {"status": "error", "msg": "Erreur inattendue pendant l'installation.",
                "detail": "".join(traceback.format_exception(e))[-3000:], "tv": tv, "server": server,
                "fallback": fallback.instructions(tv, server)}


REACH_PORTS = {"samsung": (8001, 26101), "lg": (9922, 3000), "android": (5555,), "firetv": (5555,)}


def _reachable(tv: dict) -> bool:
    ports = REACH_PORTS.get(tv.get("platform", ""), ())
    if tv.get("platform") in ("android", "firetv"):
        return True     # débogage sans fil : port variable, retrouvé par mDNS dans android.install
    return any(common.tcp_open(tv["ip"], p, 1.0) for p in ports) if ports else False


def redeploy(app: Optional[str] = None, report=common.null_reporter, force: bool = False) -> dict:
    """Après une mise à jour du PC : remet à niveau les télés déjà installées, SANS rien demander.

    Rend {nom de la télé: "ok" | "en_attente" | "erreur: …"} (télés protégées exclues).
    - Samsung / LG : le paquet est un lanceur qui charge l'appli depuis le PC ; on ne réinstalle que si
      la version du lanceur a changé (sinon « ok » tout de suite : l'appli est déjà à jour via le PC).
    - Android / Fire TV : réinstalle l'APK si une version plus récente est disponible (install -r).
    - Télé éteinte, injoignable ou qui demande une action (mode développeur perdu…) : « en_attente ».
    """
    from . import appbuild
    if app:
        os.environ["SAVTV_WEBAPP_SRC"] = str(app)
        common.WEBAPP_SRC = Path(app)
    state = common.load_state()
    out: dict = {}
    todo = [(k, dict(v)) for k, v in state.items() if v.get("installed") and not common.is_protected(v)]
    # IP changée ? on la retrouve par l'adresse MAC (un seul balayage, ~4 s)
    if any(not _reachable(tv) and tv.get("mac") for _, tv in todo):
        try:
            by_mac = {t.get("mac"): t["ip"] for t in _scan.scan(report=report) if t.get("mac")}
        except Exception:
            by_mac = {}
        for _, tv in todo:
            if tv.get("mac") in by_mac:
                tv["ip"] = by_mac[tv["mac"]]
    names: dict = {}
    for key, tv in todo:
        name = tv.get("name") or " ".join(x for x in (tv.get("brand"), tv.get("model")) if x) or key
        if name in names:
            name = f"{name} ({tv.get('ip')})"
        names[name] = 1
        plat = tv.get("platform", "")
        try:
            if plat in ("samsung", "lg") and tv.get("boot") == appbuild.BOOT_VERSION and not force:
                out[name] = "ok"
                continue
            if plat in ("android", "firetv") and not force:
                try:
                    from .android import find_apk
                    _, info = find_apk()
                    if tv.get("version_code") and info.get("versionCode") and int(tv["version_code"]) >= int(info["versionCode"]):
                        out[name] = "ok"
                        continue
                except Exception:
                    pass
            if not _reachable(tv):
                out[name] = "en_attente"
                continue
            r = install(tv, server=None, report=report, launch=False, open_browser=False, auth_wait=5)
            st = r.get("status")
            out[name] = "ok" if st == "ok" else ("en_attente" if st == "need_user" else "erreur: " + str(r.get("msg", ""))[:200])
        except OSError:
            out[name] = "en_attente"
        except Exception as e:  # noqa: BLE001
            out[name] = "erreur: " + str(e)[:200]
    return out


def keepalive_all(report=common.null_reporter) -> list:
    """À lancer chaque jour par l'appli PC : entretien des télés installées (LG : session dev)."""
    out = []
    for key, tv in common.load_state().items():
        mod = platform_module(tv.get("platform", ""))
        if mod is not None and hasattr(mod, "keepalive"):
            try:
                out.append({"tv": key, **(mod.keepalive(tv, report) or {})})
            except Exception as e:
                out.append({"tv": key, "status": "error", "msg": str(e)[:300]})
    return out


def status(tv_or_ip: Union[dict, str]) -> dict:
    tv = _as_tv(tv_or_ip)
    mod = platform_module(tv.get("platform", ""))
    st = {"tv": tv}
    if mod is not None and hasattr(mod, "status"):
        try:
            st.update(mod.status(tv) or {})
        except Exception as e:
            st["error"] = str(e)[:300]
    return st


def _script(name: str):
    """Charge scripts/<name>.py comme module (scripts de construction livrés avec le module)."""
    import importlib.util
    p = common.ROOT_DIR / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_savtv_{name}", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build(platforms=("tizen", "webos", "android"), server: Optional[str] = None, report=common.null_reporter) -> dict:
    """Construit les paquets génériques (build/) : .wgt (certificat de DÉMO), .ipk, .apk."""
    out = {}
    for p in platforms:
        try:
            report({"step": f"build_{p}", "status": "run", "msg": f"Construction du paquet {p}…"})
            if p == "tizen":
                dst = common.BUILD_DIR / "SavTV-tizen-demo.wgt"
                rc = _script("build_tizen").main((["--server", server] if server else []) + ["--out", str(dst)])
                if rc:
                    raise RuntimeError(f"build_tizen : code {rc}")
            elif p == "webos":
                dst = importlib.import_module(f"{__package__}.webos").build(common.BUILD_DIR, server=server, report=report)
            elif p == "android":
                meta = _script("build_android").main([])
                dst = common.BUILD_DIR / meta["file"]
            else:
                raise ValueError(f"plateforme inconnue : {p}")
            out[p] = {"status": "ok", "path": str(dst)}
            report({"step": f"build_{p}", "status": "ok", "msg": str(dst)})
        except BaseException as e:  # SystemExit des scripts compris
            out[p] = {"status": "error", "msg": f"{type(e).__name__}: {e}"[:500]}
            report({"step": f"build_{p}", "status": "fail", "msg": out[p]["msg"]})
    return out


def guide_path(platform: str) -> Optional[str]:
    names = {"samsung": "samsung", "lg": "lg", "android": "android", "firetv": "android"}
    g = common.PKG_DIR / "guides" / f"{names.get(platform, 'autres')}.md"
    return str(g) if g.is_file() else None
