r"""Sav TV — lancement PORTABLE (« mode découverte ») : l'appli PC sans installation, sans service, sans droits admin.
Dossier : <racine>\app (Python embarqué, bin), <racine>\data (pc, tv-relais, tv-iptv, config.json, logs, jellyfin).
1. choisit un port libre (8875 à 8879) et le port Jellyfin (port + 10000) ; jamais 8899 ;
2. démarre Jellyfin (données à part) et le serveur Sav TV en mode portable (127.0.0.1 seulement, aucune action vers une télé) ;
3. ouvre la fenêtre Sav TV (fenetre.py : WebView2, sinon Edge, sinon Chrome) ;
4. quand la fenêtre est fermée : arrête tout (serveur, ffmpeg, Jellyfin).
Usage : pythonw savtv_portable.py [--stop] [--test-port N] [--cache]
  --stop       arrête une instance portable en cours (raccourci « Arrêter Sav TV »)
  --test-port  test automatique : port CDP de la fenêtre ; --cache : fenêtre invisible."""
import json, os, socket, subprocess, sys, threading, time, urllib.request

PCDIR = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(PCDIR); ROOT = os.path.dirname(DATA); APP = os.path.join(ROOT, 'app')
CFGF = os.path.join(DATA, 'config.json'); LOGD = os.path.join(DATA, 'logs'); LOGF = os.path.join(LOGD, 'portable.log')
PIDF = os.path.join(DATA, 'portable_pids.json')
PORTS = range(8875, 8880)
NOWIN = 0x08000000
sys.path.insert(0, PCDIR)


def log(*a):
    os.makedirs(LOGD, exist_ok=True)
    with open(LOGF, 'a', encoding='utf-8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(map(str, a)) + '\n')


def cfg_load():
    try: return json.load(open(CFGF, encoding='utf-8'))
    except Exception: return {}


def cfg_save(c):
    open(CFGF + '.tmp', 'w', encoding='utf-8').write(json.dumps(c, ensure_ascii=False, indent=1)); os.replace(CFGF + '.tmp', CFGF)


def is_savtv(p):
    """Un Sav TV PORTABLE répond déjà sur ce port (2e double-clic) : on rouvre seulement la fenêtre."""
    try:
        j = json.loads(urllib.request.urlopen('http://127.0.0.1:%d/savtv.json' % p, timeout=2).read())
        return j.get('app') == 'savtv' and bool(j.get('portable'))
    except Exception: return False


def free(p):
    """Personne n'écoute et 127.0.0.1:p est libre (sans écouter : pas de question du pare-feu)."""
    try: socket.create_connection(('127.0.0.1', p), 0.5).close(); return False
    except OSError: pass
    s = socket.socket()
    try: s.bind(('127.0.0.1', p)); return True
    except OSError: return False
    finally: s.close()


def up(p):
    try: return urllib.request.urlopen('http://127.0.0.1:%d/ping' % p, timeout=2).read() == b'ok'
    except Exception: return False


def jellyfin_dir():
    for d in (os.path.join(APP, 'jellyfin'), (cfg_load().get('jellyfin_dir') or '')):
        if d and os.path.isfile(os.path.join(d, 'jellyfin.exe')): return d
    return None


def network_xml(jport):
    import re
    p = os.path.join(DATA, 'jellyfin', 'data', 'config', 'network.xml'); os.makedirs(os.path.dirname(p), exist_ok=True)
    s = open(p, encoding='utf-8-sig').read() if os.path.isfile(p) else None
    if s and '<InternalHttpPort>%d<' % jport in s: return
    tpl = s or open(os.path.join(PCDIR, 'network.portable.xml'), encoding='utf-8').read()
    for tag in ('InternalHttpPort', 'PublicHttpPort'): tpl = re.sub(r'<%s>\d+</%s>' % (tag, tag), '<%s>%d</%s>' % (tag, jport, tag), tpl)
    open(p, 'w', encoding='utf-8').write(tpl)


def kill_tree(pid):
    subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True, creationflags=NOWIN, stdin=subprocess.DEVNULL)


def ours(pid):
    """Le processus <pid> appartient bien à CE Sav TV portable (ligne de commande ou exécutable sous ROOT)."""
    ps = "$p = Get-CimInstance Win32_Process -Filter 'ProcessId=%d'; if ($p) { $p.ExecutablePath + ' ' + $p.CommandLine }" % int(pid)
    r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, creationflags=NOWIN, stdin=subprocess.DEVNULL, timeout=60)
    s = (r.stdout or '').lower()
    return ROOT.lower() in s or (jellyfin_dir() or '?').lower() in s and DATA.lower() in s


def webview_orphans():
    """Processus WebView2 / Edge / Chrome restés sur le profil de fenêtre de Sav TV portable (ex. lanceur tué) : ils bloquent le profil (0x800700AA)."""
    prof = os.path.join(DATA, 'fenetre')
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedgewebview2.exe' or Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $_.ProcessId }" % prof)
    n = 0
    try: known = json.load(open(PIDF, encoding='utf-8')).get('webview') or []
    except Exception: known = []
    for pid in known:       # processus WebView2 notés pendant la session (leur ligne de commande peut devenir illisible à la fermeture)
        ps2 = "$p = Get-Process -Id %d -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -eq 'msedgewebview2') { Stop-Process -Id %d -Force; 'x' }" % (int(pid), int(pid))
        r = subprocess.run(['powershell', '-NoProfile', '-Command', ps2], capture_output=True, text=True, creationflags=NOWIN, stdin=subprocess.DEVNULL, timeout=60)
        n += 1 if 'x' in (r.stdout or '') else 0
    for _ in range(3):      # le processus principal de WebView2 met quelques secondes à s'éteindre après ses enfants
        r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, creationflags=NOWIN, stdin=subprocess.DEVNULL, timeout=60)
        k = len((r.stdout or '').split()); n += k
        if not k: break
        time.sleep(2)
    if n: log('fenêtres orphelines arrêtées :', n)


def alive(pid):
    try: return bool(pid) and ours(pid)
    except Exception: return False


def stop():
    try: pids = json.load(open(PIDF, encoding='utf-8'))
    except Exception: pids = {}
    n = 0
    for k in ('launcher', 'service', 'jellyfin'):
        pid = pids.get(k)
        if pid and pid != os.getpid() and ours(pid): kill_tree(pid); n += 1
    webview_orphans()
    try: os.remove(PIDF)
    except OSError: pass
    log('arrêt demandé (--stop) :', n, 'processus')


def main():
    if '--stop' in sys.argv: return stop()
    test = None
    if '--test-port' in sys.argv: test = {'port': int(sys.argv[sys.argv.index('--test-port') + 1]), 'cache': '--cache' in sys.argv}
    c = cfg_load()
    port = c.get('port') if c.get('port') in PORTS else 8875
    if not is_savtv(port):
        port = next((p for p in [port] + list(PORTS) if free(p)), None)
        if not port: log('aucun port libre entre 8875 et 8879'); sys.exit(2)
    jport = port + 10000
    c.update({'port': port, 'jellyfin_port': jport, 'portable': True, 'auto_update_tools': False, 'tv_mac': '', 'mdns_name': 'savtv-portable'})
    cfg_save(c)
    py = os.path.join(APP, 'python', 'python.exe')
    home = os.path.join(DATA, 'home')
    env = {k: v for k, v in os.environ.items() if not k.startswith(('SAVTV_', 'PYTHON'))}
    env.update({'SAVTV_DATA': DATA, 'SAVTV_HOME': APP, 'SAVTV_PORTABLE': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUNBUFFERED': '1',
                'APPDATA': os.path.join(home, 'AppData', 'Roaming'), 'LOCALAPPDATA': os.path.join(home, 'AppData', 'Local')})   # comme chez un nouvel utilisateur
    for d in (env['APPDATA'], env['LOCALAPPDATA']): os.makedirs(d, exist_ok=True)
    procs = {}
    owner = not up(port)
    svc_cmd = [py, '-X', 'utf8', os.path.join(PCDIR, 'savtv_service.py')]
    if owner:
        log('démarrage portable', ROOT, 'port', port, 'jellyfin', jport)
        try: prev = json.load(open(PIDF, encoding='utf-8')).get('launcher')
        except Exception: prev = None
        if not alive(prev): webview_orphans()
        jd = jellyfin_dir()
        if jd and free(jport):
            network_xml(jport); jdat = os.path.join(DATA, 'jellyfin')
            procs['jellyfin'] = subprocess.Popen([os.path.join(jd, 'jellyfin.exe'), '--service', '--datadir', os.path.join(jdat, 'data'), '--cachedir', os.path.join(jdat, 'cache'),
                                                  '--logdir', os.path.join(jdat, 'log'), '--webdir', os.path.join(jd, 'jellyfin-web'), '--ffmpeg', os.path.join(jd, 'ffmpeg.exe')],
                                                 cwd=jd, stdin=subprocess.DEVNULL, stdout=open(os.path.join(LOGD, 'jellyfin_out.log'), 'w'), stderr=subprocess.STDOUT, creationflags=NOWIN)
        else: log('Jellyfin non démarré (absent ou port pris)', jd, jport)
        procs['service'] = subprocess.Popen(svc_cmd, cwd=DATA, env=env, stdin=subprocess.DEVNULL, stdout=open(os.path.join(LOGD, 'service_out.log'), 'a'),
                                            stderr=subprocess.STDOUT, creationflags=NOWIN)
        json.dump({'launcher': os.getpid(), **{k: p.pid for k, p in procs.items()}, 'port': port}, open(PIDF, 'w'))
        import threading

        def garde():   # serveur tombé pendant que la fenêtre est ouverte : relance (5 fois au plus)
            n = 0
            while n < 5:
                time.sleep(3)
                p = procs.get('service')
                if p and p.poll() is not None and not procs.get('fin'):
                    n += 1; log('serveur arrêté (code %s), relance %d' % (p.returncode, n))
                    procs['service'] = subprocess.Popen(svc_cmd, cwd=DATA, env=env, stdin=subprocess.DEVNULL, stdout=open(os.path.join(LOGD, 'service_out.log'), 'a'),
                                                        stderr=subprocess.STDOUT, creationflags=NOWIN)
                    json.dump({'launcher': os.getpid(), **{k: q.pid for k, q in procs.items() if hasattr(q, 'pid')}, 'port': port}, open(PIDF, 'w'))
        threading.Thread(target=garde, daemon=True).start()
    import fenetre
    url = 'http://localhost:%d/admin/' % port
    if owner:
        def note_webview():
            time.sleep(15)
            prof = os.path.join(DATA, 'fenetre')
            ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedgewebview2.exe'\" | Where-Object { $_.CommandLine -like '*%s*' } | "
                  "ForEach-Object { $_.ProcessId }" % prof)
            try:
                r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, creationflags=NOWIN, stdin=subprocess.DEVNULL, timeout=60)
                d = json.load(open(PIDF, encoding='utf-8')); d['webview'] = [int(x) for x in (r.stdout or '').split() if x.isdigit()]
                json.dump(d, open(PIDF, 'w'))
            except Exception as e: log('pid webview', e)
        threading.Thread(target=note_webview, daemon=True).start()
    mode = fenetre.ouvrir(url, os.path.join(DATA, 'fenetre' if owner else 'fenetre2'), 'Sav TV',   # 2e fenêtre : profil à part (WebView2 refuse un profil déjà ouvert autrement) icone=os.path.join(PCDIR, 'admin', 'favicon.ico'),
                          attendre_url=(lambda: up(port)), test=test, log=log)
    log('fenêtre fermée (%s)' % mode, 'propriétaire' if owner else '(serveur déjà en marche)')
    if not owner: return
    if mode == 'navigateur':
        log('navigateur par défaut : serveur laissé en marche (raccourci « Arrêter Sav TV » pour arrêter)'); return
    procs['fin'] = True
    for k, p in list(procs.items()):
        if hasattr(p, 'pid'): kill_tree(p.pid)
    time.sleep(5); webview_orphans()      # processus WebView2 qui traînent après la fermeture (vu le 08/12 : 2 restaient)
    try: os.remove(PIDF)
    except OSError: pass
    log('arrêté')


if __name__ == '__main__':
    try: main()
    except Exception as e:
        import traceback; log('ERREUR', repr(e), traceback.format_exc())
