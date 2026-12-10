"""Sav TV — routes du PC ajoutées au relais : page /admin (127.0.0.1 seulement), API /api/pc/*, identité publique /savtv.json et /savtv.xml.
Extensions des autres modules (comptes, télés, mises à jour) : un fichier pc/plugins/<nom>.py qui définit
    handle(req) -> (code_http, objet_json)     req = {'method', 'parts', 'query', 'body', 'client', 'ctx'}
est servi sous /api/pc/<nom>/... (local seulement) ; INFO = {'titre': ..., 'ordre': n} facultatif."""
import http.server, importlib, json, os, re, socket, string, sys, threading, time, urllib.parse

C = {}
STATUS = {'jellyfin': {'ok': False, 'etape': 'démarrage'}, 'start': time.time()}
SEEN = {}          # ip -> {first, last, ua, n}
LOCAL = ('127.0.0.1', '::1', '::ffff:127.0.0.1')
STATIC = {'.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
          '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.json': 'application/json', '.pdf': 'application/pdf'}


# Routes qui pilotent une télé (Samsung : SmartThings, touches, applis, veille) : seulement depuis une télé du réseau, jamais depuis le PC
# lui-même (« Regarder sur ce PC » ne doit pas allumer/éteindre la télé du salon), et jamais en mode portable.
TV_CONTROL = ('st', 'key', 'launch', 'sleep')
PORTABLE_MSG = ('Mode découverte : Sav TV tourne ici sans installation, sans lien avec la télé. '
                'La recherche et l\'installation sur une télé, les mises à jour et la veille se règlent dans le Sav TV installé.')


def portable(): return bool(C.get('cfg', {}).get('portable'))


_UPD = {}


def portable_update():
    """Mode découverte : état des mises à jour + vérification en LECTURE seule (manifest de la dernière Release publique),
    sans savtv_update.setup() (qui créerait la tâche planifiée) et sans rien installer."""
    import savtv_update as su
    port = int(C['cfg']['port'])
    u = _UPD.get('u')
    if not u: u = _UPD['u'] = su.Updater(C['data'], C['home'], su.Service(C['home'], port), log=lambda *a: log('maj', *a), port=port)
    if time.time() - u.state().get('last_check', 0) > 6 * 3600 and not _UPD.get('busy'):
        _UPD['busy'] = 1

        def peek():
            try: u.latest()
            except Exception as e: log('maj : vérification impossible', repr(e)[:200])
            finally: _UPD['busy'] = 0
        threading.Thread(target=peek, daemon=True).start()
    st = su.status(u)
    st['journal'] = ['Mode découverte : vérification seulement ; les mises à jour s\'installent dans le Sav TV installé.'] + (st.get('journal') or [])
    return st


def init(**k):
    C.update(k)
    import jfsetup
    jfsetup.CTX.update(url='http://127.0.0.1:%d' % int(k['cfg'].get('jellyfin_port', 18096)), data=k['data'], relais=k['relais'], log=k['log'])
    try: SEEN.update(json.load(open(os.path.join(k['data'], 'tvs_seen.json'), encoding='utf-8')))
    except Exception: pass
    threading.Thread(target=_seen_saver, daemon=True).start()
    threading.Thread(target=_start_plugins, daemon=True, name='plugins').start()


def log(*a): C['log']('admin', *a)


def ctx():
    return {'data': C['data'], 'home': C['home'], 'relais': C['relais'], 'appweb': C['appweb'], 'port': int(C['cfg']['port']),
            'ip': os.environ.get('SAVTV_HOST'), 'log': C['log'], 'version': C.get('version')}


def _start_plugins():
    """Extensions qui ont un start(ctx) (tâches de fond, ex. entretien des télés LG) : appelé une fois, 20 s après le démarrage."""
    time.sleep(20)
    if portable(): log('mode portable : extensions sans tâche de fond'); return
    for p in plugins_info():
        try:
            mod = plugin(p['name'])
            if mod and hasattr(mod, 'start'): mod.start(ctx()); log('extension démarrée', p['name'])
        except Exception as e: log('extension', p['name'], 'start en erreur', repr(e))


def _seen_saver():
    last = None
    while True:
        time.sleep(60)
        s = json.dumps(SEEN, ensure_ascii=False)
        if s != last:
            try:
                p = os.path.join(C['data'], 'tvs_seen.json'); open(p + '.tmp', 'w', encoding='utf-8').write(s); os.replace(p + '.tmp', p); last = s
            except OSError: pass


def jellyfin_boot():
    import jfsetup
    for i in range(200):
        try:
            STATUS['jellyfin'] = jfsetup.setup()
            if STATUS['jellyfin'].get('ok'): log('jellyfin prêt', STATUS['jellyfin']); return
        except Exception as e: STATUS['jellyfin'] = {'ok': False, 'etape': 'erreur : %s' % e}
        log('jellyfin pas prêt', STATUS['jellyfin']); time.sleep(min(30, 5 + i * 5))


# ------------------------------------------------------------------ identité publique
def identity():
    import discovery
    ip = 'localhost' if portable() else (os.environ.get('SAVTV_HOST') or discovery.primary_ip())
    return {'app': 'savtv', 'name': 'Sav TV', 'pc': socket.gethostname(), 'version': C.get('version'), 'port': int(C['cfg']['port']),
            'url': 'http://%s:%d/app/index.html' % (ip, int(C['cfg']['port'])), 'mdns': '%s.local' % (C['cfg'].get('mdns_name') or 'savtv'),
            'portable': portable()}


# ------------------------------------------------------------------ dossiers (parcours côté serveur)
def _hidden(e):
    try: return bool(e.stat(follow_symlinks=False).st_file_attributes & 0x6)   # caché | système
    except (OSError, AttributeError): return False


VEXT = {'.mp4', '.mkv', '.avi', '.mov', '.m4v', '.wmv', '.mpg', '.mpeg', '.ts', '.webm', '.flv', '.3gp', '.vob', '.m2ts'}


def fs_list(path):
    if not path:
        places = []
        users = os.path.join(os.environ.get('SystemDrive', 'C:') + '\\', 'Users')
        try:
            for u in sorted(os.listdir(users)):
                if u.lower() in ('public', 'default', 'default user', 'all users', 'defaultapppool') or u.startswith('.'): continue
                for sub, lab in (('Videos', 'Vidéos'), ('Desktop', 'Bureau'), ('Downloads', 'Téléchargements'), ('OneDrive', 'OneDrive')):
                    p = os.path.join(users, u, sub)
                    if os.path.isdir(p): places.append({'name': '%s de %s' % (lab, u), 'path': p, 'kind': 'place'})
        except OSError: pass
        pv = os.path.join(users, 'Public', 'Videos')
        if os.path.isdir(pv): places.append({'name': 'Vidéos publiques', 'path': pv, 'kind': 'place'})
        drives = []
        try: dl = os.listdrives()
        except AttributeError: dl = ['%s:\\' % d for d in string.ascii_uppercase if os.path.exists('%s:\\' % d)]
        for d in dl:
            try:
                import shutil
                u = shutil.disk_usage(d); drives.append({'name': 'Disque %s' % d[:2], 'path': d, 'kind': 'drive', 'free_go': round(u.free / 1e9), 'total_go': round(u.total / 1e9)})
            except OSError: drives.append({'name': 'Lecteur %s' % d[:2], 'path': d, 'kind': 'drive'})
        return {'path': '', 'parent': None, 'dirs': places + drives, 'videos': 0}
    path = os.path.normpath(path)
    if not os.path.isdir(path): raise ValueError('dossier introuvable')
    dirs = []; vids = 0
    with os.scandir(path) as it:
        for i, e in enumerate(it):
            if i > 5000: break
            if e.name.startswith(('$', '.')) or e.name in ('System Volume Information', 'Windows', 'ProgramData', 'Program Files', 'Program Files (x86)', 'Recovery'): continue
            try:
                if e.is_dir(follow_symlinks=False):
                    if not _hidden(e): dirs.append({'name': e.name, 'path': e.path, 'kind': 'dir'})
                elif os.path.splitext(e.name)[1].lower() in VEXT: vids += 1
            except OSError: pass
    dirs.sort(key=lambda d: d['name'].lower())
    par = os.path.dirname(path.rstrip('\\'))
    return {'path': path, 'parent': '' if (not par or par == path or len(path) <= 3) else par, 'dirs': dirs[:2000], 'videos': vids}


# ------------------------------------------------------------------ mise en veille du PC
def power_get():
    """Délai de mise en veille sur secteur / batterie (minutes, 0 = jamais) du mode d'alimentation actif."""
    import subprocess
    try:
        out = subprocess.run(['powercfg', '/query', 'SCHEME_CURRENT', 'SUB_SLEEP', 'STANDBYIDLE'], capture_output=True, text=True, timeout=20,
                             stdin=subprocess.DEVNULL, creationflags=0x08000000, encoding='oem', errors='replace').stdout
        hx = re.findall(r'0x([0-9a-fA-F]{8})', out)
        if len(hx) >= 2: return {'secteur_min': int(hx[-2], 16) // 60, 'batterie_min': int(hx[-1], 16) // 60}
    except Exception as e: log('powercfg', e)
    return {'secteur_min': None, 'batterie_min': None}


def power_never():
    import subprocess
    for a in (['/change', 'standby-timeout-ac', '0'], ['/change', 'hibernate-timeout-ac', '0']):
        subprocess.run(['powercfg'] + a, capture_output=True, timeout=20, stdin=subprocess.DEVNULL, creationflags=0x08000000)
    log('veille sur secteur désactivée depuis la page admin')
    return power_get()


# ------------------------------------------------------------------ état
def _tool_versions():
    out = {}
    for mod, name in (('yt_dlp.version', 'yt-dlp'), ('streamlink', 'streamlink')):
        try:
            m = importlib.import_module(mod); out[name] = getattr(m, '__version__', None) or getattr(m, 'RELEASE_GIT_HEAD', None)
        except Exception: out[name] = None
    return out


def status():
    import discovery
    ident = identity(); port = int(C['cfg']['port'])
    ips = discovery.local_ips()
    tvs = sorted(({'ip': ip, **v} for ip, v in SEEN.items()), key=lambda x: -x.get('last', 0))
    jf = dict(STATUS['jellyfin'])
    if jf.get('ok'):
        import jfsetup
        jf['counts'] = jfsetup.counts()
    return {'version': C.get('version'), 'pc': socket.gethostname(), 'ip': os.environ.get('SAVTV_HOST'), 'ips': ips, 'port': port,
            'url_tv': ident['url'], 'urls': ['http://%s:%d' % (i, port) for i in ips], 'mdns': ident['mdns'], 'mdns_stats': discovery.STATE['stats'],
            'uptime_s': int(time.time() - STATUS['start']), 'jellyfin': jf, 'tvs': tvs[:20], 'outils': _tool_versions(),
            'plugins': plugins_info(), 'data': C['data'], 'portable': portable()}


# ------------------------------------------------------------------ extensions
_PLUG = {}


def plugin(name):
    if not re.fullmatch(r'[a-z][a-z0-9_]{1,30}', name or ''): return None
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'plugins', name + '.py')
    if not os.path.isfile(p): return None
    m = os.path.getmtime(p)
    if name not in _PLUG or _PLUG[name][0] != m:
        import importlib.util
        spec = importlib.util.spec_from_file_location('savtv_plugin_' + name, p); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        _PLUG[name] = (m, mod); log('extension chargée', name)
    return _PLUG[name][1]


def plugins_info():
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'plugins'); out = []
    try:
        for f in sorted(os.listdir(d)):
            if f.endswith('.py') and not f.startswith('_'):
                n = f[:-3]
                try: mod = plugin(n); out.append({'name': n, **(getattr(mod, 'INFO', None) or {})})
                except Exception as e: out.append({'name': n, 'erreur': str(e)[:200]})
    except OSError: pass
    return out


# ------------------------------------------------------------------ HTTP
def _local_ok(h):
    if h.client_address[0] not in LOCAL: return False
    host = (h.headers.get('Host') or '').lower()
    hn = host.rsplit(':', 1)[0] if not host.startswith('[') else host.split(']')[0] + ']'
    return hn in ('localhost', '127.0.0.1', '[::1]', '')     # anti « DNS rebinding »


def _send(h, code, obj=None, raw=None, ctype='application/json; charset=utf-8', cors=False):
    body = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode()
    try:
        h.send_response(code); h.send_header('Content-Type', ctype); h.send_header('Content-Length', str(len(body)))
        h.send_header('Cache-Control', 'no-store')
        if cors: h.send_header('Access-Control-Allow-Origin', '*')
        else: h.send_header('X-Frame-Options', 'DENY'); h.send_header('Referrer-Policy', 'no-referrer')
        h.end_headers(); h.wfile.write(body)
    except (ConnectionError, OSError): pass


def route(h, method):
    """True si la requête a été traitée ici (sinon le relais s'en charge)."""
    path, _, q = h.path.partition('?')
    ip = h.client_address[0]
    if ip not in LOCAL:
        C['act']['lan'] = time.time()
        if path.startswith('/app/') or path in ('/home.json', '/chaines.json', '/ping'):
            s = SEEN.setdefault(ip, {'first': time.time(), 'n': 0}); s['last'] = time.time(); s['n'] = s.get('n', 0) + 1
            ua = h.headers.get('User-Agent') or ''
            if ua: s['ua'] = ua[:160]
    seg0 = path.strip('/').split('/')[0]
    if seg0 in TV_CONTROL and (portable() or ip in LOCAL):
        _send(h, 403, {'err': PORTABLE_MSG if portable() else 'commande de télé refusée depuis le PC'}); return True
    if path == '/savtv.json': _send(h, 200, identity(), cors=True); return True
    if path == '/savtv.xml':
        import discovery
        _send(h, 200, raw=discovery.device_xml(discovery.ip_for(ip)), ctype='text/xml; charset=utf-8', cors=True); return True
    if not (path == '/admin' or path.startswith(('/admin/', '/api/pc/'))): return False
    if not _local_ok(h): _send(h, 403, {'err': 'page réservée au PC'}); return True
    if path == '/admin':                                   # liens relatifs de la page : il faut la barre finale
        try: h.send_response(302); h.send_header('Location', '/admin/'); h.send_header('Content-Length', '0'); h.end_headers()
        except (ConnectionError, OSError): pass
        return True
    if path == '/admin/': path = '/admin/index.html'
    if path.startswith('/admin/'):
        rel = path[len('/admin/'):]
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'admin')
        fp = os.path.normpath(os.path.join(root, urllib.parse.unquote(rel)))
        ext = os.path.splitext(fp)[1].lower()
        if not fp.startswith(root + os.sep) or not os.path.isfile(fp) or ext not in STATIC: _send(h, 404, {'err': 'introuvable'}); return True
        _send(h, 200, raw=open(fp, 'rb').read(), ctype=STATIC[ext]); return True
    parts = [urllib.parse.unquote(x) for x in path[len('/api/pc/'):].strip('/').split('/') if x]
    query = {k: v[0] for k, v in urllib.parse.parse_qs(q).items()}
    body = None
    if method == 'POST':
        if h.headers.get('X-SavTV-Admin') != '1': _send(h, 403, {'err': 'en-tête manquant'}); return True
        n = int(h.headers.get('Content-Length') or 0)
        if n > 1_000_000: _send(h, 413, {'err': 'trop gros'}); return True
        try: body = json.loads(h.rfile.read(n) or b'{}') if n else {}
        except ValueError: _send(h, 400, {'err': 'JSON invalide'}); return True
    try: code, obj = api(method, parts, query, body, ip)
    except ValueError as e: code, obj = 400, {'err': str(e)}
    except Exception as e:
        log('api err', method, parts, repr(e)); code, obj = 500, {'err': str(e)[:300]}
    _send(h, code, obj); return True


def api(method, parts, query, body, ip):
    import jfsetup
    p0 = parts[0] if parts else ''
    if p0 == 'status' and method == 'GET': return 200, status()
    if portable():
        if p0 in ('tv', 'update', 'power') and method == 'POST': return 403, {'err': PORTABLE_MSG}
        if p0 == 'update' and method == 'GET': return 200, portable_update()
    if p0 == 'fs' and method == 'GET': return 200, fs_list(query.get('path', ''))
    if p0 == 'power':
        if method == 'GET': return 200, power_get()
        if method == 'POST' and body.get('never'): return 200, power_never()
    if p0 == 'videos':
        if not STATUS['jellyfin'].get('ok'): return 503, {'err': 'Jellyfin démarre encore (%s)' % STATUS['jellyfin'].get('etape')}
        if method == 'GET': return 200, {'folders': jfsetup.folders(), 'counts': jfsetup.counts(), 'types': jfsetup.TYPES}
        if method == 'POST' and parts[1:] == ['add']: return 200, jfsetup.add_folder(body.get('path', ''), body.get('type', 'movies'))
        if method == 'POST' and parts[1:] == ['remove']: return 200, jfsetup.remove_folder(body.get('name', ''))
        if method == 'POST' and parts[1:] == ['scan']: return 200, jfsetup.scan()
    if p0 == 'logs' and method == 'GET':
        n = min(int(query.get('n', 80)), 400); out = {}
        for k, f in (('pc', os.path.join(C['data'], 'logs', 'savtv-pc.log')), ('relais', os.path.join(C['relais'], 'relay.log'))):
            try:
                with open(f, 'rb') as fh:
                    fh.seek(0, 2); sz = fh.tell(); fh.seek(max(0, sz - 200_000)); out[k] = fh.read().decode('utf-8', 'replace').splitlines()[-n:]
            except OSError: out[k] = []
        return 200, out
    if p0 == 'settings':
        if method == 'GET': return 200, {k: C['cfg'].get(k) for k in ('port', 'mdns_name', 'auto_update_tools', 'pc_name')}
        if method == 'POST':
            c = C['load_cfg']()
            for k in ('auto_update_tools', 'pc_name'):
                if k in body: c[k] = body[k]
            C['save_cfg'](c); C['cfg'].update(c); return 200, {'ok': True}
    mod = plugin(p0)
    if mod and portable() and hasattr(mod, '_ensure_daily'): mod._ensure_daily = lambda *a, **k: None   # pas d'entretien des télés LG
    if mod:
        return mod.handle({'method': method, 'parts': parts[1:], 'query': query, 'body': body, 'client': ip, 'ctx': ctx()})
    return 404, {'err': 'route inconnue'}


def make_handler(base):
    class PCHandler(base):
        def do_GET(self):
            if route(self, 'GET'): return
            return base.do_GET(self)

        def do_HEAD(self):
            if hasattr(base, 'do_HEAD'): return base.do_HEAD(self)
            self.send_response(405); self.end_headers()

        def do_POST(self):
            if route(self, 'POST'): return
            if hasattr(base, 'do_POST'): return base.do_POST(self)
            _send(self, 405, {'err': 'méthode non permise'})

        def do_OPTIONS(self):
            if hasattr(base, 'do_OPTIONS'): return base.do_OPTIONS(self)
            _send(self, 204, raw=b'', cors=not self.path.startswith(('/api/pc/', '/admin')))
    PCHandler.__name__ = base.__name__
    return PCHandler


BIND = {'host': None}


class PCServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, addr, handler, *a, **k):
        if BIND['host']: addr = (BIND['host'], addr[1])        # mode portable : jamais joignable depuis le réseau
        super().__init__(addr, make_handler(handler), *a, **k)

    def server_bind(self):
        if os.name == 'nt' and hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)   # jamais deux relais sur le même port
        super().server_bind()


def patch_http_server(host=None):
    BIND['host'] = host
    http.server.ThreadingHTTPServer = PCServer
