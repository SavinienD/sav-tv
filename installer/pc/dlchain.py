r"""Sav TV — chaîne de téléchargement native (sans Docker) : Radarr (films), Sonarr (séries), Prowlarr (sources), qBittorrent.

Disposition : programmes dans <HOME>\dl\{radarr,sonarr,prowlarr,qbittorrent,service} (installeur, case « Téléchargements »),
données dans <DATA>\dl\{radarr,sonarr,prowlarr,qbittorrent,downloads}, état dans <DATA>\dl\state.json (clés : SYSTEM et administrateurs),
clés pour l'appli dans <DATA>\tv-relais\dl_keys.json (lu par l'appli Sav TV et le relais ; jamais dans le dépôt).
Tout écoute sur 127.0.0.1 : ports 7878 / 8989 / 9696 / 8085 par défaut, ou les suivants libres.

  python dlchain.py install   --data D --home H   (installeur, admin) ports, config.xml, qBittorrent.ini, services WinSW, démarrage
  python dlchain.py configure --data D --home H   configuration par API, idempotente et rejouable (aussi lancée par le service Sav TV)
  python dlchain.py repair    --data D --home H   install + configure (bouton « Réparer » de la page du serveur)
  python dlchain.py status    --data D --home H   état (OK / à réparer) en JSON
  python dlchain.py stop-qbt  --data D            arrêt propre de qBittorrent (appelé par WinSW)
  python dlchain.py uninstall --data D --home H   services arrêtés et retirés, règle de pare-feu retirée
Banc : --mode process (processus au lieu de services, qBittorrent sur un bureau invisible), --ports 17878,18989,19696,18085,
--jellyfin http://127.0.0.1:N, --media <dossier> (Films et Séries créés dessous si Jellyfin n'en a pas).

configure() : clés API lues/fixées dans les config.xml ; qBittorrent (WebUI 127.0.0.1, mot de passe aléatoire, catégories radarr/sonarr,
partage limité) ; Radarr/Sonarr : dossier racine = bibliothèque Films / Séries de Jellyfin (créées si absentes), client qBittorrent,
profil HD-1080p, renommage propre, connexion Jellyfin (rafraîchissement de la bibliothèque à chaque import) ; Prowlarr : Radarr + Sonarr
en fullSync, indexeurs publics sans compte (au moins 5), catégories propres à chaque indexeur ajoutées à la synchronisation
(sans elles Sonarr rejette tout : « no results in the configured categories », vu le 10/12)."""
import argparse, base64, hashlib, http.cookiejar as cookiejar, json, os, re, secrets, socket, subprocess, sys, threading, time
import urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

PCDIR = os.path.dirname(os.path.abspath(__file__))
if PCDIR not in sys.path: sys.path.insert(0, PCDIR)
NOWIN = 0x08000000
APPS = {
    'qbittorrent': {'port': 8085, 'exe': ('qbittorrent', 'qbittorrent.exe'), 'svc': 'SavTVqBittorrent', 'name': 'qBittorrent'},
    'prowlarr': {'port': 9696, 'exe': ('prowlarr', 'Prowlarr.Console.exe'), 'svc': 'SavTVProwlarr', 'name': 'Prowlarr', 'api': 'v1'},
    'radarr': {'port': 7878, 'exe': ('radarr', 'Radarr.Console.exe'), 'svc': 'SavTVRadarr', 'name': 'Radarr', 'api': 'v3'},
    'sonarr': {'port': 8989, 'exe': ('sonarr', 'Sonarr.Console.exe'), 'svc': 'SavTVSonarr', 'name': 'Sonarr', 'api': 'v3'},
}
ARRS = ('prowlarr', 'radarr', 'sonarr')
# indexeurs publics sans compte (définitions Prowlarr) : on garde ceux qui répondent au test, au moins MIN_INDEXERS
INDEXERS = [('yts', 'YTS'), ('thepiratebay', 'The Pirate Bay'), ('limetorrents', 'LimeTorrents'), ('torrent9', 'Torrent9'), ('1337x', '1337x')]
EXTRA_INDEXERS = [('knaben', 'Knaben'), ('internetarchive', 'Internet Archive'), ('kickasstorrents-to', 'kickasstorrents'), ('eztv', 'EZTV'),
                  ('torrentproject2', 'TorrentProject2'), ('magnetdownload', 'MagnetDownload'), ('uindex', 'Uindex'), ('world-torrent', 'World-torrent'),
                  ('kickasstorrents-ws', 'kickasstorrents.ws'), ('extratorrent-st', 'ExtraTorrent.st'), ('torrentdownloads', 'TorrentDownloads')]
TARGET_INDEXERS = 8      # au-delà, les recherches deviennent lentes
MIN_INDEXERS = 5
MOVIE_STD = [2000, 2010, 2020, 2030, 2040, 2045, 2050, 2060, 2070, 2080, 2090]
TV_STD = [5000, 5010, 5020, 5030, 5040, 5045, 5050, 5060, 5080, 5090]
ANIME_STD = [5070]
PROFILE = 'HD-1080p'
QBT_USER = 'savtv'
NAMES = {'client': 'Sav TV qBittorrent', 'jellyfin': 'Sav TV Jellyfin', 'scan': 'Sav TV Jellyfin (scan)'}
LOCK = threading.RLock()   # réentrant : _qbt_reset() est appelé pendant configure()


class ApiError(Exception):
    def __init__(self, code, msg): super().__init__('%s %s' % (code, msg)); self.code = code; self.msg = msg


class AuthError(ApiError):
    """qBittorrent refuse la connexion (mot de passe) ou a banni 127.0.0.1."""


_OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # jamais de proxy système pour 127.0.0.1


def call(url, body=None, method=None, headers=None, timeout=30, opener=None, form=False):
    data = None; h = dict(headers or {})
    if body is not None:
        if form: data = urllib.parse.urlencode(body).encode(); h.setdefault('Content-Type', 'application/x-www-form-urlencoded')
        else: data = json.dumps(body).encode(); h.setdefault('Content-Type', 'application/json')
    rq = urllib.request.Request(url, data=data, method=method or ('POST' if data is not None else 'GET'), headers=h)
    try:
        with (opener or _OPEN).open(rq, timeout=timeout) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        try: msg = e.read().decode('utf-8', 'replace')
        except Exception: msg = ''
        raise ApiError(e.code, msg[:600]) from None
    s = b.decode('utf-8', 'replace').strip()
    if s[:1] in ('{', '['): return json.loads(s)
    return s


def port_open(port, host='127.0.0.1', t=0.6):
    s = socket.socket(); s.settimeout(t)
    try: return s.connect_ex((host, port)) == 0
    except OSError: return False
    finally: s.close()


def port_free(port):
    if port_open(port): return False
    s = socket.socket()
    try:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'): s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(('127.0.0.1', port)); return True
    except OSError: return False
    finally: s.close()


def pbkdf2(password):
    """Mot de passe de la WebUI au format de qBittorrent (PBKDF2-HMAC-SHA512, 100 000 tours, sel 16 o, clé 64 o)."""
    salt = os.urandom(16); dk = hashlib.pbkdf2_hmac('sha512', password.encode(), salt, 100000, 64)
    return '@ByteArray(%s:%s)' % (base64.b64encode(salt).decode(), base64.b64encode(dk).decode())


def ini_set(path, values):
    """Modifie un INI de QSettings (qBittorrent.ini) sans toucher au reste. values = {section: {clé: valeur}}."""
    lines = open(path, encoding='utf-8').read().splitlines() if os.path.isfile(path) else []
    for sec, kv in values.items():
        head = '[%s]' % sec
        if head not in lines: lines += ([''] if lines else []) + [head]
        i = lines.index(head); j = i + 1
        while j < len(lines) and not lines[j].startswith('['): j += 1
        for k, v in kv.items():
            row = '%s=%s' % (k, v)
            hit = next((n for n in range(i + 1, j) if lines[n].split('=', 1)[0] == k), None)
            if hit is None: lines.insert(j, row); j += 1
            else: lines[hit] = row
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\r\n') as f: f.write('\n'.join(lines) + '\n')
    os.replace(tmp, path)


def ini_ok(path, password):
    """qBittorrent.ini déjà conforme : accès local sans mot de passe ET hachage du mot de passe de l'état (toutes les copies)."""
    try: s = open(path, encoding='utf-8').read()
    except OSError: return False
    hs = re.findall(r'Password_PBKDF2="?@ByteArray\(([^:]+):([^)]+)\)', s)
    if not hs or re.search(r'(?mi)^(?:WebUI\\)?LocalHostAuth=true', s): return False
    try:
        return all(hashlib.pbkdf2_hmac('sha512', password.encode(), base64.b64decode(a), 100000, 64) == base64.b64decode(b) for a, b in hs)
    except ValueError: return False


def xml_set(path, values):
    """config.xml de Radarr / Sonarr / Prowlarr : valeurs posées, ApiKey gardée si elle existe. Retourne le dict final."""
    root = ET.Element('Config')
    if os.path.isfile(path):
        try: root = ET.parse(path).getroot()
        except ET.ParseError: pass
    for k, v in values.items():
        el = root.find(k)
        if el is None: el = ET.SubElement(root, k)
        if k == 'ApiKey' and (el.text or '').strip() and re.fullmatch(r'[0-9a-f]{32}', el.text.strip()): continue
        el.text = str(v)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ET.indent(root, '  '); tmp = path + '.tmp'
    ET.ElementTree(root).write(tmp, encoding='utf-8', xml_declaration=False); os.replace(tmp, path)
    return {c.tag: (c.text or '') for c in root}


def private(path):
    """Lisible seulement par SYSTEM et les administrateurs (état avec le mot de passe de qBittorrent et les clés)."""
    if os.name != 'nt': return
    try:
        import jfsetup; jfsetup.private(path)
    except Exception: pass


def fields(obj, **kv):
    for f in obj.get('fields') or []:
        if f.get('name') in kv: f['value'] = kv[f['name']]
    return obj


def fval(obj, name):
    return next((f.get('value') for f in obj.get('fields') or [] if f.get('name') == name), None)


# ------------------------------------------------------------------ lancement : services WinSW (installé) ou processus (banc)
class Services:
    def __init__(self, ch): self.ch = ch

    def _winsw(self, app, verb, timeout=120):
        exe = os.path.join(self.ch.bin, 'service', APPS[app]['svc'] + '.exe')
        r = subprocess.run([exe, verb], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, creationflags=NOWIN,
                           encoding='utf-8', errors='replace')
        return r.returncode, (r.stdout + r.stderr).strip()

    def state(self, app):
        try: return self._winsw(app, 'status', 30)[1].splitlines()[-1].strip()   # Started / Stopped / NonExistent
        except Exception as e: return 'erreur %s' % e

    def ensure(self, app):
        st = self.state(app)
        if 'NonExistent' in st:
            c, out = self._winsw(app, 'install'); self.ch.log('service', APPS[app]['svc'], 'installé', c, out[-200:])
            subprocess.run(['sc.exe', 'failure', APPS[app]['svc'], 'reset=', '3600', 'actions=', 'restart/10000/restart/30000/restart/120000'],
                           capture_output=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=NOWIN)
            st = 'Stopped'
        if 'Started' not in st:
            c, out = self._winsw(app, 'start'); self.ch.log('service', APPS[app]['svc'], 'démarré', c, out[-200:])

    def stop(self, app):
        if 'Started' in self.state(app): self._winsw(app, 'stop', 120)

    def remove(self, app):
        self.stop(app)
        if 'NonExistent' not in self.state(app): self._winsw(app, 'uninstall')

    def running(self, app): return 'Started' in self.state(app)


class Processes(Services):
    """Banc : mêmes programmes lancés comme processus (sans fenêtre ; qBittorrent sur un bureau Windows invisible)."""
    def _pidf(self, app): return os.path.join(self.ch.dl, app + '.pid')

    def _pid(self, app):
        try: pid = int(open(self._pidf(app)).read())
        except Exception: return 0
        r = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH', '/FO', 'CSV'], capture_output=True, text=True, encoding='oem', errors='replace', timeout=20,
                           stdin=subprocess.DEVNULL, creationflags=NOWIN)
        return pid if ('"%d"' % pid) in r.stdout else 0

    def state(self, app): return 'Started' if self._pid(app) else 'Stopped'

    def ensure(self, app):
        if self._pid(app): return
        exe = os.path.join(self.ch.bin, *APPS[app]['exe'])
        if app == 'qbittorrent': args = [exe, '--profile=' + os.path.join(self.ch.dl, 'qbittorrent')]
        else: args = [exe, '-nobrowser', '-data=' + os.path.join(self.ch.dl, app)]
        logf = open(os.path.join(self.ch.dl, app + '.out.log'), 'ab')
        if app == 'qbittorrent': pid = spawn_hidden_desktop(subprocess.list2cmdline(args), self.ch.dl)
        else:
            pid = subprocess.Popen(args, cwd=self.ch.dl, stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   creationflags=NOWIN | 0x00000200).pid
        open(self._pidf(app), 'w').write(str(pid)); self.ch.log('processus', app, pid)

    def stop(self, app):
        if app == 'qbittorrent' and self._pid(app): stop_qbt(self.ch, wait=20)
        pid = self._pid(app)
        if pid: subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)], capture_output=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=NOWIN)

    def remove(self, app): self.stop(app)


def spawn_hidden_desktop(cmdline, cwd):
    """CreateProcess sur un bureau Windows dédié et invisible : aucune fenêtre ni icône chez l'utilisateur (banc)."""
    import ctypes
    from ctypes import wintypes as W
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    u32.CreateDesktopW.restype = W.HANDLE
    if not u32.CreateDesktopW('savtv_banc', None, None, 0, 0x10000000, None): raise OSError('CreateDesktop')

    class SI(ctypes.Structure):
        _fields_ = [('cb', W.DWORD), ('lpReserved', W.LPWSTR), ('lpDesktop', W.LPWSTR), ('lpTitle', W.LPWSTR), ('dwX', W.DWORD), ('dwY', W.DWORD),
                    ('dwXSize', W.DWORD), ('dwYSize', W.DWORD), ('dwXCountChars', W.DWORD), ('dwYCountChars', W.DWORD), ('dwFillAttribute', W.DWORD),
                    ('dwFlags', W.DWORD), ('wShowWindow', W.WORD), ('cbReserved2', W.WORD), ('lpReserved2', ctypes.c_void_p),
                    ('hStdInput', W.HANDLE), ('hStdOutput', W.HANDLE), ('hStdError', W.HANDLE)]

    class PI(ctypes.Structure):
        _fields_ = [('hProcess', W.HANDLE), ('hThread', W.HANDLE), ('dwProcessId', W.DWORD), ('dwThreadId', W.DWORD)]
    si = SI(); si.cb = ctypes.sizeof(SI); si.lpDesktop = 'savtv_banc'; si.dwFlags = 1; si.wShowWindow = 0
    pi = PI(); buf = ctypes.create_unicode_buffer(cmdline)
    if not k32.CreateProcessW(None, buf, None, None, False, 0x00000200, None, cwd, ctypes.byref(si), ctypes.byref(pi)):
        raise ctypes.WinError()
    k32.CloseHandle(pi.hThread); k32.CloseHandle(pi.hProcess)
    return pi.dwProcessId


def _pid_on_port(port):
    r = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, encoding='oem', errors='replace', timeout=30,
                       stdin=subprocess.DEVNULL, creationflags=NOWIN)
    for ln in r.stdout.splitlines():
        p = ln.split()
        if len(p) >= 5 and p[1] in ('127.0.0.1:%d' % port, '0.0.0.0:%d' % port) and p[3].upper().startswith('LISTEN'): return int(p[4])
    return 0


def stop_qbt(ch, wait=35):
    """Arrêt propre : /api/v2/app/shutdown (qBittorrent écrit la reprise des torrents), sinon fin forcée du processus du port WebUI."""
    st = ch.state(); port = (st.get('ports') or {}).get('qbittorrent')
    if not port: return
    pid = _pid_on_port(port)
    try: ch.qbt('app/shutdown', {}, _reset=False); ch.log('qbittorrent : arrêt demandé')   # jamais de réinitialisation ici (appelé par l'arrêt du service)
    except Exception as e: ch.log('qbittorrent : arrêt par API impossible', repr(e)[:150])
    t0 = time.time()
    while time.time() - t0 < wait and port_open(port): time.sleep(0.5)
    if pid and port_open(port):
        subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        ch.log('qbittorrent : fin forcée', pid)


# ------------------------------------------------------------------ la chaîne
class Chain:
    def __init__(self, data, home, mode='service', ports=None, jellyfin=None, media=None, log=None):
        self.data, self.home = os.path.normpath(data), os.path.normpath(home)
        self.bin = os.path.join(self.home, 'dl'); self.dl = os.path.join(self.data, 'dl')
        self.statef = os.path.join(self.dl, 'state.json'); self.keysf = os.path.join(self.data, 'tv-relais', 'dl_keys.json')
        self.want_ports = ports or {}; self.jf_url = jellyfin; self.media = media; self._log = log
        self.svc = Processes(self) if mode == 'process' else Services(self); self.mode = mode
        self._qop = None; self.progress = ''

    # --- journal, état
    def log(self, *a):
        line = time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(map(str, a))
        if self._log:
            try: self._log('dl', *a)
            except Exception: pass
        else: print(line, flush=True)
        try:
            os.makedirs(os.path.join(self.data, 'logs'), exist_ok=True)
            with open(os.path.join(self.data, 'logs', 'dlchain.log'), 'a', encoding='utf-8') as f: f.write(line + '\n')
        except OSError: pass

    def step(self, txt): self.progress = txt; self.log('étape :', txt)

    def installed(self): return all(os.path.isfile(os.path.join(self.bin, *APPS[a]['exe'])) for a in APPS)

    def state(self):
        """{} seulement si le fichier n'existe pas. Illisible (remplacé pendant la lecture, droits) : nouvel essai puis erreur, jamais {} :
        un état vide fait croire à une chaîne neuve -> install() -> NOUVEAU mot de passe écrit dans qBittorrent.ini pendant que qBittorrent
        tourne avec l'ancien -> connexions refusées -> 127.0.0.1 banni (vu sur un PC réel, 1.9.11)."""
        for i in range(10):
            try:
                with open(self.statef, encoding='utf-8') as f: return json.load(f)
            except FileNotFoundError: return {}
            except (OSError, ValueError) as e:
                if i == 9: raise RuntimeError('état illisible (%s) : %s' % (self.statef, e))
                time.sleep(0.3)

    def save(self, st):
        os.makedirs(self.dl, exist_ok=True); tmp = self.statef + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(st, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.statef); private(self.statef)

    def external(self):
        """dl_keys.json posé à la main (chaîne Docker, etc.) : on n'y touche pas."""
        try: k = json.load(open(self.keysf, encoding='utf-8'))
        except Exception: return False
        return bool(k) and k.get('managed') != 'savtv'

    def url(self, app): return 'http://127.0.0.1:%d' % self.state()['ports'][app]

    # --- API
    def api(self, app, path, method=None, body=None, timeout=30):
        st = self.state()
        return call('http://127.0.0.1:%d/api/%s/%s' % (st['ports'][app], APPS[app]['api'], path), body, method,
                    {'X-Api-Key': st['keys'][app]}, timeout)

    def qbt(self, path, data=None, timeout=20, _reset=True):
        """API qBittorrent. Accès local sans connexion (LocalHostAuth=false) ; sinon connexion avec le mot de passe de l'état.
        Connexion refusée (mot de passe différent, 401) ou 127.0.0.1 banni (403) : qBittorrent est arrêté, son ini réécrit et relancé
        (_qbt_reset), une seule fois ; jamais depuis l'état de la page ni l'arrêt du service (_reset=False)."""
        try: return self._qbt_call(path, data, timeout)
        except AuthError as e:
            if not _reset: raise
            return self._qbt_reset(path, data, timeout, e)

    def _qbt_call(self, path, data, timeout):
        st = self.state(); base = 'http://127.0.0.1:%d/api/v2/' % st['ports']['qbittorrent']; ref = {'Referer': base[:-8]}
        if not self._qop:
            try: return call(base + path, data, opener=_OPEN, form=True, timeout=timeout, headers=ref)
            except ApiError as e:
                if e.code not in (401, 403): raise
        for k in range(2):
            if not self._qop or k:
                op = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(cookiejar.CookieJar()))
                try: r = call(base + 'auth/login', {'username': st['qbt']['user'], 'password': st['qbt']['pass']}, opener=op, form=True, timeout=10, headers=ref)
                except ApiError as e:
                    if e.code in (401, 403): raise AuthError(e.code, e.msg) from None    # 5.x : 401 mot de passe faux, 403 « adresse IP bannie »
                    raise
                if str(r).strip().startswith('Fails'): raise AuthError(401, 'connexion qBittorrent refusée')   # 4.x : « Ok. » / « Fails. » ; 5.x : 204
                self._qop = op
            try: return call(base + path, data, opener=self._qop, form=True, timeout=timeout, headers=ref)
            except ApiError as e:
                if e.code == 403 and not k: continue
                raise

    def _qbt_reset(self, path, data, timeout, why=None):
        """Mot de passe différent ou 127.0.0.1 banni : arrêt de qBittorrent (le bannissement est en mémoire), qBittorrent.ini réécrit
        (accès local sans mot de passe, mot de passe de l'état), relance, nouvel essai pendant 2 min."""
        self.log('qbittorrent : connexion refusée (%s) -> réinitialisation de la WebUI' % str(why)[:80]); self.step('qBittorrent : réinitialisation')
        with LOCK:
            self.svc.stop('qbittorrent')
            self.prepare(); self.svc.ensure('qbittorrent')
        self._qop = None; t0 = time.time()
        while True:
            try: return self.qbt(path, data, timeout, _reset=False)
            except Exception:
                if time.time() - t0 > 120: raise
                time.sleep(2)

    def wait_ready(self, app, timeout=240):
        t0 = time.time(); last = None
        while time.time() - t0 < timeout:
            try:
                if app == 'qbittorrent': self.qbt('app/version', timeout=5); return True
                self.api(app, 'system/status', timeout=8); return True
            except Exception as e: last = e
            time.sleep(2)
        raise RuntimeError('%s ne répond pas (%s)' % (APPS[app]['name'], str(last)[:120]))

    # --- 1. préparation (installeur, réparation) : ports, fichiers de config, services
    def _pick_ports(self, st):
        ports = dict(st.get('ports') or {}); used = set()
        for app in APPS:
            p = ports.get(app)
            ours = p and self.svc.running(app)
            if p and (ours or port_free(p)) and p not in used: used.add(p); continue
            want = self.want_ports.get(app) or APPS[app]['port']
            p = next(x for x in range(want, want + 200) if x not in used and port_free(x))
            ports[app] = p; used.add(p); self.log('port', app, p)
        tp = st.get('torrent_port')
        if not tp or not port_free(tp):
            tp = next(x for x in (secrets.randbelow(20000) + 40000 for _ in range(50)) if port_free(x))
        return ports, tp

    def prepare(self):
        if not self.installed(): raise RuntimeError('programmes de téléchargement absents (%s)' % self.bin)
        for d in ('radarr', 'sonarr', 'prowlarr', 'qbittorrent', 'downloads'): os.makedirs(os.path.join(self.dl, d), exist_ok=True)
        st = self.state(); st['managed'] = 'savtv'
        st['ports'], st['torrent_port'] = self._pick_ports(st)
        keys = st.setdefault('keys', {})
        for app in ARRS:
            cfg = xml_set(os.path.join(self.dl, app, 'config.xml'), {
                'BindAddress': '127.0.0.1', 'Port': st['ports'][app], 'SslPort': st['ports'][app] + 1000, 'EnableSsl': 'False',
                'LaunchBrowser': 'False', 'ApiKey': keys.get(app) or secrets.token_hex(16), 'AuthenticationMethod': 'External',
                'AuthenticationRequired': 'DisabledForLocalAddresses', 'UrlBase': '', 'InstanceName': '%s (Sav TV)' % APPS[app]['name'],
                'UpdateMechanism': 'External', 'UpdateAutomatically': 'False', 'AnalyticsEnabled': 'False', 'LogLevel': 'info'})
            keys[app] = cfg['ApiKey']
        q = st.setdefault('qbt', {})
        q.setdefault('user', QBT_USER)
        if not q.get('pass'): q['pass'] = secrets.token_urlsafe(18)
        ini = os.path.join(self.dl, 'qbittorrent', 'qBittorrent', 'config', 'qBittorrent.ini')
        if os.path.isfile(ini) and not ini_ok(ini, q['pass']) and self.svc.running('qbittorrent'):
            # qBittorrent ne relit son ini qu'au démarrage : l'écrire pendant qu'il tourne laisserait l'ancien mot de passe actif
            self.log('qbittorrent : réglages de la WebUI à changer -> arrêt avant écriture'); self.svc.stop('qbittorrent')
        web = {'Enabled': 'true', 'Address': '127.0.0.1', 'Port': st['ports']['qbittorrent'], 'Username': q['user'], 'LocalHostAuth': 'false',   # 127.0.0.1 seulement : pas de mot de passe en local (plus de bannissement après des essais ratés)
               'UseUPnP': 'false', 'MaxAuthenticationFailCount': 0, 'Password_PBKDF2': '"%s"' % pbkdf2(q['pass'])}
        pref = {'General\\Locale': 'fr', 'General\\ExitConfirm': 'false', 'General\\StartMinimized': 'true', 'General\\NoSplashScreen': 'true',
                'Advanced\\updateCheck': 'false', 'Downloads\\SavePath': os.path.join(self.dl, 'downloads').replace('\\', '/') + '/'}
        pref.update({'WebUI\\' + k: v for k, v in web.items()})       # qBittorrent < 5 : [Preferences] WebUI\... ; 5.x (MigrationVersion 12) : section [WebUI]
        ini_set(ini, {'LegalNotice': {'Accepted': 'true'}, 'Preferences': pref, 'WebUI': web,
                      'BitTorrent': {'Session\\Port': st['torrent_port'], 'Session\\DefaultSavePath': os.path.join(self.dl, 'downloads').replace('\\', '/')},
                      'Application': {'FileLogger\\Enabled': 'true', 'FileLogger\\MaxSizeBytes': 1048576, 'FileLogger\\Age': 7}})
        self.save(st); self._qop = None
        return st

    def firewall(self, on=True):
        name = 'Sav TV - torrents'
        run = lambda a: subprocess.run(['netsh', 'advfirewall', 'firewall'] + a, capture_output=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        run(['delete', 'rule', 'name=' + name])
        if on:
            run(['add', 'rule', 'name=' + name, 'dir=in', 'action=allow', 'profile=any', 'program=' + os.path.join(self.bin, *APPS['qbittorrent']['exe']),
                 'description=Sav TV : connexions entrantes de qBittorrent (téléchargements)'])

    def install(self, force=False):
        with LOCK:
            if self.external() and not force:
                self.log('dl_keys.json existant non géré par Sav TV : chaîne laissée telle quelle'); return {'ok': False, 'etat': 'externe'}
            self.step('préparation'); st = self.prepare()
            if self.mode == 'service': self.firewall(True)
            for app in APPS: self.svc.ensure(app)
            return {'ok': True, 'ports': st['ports']}

    def restart_on_ports(self):
        """Réparation : services arrêtés, ports et fichiers de config revus, services relancés."""
        for app in ('sonarr', 'radarr', 'prowlarr', 'qbittorrent'): self.svc.stop(app)
        self.prepare()
        for app in APPS: self.svc.ensure(app)

    # --- 2. configuration par API (idempotente)
    def jellyfin(self):
        """URL, clé API, bibliothèques Films / Séries de Jellyfin (créées dans Vidéos publiques\\Sav TV si absentes)."""
        import jfsetup
        if self.jf_url: jfsetup.CTX['url'] = self.jf_url
        elif jfsetup.CTX.get('data') != self.data:
            try: port = int(json.load(open(os.path.join(self.data, 'config.json'), encoding='utf-8')).get('jellyfin_port', 18096))
            except Exception: port = 18096
            jfsetup.CTX['url'] = 'http://127.0.0.1:%d' % port
        jfsetup.CTX['data'] = self.data
        if not jfsetup.public_info(): raise RuntimeError('Jellyfin ne répond pas encore')
        try: key = json.load(open(os.path.join(self.data, 'jellyfin_key.json'), encoding='utf-8'))['api_key']
        except Exception: raise RuntimeError('Jellyfin pas encore configuré (jellyfin_key.json)')
        base = self.media or os.path.join(os.environ.get('PUBLIC') or r'C:\Users\Public', 'Videos', 'Sav TV')
        out = {'url': jfsetup.CTX['url'], 'key': key}; created = False
        for ctype, label, rx in (('movies', 'Films', r'(?i)film|movie|cin[ée]'), ('tvshows', 'Séries', r'(?i)s[ée]rie|tv|show')):
            libs = [f for f in jfsetup.folders() if f['type'] == ctype]
            libs.sort(key=lambda f: (not re.search(rx, f['name'] or ''), f['name'] or ''))
            path = next((p for f in libs if ctype == 'tvshows' or re.search(rx, f['name'] or '') for p in f['paths'] if os.path.isdir(p)), None)
            if not path:
                path = os.path.join(base, label); os.makedirs(path, exist_ok=True)
                r = jfsetup.add_folder(path, ctype); self.log('jellyfin : bibliothèque', label, path, r); created = True
            out[ctype] = os.path.normpath(path)
        if created:      # Jellyfin ne surveille une bibliothèque neuve qu'après un scan complet (vu au banc : imports ignorés sans lui)
            time.sleep(3); jfsetup.scan(); self.log('jellyfin : scan lancé (surveillance des nouveaux dossiers)')
        return out

    def _qbt_setup(self):
        st = self.state(); dl = os.path.join(self.dl, 'downloads')
        prefs = {'save_path': dl, 'temp_path_enabled': False, 'listen_port': st['torrent_port'], 'upnp': True, 'locale': 'fr',
                 'web_ui_address': '127.0.0.1', 'web_ui_port': st['ports']['qbittorrent'], 'bypass_local_auth': True,   # = LocalHostAuth=false (sinon configure le remet)
                 'web_ui_max_auth_fail_count': 0, 'auto_tmm_enabled': False,
                 'max_ratio_enabled': True, 'max_ratio': 1.5, 'max_seeding_time_enabled': True, 'max_seeding_time': 1440, 'max_ratio_act': 0,
                 'dont_count_slow_torrents': True, 'max_active_downloads': 4, 'max_active_torrents': 8}
        self.qbt('app/setPreferences', {'json': json.dumps(prefs)})
        have = self.qbt('torrents/categories') or {}
        for c in ('radarr', 'sonarr'):
            if c not in have: self.qbt('torrents/createCategory', {'category': c, 'savePath': ''})
        return dl

    def _client(self, app):
        st = self.state()
        cur = next((c for c in self.api(app, 'downloadclient') if c.get('name') == NAMES['client']), None)
        body = cur or next(s for s in self.api(app, 'downloadclient/schema') if s.get('implementation') == 'QBittorrent')
        body = dict(body, name=NAMES['client'], enable=True, priority=1, removeCompletedDownloads=True, removeFailedDownloads=True)
        kv = {'host': '127.0.0.1', 'port': st['ports']['qbittorrent'], 'useSsl': False, 'urlBase': '', 'username': st['qbt']['user'],
              'password': st['qbt']['pass']}
        kv['movieCategory' if app == 'radarr' else 'tvCategory'] = app
        fields(body, **kv)
        if cur: self.api(app, 'downloadclient/%d' % cur['id'], 'PUT', body, timeout=60)
        else: self.api(app, 'downloadclient', 'POST', body, timeout=60)

    def _root(self, app, path):
        os.makedirs(path, exist_ok=True)
        rf = self.api(app, 'rootfolder')
        if not any(os.path.normcase(os.path.normpath(r['path'])) == os.path.normcase(path) for r in rf):
            self.api(app, 'rootfolder', 'POST', {'path': path})
        return path

    def _profile(self, app):
        P = self.api(app, 'qualityprofile')
        p = next((x for x in P if x.get('name') == PROFILE), None) or next((x for x in P if '1080' in (x.get('name') or '')), None) or P[0]
        return p['id']

    def _naming(self, app):
        n = self.api(app, 'config/naming'); k = 'renameMovies' if app == 'radarr' else 'renameEpisodes'
        if not n.get(k): n[k] = True; self.api(app, 'config/naming/%d' % n.get('id', 1), 'PUT', n)

    def _notify(self, app, jf):
        u = urllib.parse.urlsplit(jf['url'])
        cur = next((c for c in self.api(app, 'notification') if c.get('name') == NAMES['jellyfin']), None)
        body = cur or next(s for s in self.api(app, 'notification/schema') if s.get('implementation') == 'MediaBrowser')
        body = dict(body, name=NAMES['jellyfin'])
        for k in list(body):
            if re.fullmatch(r'on(Download|Upgrade|Rename|MovieDelete|MovieFileDelete|MovieFileDeleteForUpgrade|SeriesDelete|EpisodeFileDelete|EpisodeFileDeleteForUpgrade|ImportComplete)', k):
                if body.get('supports' + k[0].upper() + k[1:], True): body[k] = True
        fields(body, host=u.hostname, port=u.port or 80, useSsl=False, apiKey=jf['key'], notify=False, updateLibrary=True, mapFrom='', mapTo='')
        if cur: self.api(app, 'notification/%d' % cur['id'], 'PUT', body, timeout=60)
        else: self.api(app, 'notification', 'POST', body, timeout=60)

    def _scan_hook(self, app, jf):
        """Webhook -> POST Jellyfin /Library/Refresh après chaque import. Filet de sécurité : la notification « Emby / Jellyfin » ne passe
        que par la surveillance de dossiers de Jellyfin, qui ignore une bibliothèque neuve et vide jusqu'à son redémarrage (vu au banc)."""
        cur = next((c for c in self.api(app, 'notification') if c.get('name') == NAMES['scan']), None)
        body = cur or next(s for s in self.api(app, 'notification/schema') if s.get('implementation') == 'Webhook')
        body = dict(body, name=NAMES['scan'])
        for k in list(body):
            if re.fullmatch(r'on(Download|Upgrade|Rename|MovieFileDelete|EpisodeFileDelete|ImportComplete)', k):
                if body.get('supports' + k[0].upper() + k[1:], True): body[k] = True
        fields(body, url=jf['url'].rstrip('/') + '/Library/Refresh', method=1, username='', password='',
               headers=[{'key': 'Authorization', 'value': 'MediaBrowser Token="%s"' % jf['key']}])
        if cur: self.api(app, 'notification/%d' % cur['id'], 'PUT', body, timeout=60)
        else: self.api(app, 'notification', 'POST', body, timeout=60)

    def _prowlarr_apps(self, cats):
        st = self.state(); schema = None; cur = {a.get('implementation'): a for a in self.api('prowlarr', 'applications')}
        for app in ('radarr', 'sonarr'):
            impl = APPS[app]['name']
            body = cur.get(impl)
            if not body:
                schema = schema or self.api('prowlarr', 'applications/schema'); body = next(s for s in schema if s.get('implementation') == impl)
            body = dict(body, name='%s (Sav TV)' % impl, syncLevel='fullSync')
            kv = {'prowlarrUrl': self.url('prowlarr'), 'baseUrl': self.url(app), 'apiKey': st['keys'][app],
                  'syncCategories': cats[app]}
            if app == 'sonarr': kv.update(animeSyncCategories=cats['anime'], syncAnimeStandardFormatSearch=True)
            fields(body, **kv)
            if body.get('id'): self.api('prowlarr', 'applications/%d' % body['id'], 'PUT', body, timeout=60)
            else: self.api('prowlarr', 'applications', 'POST', body, timeout=60)

    def _indexers(self):
        """Indexeurs publics : les 5 demandés (YTS, TPB, LimeTorrents, Torrent9, 1337x) puis des réserves jusqu'à TARGET_INDEXERS.
        Chaque ajout est testé par Prowlarr (Cloudflare, site fermé : refusé et noté)."""
        have = {(i.get('definitionName') or '').lower() for i in self.api('prowlarr', 'indexer', timeout=60)}
        ok = [d for d, _ in INDEXERS + EXTRA_INDEXERS if d in have]
        st = self.state(); tried = st.get('indexer_tried') or {}
        fresh = lambda d: time.time() - tried.get(d, 0) > 7 * 86400                       # un refusé n'est réessayé qu'une fois par semaine
        req = [(d, n) for d, n in INDEXERS if d not in have and fresh(d)]
        extra = [(d, n) for d, n in EXTRA_INDEXERS if d not in have and fresh(d)]
        if not req and (len(ok) >= TARGET_INDEXERS or not extra): return ok, {}
        prof = (self.api('prowlarr', 'appprofile') or [{'id': 1}])[0]['id']
        schema = {(s.get('definitionName') or '').lower(): s for s in self.api('prowlarr', 'indexer/schema', timeout=120)}
        fails = {}

        def add(d, n):
            s = schema.get(d)
            if not s: fails[d] = 'définition absente de Prowlarr'; self.log('indexeur', n, fails[d]); return
            body = dict(s, name=n, enable=True, appProfileId=prof, priority=25)
            try: self.api('prowlarr', 'indexer', 'POST', body, timeout=120); ok.append(d); self.log('indexeur ajouté', n)
            except ApiError as e:
                m = re.findall(r'"errorMessage"\s*:\s*"([^"]+)', e.msg); fails[d] = (m[0] if m else e.msg)[:160]; self.log('indexeur refusé', n, fails[d])
            except Exception as e: fails[d] = repr(e)[:160]; self.log('indexeur refusé', n, fails[d])

        def batch(L):
            th = [threading.Thread(target=add, args=x, daemon=True) for x in L]
            for t in th: t.start()
            end = time.time() + 120                              # Prowlarr teste chaque site : on n'attend pas un site muet plus de 2 min
            for t in th: t.join(max(1, end - time.time()))
        batch(req)
        while extra and len(ok) < TARGET_INDEXERS:
            n = TARGET_INDEXERS - len(ok); batch(extra[:n]); extra = extra[n:]
        # refus durables (Cloudflare, DNS, définition absente) : nouvel essai dans une semaine ; délai dépassé, site en panne : au prochain passage
        hard = {d: time.time() for d, m in fails.items() if re.search(r'(?i)cloudflare|dns|définition absente|ssl', m)}
        st = self.state(); st['indexer_tried'] = dict(st.get('indexer_tried') or {}, **hard); self.save(st)
        return ok, fails

    def _sync_cats(self):
        """Catégories à synchroniser : standard + catégories propres à chaque indexeur rangées sous Films / Séries (ordre des capacités)."""
        movie, tv, anime = set(MOVIE_STD), set(TV_STD), set(ANIME_STD)
        for ix in self.api('prowlarr', 'indexer', timeout=60):
            parent = None
            for c in ((ix.get('capabilities') or {}).get('categories') or []):
                cid = c.get('id') or 0
                if cid < 100000: parent = cid
                elif parent is not None:
                    if 2000 <= parent < 3000: movie.add(cid)
                    elif parent == 5070: anime.add(cid)
                    elif 5000 <= parent < 6000: tv.add(cid)
                for sc in c.get('subCategories') or []:
                    sid = sc.get('id') or 0
                    if sid >= 100000 and 2000 <= (parent or 0) < 3000: movie.add(sid)
                    elif sid >= 100000 and 5000 <= (parent or 0) < 6000: tv.add(sid)
        return {'radarr': sorted(movie), 'sonarr': sorted(tv), 'anime': sorted(anime)}

    def _sync(self, timeout=300):
        """Synchronisation Prowlarr -> Radarr / Sonarr, attendue jusqu'à la fin de la commande."""
        c = self.api('prowlarr', 'command', 'POST', {'name': 'ApplicationIndexerSync'}); t0 = time.time()
        while time.time() - t0 < timeout:
            s = (self.api('prowlarr', 'command/%d' % c['id']) or {}).get('status')
            if s in ('completed', 'failed', 'aborted', 'cancelled', 'orphaned'): break
            time.sleep(2)
        return {app: len(self.api(app, 'indexer')) for app in ('radarr', 'sonarr')}

    def _want(self):
        want = {'radarr': 0, 'sonarr': 0}
        for ix in self.api('prowlarr', 'indexer', timeout=60):
            if not ix.get('enable'): continue
            ids = set()
            for c in (ix.get('capabilities') or {}).get('categories') or []: ids.add(c.get('id') or 0); ids |= {x.get('id') or 0 for x in c.get('subCategories') or []}
            if any(2000 <= i < 3000 for i in ids): want['radarr'] += 1
            if any(5000 <= i < 6000 for i in ids): want['sonarr'] += 1
        return want

    def configure(self):
        """Toute la configuration par API ; retourne l'état (comme status()) et l'enregistre."""
        with LOCK:
            if self.external(): return {'ok': False, 'etat': 'externe', 'checks': []}
            st = self.state()
            if not st.get('ports'): raise RuntimeError('chaîne pas préparée (dlchain install)')
            for app in APPS:
                self.step('attente de %s' % APPS[app]['name']); self.wait_ready(app)
            self.step('Jellyfin'); jf = self.jellyfin()
            self.step('qBittorrent'); dl = self._qbt_setup()
            keys = {}
            for app, ctype in (('radarr', 'movies'), ('sonarr', 'tvshows')):
                self.step(APPS[app]['name'])
                root = self._root(app, jf[ctype]); self._client(app); prof = self._profile(app); self._naming(app); self._notify(app, jf); self._scan_hook(app, jf)
                keys[app] = {'url': self.url(app), 'key': st['keys'][app], 'profile': prof, 'root': root}
            self.step('Prowlarr : indexeurs'); ok, fails = self._indexers()
            self.step('Prowlarr : Radarr et Sonarr'); cats = self._sync_cats(); self._prowlarr_apps(cats)
            self.step('synchronisation des sources'); got = self._sync()
            for _ in range(0 if st.get('configured') else 1):   # 1re fois : Radarr / Sonarr testent chaque source, un refus passager se rattrape
                want = self._want()
                if all(got[a] >= want[a] for a in got): break
                self.log('sources synchronisées', got, 'sur', want, ': nouvel essai dans 60 s'); time.sleep(60); got = self._sync()
            keys.update({'prowlarr': {'url': self.url('prowlarr'), 'key': st['keys']['prowlarr']},
                         'qbittorrent': {'url': self.url('qbittorrent'), 'user': st['qbt']['user'], 'pass': st['qbt']['pass']},
                         'downloads_host': dl, 'managed': 'savtv'})
            self.write_keys(keys)
            st = self.state(); st.update(media={'movies': jf['movies'], 'tv': jf['tvshows']}, indexers=ok, indexer_fails=fails, configured=time.time())
            self.save(st); self.progress = ''
            self.log('configuration terminée : indexeurs', ok, 'refusés', list(fails), 'synchronisés', got)
        return self.status()

    def write_keys(self, keys):
        os.makedirs(os.path.dirname(self.keysf), exist_ok=True)
        tmp = self.keysf + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(keys, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.keysf)       # lisible par les comptes du PC (l'appli Sav TV tourne sous l'utilisateur), comme les données de Sav TV

    def repair(self):
        self.step('réparation')
        if self.external(): return self.status()
        if not self.state().get('ports'): self.install()
        else:
            with LOCK:
                if self.mode == 'service': self.firewall(True)
                self.restart_on_ports()
        return self.configure()

    def uninstall(self):
        for app in ('sonarr', 'radarr', 'prowlarr', 'qbittorrent'):
            try: self.svc.remove(app)
            except Exception as e: self.log('retrait', app, e)
        if self.mode == 'service': self.firewall(False)

    # --- 3. état (rapide)
    def status(self):
        if not self.installed(): return {'ok': False, 'etat': 'non installé', 'checks': [], 'installed': False}
        if self.external(): return {'ok': True, 'etat': 'externe', 'checks': [], 'installed': True,
                                    'detail': 'dl_keys.json posé à la main (autre installation) : Sav TV ne le modifie pas'}
        st = self.state(); C = []
        def chk(n, f):
            try: v = f(); C.append({'n': n, 'ok': bool(v), 'detail': v if isinstance(v, str) else ''})
            except Exception as e: C.append({'n': n, 'ok': False, 'detail': str(e)[:160]})
        if not st.get('ports'): return {'ok': False, 'etat': 'à réparer', 'checks': [{'n': 'Préparation', 'ok': False, 'detail': 'jamais faite'}], 'installed': True}
        down = {app for app in APPS if not port_open(st['ports'][app])}
        def up(app, f):
            if app in down: raise RuntimeError('arrêté (port %d)' % st['ports'][app])
            return f()
        chk('qBittorrent', lambda: up('qbittorrent', lambda: 'version %s' % self.qbt('app/version', timeout=5, _reset=False)))   # l'état ne relance rien
        for app in ARRS: chk(APPS[app]['name'], lambda app=app: up(app, lambda: 'version %s' % self.api(app, 'system/status', timeout=6).get('version')))
        if down:
            ok = False
            return {'ok': False, 'etat': 'à réparer', 'checks': C, 'installed': True, 'ports': st.get('ports'), 'configure_le': st.get('configured'),
                    'indexeurs': st.get('indexers'), 'media': st.get('media')}
        def ix():
            L = [i for i in self.api('prowlarr', 'indexer', timeout=10) if i.get('enable')]
            if len(L) < MIN_INDEXERS: raise RuntimeError('%d source(s) seulement' % len(L))
            return '%d sources' % len(L)
        chk('Sources (Prowlarr)', ix)
        for app in ('radarr', 'sonarr'):
            def one(app=app):
                rf = self.api(app, 'rootfolder', timeout=8); dc = [c for c in self.api(app, 'downloadclient', timeout=8) if c.get('enable')]
                n = len(self.api(app, 'indexer', timeout=8))
                if not rf: raise RuntimeError('aucun dossier de destination')
                if not dc: raise RuntimeError('pas de client qBittorrent')
                if not n: raise RuntimeError('aucune source synchronisée')
                return '%s, %d sources' % (rf[0]['path'], n)
            chk(APPS[app]['name'] + ' : réglages', one)
        chk("Clés pour l'appli", lambda: os.path.isfile(self.keysf) and 'dl_keys.json')
        ok = all(c['ok'] for c in C)
        return {'ok': ok, 'etat': 'OK' if ok else 'à réparer', 'checks': C, 'installed': True, 'ports': st.get('ports'),
                'configure_le': st.get('configured'), 'indexeurs': st.get('indexers'), 'media': st.get('media')}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Sav TV : chaîne de téléchargement')
    ap.add_argument('cmd', choices=['install', 'configure', 'repair', 'status', 'stop-qbt', 'uninstall'])
    ap.add_argument('--data', default=os.environ.get('SAVTV_DATA') or os.path.dirname(PCDIR))
    ap.add_argument('--home', default=os.environ.get('SAVTV_HOME') or os.path.dirname(os.path.dirname(os.path.abspath(sys.executable))))
    ap.add_argument('--mode', choices=['service', 'process'], default='service')
    ap.add_argument('--ports', help='radarr,sonarr,prowlarr,qbittorrent (ports voulus)')
    ap.add_argument('--jellyfin'); ap.add_argument('--media'); ap.add_argument('--force', action='store_true')
    a = ap.parse_args(argv)
    ports = dict(zip(('radarr', 'sonarr', 'prowlarr', 'qbittorrent'), map(int, a.ports.split(',')))) if a.ports else None
    ch = Chain(a.data, a.home, a.mode, ports, a.jellyfin, a.media)
    if a.cmd == 'stop-qbt': stop_qbt(ch); return 0
    if a.cmd == 'uninstall': ch.uninstall(); return 0
    r = {'install': lambda: ch.install(a.force), 'configure': ch.configure, 'repair': ch.repair, 'status': ch.status}[a.cmd]()
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r.get('ok') or r.get('etat') in ('externe',) else 1


if __name__ == '__main__':
    sys.exit(main())
