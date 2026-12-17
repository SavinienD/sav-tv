"""python -m savtv_update [statut|verifier|appliquer|retour|tache|page] [--data D] [--home H] [--force] [--port 8891]

appliquer : vérifie la dernière Release et l'installe (lancé par la tâche planifiée SYSTEM « SavTV-maj »).
tache     : crée la tâche planifiée SYSTEM « SavTV-maj-auto » (installeur).
page      : petite page locale http://127.0.0.1:8891/ avec le bouton « Mettre à jour » (si la page du PC ne l'a pas).
"""
import json, os, socketserver, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import savtv_update as su

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Sav TV : mises à jour</title>
<style>
body{margin:0;font:16px/1.45 "Segoe UI",system-ui,sans-serif;background:#101014;color:#f2f2f5}
main{max-width:620px;margin:48px auto;padding:0 24px}
h1{font-size:26px;margin:0 0 4px}.sub{color:#9a9aa8;margin:0 0 28px}
.card{background:#1b1b22;border-radius:14px;padding:20px 22px;margin-bottom:16px}
.row{display:flex;justify-content:space-between;gap:16px;padding:6px 0}.row span:first-child{color:#9a9aa8}
button{font:600 17px "Segoe UI",sans-serif;background:#fff;color:#101014;border:0;border-radius:10px;padding:12px 26px;cursor:pointer}
button:disabled{opacity:.45;cursor:default}#msg{margin-left:14px;color:#c8c8d2}
pre{white-space:pre-wrap;font:12.5px Consolas,monospace;color:#b4b4c0;margin:0;max-height:220px;overflow:auto}
</style></head><body><main>
<h1>Sav TV</h1><p class="sub">Mises à jour automatiques : au démarrage du PC puis toutes les heures, jamais pendant un film.</p>
<div class="card"><div class="row"><span>Version installée</span><b id="cur">…</b></div>
<div class="row"><span>Dernière version publiée</span><b id="lat">…</b></div>
<div class="row"><span>Dernière vérification</span><span id="chk">…</span></div>
<div class="row"><span>Télés</span><span id="tv">…</span></div></div>
<div class="card"><button id="b" onclick="go()">Mettre à jour</button><span id="msg"></span></div>
<div class="card"><pre id="log"></pre></div>
</main><script>
var M='';function $(i){return document.getElementById(i)}
function show(s){$('cur').textContent=s.version||'?';$('lat').textContent=s.derniere||'?';
 $('chk').textContent=s.verifie||'jamais';$('tv').textContent=s.teles||'rien à signaler';
 $('log').textContent=(s.journal||[]).join('\\n');$('b').disabled=!!s.occupe;
 $('msg').textContent=s.occupe?'En cours : '+s.occupe+'…':(M||s.attente||'')}
function st(){fetch('statut').then(function(r){return r.json()}).then(show)}
function go(){$('b').disabled=true;M='Vérification…';$('msg').textContent=M;
 fetch('maj',{method:'POST'}).then(function(r){return r.json()}).then(function(r){M=r.message||'';st()})}
st();setInterval(st,2000)
</script></body></html>"""


def serve(port, request=su.request, status=su.status):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def send(self, code, body, ctype):
            b = body.encode('utf-8') if isinstance(body, str) else body
            self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(b)))
            self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(b)

        def do_GET(self):
            if self.path in ('/', '/index.html'): return self.send(200, PAGE, 'text/html; charset=utf-8')
            if self.path == '/statut': return self.send(200, json.dumps(status(), ensure_ascii=False), 'application/json; charset=utf-8')
            self.send(404, 'introuvable', 'text/plain; charset=utf-8')

        def do_POST(self):
            if self.path != '/maj': return self.send(404, '', 'text/plain')
            if self.headers.get('Origin') not in (None, 'http://127.0.0.1:%d' % port, 'http://localhost:%d' % port): return self.send(403, '', 'text/plain')
            self.send(200, json.dumps(request(), ensure_ascii=False), 'application/json; charset=utf-8')

    class Srv(ThreadingHTTPServer):
        def server_bind(self):   # sans getfqdn (lent si le DNS rame)
            socketserver.TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]

    Srv(('127.0.0.1', port), H).serve_forever()


def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


def main(argv):
    cmd = argv[0] if argv else 'statut'
    data = opt(argv, '--data', os.environ.get('SAVTV_DATA') or os.path.join(os.environ.get('ProgramData', r'C:\ProgramData'), 'SavTV'))
    home = opt(argv, '--home', os.environ.get('SAVTV_HOME') or os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), 'Sav TV'))
    try: port = int(json.load(open(os.path.join(data, 'config.json'), encoding='utf-8')).get('port', 8899))
    except (OSError, ValueError): port = 8899
    u = su.Updater(data, home, su.Service(home, port), log=None if cmd in ('page', 'statut') else print, port=port)
    if cmd == 'statut': print(json.dumps(su.status(u), ensure_ascii=False, indent=1)); return 0
    if cmd == 'verifier':
        m = u.latest(); print(json.dumps({'installee': u.current(), 'publiee': m['version'], 'nouvelle': u.wanted(m)}, ensure_ascii=False)); return 0
    if cmd == 'appliquer':
        u.boot_check()
        r = u.run_auto(force='--force' in argv); u.log('résultat', r.get('etat'), r.get('message', ''))
        if su.task_due(u): su._ensure_task(u, data, home)   # tâche d'une ancienne version (1 fois/jour) : réécrite
        return 0 if r['etat'] in ('a_jour', 'mis_a_jour', 'reporte') else 1
    if cmd == 'retour':
        if not os.path.isdir(os.path.join(u.dl, 'backup')): print('pas de sauvegarde'); return 1
        return 0 if u.rollback_light(u.current(), u.state().get('previous')) else 1
    if cmd == 'tache':
        su.install_task(data, home); u.save(tache=su.TASK_VER); print('tâche SavTV-maj-auto installée'); return 0
    if cmd == 'page':
        su._CTX.update(u=u, data=data, home=home)
        serve(int(opt(argv, '--port', '8891'))); return 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
