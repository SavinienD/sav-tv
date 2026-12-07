"""Test du lanceur dans Chrome headless (sans télé) : compare l'appli chargée directement
depuis le serveur de test (A) et via le lanceur file:// (B), avec la fausse API Tizen.
Usage : python tests/test_boot.py [--port 8897] [--shots DIR]
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
import websocket

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import fake_server  # noqa: E402
from savtv_tvsetup import appbuild, common  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
FAKE_TZ = common.WEBAPP_SRC / "tests" / "e2e" / "fake_tizen.js"


class Tab:
    def __init__(self, w=1920, h=1080):
        s = socket.socket(); s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]; s.close()
        self.profile = tempfile.mkdtemp(prefix="savtv-boot-")
        self.proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={self.port}",
                                      "--user-data-dir=" + self.profile, f"--window-size={w},{h}", "--hide-scrollbars",
                                      "--no-first-run", "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required",
                                      "--disable-background-networking", "--disable-component-update", "--disable-sync",
                                      "--disable-domain-reliability", "--no-pings", "--no-proxy-server",
                                      "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost",
                                      "about:blank"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tabs = None
        for _ in range(240):
            try:
                import http.client
                hc = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
                hc.request("GET", "/json")
                tabs = json.loads(hc.getresponse().read()); hc.close(); break
            except Exception:
                time.sleep(0.5)
        if not tabs:
            self.close(); raise RuntimeError("Chrome headless injoignable")
        pg = [t for t in tabs if t["type"] == "page"][0]
        self.ws = websocket.create_connection(pg["webSocketDebuggerUrl"], timeout=60)
        self.id = 0; self.events = []
        for m in ("Runtime.enable", "Log.enable", "Page.enable"):
            self.call(m)
        self.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)

    def call(self, method, **params):
        self.id += 1
        self.ws.send(json.dumps({"id": self.id, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.id:
                return m.get("result", m)
            if "method" in m:
                self.events.append(m)

    def eval(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(str(r["exceptionDetails"])[:300])
        return r.get("result", {}).get("value")

    def wait(self, expr, timeout=40):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if self.eval(expr):
                    return True
            except RuntimeError:
                pass
            time.sleep(0.4)
        return False

    def key(self, code):
        for t in ("rawKeyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", type=t, windowsVirtualKeyCode=code, nativeVirtualKeyCode=code)

    def errors(self):
        out = []
        for e in self.events:
            p = e.get("params", {})
            if e["method"] == "Runtime.exceptionThrown":
                out.append(p["exceptionDetails"].get("exception", {}).get("description", str(p["exceptionDetails"]))[:300])
            elif e["method"] == "Runtime.consoleAPICalled" and p["type"] == "error":
                out.append(" ".join(str(a.get("value", a.get("description", ""))) for a in p["args"])[:300])
        return out

    def logs(self):
        return [" ".join(str(a.get("value", "")) for a in e["params"]["args"])[:200] for e in self.events
                if e["method"] == "Runtime.consoleAPICalled"]

    def shot(self, path):
        import base64
        d = self.call("Page.captureScreenshot", format="png")["data"]
        Path(path).write_bytes(base64.b64decode(d))

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        shutil.rmtree(self.profile, ignore_errors=True)


INFO = ("JSON.stringify({atv:!!(window.ATV&&ATV.on),rl:window.UI&&UI.RL,boot:!!document.getElementById('svb'),"
        "base:(document.querySelector('base')||{}).href||'',tz:!!window.tizen,"
        "reg:Object.keys((window.__tz||{}).registered||{}).length,ls:localStorage.getItem('savtv_server'),"
        "st:(document.getElementById('svb_st')||{}).textContent||'',href:location.href.slice(0,80)})")


def run(url, pre_scripts, wait_expr, t=40, shot=None, after=None):
    print("cas", url[-60:], flush=True)
    tab = Tab()
    print("  chrome prêt", flush=True)
    try:
        for s in pre_scripts:
            tab.call("Page.addScriptToEvaluateOnNewDocument", source=s)
        tab.call("Page.navigate", url=url)
        ok = tab.wait(wait_expr, t)
        time.sleep(1.5)
        extra = after(tab) if after else None
        info = json.loads(tab.eval(INFO))
        if shot:
            tab.shot(shot)
        return {"ok": ok, "info": info, "errors": tab.errors(), "logs": tab.logs()[-8:], "extra": extra}
    finally:
        tab.close()


def main():
    import faulthandler
    faulthandler.dump_traceback_later(int(os.environ.get("SAVTV_TB_DUMP", "0")) or 10**6, repeat=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0, help="0 = port libre")
    ap.add_argument("--shots", default=str(ROOT / "build" / "test_boot"))
    ap.add_argument("--only", default="", help="ex. A,B,E")
    a = ap.parse_args()
    only = set(a.only.upper().split(",")) if a.only else set("ABCDE")
    if not a.port:
        s = socket.socket(); s.bind(("127.0.0.1", 0)); a.port = s.getsockname()[1]; s.close()
    assert a.port not in (8899, 8898)
    shots = Path(a.shots); shots.mkdir(parents=True, exist_ok=True)
    srv = fake_server.start(a.port)
    print("serveur de test prêt", flush=True)
    tz = FAKE_TZ.read_text("utf-8") if FAKE_TZ.is_file() else ""
    res = {}
    # A : témoin, appli servie directement
    if "A" in only:
     res["A_direct"] = run(f"http://127.0.0.1:{a.port}/app/index.html", [tz], "window.ATV&&ATV.on", shot=shots / "A_direct.png")
    # B : lanceur avec l'adresse gravée
    if "B" in only:
     st = appbuild.stage(ROOT / "build" / "_stage_B", f"http://127.0.0.1:{a.port}", "tizen")
     res["B_boot"] = run((st / "index.html").as_uri(), [tz], "window.ATV&&ATV.on", shot=shots / "B_boot.png")
    # C : lanceur avec une mauvaise adresse -> balayage 127.0.0.x : doit trouver 127.0.0.1
    if "C" in only:
     st = appbuild.stage(ROOT / "build" / "_stage_C", "http://127.0.0.250:9", "tizen")
     cfg = (st / "boot-config.js").read_text("utf-8").replace('"port": 8899', f'"port": {a.port}')
     (st / "boot-config.js").write_text(cfg, "utf-8")
     res["C_scan"] = run((st / "index.html").as_uri(), [tz], "window.ATV&&ATV.on", t=90)
    # D : serveur absent -> écran « Le PC ne répond pas » puis Retour = sortie
    def back(tab):
        tab.key(10009); time.sleep(0.5)
        return tab.eval("(window.__tz||{}).exited||0")
    if "D" in only:
     st = appbuild.stage(ROOT / "build" / "_stage_D", "http://127.0.0.1:9", "tizen")
     (st / "boot-config.js").write_text((st / "boot-config.js").read_text("utf-8").replace('"port": 8899', '"port": 9'), "utf-8")
     res["D_offline"] = run((st / "index.html").as_uri(), [tz.replace("'0':48", "'0':48") + ";window.__SAVTV_T=1"],
                           "(document.getElementById('svb_st')||{}).textContent=='Le PC Sav TV ne répond pas'", t=120,
                           shot=shots / "D_offline.png", after=back)
    # E : lanceur webOS (sans API tizen) : l'adaptateur doit traduire RETOUR 461 -> 10009 pour l'appli
    def webos_keys(tab):
        tab.eval("window.__k=[];document.addEventListener('keydown',function(e){window.__k.push(e.keyCode)},false);1")
        tab.key(461); time.sleep(0.6)
        ex_root = tab.eval("window.__exit||0")
        tab.key(40); time.sleep(0.5); tab.key(461); time.sleep(0.6)
        return tab.eval("JSON.stringify({keys:window.__k,exit_root:" + str(ex_root) + ",exit:window.__exit||0,"
                        "shim:!!window.SAVTV_SHIM&&window.SAVTV_PLATFORM,tz:typeof tizen})")
    if "E" in only:
     st = appbuild.stage(ROOT / "build" / "_stage_E", f"http://127.0.0.1:{a.port}", "webos")
     spy = "window.webOS={platformBack:function(){window.__exit=(window.__exit||0)+1}};"
     res["E_webos"] = run((st / "index.html").as_uri(), [spy], "window.ATV&&ATV.on", shot=shots / "E_webos.png", after=webos_keys)
    srv.shutdown()
    out = shots / "result.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")
    ok = all(v["ok"] for v in res.values())
    if "A_direct" in res and "B_boot" in res:
        ok = ok and not res["B_boot"]["info"]["boot"] and res["B_boot"]["info"]["reg"] >= res["A_direct"]["info"]["reg"] \
            and len(res["B_boot"]["errors"]) <= len(res["A_direct"]["errors"])
    if "D_offline" in res:
        ok = ok and res["D_offline"]["extra"] == 1
    if "E_webos" in res:
        ek = json.loads(res["E_webos"]["extra"] or "{}")
        # RETOUR 461 : hors racine -> 10009 pour l'appli ; à la racine -> sortie webOS (les deux doivent arriver)
        ok = ok and 10009 in ek.get("keys", []) and 461 not in ek.get("keys", []) and ek.get("exit", 0) >= 1 \
            and not res["E_webos"]["errors"]
    print(json.dumps({k: {"ok": v["ok"], "info": v["info"], "n_err": len(v["errors"]), "extra": v["extra"]} for k, v in res.items()}, ensure_ascii=False, indent=1))
    print("RESULTAT", "OK" if ok else "ECHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
