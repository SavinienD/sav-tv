"""Sav TV — fenêtre du PC (lancée par le raccourci du bureau, sous le compte de l'utilisateur).
Ouvre http://localhost:<port>/admin dans une fenêtre dédiée (Edge ou Chrome en mode « application »),
sinon dans le navigateur par défaut. Si le service ne répond pas, affiche une page d'aide locale.
Usage : pythonw savtv_window.py [--tele] [--port N] [--test-port N [--cache]]
  --tele       ouvre la carte « Installer Sav TV sur une télé » et lance la recherche (/admin/#tele)
  --port       port du serveur (défaut : config.json) ; --test-port : test automatique (port CDP, profil temporaire)."""
import json, os, subprocess, sys, tempfile, time, urllib.request, webbrowser

DATA = os.path.join(os.environ.get('ProgramData', r'C:\ProgramData'), 'SavTV')
OFFLINE = """<!doctype html><meta charset="utf-8"><title>Sav TV</title>
<body style="background:#0d0d12;color:#f4f4f7;font:17px Segoe UI,sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
<div style="max-width:560px"><h1>Sav TV ne répond pas</h1><p>Le service « Sav TV » démarre avec Windows. S'il vient d'être installé, patientez une minute puis
<a style="color:#0a84ff" href="http://localhost:%d/admin">réessayez</a>.</p><p>Sinon, redémarrez le PC. Si le problème continue, réinstallez Sav TV
(vos réglages sont gardés).</p></div><script>setInterval(function(){fetch("http://localhost:%d/ping").then(function(r){if(r.ok)location.href="http://localhost:%d/admin"})},3000)</script>"""


def port():
    try: return int(json.load(open(os.path.join(DATA, 'config.json'), encoding='utf-8')).get('port', 8899))
    except Exception: return 8899


def up(p):
    try: return urllib.request.urlopen('http://127.0.0.1:%d/ping' % p, timeout=2).read() == b'ok'
    except Exception: return False


def browser():
    cands = []
    for k in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA'):
        base = os.environ.get(k)
        if not base: continue
        cands += [os.path.join(base, 'Microsoft', 'Edge', 'Application', 'msedge.exe'), os.path.join(base, 'Google', 'Chrome', 'Application', 'chrome.exe'),
                  os.path.join(base, 'BraveSoftware', 'Brave-Browser', 'Application', 'brave.exe'), os.path.join(base, 'Chromium', 'Application', 'chrome.exe')]
    return next((c for c in cands if os.path.isfile(c)), None)


def offline_page(p):
    d = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'SavTV'); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, 'hors_ligne.html')
    open(f, 'w', encoding='utf-8').write(OFFLINE % (p, p, p))
    return 'file:///' + f.replace('\\', '/')


def main():
    a = sys.argv[1:]
    p = int(a[a.index('--port') + 1]) if '--port' in a else port()
    test = {'port': int(a[a.index('--test-port') + 1]), 'cache': '--cache' in a} if '--test-port' in a else None
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fenetre
    prof = tempfile.mkdtemp(prefix='savtv_fenetre_') if test else os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'SavTV', 'fenetre')
    page = '/admin/#tele' if '--tele' in a else '/admin/'
    fenetre.ouvrir('http://localhost:%d%s' % (p, page), prof, 'Sav TV', icone=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'admin', 'favicon.ico'),
                   attendre_url=lambda: up(p), test=test)


if __name__ == '__main__':
    main()
