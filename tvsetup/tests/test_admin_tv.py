"""Banc de la carte « tv » de la page admin Sav TV (savtv-pc) : vrai admin.py (route, contrôle local,
en-tête POST) + vraie extension pc/plugins/tv.py + vrai savtv_tvsetup, servis sur un port libre (jamais 8899).
Données dans un dossier temporaire (protected.json recopié : les télés de ce PC restent intouchables).
Télés fictives sur des IP non routables 10.255.255.x pour les parcours (aucune vraie télé n'est touchée).

    python tests/test_admin_tv.py [--pc DOSSIER_savtv-pc] [--shots DIR] [--real-scan]
"""
import argparse
import base64
import json
import os
import shutil
import socket
import socketserver
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from test_boot import CHROME, Tab  # noqa: E402
from _env import SKIP  # noqa: E402

FAKE = [
    {"ip": "10.255.255.10", "platform": "samsung", "brand": "Samsung", "model": "UE50TU7105", "name": "[TV] Salon", "os": "Tizen",
     "os_version": "5.5", "year": 2020, "dev_mode": False, "install": "wgt", "install_label": "Appli Sav TV Samsung (mode développeur)",
     "is_tv": True, "mac": "02:00:00:00:00:10", "protected": False},
    {"ip": "10.255.255.11", "platform": "lg", "brand": "LG", "model": "43UP7500", "name": "Chambre", "os": "webOS", "os_version": "6.0",
     "dev_mode": False, "install": "ipk", "install_label": "Appli Sav TV LG (mode développeur)", "is_tv": True, "mac": "02:00:00:00:00:11", "protected": False},
    {"ip": "10.255.255.12", "platform": "hisense", "brand": "Hisense", "model": "55A6G", "name": "Cuisine", "os": "VIDAA",
     "install": "web", "install_label": "Navigateur de la télé (adresse du PC)", "is_tv": True, "mac": "02:00:00:00:00:12", "protected": False},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pc", default=None, help="dossier qui contient pc/admin.py (défaut : SAVTV_PC_SRC, ../pc, ~/savtv-pc)")
    ap.add_argument("--shots", default=str(ROOT / "build" / "test_admin_tv"))
    ap.add_argument("--real-scan", action="store_true", help="faire aussi une vraie recherche (lecture seule)")
    a = ap.parse_args()
    if not a.pc:
        cands = [os.environ.get("SAVTV_PC_SRC"), ROOT.parent, ROOT.parent / "pc", Path.home() / "savtv-pc"]
        a.pc = next((str(c) for c in cands if c and (Path(c) / "pc" / "admin.py").is_file()), None)
    if not a.pc or not CHROME:
        print("RESULTAT SAUTÉ : " + ("appli PC (pc/admin.py) introuvable, SAVTV_PC_SRC" if not a.pc else "Chrome introuvable"))
        return SKIP
    shots = Path(a.shots); shots.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="savtv_admin_tv_"))
    (tmp / "tvsetup").mkdir()
    prot = Path(os.environ.get("ProgramData", "C:\\ProgramData")) / "SavTV" / "tvsetup" / "protected.json"
    if prot.is_file():
        shutil.copyfile(prot, tmp / "tvsetup" / "protected.json")
    (tmp / "tvsetup" / "tvs.json").write_text(json.dumps({"02:00:00:00:00:20": {
        "ip": "10.255.255.20", "mac": "02:00:00:00:00:20", "platform": "android", "brand": "Sony", "model": "BRAVIA KD-55X80J",
        "name": "Télé du salon", "installed": True, "pkg_version": "1.0.6", "updated": "2026-12-07 23:50:00"}}), "utf-8")
    os.environ["SAVTV_TVSETUP_DATA"] = str(tmp / "tvsetup")
    os.environ["SAVTV_TVSETUP_SRC"] = str(ROOT)
    sys.path.insert(0, os.path.join(a.pc, "pc"))
    import admin  # noqa: E402

    logs = []
    admin.C.update(cfg={"port": 8899}, data=str(tmp), home=str(tmp), relais=str(tmp), appweb=os.environ.get("SAVTV_WEBAPP_SRC", ""),
                   log=lambda *x: logs.append(" ".join(map(str, x))), version="test", act={"lan": 0})
    os.environ["SAVTV_HOST"] = "192.168.1.20"
    # ISOLEMENT : seule l'extension « tv » est chargée (les autres, ex. « update », créent des tâches
    # planifiées Windows ou interrogent GitHub : jamais depuis ce banc).
    _orig_plugin = admin.plugin
    admin.plugin = lambda name: _orig_plugin(name) if name == "tv" else None
    admin.plugins_info = lambda: [{"name": "tv", **(getattr(_orig_plugin("tv"), "INFO", None) or {})}]
    admin.status = lambda: {"version": "test", "pc": "PC-TEST", "ip": "192.168.1.20", "ips": ["192.168.1.20"], "port": 8899,
                            "url_tv": "http://192.168.1.20:8899/app/index.html", "urls": [], "mdns": "savtv.local", "mdns_stats": {"mdns": 0, "ssdp": 0},
                            "uptime_s": 60, "jellyfin": {"ok": True, "version": "test"}, "tvs": [], "outils": {}, "plugins": admin.plugins_info(), "data": str(tmp)}

    class Base(BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def do_GET(self):
            self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers()

    class Srv(admin.PCServer):
        def server_bind(self):                       # sans getfqdn (DNS inverse parfois très lent)
            socketserver.TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]

    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    assert port not in (8899, 8898)
    srv = Srv(("127.0.0.1", port), Base)
    import threading
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    st = sys.modules["savtv_plugin_tv_state"] if "savtv_plugin_tv_state" in sys.modules else None
    admin.plugin("tv")
    st = sys.modules["savtv_plugin_tv_state"]
    st.scan = {"t": time.time(), "tvs": FAKE, "err": None, "s": 4.2}

    res, ok = {}, True
    tab = Tab(w=1100, h=900)

    def shot(name):
        h = int(tab.eval("Math.min(document.documentElement.scrollHeight, 9000)"))
        tab.call("Emulation.setDeviceMetricsOverride", width=1100, height=h, deviceScaleFactor=1, mobile=False)
        time.sleep(0.5)
        d = tab.call("Page.captureScreenshot", format="png", captureBeyondViewport=True)["data"]
        (shots / name).write_bytes(base64.b64decode(d))
        tab.call("Emulation.setDeviceMetricsOverride", width=1100, height=900, deviceScaleFactor=1, mobile=False)

    def check(name, cond, t=40):
        r = tab.wait(cond, t)
        res[name] = r
        print(("OK " if r else "KO ") + name, flush=True)
        return r

    try:
        tab.call("Page.navigate", url=f"http://127.0.0.1:{port}/admin/")
        ok &= check("carte_rendue", "!!document.querySelector('#plug-tv .tvp #tvp-list li button')")
        ok &= check("installees", "document.querySelector('#tvp-inst').textContent.indexOf('Télé du salon')>=0")
        tab.eval("document.querySelector('#plug-tv').scrollIntoView()")
        shot("1_carte_liste.png")
        # télé sans installation possible -> consignes navigateur
        tab.eval("document.querySelectorAll('#tvp-list button[data-i]')[2].click()")
        ok &= check("repli_navigateur", "/192\\.168\\.1\\.20:8899/.test((document.querySelector('#tvp-flow')||{}).textContent||'')")
        shot("2_repli_navigateur.png")
        # LG (injoignable) -> doit demander une action à l'utilisateur, avec schéma
        tab.eval("document.querySelectorAll('#tvp-list button[data-i]')[1].click()")
        ok &= check("lg_action", "!!document.querySelector('#tvp-flow #tvp-go') && !!document.querySelector('#tvp-flow img')", 90)
        shot("3_lg_action.png")
        # Samsung (injoignable) -> action ou erreur claire, jamais un plantage
        tab.eval("document.querySelectorAll('#tvp-list button[data-i]')[0].click()")
        ok &= check("samsung_reponse", "!!document.querySelector('#tvp-flow #tvp-go, #tvp-flow #tvp-retry')", 120)
        res["samsung_texte"] = tab.eval("document.querySelector('#tvp-flow h4').textContent")
        shot("4_samsung.png")
        # guide intégré
        tab.eval("document.querySelector('#tvp-g') ? document.querySelector('#tvp-g').click() : document.querySelector('#tvp-help').click()")
        ok &= check("guide", "document.querySelectorAll('#tvp-guide .gd img').length>=2 && /Samsung/.test(document.querySelector('#tvp-guide').textContent)")
        shot("5_guide.png")
        if a.real_scan:
            tab.eval("document.querySelector('#tvp-guide').innerHTML='';document.querySelector('#tvp-flow').innerHTML='';document.querySelector('#tvp-scan').click()")
            ok &= check("vraie_recherche", "document.querySelectorAll('#tvp-list li button').length>0 || /Aucune télé/.test(document.querySelector('#tvp-list').textContent)", 60)
            res["protegees"] = tab.eval("document.querySelectorAll('#tvp-list .tag.bad').length")
            tab.eval("document.querySelector('#plug-tv').scrollIntoView()")
            shot("6_vraie_recherche.png")
        # contrôles de sécurité de l'API (admin.py) : POST sans en-tête refusé, accès hors 127.0.0.1 testé par admin
        import urllib.request
        import urllib.error
        try:
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/pc/tv/scan", data=b"{}", method="POST"), timeout=10)
            res["post_sans_entete_refuse"] = False
        except urllib.error.HTTPError as e:
            res["post_sans_entete_refuse"] = e.code == 403
        ok &= res["post_sans_entete_refuse"]
        res["erreurs_js"] = tab.errors()
        ok &= not res["erreurs_js"]
    finally:
        tab.close()
        srv.shutdown()
    res["journal"] = logs[-10:]
    (shots / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print("RESULTAT", "OK" if ok else "ECHEC")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
