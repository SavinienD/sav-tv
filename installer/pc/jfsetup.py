r"""Sav TV — Jellyfin local : premier démarrage sans assistant, clés pour le relais, dossiers de vidéos.
Le serveur Jellyfin (service « SavTVJellyfin ») écoute sur 127.0.0.1:<jellyfin_port> seulement ; la télé passe par le relais (jf.py).
setup() : assistant par l'API (fr/FR), compte « savtv » (mot de passe aléatoire), clé API « SavTV »,
          écrit %ProgramData%\SavTV\jellyfin_key.json (lu par jf.py) ; idempotent.
folders()/add_folder()/remove_folder() : bibliothèques = dossiers choisis dans la page admin (surveillance en temps réel)."""
import json, os, secrets, time, urllib.error, urllib.parse, urllib.request

CTX = {'url': 'http://127.0.0.1:18096', 'data': None, 'relais': None, 'log': None}
DEV = 'MediaBrowser Client="SavTV-PC", Device="Sav TV PC", DeviceId="savtv-pc-setup", Version="1.0"'
TYPES = {'movies': 'Films et vidéos', 'tvshows': 'Séries'}


def _log(*a):
    if CTX['log']:
        try: CTX['log']('jellyfin', *a)
        except Exception: pass


def _secret_path(): return os.path.join(CTX['data'], 'jellyfin', 'savtv_admin.json')
def _key_path(): return os.path.join(CTX['data'], 'jellyfin_key.json')   # lu en premier par jf.py (SAVTV_DATA), garde la clé lors des mises à jour


def req(path, body=None, method=None, token=None, timeout=20, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(CTX['url'] + path, data=data, method=method or ('POST' if data is not None else 'GET'))
    rq.add_header('Authorization', DEV + ((', Token="%s"' % token) if token else ''))
    if data is not None: rq.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        b = r.read()
        if raw: return b
        return json.loads(b) if b.strip() else None


def public_info():
    """None tant que le vrai serveur n'est pas prêt (au démarrage, Jellyfin 12 répond d'abord par une appli d'attente en camelCase / 503)."""
    try:
        i = req('/System/Info/Public', timeout=4)
        return i if isinstance(i, dict) and 'Version' in i else None
    except Exception: return None


def wait_up(timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        i = public_info()
        if i: return i
        time.sleep(3)
    return None


def _load_secret():
    try: return json.load(open(_secret_path(), encoding='utf-8'))
    except Exception: return None


def _save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    private(path)


_ME = []


def _my_sid():
    if not _ME:
        import subprocess
        try:
            out = subprocess.run(['whoami', '/user', '/fo', 'csv', '/nh'], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL,
                                 creationflags=0x08000000).stdout
            _ME.append(out.strip().split(',')[-1].strip('"'))
        except Exception: _ME.append('S-1-5-18')
    return _ME[0]


def private(path):
    """Fichier de clés : lisible seulement par SYSTEM, les administrateurs et le compte du service (pas par les autres comptes du PC)."""
    if os.name != 'nt': return
    try:
        import subprocess
        g = ['*S-1-5-18:F', '*S-1-5-32-544:F']
        me = _my_sid()
        if me.startswith('S-1-') and me != 'S-1-5-18': g.append('*%s:F' % me)
        subprocess.run(['icacls', path, '/inheritance:r', '/grant:r'] + g + ['/Q'], capture_output=True, timeout=30,
                       stdin=subprocess.DEVNULL, creationflags=0x08000000)
    except Exception as e: _log('acl', e)


def login():
    s = _load_secret()
    if not s: raise RuntimeError('compte Jellyfin Sav TV inconnu')
    r = req('/Users/AuthenticateByName', {'Username': s['user'], 'Pw': s['password']})
    return r['AccessToken'], r['User']['Id']


def setup():
    """Idempotent. Retourne {'ok': bool, 'etape': str}."""
    info = wait_up()
    if not info: return {'ok': False, 'etape': 'Jellyfin ne répond pas'}
    s = _load_secret()
    if not info.get('StartupWizardCompleted'):
        if not s:
            s = {'user': 'savtv', 'password': secrets.token_urlsafe(24), 'created': time.strftime('%Y-%m-%d %H:%M:%S')}
            _save(_secret_path(), s)
        req('/Startup/Configuration', {'UICulture': 'fr', 'MetadataCountryCode': 'FR', 'PreferredMetadataLanguage': 'fr'})
        try: req('/Startup/User')            # crée l'utilisateur initial côté serveur
        except Exception: pass
        req('/Startup/User', {'Name': s['user'], 'Password': s['password']})
        try: req('/Startup/RemoteAccess', {'EnableRemoteAccess': False, 'EnableAutomaticPortMapping': False})
        except Exception as e: _log('remote access', e)
        req('/Startup/Complete', {})
        _log('assistant terminé')
        time.sleep(2)
    if not s: return {'ok': False, 'etape': 'Jellyfin déjà configuré sans le compte Sav TV (supprimer %ProgramData%\\SavTV\\jellyfin pour repartir de zéro)'}
    cur = None
    try: cur = json.load(open(_key_path(), encoding='utf-8'))
    except Exception: pass
    # jeton utilisateur : on garde celui du fichier s'il marche encore. Une nouvelle connexion du même appareil RÉVOQUE l'ancien jeton :
    # se reconnecter à chaque démarrage sans réécrire le fichier donnait des 401 sur /jf/play (vu le 08/12).
    tok = uid = None
    if cur and cur.get('user_token') and cur.get('url') == CTX['url']:
        try:
            me = req('/Users/Me', token=cur['user_token'], timeout=8); tok, uid = cur['user_token'], me.get('Id') or cur.get('user_id')
        except Exception: tok = None
    if not tok: tok, uid = login()
    # réglages utiles à la télé : reprise dès 1 %, langue des métadonnées
    try:
        c = req('/System/Configuration', token=tok)
        ch = False
        for k, v in (('MinResumePct', 1), ('PreferredMetadataLanguage', 'fr'), ('MetadataCountryCode', 'FR'), ('UICulture', 'fr'), ('EnableFolderView', False), ('LibraryMonitorDelay', 15)):
            if c.get(k) != v: c[k] = v; ch = True
        if ch: req('/System/Configuration', c, token=tok)
    except Exception as e: _log('config', e)
    key = None
    try:
        ks = req('/Auth/Keys', token=tok).get('Items', [])
        key = next((k['AccessToken'] for k in ks if k.get('AppName') == 'SavTV'), None)
        if not key:
            req('/Auth/Keys?' + urllib.parse.urlencode({'app': 'SavTV'}), {}, token=tok)
            ks = req('/Auth/Keys', token=tok).get('Items', [])
            key = next((k['AccessToken'] for k in ks if k.get('AppName') == 'SavTV'), None)
    except Exception as e: _log('clé api', e)
    if not key: return {'ok': False, 'etape': 'clé API non créée'}
    want = {'url': CTX['url'], 'api_key': key, 'user_id': uid, 'user': s['user'], 'user_token': tok, 'device_id': 'savtv-relais'}
    if not cur or any(cur.get(k) != v for k, v in want.items()):
        want['created'] = time.strftime('%Y-%m-%d %H:%M:%S'); _save(_key_path(), want); _log('jellyfin_key.json écrit')
    return {'ok': True, 'etape': 'prêt', 'version': info.get('Version')}


def _tok():
    try: return json.load(open(_key_path(), encoding='utf-8'))['api_key']
    except Exception: return login()[0]


def folders():
    out = []
    for v in req('/Library/VirtualFolders', token=_tok()) or []:
        out.append({'name': v.get('Name'), 'type': v.get('CollectionType') or 'mixed', 'paths': v.get('Locations') or [],
                    'realtime': ((v.get('LibraryOptions') or {}).get('EnableRealtimeMonitor')), 'id': v.get('ItemId'),
                    'refresh': v.get('RefreshStatus'), 'progress': v.get('RefreshProgress')})
    return out


def _uniq_name(base, existing):
    n = base; i = 2
    while n in existing: n = '%s %d' % (base, i); i += 1
    return n


def add_folder(path, ctype='movies'):
    if ctype not in TYPES: raise ValueError('type inconnu')
    path = os.path.normpath(path)
    if not os.path.isdir(path): raise ValueError('dossier introuvable : %s' % path)
    cur = folders()
    for f in cur:
        if any(os.path.normcase(os.path.normpath(p)) == os.path.normcase(path) for p in f['paths']): return {'deja': True, 'name': f['name']}
    name = _uniq_name(os.path.basename(path.rstrip('\\/')) or path[:2], {f['name'] for f in cur})
    opts = {'LibraryOptions': {'EnableRealtimeMonitor': True, 'PathInfos': [{'Path': path}], 'PreferredMetadataLanguage': 'fr', 'MetadataCountryCode': 'FR',
                               'EnableChapterImageExtraction': False, 'ExtractChapterImagesDuringLibraryScan': False, 'EnableInternetProviders': True,
                               'SaveLocalMetadata': False, 'EnableEmbeddedTitles': False, 'AutomaticRefreshIntervalDays': 0}}
    q = urllib.parse.urlencode({'name': name, 'collectionType': ctype, 'refreshLibrary': 'true'})
    req('/Library/VirtualFolders?' + q, opts, token=_tok(), timeout=60)
    _log('bibliothèque ajoutée', name, path, ctype)
    return {'ok': True, 'name': name}


def remove_folder(name):
    q = urllib.parse.urlencode({'name': name, 'refreshLibrary': 'true'})
    req('/Library/VirtualFolders?' + q, method='DELETE', token=_tok(), timeout=60)
    _log('bibliothèque retirée', name)
    return {'ok': True}


def scan():
    req('/Library/Refresh', {}, token=_tok(), timeout=30); return {'ok': True}


def counts():
    try: return req('/Items/Counts', token=_tok(), timeout=8)
    except Exception: return None
