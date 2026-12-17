"""Banc du repli console « Installer Sav TV sur une télé » (savtv-pc pc/installer_tele.py) et du lien profond
du raccourci (savtv_window.py --tele -> /admin/#tele). Aucune vraie télé : fausses télés (FakeAdb de test_android,
listes fictives 10.255.255.x / 10.9.8.7), admin.py sur un port libre (jamais 8899), données dans un dossier temporaire.

    python tests/test_installer_tele.py [--pc DOSSIER_savtv-pc | DONNÉES_installées] [--home DOSSIER_programme] [--sans-fenetre]
1) simulation (sous-processus, Python embarqué de Sav TV s'il est installé) ; 2) module en direct + fausse télé Android
(code d'association faux puis bon, désinstallation confirmée) ; 3) même parcours via le service (vrai admin.py + extension tv) ;
4) raccourci .lnk réel (pythonw de Sav TV + savtv_window.py --tele, fenêtre invisible) : carte en vue + recherche lancée.
"""
import argparse
import builtins
import io
import json
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp(prefix="savtv_installer_tele_"))
(TMP / "tvsetup").mkdir()
_prot = Path(os.environ.get("ProgramData", "C:\\ProgramData")) / "SavTV" / "tvsetup" / "protected.json"
if _prot.is_file():
    shutil.copyfile(_prot, TMP / "tvsetup" / "protected.json")
os.environ["SAVTV_TVSETUP_DATA"] = str(TMP / "tvsetup")
os.environ["SAVTV_TVSETUP_SRC"] = str(ROOT)

from _env import SKIP  # noqa: E402
import test_android as TA  # noqa: E402
from savtv_tvsetup import android as A, common, installer as I  # noqa: E402

HOME = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Sav TV"
IP = "10.9.8.7"
FAKE_TV = {"ip": IP, "platform": "android", "brand": "TCL", "model": "Smart TV Pro", "install": "apk", "is_tv": True, "mac": "02:00:00:00:09:87"}
RES = {}


def check(name, cond, info=""):
    RES[name] = bool(cond)
    print(("OK " if cond else "KO ") + name + (("  :: " + info) if info and not cond else ""), flush=True)
    return bool(cond)


class _T:                                     # time sans attente pour le module android (le reste garde le vrai time)
    sleep = staticmethod(lambda s: None)

    def __getattr__(self, n):
        return getattr(time, n)


def fausse_tele():
    """Fausse télé Android : association sans fil (mDNS) puis appli d'une autre signature déjà installée."""
    A.Adb, A.time = TA.FakeAdb, _T()
    common.tcp_open = lambda ip, port, timeout=0.6: TA.FakeAdb.tv is not None and ip == TA.FakeAdb.tv.ip and port in TA.FakeAdb.tv.ports
    A.find_apk = lambda path=None: (Path("SavTV_1.0.3.apk"), {"package": TA.PKG, "versionCode": 4, "versionName": "1.0.3", "minSdk": 21})
    I.scan = lambda deep=False, include_unknown=False, report=None: [dict(FAKE_TV)]
    mdns = [{"name": "adb-X", "type": "adb-tls-pairing", "host": IP, "port": 37123}, {"name": "adb-X", "type": "adb-tls-connect", "host": IP, "port": 41235}]
    TA.FakeAdb.tv = TA.FakeTV(ip=IP, ports=(41235,), mdns=mdns, pair_code="482913", installed=(1, "1.0.0"),
                              install_results=["INSTALL_FAILED_UPDATE_INCOMPATIBLE", "INSTALL_FAILED_UPDATE_INCOMPATIBLE"])
    (TMP / "tvsetup" / "tvs.json").unlink(missing_ok=True)
    return TA.FakeAdb.tv


def console(mod, argv, reponses):
    """Lance installer_tele.main() dans ce processus avec des réponses au clavier ; rend (code, sortie)."""
    rep, out = list(reponses), io.StringIO()

    def fin(q=""):
        out.write(q)
        if not rep:
            raise EOFError
        v = rep.pop(0); out.write(v + "\n"); return v
    old_in, old_out = builtins.input, sys.stdout
    builtins.input, sys.stdout = fin, out
    try:
        rc = mod.main(argv + ["--no-pause"])
    finally:
        builtins.input, sys.stdout = old_in, old_out
    return rc, out.getvalue()


def parcours_android(mod, argv, nom):
    t = fausse_tele()
    rc, o = console(mod, argv, ["1", "111111", "482 913", "o", "n"])
    (TMP / (nom + ".txt")).write_text(o, "utf-8")
    check(nom + "_liste", " 1. TCL Smart TV Pro" in o and IP in o, o[-800:])
    check(nom + "_code_demande", o.count("Code à 6 chiffres") >= 2, o[-800:])
    check(nom + "_code_faux_signale", "pas été accepté" in o, o[-800:])
    check(nom + "_confirmation", "Continuer ? (o/n)" in o, o[-800:])
    check(nom + "_installee", "✓ Sav TV est installée sur TCL Smart TV Pro" in o and rc == 0, o[-800:])
    check(nom + "_fausse_tele", any(l.startswith("pair %s:37123 482913" % IP) for l in t.log) and "uninstall " + TA.PKG in t.log and t.installed == (4, "1.0.3"))
    return o


class Base(BaseHTTPRequestHandler):
    def log_message(self, *x):
        pass

    def do_GET(self):
        b = b"ok" if self.path == "/ping" else b""
        self.send_response(200 if b else 404); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


def banc_admin(pcdir):
    """Vrai admin.py (+ extension tv seulement) sur un port libre ; rend (serveur, port)."""
    sys.path.insert(0, str(pcdir))
    import admin
    admin.C.update(cfg={"port": 8899}, data=str(TMP), home=str(TMP), relais=str(TMP), appweb="", log=lambda *x: None, version="test", act={"lan": 0})
    os.environ["SAVTV_HOST"] = "192.168.1.20"
    orig = admin.plugin
    admin.plugin = lambda name: orig(name) if name == "tv" else None
    admin.plugins_info = lambda: [{"name": "tv", **(getattr(orig("tv"), "INFO", None) or {})}]
    admin.status = lambda: {"version": "test", "pc": "PC-TEST", "ip": "192.168.1.20", "ips": ["192.168.1.20"], "port": 8899,
                            "url_tv": "http://192.168.1.20:8899/app/index.html", "urls": [], "mdns": "savtv.local", "mdns_stats": {"mdns": 0, "ssdp": 0},
                            "uptime_s": 60, "jellyfin": {"ok": True, "version": "test"}, "tvs": [], "outils": {}, "plugins": admin.plugins_info(), "data": str(TMP)}

    class Srv(admin.PCServer):
        def server_bind(self):                       # sans getfqdn (DNS inverse parfois très lent)
            socketserver.TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]
    port = libre()
    srv = Srv(("127.0.0.1", port), Base)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def libre():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    assert p not in (8899, 8898, 8897, 8896, 8895, 8885)
    return p


def lnk(path, target, args, cwd):
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');$s.TargetPath='%s';$s.Arguments='%s';$s.WorkingDirectory='%s';$s.Save()"
          % (path, target, args.replace("'", "''"), cwd))
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)


def cdp_page(port, motif, timeout=90):
    import http.client
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            hc = http.client.HTTPConnection("127.0.0.1", port, timeout=2); hc.request("GET", "/json")
            for t in json.loads(hc.getresponse().read()):
                if t.get("type") == "page" and motif in t.get("url", ""):
                    return t
        except Exception:
            pass
        time.sleep(0.5)
    return None


def fenetre(pcdir, port):
    """4) raccourci réel : pythonw de Sav TV + savtv_window.py --tele (copie temporaire), fenêtre de test invisible."""
    import websocket
    py = HOME / "python" / "pythonw.exe"
    if not py.is_file():
        py = Path(sys.executable).with_name("pythonw.exe")
    w = TMP / "pc"; (w / "admin").mkdir(parents=True)
    for f in ("savtv_window.py", "fenetre.py"):
        shutil.copy2(pcdir / f, w / f)
    shutil.copy2(pcdir / "admin" / "favicon.ico", w / "admin" / "favicon.ico")
    cdp = libre()
    lien = TMP / "Installer Sav TV sur une télé.lnk"
    lnk(str(lien), str(py), '"%s" --tele --port %d --test-port %d --cache' % (w / "savtv_window.py", port, cdp), str(w))
    check("raccourci_cree", lien.is_file())
    os.startfile(str(lien))                           # comme un double-clic
    try:
        pg = cdp_page(cdp, "/admin/")
        check("fenetre_admin_ouverte", pg is not None)
        if not pg:
            return
        RES["url"] = pg["url"]
        check("url_lien_profond", pg["url"].endswith("/admin/#tele"), pg["url"])
        ws = websocket.create_connection(pg["webSocketDebuggerUrl"], timeout=30)
        n = [0]

        def ev(expr):
            n[0] += 1
            ws.send(json.dumps({"id": n[0], "method": "Runtime.evaluate", "params": {"expression": expr, "returnByValue": True}}))
            while True:
                m = json.loads(ws.recv())
                if m.get("id") == n[0]:
                    return m.get("result", {}).get("result", {}).get("value")

        def attendre(expr, t=40):
            t0 = time.time()
            while time.time() - t0 < t:
                if ev(expr):
                    return True
                time.sleep(0.4)
            return False
        check("carte_en_evidence", attendre("!!document.querySelector('#plug-tv.tvp-deep .tvp')"))
        check("recherche_lancee", attendre("document.querySelector('#tvp-list').textContent.indexOf('Smart TV Pro')>=0"))
        RES["carte_visible"] = ev("(function(){var r=document.querySelector('#plug-tv').getBoundingClientRect();return r.top>=-5&&r.top<innerHeight})()")
        check("carte_visible", RES["carte_visible"])
        check("aucune_installation", not ev("!!document.querySelector('#tvp-flow .step')") and not (TMP / "tvsetup" / "tvs.json").exists())
        RES["mode_fenetre"] = ev("navigator.userAgent")
        n[0] += 1
        ws.send(json.dumps({"id": n[0], "method": "Page.captureScreenshot", "params": {"format": "png"}}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id") == n[0]:
                import base64
                (TMP / "raccourci_carte.png").write_bytes(base64.b64decode(m["result"]["data"])); break
        try:
            ws.send(json.dumps({"id": 9999, "method": "Browser.close"}))
        except Exception:
            pass
        ws.close()
    finally:
        time.sleep(2)
        # arrêt : seulement les processus lancés par CE banc (chemin temporaire unique dans la ligne de commande)
        ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" % TMP.name)
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pc", default=None)
    ap.add_argument("--home", default=None, help="dossier du programme Sav TV (Python embarqué) ; défaut : Program Files\\Sav TV")
    ap.add_argument("--sans-fenetre", action="store_true")
    a = ap.parse_args()
    global HOME
    if a.home:
        HOME = Path(a.home)
    if not a.pc:
        cands = [os.environ.get("SAVTV_PC_SRC"), ROOT.parent, ROOT.parent / "pc", Path.home() / "savtv-pc"]
        a.pc = next((str(c) for c in cands if c and (Path(c) / "pc" / "installer_tele.py").is_file()), None)
    if not a.pc:
        print("RESULTAT SAUTÉ : pc/installer_tele.py introuvable (SAVTV_PC_SRC)")
        return SKIP
    pcdir = Path(a.pc) / "pc"
    # 1) simulation, dans un vrai processus (Python embarqué de Sav TV s'il est installé)
    py = HOME / "python" / "python.exe"
    py = str(py) if py.is_file() else sys.executable
    r = subprocess.run([py, "-X", "utf8", str(pcdir / "installer_tele.py"), "--simulation", "--no-pause"], input="1\n\no\n2\nABC123\no\n5\n4\nn\n",
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    o = r.stdout + r.stderr
    (TMP / "simulation.txt").write_text(o, "utf-8")
    RES["python_simulation"] = py
    check("simulation_liste", " 5. Samsung QE55Q70" in o and "[protégée" in o, o[-600:])
    check("simulation_samsung_action", "Activez le mode développeur" in o and "✓ Sav TV est installée sur Samsung UE50TU7105" in o, o[-600:])
    check("simulation_lg_phrase", "Phrase de passe (6 caractères) (q = annuler)" in o and "✓ Sav TV est installée sur LG 43UP7500" in o, o[-600:])
    check("simulation_protegee_refusee", "Cette télé est protégée" in o, o[-600:])
    check("simulation_navigateur", "Tapez 192.168.1.20:8899" in o and r.returncode == 0, o[-600:])
    # 2) module en direct (service absent) + fausse télé Android
    sys.path.insert(0, str(pcdir))
    import installer_tele as IT
    IT.DATA = str(TMP)
    parcours_android(IT, ["--direct", "--port", "8899"], "direct")
    st = common.load_state()
    check("direct_etat_memorise", any(v.get("installed") and v.get("ip") == IP for v in st.values()))
    # 3) même parcours par le service (vrai admin.py + extension tv, tâches en fond)
    srv, port = banc_admin(pcdir)
    try:
        check("service_detecte", IT.Service(port).ok())
        o = parcours_android(IT, ["--port", str(port)], "service")
        check("service_utilise", "(par le service Sav TV)" in o)
        # 4) raccourci réel -> page admin, carte en vue, recherche lancée (télés fictives), rien d'installé
        (TMP / "tvsetup" / "tvs.json").unlink(missing_ok=True)
        if not a.sans_fenetre:
            fenetre(pcdir, port)
    finally:
        srv.shutdown()
    ok = all(RES[k] for k in RES if isinstance(RES[k], bool))
    print(json.dumps(RES, ensure_ascii=False, indent=1))
    print("traces :", TMP)
    print("RESULTAT", "OK" if ok else "ECHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
