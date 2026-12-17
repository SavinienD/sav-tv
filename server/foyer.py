r"""Sav TV — profil du foyer : comptes et personnalisation (savtv_accounts).
Le profil vit dans %ProgramData%\SavTV\profil.json (SAVTV_PROFIL = autre fichier, SAVTV_DATA = autre dossier ; tests).
Les jetons (Twitch) sont à part dans %ProgramData%\SavTV\accounts\jetons.json (ACL restreinte), jamais envoyés à la télé ni au PC.
Aucun compte ni chaîne par défaut : un foyer neuf part d'un profil vide.
Routes (relay.py -> handle(h, p), p = segments après 'foyer') :
  GET  foyer/profil.json                         vue publique du profil (sans jeton)
  GET  foyer/reglages?foyer=&langue=&pays=       nom du foyer, langue, pays
  GET  foyer/reglages?soustitres=mwo0           apparence des sous-titres de la télé (subst.js : taille, couleur, fond, police)
  GET  foyer/tw/code                             Twitch : code d'appareil (twitch.tv/activate)
  GET  foyer/tw/etat                             Twitch : attente | ok | expire | refuse (+ compte)
  GET  foyer/tw/sync                             Twitch : relit les chaînes suivies
  GET  foyer/tw/deconnecter                      Twitch : oublie le compte et ses suivis
  GET  foyer/tw/ajouter?login=  | retirer?login=   streamers ajoutés / retirés à la main
  GET  foyer/tw/cherche?q=                       recherche de chaînes Twitch
  GET  foyer/yt/cherche?q=                       recherche de chaînes YouTube (nom, @pseudo, lien, UC…)
  GET  foyer/yt/ajouter?id=UC…|q=@pseudo         ajoute une chaîne   | yt/retirer?id=UC…  | yt/vider
  POST foyer/yt/import                           corps = subscriptions.csv (Google Takeout) -> chaînes ajoutées
  GET  foyer/mus/pays.json                       pays disponibles pour le top musique
  GET  foyer/mus/pays?c=FR                       pays du top musique
  GET  foyer/mus/fav/ajouter?it={json} | mus/fav/retirer?id=
  GET  foyer/pc                                  page de réglages pour le PC (pc/foyer.html)
API pour relay.py : rev(), yt_ids(), tw_logins(), langue(), pays(), mus_sources(), mus_fav()."""
import csv, io, json, os, re, threading, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get('SAVTV_DATA') or (os.path.join(os.environ.get('ProgramData') or r'C:\ProgramData', 'SavTV') if os.name == 'nt'
                                        else os.path.join(os.path.expanduser('~'), '.local', 'share', 'savtv'))   # Linux (Oracle, Raspberry Pi)
PROFF = os.environ.get('SAVTV_PROFIL') or os.path.join(DATA, 'profil.json')   # SAVTV_PROFIL : banc de test (copie du profil)
SECF = os.environ.get('SAVTV_JETONS') or (os.path.join(os.path.dirname(PROFF), 'jetons.json') if os.environ.get('SAVTV_PROFIL')
                                          else os.path.join(DATA, 'accounts', 'jetons.json'))   # accounts\ : SYSTEM + admins + compte du relais
LOGF = os.path.join(ROOT, 'relay.log')
_G = globals()   # rechargement à chaud (_fresh) : on garde l'état en mémoire (code Twitch en cours, verrous, caches)
LOCK = _G.get('LOCK') or threading.RLock()
TW_TV = 'ue6666qo983tsx6so1t0vnawi233wa'   # client public de l'appli Twitch TV : seul à accepter le code d'appareil sans secret
TW_WEB = 'kimne78kx3ncx6brgo4mv6wki5h1ko'  # client du site (GQL public : profils, lives, recherche)
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
UC = re.compile(r'UC[A-Za-z0-9_-]{22}')
LOGIN = re.compile(r'[a-z0-9_]{2,30}')
MAX_YT = 500; MAX_TW = 300; MAX_FAV = 300

# pays du top musique : nom, playlist Deezer « Top … » (compte Deezer Charts), Top 50 Spotify. YouTube Music : lu dans ses classements.
PAYS = {
 'FR': ('France', 1109890291, '37i9dQZEVXbIPWwFssbupI'), 'BE': ('Belgique', 1266968331, '37i9dQZEVXbJNSeeHswcKB'),
 'CH': ('Suisse', 1313617925, '37i9dQZEVXbJiyhoAPEfMK'), 'CA': ('Canada', 1652248171, '37i9dQZEVXbKj23U1GF4IR'),
 'LU': ('Luxembourg', None, '37i9dQZEVXbKGcyg6TFGx6'), 'MA': ('Maroc', 1362512715, '37i9dQZEVXbJU9eQpX8gPT'),
 'DZ': ('Algérie', 1362501015, None), 'TN': ('Tunisie', 1362525375, None), 'CI': ("Côte d'Ivoire", 1362497945, None),
 'SN': ('Sénégal', 1362523075, None), 'GB': ('Royaume-Uni', 1111142221, '37i9dQZEVXbLnolsZ8PSNw'),
 'US': ('États-Unis', 1313621735, '37i9dQZEVXbLRQDuF5jeBp'), 'ES': ('Espagne', 1116190041, '37i9dQZEVXbNFJfN1Vw8d9'),
 'IT': ('Italie', 1116187241, '37i9dQZEVXbIQnj7RRhdSX'), 'DE': ('Allemagne', 1111143121, '37i9dQZEVXbJiZcmkrIHGU'),
 'PT': ('Portugal', 1362519755, '37i9dQZEVXbKyJS56d1pgi'), 'NL': ('Pays-Bas', 1266971851, '37i9dQZEVXbKCF6dqVpDkS'),
 'MONDE': ('Monde', 3155776842, '37i9dQZEVXbMDoHDwVN2tF'),
}
LANGUES = {'fr': 'Français', 'en': 'English', 'es': 'Español', 'it': 'Italiano', 'de': 'Deutsch', 'pt': 'Português', 'nl': 'Nederlands', 'ar': 'العربية'}


def log(*a):
    try:
        with open(LOGF, 'a', encoding='utf-8') as f: f.write(time.strftime('%m-%d %H:%M:%S ') + 'foyer ' + ' '.join(map(str, a)) + '\n')
    except OSError: pass


# ---------------------------------------------------------------- stockage
def vide():
    return {'v': 1, 'rev': 0, 'foyer': '', 'langue': 'fr', 'pays': 'FR',
            'twitch': {'compte': None, 'suivis': [], 'favoris': [], 'retires': [], 'infos': {}, 'maj': 0},
            'youtube': {'chaines': [], 'maj': 0},
            'musique': {'pays': '', 'favoris': []}}

_P = _G.get('_P') or {'m': None, 'd': None}


def _read(fp, default):
    try:
        with open(fp, encoding='utf-8-sig') as f: return json.load(f)
    except FileNotFoundError: return default
    except Exception as e:
        log('lecture illisible', os.path.basename(fp), repr(e)[:100])
        try: os.replace(fp, fp + '.illisible-%d' % int(time.time()))   # garde le fichier abîmé, repart de zéro
        except OSError: pass
        return default


def _write(fp, d):
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    tmp = fp + '.tmp%d' % threading.get_ident()
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=1)
    for i in range(20):
        try: os.replace(tmp, fp); return
        except PermissionError: time.sleep(0.05)   # antivirus / lecteur concurrent sous Windows
    os.replace(tmp, fp)


def charge():
    """Profil courant (dict partagé : ne pas modifier hors de maj())."""
    with LOCK:
        try: m = os.path.getmtime(PROFF)
        except OSError: m = None
        if _P['d'] is None or m != _P['m']:
            d = _read(PROFF, None) if m is not None else None
            base = vide()
            if isinstance(d, dict):
                for k, v in d.items():
                    if isinstance(v, dict) and isinstance(base.get(k), dict): base[k].update(v)
                    else: base[k] = v
            _P['d'] = base; _P['m'] = m
        return _P['d']


def maj(fn):
    """Applique fn(profil) sous verrou puis enregistre (rev + 1)."""
    with LOCK:
        d = json.loads(json.dumps(charge()))
        r = fn(d)
        d['rev'] = int(d.get('rev') or 0) + 1
        _write(PROFF, d); _P['d'] = d
        try: _P['m'] = os.path.getmtime(PROFF)
        except OSError: _P['m'] = None
        return r


def secrets():
    with LOCK: return _read(SECF, {})


def set_secret(k, v):
    with LOCK:
        neuf = not os.path.exists(SECF); dneuf = not os.path.isdir(os.path.dirname(SECF))
        s = _read(SECF, {})
        if v is None: s.pop(k, None)
        else: s[k] = v
        _write(SECF, s)
        if dneuf and os.path.basename(os.path.dirname(SECF)) == 'accounts': _proteger(os.path.dirname(SECF))
        if neuf: _proteger(SECF)


def _proteger(fp):
    """jetons.json : lisible seulement par le compte qui fait tourner le relais, SYSTEM et les administrateurs (ProgramData est lisible par tous)."""
    if os.name != 'nt': os.chmod(fp, 0o600); return
    try:
        import subprocess
        w = subprocess.run(['whoami', '/user', '/fo', 'csv', '/nh'], capture_output=True, timeout=20, stdin=subprocess.DEVNULL, creationflags=0x08000000)
        sid = re.search(rb'S-1-[0-9-]+', w.stdout); u = '*' + sid.group(0).decode() if sid else '*S-1-5-18'   # SID du compte du relais (service : SYSTEM)
        g = ':(OI)(CI)F' if os.path.isdir(fp) else ':F'
        r = subprocess.run(['icacls', fp, '/inheritance:r', '/grant:r', u + g, '*S-1-5-18' + g, '*S-1-5-32-544' + g], capture_output=True,
                           timeout=20, stdin=subprocess.DEVNULL, creationflags=0x08000000)
        if r.returncode: log('icacls', r.returncode, (r.stdout + r.stderr)[-150:].decode('cp850', 'replace'))
    except Exception as e: log('icacls', repr(e)[:100])


# ---------------------------------------------------------------- API pour relay.py
def rev(): return int(charge().get('rev') or 0)
def langue(): return charge().get('langue') or 'fr'
def pays(): return charge().get('pays') or 'FR'


def yt_ids(n=None):
    """Chaînes YouTube du foyer, dans l'ordre (ajoutées à la main d'abord, puis Takeout)."""
    L = charge()['youtube'].get('chaines') or []
    L = [c for c in L if c.get('src') != 'takeout'] + [c for c in L if c.get('src') == 'takeout']
    ids = [c['id'] for c in L if UC.fullmatch(c.get('id', ''))]
    return ids[:n] if n else ids


def yt_noms():
    return {c['id']: c.get('nom', '') for c in charge()['youtube'].get('chaines') or []}


def tw_logins():
    """« Tes streamers » : ajoutés à la main puis chaînes suivies du compte, moins ceux retirés."""
    t = charge()['twitch']; out = []; ret = set(t.get('retires') or [])
    for l in list(t.get('favoris') or []) + [s['login'] for s in t.get('suivis') or []]:
        if l and l not in out and l not in ret: out.append(l)
    return out[:MAX_TW]


def mus_pays():
    d = charge(); c = (d['musique'].get('pays') or d.get('pays') or 'FR').upper()
    return c if c in PAYS else 'FR'


_YTM = _G.get('_YTM') or {}
def _ytm_chart(gl):
    """Playlist « classement » YouTube Music du pays (premier PL4fGSI1pDJn… de FEmusic_charts), gardée 24 h."""
    c = _YTM.get(gl)
    if c and time.time() - c[0] < 86400: return c[1]
    pid = None
    try:
        body = {'context': {'client': {'clientName': 'WEB_REMIX', 'clientVersion': '1.20261201.01.00', 'hl': 'fr', 'gl': gl if gl != 'MONDE' else 'US'}},
                'browseId': 'FEmusic_charts', 'formData': {'selectedValues': [gl if gl != 'MONDE' else 'ZZ']}}
        t = _post_json('https://music.youtube.com/youtubei/v1/browse?prettyPrint=false', body, {'Origin': 'https://music.youtube.com', 'Referer': 'https://music.youtube.com/'}, raw=True)
        m = re.search(r'PL4fGSI1pDJn[A-Za-z0-9_-]{20,30}', t); pid = m.group(0) if m else None
    except Exception as e: log('ytm charts', gl, repr(e)[:100])
    if pid or not c: _YTM[gl] = (time.time(), pid)
    return pid or (c and c[1])


def mus_sources(c=None):
    """{'pays','nom','ytm','deezer','spotify'} pour le top musique (None = source absente pour ce pays)."""
    c = (c or mus_pays()).upper(); nom, dz, sp = PAYS.get(c, PAYS['FR'])
    return {'pays': c, 'nom': nom, 'ytm': _ytm_chart(c), 'deezer': dz, 'spotify': sp}


def mus_fav(): return list(charge()['musique'].get('favoris') or [])


# ---------------------------------------------------------------- HTTP sortant
def _http(u, data=None, headers=None, timeout=15, method=None):
    h = dict(UA); h.update(headers or {})
    rq = urllib.request.Request(u, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r: return r.status, r.read()
    except urllib.error.HTTPError as e:
        try: b = e.read()
        except Exception: b = b''
        return e.code, b


def _post_json(u, body, headers=None, raw=False, timeout=15):
    h = {'Content-Type': 'application/json'}; h.update(headers or {})
    st, b = _http(u, json.dumps(body).encode(), h, timeout)
    if st != 200: raise RuntimeError('HTTP %d %s' % (st, b[:120]))
    return b.decode('utf-8', 'replace') if raw else json.loads(b)


def _form(u, fields, timeout=15):
    st, b = _http(u, urllib.parse.urlencode(fields).encode(), {'Content-Type': 'application/x-www-form-urlencoded'}, timeout)
    try: j = json.loads(b)
    except Exception: j = {'message': b[:200].decode('utf-8', 'replace')}
    return st, j


def gql(q, cid=TW_WEB, token=None):
    h = {'Client-ID': cid}
    if token: h['Authorization'] = 'OAuth ' + token
    return _post_json('https://gql.twitch.tv/gql', {'query': q}, h)


# ---------------------------------------------------------------- Twitch
DEV = _G.get('DEV', {})   # code d'appareil en cours (gardé au rechargement : sinon le code affiché sur la télé ne marche plus) (un seul à la fois pour le foyer)
_DEVL = _G.get('_DEVL') or threading.Lock()   # état du code d'appareil : jamais LOCK (profil) pendant un appel réseau (ordre : _DEVL -> _TOKL -> LOCK)
_TOKL = _G.get('_TOKL') or threading.Lock()   # un seul renouvellement de jeton à la fois (refresh_token Twitch à usage unique)


def tw_code():
    with _DEVL:
        if DEV.get('exp', 0) - time.time() > 60: return _dev_pub()
        st, j = _form('https://id.twitch.tv/oauth2/device', {'client_id': TW_TV, 'scopes': 'user:read:follows'})
        if st != 200 or 'user_code' not in j: raise RuntimeError('Twitch refuse le code : %s' % j.get('message', st))
        DEV.clear(); DEV.update({'dc': j['device_code'], 'code': j['user_code'], 'exp': time.time() + int(j.get('expires_in', 1800)),
                                 'iv': int(j.get('interval', 5)), 'next': time.time() + int(j.get('interval', 5)), 'etat': 'attente'})
        log('twitch code demandé')
        return _dev_pub()


def _dev_pub():
    return {'etat': DEV.get('etat', 'aucun'), 'code': DEV.get('code', ''), 'uri': 'twitch.tv/activate',
            'url': 'https://www.twitch.tv/activate?device-code=' + DEV.get('code', ''), 'expire_s': max(0, int(DEV.get('exp', 0) - time.time()))}


def tw_etat():
    with _DEVL:
        if not DEV:
            c = charge()['twitch'].get('compte')
            return {'etat': 'ok' if c else 'aucun', 'compte': c}
        if DEV.get('etat') in ('ok', 'refuse', 'expire'): r = _dev_pub(); r['compte'] = charge()['twitch'].get('compte'); return r
        if time.time() > DEV['exp']: DEV['etat'] = 'expire'; return _dev_pub()
        if time.time() < DEV['next']: return _dev_pub()
        DEV['next'] = time.time() + DEV['iv']
        st, j = _form('https://id.twitch.tv/oauth2/token', {'client_id': TW_TV, 'scopes': 'user:read:follows', 'device_code': DEV['dc'],
                                                            'grant_type': 'urn:ietf:params:oauth:grant-type:device_code'})
        if st == 200 and j.get('access_token'):
            _tw_store(j)
            try: c = _tw_whoami()
            except Exception as e: log('twitch whoami', repr(e)[:120]); c = None
            if not c: DEV['etat'] = 'refuse'; return _dev_pub()
            DEV['etat'] = 'ok'; log('twitch connecté', c['login'])
            threading.Thread(target=_sync_fond, daemon=True).start()
            r = _dev_pub(); r['compte'] = c; return r
        m = str(j.get('message', '')).lower()
        if 'pending' in m: return _dev_pub()
        if 'slow' in m: DEV['iv'] += 5; return _dev_pub()
        if 'denied' in m: DEV['etat'] = 'refuse'
        else: DEV['etat'] = 'expire'; log('twitch code', st, m[:80])
        return _dev_pub()


def _tw_store(j):
    s = secrets().get('twitch') or {}
    s.update({'access': j['access_token'], 'refresh': j.get('refresh_token') or s.get('refresh', ''), 'exp': time.time() + int(j.get('expires_in') or 3600)})
    set_secret('twitch', s)


def tw_token():
    s = secrets().get('twitch')
    if not s: return None
    if s.get('exp', 0) - time.time() > 300: return s['access']
    with _TOKL:
        s = secrets().get('twitch')   # relu sous verrou : un autre thread vient peut-être de renouveler
        if not s: return None
        if s.get('exp', 0) - time.time() > 300: return s['access']
        if not s.get('refresh'): return None
        st, j = _form('https://id.twitch.tv/oauth2/token', {'client_id': TW_TV, 'grant_type': 'refresh_token', 'refresh_token': s['refresh']})
        if st == 200 and j.get('access_token'): _tw_store(j); return j['access_token']
        log('twitch refresh refusé', st, str(j.get('message', ''))[:80])
        if st in (400, 401): set_secret('twitch', None); maj(lambda d: d['twitch'].update({'compte': None}))   # jeton révoqué : reconnecter
        return None


def _tw_whoami():
    tok = tw_token()
    st, b = _http('https://id.twitch.tv/oauth2/validate', headers={'Authorization': 'OAuth ' + tok})
    if st != 200: return None
    v = json.loads(b); login = v.get('login'); uid = v.get('user_id')
    img, nom = '', login
    try:
        u = gql('query{user(login:%s){displayName profileImageURL(width:150)}}' % json.dumps(login))['data']['user'] or {}
        img = u.get('profileImageURL') or ''; nom = u.get('displayName') or login
    except Exception: pass
    c = {'login': login, 'id': uid, 'nom': nom, 'img': img, 'depuis': int(time.time())}
    s = secrets().get('twitch') or {}; s.update({'login': login, 'user_id': uid}); set_secret('twitch', s)
    maj(lambda d: d['twitch'].update({'compte': c}))
    return c


def _suivis_helix(tok, uid):
    out, cur = [], None
    while len(out) < MAX_TW:
        u = 'https://api.twitch.tv/helix/channels/followed?first=100&user_id=' + urllib.parse.quote(uid) + ('&after=' + urllib.parse.quote(cur) if cur else '')
        st, b = _http(u, headers={'Client-Id': TW_TV, 'Authorization': 'Bearer ' + tok})
        if st != 200: raise RuntimeError('helix %d %s' % (st, b[:100]))
        j = json.loads(b); out += [x['broadcaster_login'] for x in j.get('data', [])]
        cur = (j.get('pagination') or {}).get('cursor')
        if not cur: break
    return out


def _suivis_gql(tok):
    out, cur = [], None
    while len(out) < MAX_TW:
        q = 'query{currentUser{follows(first:100%s){edges{cursor node{login}} pageInfo{hasNextPage}}}}' % (',after:' + json.dumps(cur) if cur else '')
        j = gql(q, TW_TV, tok); f = (((j.get('data') or {}).get('currentUser') or {}).get('follows')) or {}
        E = f.get('edges') or []; out += [e['node']['login'] for e in E if e.get('node')]
        if not (f.get('pageInfo') or {}).get('hasNextPage') or not E: break
        cur = E[-1]['cursor']
    return out


def tw_infos(logins):
    """login -> {login, nom, img} (GQL public, par paquets de 100)."""
    res = {}
    for i in range(0, len(logins), 100):
        part = logins[i:i + 100]
        try:
            for u in gql('query{users(logins:%s){login displayName profileImageURL(width:150)}}' % json.dumps(part))['data']['users'] or []:
                if u: res[u['login']] = {'login': u['login'], 'nom': u['displayName'], 'img': u['profileImageURL']}
            _TW_OK['t'] = time.time()   # Twitch a répondu : un login absent n'existe vraiment pas
        except Exception as e: log('twitch infos', repr(e)[:100])
    return res
_TW_OK = _G.get('_TW_OK', {})


def tw_sync():
    """Relit les chaînes suivies du compte connecté (Helix, sinon GQL)."""
    tok = tw_token(); s = secrets().get('twitch') or {}
    if not tok or not s.get('user_id'): return {'ok': 0, 'err': 'pas de compte Twitch connecté'}
    try: L = _suivis_helix(tok, s['user_id']); via = 'helix'
    except Exception as e:
        log('twitch helix', repr(e)[:120])
        try: L = _suivis_gql(tok); via = 'gql'
        except Exception as e2: log('twitch gql', repr(e2)[:120]); return {'ok': 0, 'err': 'Twitch ne donne pas la liste des chaînes suivies'}
    inf = tw_infos(L)
    S = [inf.get(l) or {'login': l, 'nom': l, 'img': ''} for l in L]
    maj(lambda d: d['twitch'].update({'suivis': S, 'maj': int(time.time())}))
    log('twitch suivis', len(S), via)
    return {'ok': 1, 'n': len(S)}


_LIVE = _G.get('_LIVE') or {'t': 0, 'k': None, 'd': []}


def tw_live():
    """Streamers du foyer actuellement en direct (pour la rangée Twitch de l'accueil), gardé 60 s."""
    L = tw_logins()[:100]
    if not L: return []
    if _LIVE['k'] == L and time.time() - _LIVE['t'] < 60: return _LIVE['d']
    try:
        j = gql('query{users(logins:%s){login displayName stream{title viewersCount game{name} previewImageURL(width:768,height:432)}}}' % json.dumps(L))
        out = []
        for u in (j.get('data') or {}).get('users') or []:
            s = u and u.get('stream')
            if s: out.append({'login': u['login'], 'name': u['displayName'], 'title': s.get('title') or '', 'viewers': s.get('viewersCount') or 0,
                              'game': (s.get('game') or {}).get('name', ''), 'preview': s.get('previewImageURL') or '', 'fav': 1})
        out.sort(key=lambda x: -x['viewers'])
        _LIVE.update({'t': time.time(), 'k': L, 'd': out})
    except Exception as e: log('twitch live', repr(e)[:100])
    return _LIVE['d']


def tw_deconnecter():
    with _DEVL:
        s = secrets().get('twitch') or {}
        if s.get('access'):
            try: _http('https://id.twitch.tv/oauth2/revoke', urllib.parse.urlencode({'client_id': TW_TV, 'token': s['access']}).encode(), {'Content-Type': 'application/x-www-form-urlencoded'})
            except Exception: pass
        set_secret('twitch', None); DEV.clear()
        maj(lambda d: d['twitch'].update({'compte': None, 'suivis': [], 'maj': 0}))
    return {'ok': 1}


def tw_cherche(q):
    q = q.strip()[:60]
    if not q: return []
    j = gql('query{searchFor(userQuery:%s,platform:"web",target:{index:CHANNEL}){channels{items{login displayName profileImageURL(width:150) followers{totalCount} stream{viewersCount}}}}}' % json.dumps(q))
    it = ((((j.get('data') or {}).get('searchFor') or {}).get('channels') or {}).get('items')) or []
    return [{'login': x['login'], 'nom': x.get('displayName') or x['login'], 'img': x.get('profileImageURL') or '',
             'abonnes': ((x.get('followers') or {}).get('totalCount')), 'live': bool(x.get('stream'))} for x in it[:12]]


def tw_ajouter(login):
    login = login.strip().lower().lstrip('@')
    m = re.search(r'twitch\.tv/([A-Za-z0-9_]{2,30})', login)
    if m: login = m.group(1).lower()
    if not LOGIN.fullmatch(login): raise ValueError('pseudo Twitch invalide')
    inf = tw_infos([login]).get(login)
    if inf is None and _TW_OK.get('t', 0) > time.time() - 60: raise ValueError('chaîne Twitch « %s » introuvable' % login)
    def f(d):
        t = d['twitch']; t['favoris'] = [login] + [x for x in t.get('favoris') or [] if x != login]
        t['favoris'] = t['favoris'][:MAX_TW]; t['retires'] = [x for x in t.get('retires') or [] if x != login]
        if inf: t.setdefault('infos', {})[login] = {'nom': inf['nom'], 'img': inf['img']}
    maj(f); return {'ok': 1, 'login': login, 'nom': (inf or {}).get('nom', login)}


def tw_retirer(login):
    login = login.strip().lower()
    def f(d):
        t = d['twitch']; t['favoris'] = [x for x in t.get('favoris') or [] if x != login]
        if any(s['login'] == login for s in t.get('suivis') or []) and login not in (t.get('retires') or []): t.setdefault('retires', []).append(login)
    maj(f); return {'ok': 1}


# ---------------------------------------------------------------- YouTube
def _yt_ctx(): return {'client': {'clientName': 'WEB', 'clientVersion': '2.20261201.00.00', 'hl': langue(), 'gl': pays() if pays() != 'MONDE' else 'US'}}


def _img(u):
    u = (u or '').strip()
    if u.startswith('//'): u = 'https:' + u
    return u.replace('yt3.googleusercontent.com', 'yt3.ggpht.com')   # même image, hôte accepté par /img


def _walk(o, key, out):
    if isinstance(o, dict):
        if key in o: out.append(o[key]); return
        for v in o.values(): _walk(v, key, out)
    elif isinstance(o, list):
        for v in o: _walk(v, key, out)


def _txt(x):
    if not x: return ''
    if 'simpleText' in x: return x['simpleText']
    return ''.join(r.get('text', '') for r in x.get('runs', []))


def yt_resoudre(s):
    """Chaîne YouTube depuis un UC…, un @pseudo ou un lien -> {id, nom, img} ou None."""
    s = s.strip()
    m = UC.search(s)
    if m: return yt_infos(m.group(0))
    if s.startswith('@'): s = 'https://www.youtube.com/' + s
    if re.match(r'^(https?://)?(www\.|m\.)?youtube\.com/', s):
        if not s.startswith('http'): s = 'https://' + s
        try:
            j = _post_json('https://www.youtube.com/youtubei/v1/navigation/resolve_url?prettyPrint=false', {'context': _yt_ctx(), 'url': s})
            b = (j.get('endpoint') or {}).get('browseEndpoint') or {}
            if UC.fullmatch(b.get('browseId', '')): return yt_infos(b['browseId'])
        except Exception as e: log('yt resolve', repr(e)[:100])
    h = re.search(r'@([A-Za-z0-9._-]{3,40})', s)
    if h:   # pseudo mal écrit pour resolve_url : on cherche et on garde la chaîne qui porte exactement ce @pseudo
        try:
            for c in yt_cherche(h.group(1)):
                if c.get('pseudo', '').lower() == '@' + h.group(1).lower(): return {'id': c['id'], 'nom': c['nom'], 'img': c['img']}
        except Exception as e: log('yt pseudo', repr(e)[:100])
    return None


def yt_infos(cid):
    try:
        j = _post_json('https://www.youtube.com/youtubei/v1/browse?prettyPrint=false', {'context': _yt_ctx(), 'browseId': cid})
        m = ((j.get('metadata') or {}).get('channelMetadataRenderer')) or {}
        th = ((m.get('avatar') or {}).get('thumbnails')) or []
        return {'id': cid, 'nom': m.get('title') or cid, 'img': _img(th[-1]['url'] if th else '')}
    except Exception as e:
        log('yt infos', cid, repr(e)[:100]); return {'id': cid, 'nom': '', 'img': ''}


def yt_cherche(q):
    q = q.strip()[:80]
    if not q: return []
    if UC.search(q) or q.startswith('@') or 'youtube.com/' in q:
        r = yt_resoudre(q)
        if r and r.get('nom'): return [r]
    j = _post_json('https://www.youtube.com/youtubei/v1/search?prettyPrint=false', {'context': _yt_ctx(), 'query': q, 'params': 'EgIQAg=='})
    R = []; _walk(j, 'channelRenderer', R); out = []
    for c in R[:12]:
        th = ((c.get('thumbnail') or {}).get('thumbnails')) or []
        a, b = _txt(c.get('subscriberCountText')), _txt(c.get('videoCountText'))
        handle, abo = (a, b) if a.startswith('@') else (b if b.startswith('@') else '', a if not a.startswith('@') else b)
        out.append({'id': c.get('channelId', ''), 'nom': _txt(c.get('title')), 'img': _img(th[-1]['url'] if th else ''),
                    'abonnes': abo.replace('\xa0', ' ').replace('\u202f', ' '), 'pseudo': handle})
    return [x for x in out if UC.fullmatch(x['id'])]


def yt_ajouter(cid=None, nom='', img='', q=None, src='recherche'):
    if q and not cid:
        r = yt_resoudre(q)
        if not r: raise ValueError('chaîne YouTube introuvable')
        cid, nom, img = r['id'], r['nom'], r['img']
    if not cid or not UC.fullmatch(cid): raise ValueError('identifiant de chaîne invalide')
    if not nom:
        r = yt_infos(cid); nom, img = r['nom'], r['img']
    it = {'id': cid, 'nom': nom[:120], 'img': _img(img), 'src': src}
    def f(d):
        y = d['youtube']; L = [x for x in y.get('chaines') or [] if x.get('id') != cid]
        y['chaines'] = ([it] + L)[:MAX_YT]; y['maj'] = int(time.time())
    maj(f); return {'ok': 1, 'chaine': it}


def yt_retirer(cid):
    maj(lambda d: d['youtube'].update({'chaines': [x for x in d['youtube'].get('chaines') or [] if x.get('id') != cid], 'maj': int(time.time())}))
    return {'ok': 1}


def lire_takeout(raw):
    """subscriptions.csv de Google Takeout (en-tête anglais ou français, virgule ou point-virgule) -> [(id, nom)]."""
    if isinstance(raw, bytes):
        for enc in ('utf-8-sig', 'utf-16', 'cp1252'):
            try: raw = raw.decode(enc); break
            except UnicodeDecodeError: continue
        else: raw = raw.decode('utf-8', 'replace')
    raw = raw.lstrip('\ufeff')
    head = raw.split('\n', 1)[0]
    delim = ';' if head.count(';') > head.count(',') else ','
    out, seen = [], set()
    for row in csv.reader(io.StringIO(raw), delimiter=delim):
        cells = [c.strip() for c in row]
        cid = next((m.group(0) for c in cells for m in [UC.search(c)] if m), None)
        if not cid or cid in seen: continue
        seen.add(cid)
        last = max(i for i, c in enumerate(cells) if UC.search(c) or c.lower().startswith('http'))
        out.append((cid, delim.join(cells[last + 1:]).strip()))   # titre = tout ce qui suit l'URL (virgules non échappées comprises)
    return out


def yt_import(raw):
    L = lire_takeout(raw)
    if not L: raise ValueError("aucun abonnement trouvé : choisis le fichier subscriptions.csv (Takeout > YouTube > abonnements)")
    res = {}
    def f(d):
        y = d['youtube']; cur = y.get('chaines') or []; have = {x['id'] for x in cur}; n = 0
        for cid, nom in L:
            if cid in have: continue
            cur.append({'id': cid, 'nom': nom[:120], 'img': '', 'src': 'takeout'}); have.add(cid); n += 1
        y['chaines'] = cur[:MAX_YT]; y['maj'] = int(time.time())
        res.update({'ok': 1, 'lus': len(L), 'ajoutees': n, 'total': len(y['chaines'])})
    maj(f)
    threading.Thread(target=_yt_completer, daemon=True).start()
    log('yt import', res)
    return res


def _yt_completer():
    """Complète en fond les avatars manquants (Takeout ne les donne pas), 4 à la fois."""
    import concurrent.futures as cf
    todo = [x['id'] for x in charge()['youtube'].get('chaines') or [] if not x.get('img')][:MAX_YT]
    if not todo: return
    with cf.ThreadPoolExecutor(4) as ex: infos = {r['id']: r for r in ex.map(yt_infos, todo) if r and r.get('img')}
    def f(d):
        for x in d['youtube'].get('chaines') or []:
            r = infos.get(x['id'])
            if r and not x.get('img'): x['img'] = r['img']; x['nom'] = x.get('nom') or r['nom']
    if infos: maj(f)


# ---------------------------------------------------------------- Musique
def mus_set_pays(c):
    c = (c or '').upper()
    if c not in PAYS: raise ValueError('pays inconnu')
    maj(lambda d: d['musique'].update({'pays': c})); return {'ok': 1, 'pays': c, 'nom': PAYS[c][0]}


def mus_fav_ajouter(it):
    """it = {t, a, img, y (id vidéo YouTube) ou q (« artiste titre »)} ; id stable = y ou q."""
    if not isinstance(it, dict): raise ValueError('favori invalide')
    y = str(it.get('y') or ''); k = str(it.get('k') or '')
    if not y and k.startswith('y_'):
        try: y = bytes.fromhex(k[2:]).decode()
        except Exception: y = ''
    if y and not re.fullmatch(r'[A-Za-z0-9_-]{11}', y): raise ValueError('vidéo invalide')
    q = ' '.join(str(it.get('q') or '%s %s' % (it.get('a') or '', it.get('t') or '')).split())[:160]
    fid = y or q
    if not fid: raise ValueError('favori vide')
    f_ = {'id': fid, 't': str(it.get('t') or '')[:160], 'a': str(it.get('a') or '')[:120], 'img': str(it.get('img') or '')[:400], 'y': y, 'q': '' if y else q}
    def f(d):
        L = [x for x in d['musique'].get('favoris') or [] if x.get('id') != fid]
        d['musique']['favoris'] = ([f_] + L)[:MAX_FAV]
    maj(f); return {'ok': 1, 'fav': f_}


def mus_fav_retirer(fid):
    maj(lambda d: d['musique'].update({'favoris': [x for x in d['musique'].get('favoris') or [] if x.get('id') != fid]}))
    return {'ok': 1}


# ---------------------------------------------------------------- vue publique + réglages
def vue():
    d = json.loads(json.dumps(charge()))
    t = d['twitch']; t['connecte'] = bool(t.get('compte')); t['streamers'] = tw_logins()
    I = dict(t.get('infos') or {}); I.update({s['login']: {'nom': s.get('nom'), 'img': s.get('img'), 'suivi': 1} for s in t.get('suivis') or []})
    t['details'] = {l: I.get(l) or {'nom': l, 'img': ''} for l in t['streamers']}
    if t.get('compte'): t['compte'] = {k: t['compte'].get(k) for k in ('login', 'nom', 'img', 'depuis')}
    d['musique']['pays_effectif'] = mus_pays(); d['musique']['pays_nom'] = PAYS[mus_pays()][0]
    d['youtube']['n'] = len(d['youtube'].get('chaines') or [])
    return d


def reglages(qs):
    def f(d):
        if 'foyer' in qs: d['foyer'] = qs['foyer'][0].strip()[:60]
        if 'langue' in qs and qs['langue'][0] in LANGUES: d['langue'] = qs['langue'][0]
        if 'pays' in qs and qs['pays'][0].upper() in PAYS: d['pays'] = qs['pays'][0].upper()
        if re.fullmatch(r'[smlx][wycgp][nob][01]', (qs.get('soustitres') or [''])[0]): d['soustitres'] = qs['soustitres'][0]
    maj(f); return vue()


_SYNC = _G.get('_SYNC') or {'busy': False, 'essai': 0.0}; _SYNCL = _G.get('_SYNCL') or threading.Lock()


def _sync_fond():
    """tw_sync en thread de fond : une erreur réseau (URLError, DNS lent) est journalisée, jamais une trace de thread mort."""
    try: tw_sync()
    except Exception as e: log('twitch sync', repr(e)[:120])
    finally: _SYNC['busy'] = False


def auto_sync():
    """À appeler de temps en temps (relais) : relit les suivis Twitch toutes les 6 h. Un seul thread à la fois,
    et au plus un essai par 10 min si Twitch ne répond pas (sinon un thread de plus à chaque GET /foyer/profil.json)."""
    t = charge()['twitch']
    if t.get('compte') and time.time() - (t.get('maj') or 0) > 6 * 3600:
        with _SYNCL:
            if _SYNC['busy'] or time.time() - _SYNC['essai'] < 600: return
            _SYNC.update({'busy': True, 'essai': time.time()})
        threading.Thread(target=_sync_fond, daemon=True).start()


# ---------------------------------------------------------------- HTTP entrant
_MT = os.path.getmtime(os.path.abspath(__file__))


def _fresh():
    try:
        if os.path.getmtime(os.path.abspath(__file__)) != _MT:
            import importlib, sys
            m = importlib.reload(sys.modules[__name__]); log('rechargé'); return m
    except Exception as e: log('rechargement impossible', repr(e)[:120])
    return None


def _json(h, d, code=200): return h.send(code, json.dumps(d, ensure_ascii=False).encode(), 'application/json')


def handle(h, p):
    m = _fresh()
    if m is not None: return m.handle(h, p)
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    a = lambda k, dflt='': (qs.get(k) or [dflt])[0]
    try:
        if p == ['profil.json']: auto_sync(); return _json(h, vue())
        if p == ['reglages']: return _json(h, reglages(qs))
        if p == ['pc'] or p == ['pc', 'foyer.html']:
            fp = os.path.join(ROOT, 'pc', 'foyer.html')
            return h.send(200, open(fp, 'rb').read(), 'text/html; charset=utf-8') if os.path.exists(fp) else h.send(404)
        if p[:1] == ['tw']:
            c = p[1:]
            if c == ['code']: return _json(h, tw_code())
            if c == ['etat']: return _json(h, tw_etat())
            if c == ['sync']: return _json(h, tw_sync())
            if c == ['deconnecter']: return _json(h, tw_deconnecter())
            if c == ['ajouter']: return _json(h, tw_ajouter(a('login')))
            if c == ['retirer']: return _json(h, tw_retirer(a('login')))
            if c == ['cherche']: return _json(h, tw_cherche(a('q')))
            if c == ['live.json']: return _json(h, tw_live())
        if p[:1] == ['yt']:
            c = p[1:]
            if c == ['cherche']: return _json(h, yt_cherche(a('q')))
            if c == ['ajouter']: return _json(h, yt_ajouter(a('id') or None, a('nom'), a('img'), q=a('q') or None))
            if c == ['retirer']: return _json(h, yt_retirer(a('id')))
            if c == ['vider']: maj(lambda d: d['youtube'].update({'chaines': []})); return _json(h, {'ok': 1})
        if p[:1] == ['mus']:
            c = p[1:]
            if c == ['pays.json']: return _json(h, [{'c': k, 'nom': v[0]} for k, v in PAYS.items()])
            if c == ['pays']: return _json(h, mus_set_pays(a('c')))
            if c == ['fav', 'ajouter']: return _json(h, mus_fav_ajouter(json.loads(a('it', '{}'))))
            if c == ['fav', 'retirer']: return _json(h, mus_fav_retirer(a('id')))
        return h.send(404)
    except ValueError as e: return _json(h, {'ok': 0, 'err': str(e)}, 400)
    except Exception as e:
        log('erreur', p, repr(e)[:200]); return _json(h, {'ok': 0, 'err': 'service indisponible : ' + str(e)[:120]}, 502)


MAX_POST = 4 * 1024 * 1024


def handle_post(h, p):
    m = _fresh()
    if m is not None: return m.handle_post(h, p)
    try:
        n = int(h.headers.get('Content-Length') or 0)
        if n <= 0 or n > MAX_POST: return _json(h, {'ok': 0, 'err': 'fichier vide ou trop gros (4 Mo max)'}, 413)
        body = h.rfile.read(n)
        if p == ['yt', 'import']:
            ct = h.headers.get('Content-Type') or ''
            if 'multipart/form-data' in ct:   # formulaire classique : on prend la première partie fichier
                bd = re.search(r'boundary=([^;]+)', ct); bd = bd and bd.group(1).strip('"').encode()
                if bd:
                    for part in body.split(b'--' + bd):
                        if b'\r\n\r\n' in part and b'filename=' in part.split(b'\r\n\r\n', 1)[0]:
                            body = part.split(b'\r\n\r\n', 1)[1].rstrip(b'\r\n-'); break
            return _json(h, yt_import(body))
        return h.send(404)
    except ValueError as e: return _json(h, {'ok': 0, 'err': str(e)}, 400)
    except Exception as e:
        log('erreur post', p, repr(e)[:200]); return _json(h, {'ok': 0, 'err': str(e)[:120]}, 502)
