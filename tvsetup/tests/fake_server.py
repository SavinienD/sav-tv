"""Petit serveur de test Sav TV (PAS le relais) : /ping, /version, /app/* (copie lecture seule
de tv-iptv), et des réponses JSON vides pour le reste. Port par défaut 8897 (jamais 8899/8898)."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from savtv_tvsetup.common import WEBAPP_SRC as APP  # noqa: E402  (SAVTV_WEBAPP_SRC ou emplacement par défaut)
CT = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".css": "text/css",
      ".png": "image/png", ".jpg": "image/jpeg", ".woff": "font/woff", ".svg": "image/svg+xml", ".json": "application/json"}


class H(BaseHTTPRequestHandler):
    hits = []

    def log_message(self, *a):
        pass

    def send(self, code, body=b"", ct="text/plain"):
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        H.hits.append(path)
        p = [x for x in path.split("/") if x]
        if p == ["ping"]:
            return self.send(200, b"ok")
        if p == ["version"]:
            return self.send(200, b'{"app":"test","api":1}', "application/json")
        if p and p[0] == "app":
            rel = "/".join(p[1:]) or "index.html"
            fp = (APP / rel).resolve()
            if APP.resolve() not in fp.parents or not fp.is_file() or any(x in ("tests", "android") for x in p):
                return self.send(404)
            return self.send(200, fp.read_bytes(), CT.get(fp.suffix.lower(), "application/octet-stream"))
        if path.endswith(".json"):
            return self.send(200, b"{}" if "home" in path or "top" in path else b"[]", "application/json")
        return self.send(404)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False      # Windows : sinon deux serveurs se partagent le port sans erreur

    def server_bind(self):           # pas de getfqdn() (résolution inverse parfois très lente ici)
        import socketserver
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def start(port=8897, host="127.0.0.1"):
    srv = Server((host, port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
