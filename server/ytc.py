"""ytc.py : compte YouTube de Sav TV (routes /yt/a/*, montées par ytv.handle). Connexion comme l'appli YouTube officielle des télés.

Connexion : flux « device code » OAuth 2 (RFC 8628) avec le client de l'appli YouTube TV (TVHTML5, celui de SmartTube / yt-dlp).
  La télé affiche un code ; on le saisit sur youtube.com/activate (ou google.com/device) ; le relais interroge Google jusqu'à validation.
  Jetons : SUR LE PC SEULEMENT, fichier yt_compte.json du dossier de données du relais (SAVTV_DATA, sinon à côté de ce fichier ;
  SAVTV_YTC_FILE pour un autre chemin). Jamais envoyés à la télé (aucune route ne les rend), rafraîchis tout seuls (5 min avant expiration).
  Repli : yt_compte_cookies.txt (export Netscape des cookies youtube.com d'un navigateur) -> en-tête SAPISIDHASH (clients WEB / WEB_REMIX).
Routes (GET, après token_ok du relais comme tout /yt/*) :
  status.json                      {on, mode, name, h, av, err, cl:{TVHTML5, WEB_REMIX, WEB}}  (aucun jeton)
  login/start.json                 nouveau code (ou le code en cours s'il vit encore) : {code, url, url2, exp, iv}
  login/poll.json                  {st: pending|ok|expired|denied|none|err, name}
  logout.json                      révoque le jeton chez Google, efface le fichier et les caches
  home.json  subs.json  hist.json  lib.json      rangées perso (cache disque + mémoire, jamais plus de 1,5 s d'attente : {pend:1} sinon)
  pl.json?id=PL…|WL|LL             playlist (vidéos)
  watch?id=&t=&d=&ev=start|prog|end   historique remonté à YouTube (playbackTracking du player TVHTML5, comme l'appli officielle)
  m/lib.json                       YouTube Music : bibliothèque (playlists, titres « J'aime », albums, artistes, vos mix)
  diag.json                        clients acceptés par le jeton + derniers codes HTTP (sans secret)
Crochets ytm.py : home() / playlist() / radio() passent ici quand un compte est connecté (accueil Music perso, playlists privées, mix perso).
Banc : SAVTV_YTC_FAKE=<dossier> -> faux compte, réponses Innertube lues dans <dossier>/<CLIENT>_<ep>_<id>.json (aucun appel à Google pour les rangées)."""
import hashlib, json, os, random, re, string, threading, time, urllib.error, urllib.parse
import ytv as Y

CLIENT_ID = '861556708454-d6dlm3lh05idd8npek18k6be8ba3oc68.apps.googleusercontent.com'  # appli YouTube TV (publique, embarquée dans l'appli)
CLIENT_SECRET = 'SboVhoG9s0rNafixCSGGKXAT'   # gitleaks:allow  secret public de l'appli YouTube TV (le même chez SmartTube / yt-dlp), pas un secret du foyer
SCOPE = 'http://gdata.youtube.com https://www.googleapis.com/auth/youtube'
OAUTH = 'https://oauth2.googleapis.com/'
def _ddir(): return os.environ.get('SAVTV_DATA') or Y.ROOT
TOKF = os.environ.get('SAVTV_YTC_FILE') or os.path.join(_ddir(), 'yt_compte.json')
COOKF = os.path.join(_ddir(), 'yt_compte_cookies.txt')
CACHEF = os.path.join(_ddir(), 'yt_compte_cache.json')
FAKE = os.environ.get('SAVTV_YTC_FAKE', '')
VID = re.compile(r'[A-Za-z0-9_-]{11}'); UCID = re.compile(r'UC[A-Za-z0-9_-]{22}')
PLID = re.compile(r'(WL|LL|LM|RDMM|(PL|OLAK5uy_|RDTMAK5uy_|RD|UU|FL|OL|VM)[A-Za-z0-9_-]{2,80})')
log = Y.log
TVV = {'cv': '7.20260707.07.00', 'ua': 'Mozilla/5.0 (ChromiumStylePlatform) Cobalt/25.lts.30.1034943-gold (unlike Gecko), Unknown_TV_Unknown_0/Unknown (Unknown, Unknown)'}
try:  # version du client TV tenue à jour par yt-dlp (mis à jour avec lui)
    from yt_dlp.extractor.youtube._base import INNERTUBE_CLIENTS as _IC
    TVV['cv'] = _IC['tv']['INNERTUBE_CONTEXT']['client']['clientVersion']; TVV['ua'] = _IC['tv']['INNERTUBE_CONTEXT']['client'].get('userAgent') or TVV['ua']
except Exception: pass

# ---------- jetons (PC seulement) ----------
TL = threading.Lock(); TOK = {'d': None, 'm': 0}
def _load():
    try: m = os.path.getmtime(TOKF)
    except OSError: TOK['d'] = None; return None
    if TOK['d'] is None or m != TOK['m']:
        try: TOK['d'] = json.load(open(TOKF, encoding='utf-8')); TOK['m'] = m
        except Exception as e: log('ytc jetons illisibles', e); TOK['d'] = None
    return TOK['d']
def _save(d):
    tmp = TOKF + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f)
    os.replace(tmp, TOKF); TOK['d'] = d; TOK['m'] = os.path.getmtime(TOKF)
    if os.name == 'nt':
        try: import ctypes; ctypes.windll.kernel32.SetFileAttributesW(TOKF, 0x2)  # caché
        except Exception: pass
def _post(url, data):
    """POST formulaire vers Google OAuth : (code HTTP, JSON). Jamais journalisé (contient des jetons)."""
    import http.client
    u = urllib.parse.urlsplit(url); c = http.client.HTTPSConnection(u.netloc, timeout=10, context=Y._ssl_ctx())
    try:
        c.request('POST', u.path, urllib.parse.urlencode(data), {'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': TVV['ua']})
        r = c.getresponse(); b = r.read()
        try: return r.status, json.loads(b or b'{}')
        except ValueError: return r.status, {}
    finally: c.close()
def _cookies():
    try:
        C = {}
        for ln in open(COOKF, encoding='utf-8', errors='replace'):
            if ln.startswith('#HttpOnly_'): ln = ln[10:]
            p = ln.rstrip('\n').split('\t')
            if len(p) >= 7 and not ln.startswith('#') and (p[0].endswith('youtube.com')): C[p[5]] = p[6]
        return C if (C.get('SAPISID') or C.get('__Secure-3PAPISID')) else None
    except OSError: return None
def mode():
    if FAKE: return 'fake'
    d = _load()
    if d and d.get('refresh') and not d.get('err'): return 'oauth'
    if _cookies(): return 'cookies'
    return ''
def connected(): return bool(mode())
def access():
    """Jeton d'accès valide (rafraîchi 5 min avant expiration). None si déconnecté / révoqué."""
    if FAKE: return 'fake'
    with TL:
        d = _load()
        if not d or not d.get('refresh') or d.get('err'): return None
        if d.get('access') and d.get('exp', 0) - time.time() > 300: return d['access']
        st, r = _post(OAUTH + 'token', {'client_id': CLIENT_ID, 'client_secret': CLIENT_SECRET, 'refresh_token': d['refresh'], 'grant_type': 'refresh_token'})
        if st == 200 and r.get('access_token'):
            d = dict(d, access=r['access_token'], exp=time.time() + int(r.get('expires_in') or 3600)); _save(d); log('ytc jeton rafraîchi'); return d['access']
        if r.get('error') in ('invalid_grant', 'unauthorized_client'):
            _save(dict(d, err='révoqué', access='')); log('ytc jeton révoqué par Google', r.get('error')); return None
        log('ytc rafraîchissement impossible', st, r.get('error')); return d.get('access') if d.get('exp', 0) > time.time() else None

# ---------- appels Innertube authentifiés ----------
HOST = {'TVHTML5': 'www.youtube.com', 'WEB': 'www.youtube.com', 'WEB_REMIX': 'music.youtube.com'}
NUM = {'TVHTML5': '7', 'WEB': '1', 'WEB_REMIX': '67'}
DIAG = {}  # client -> {ep: code HTTP}
def _ctx(cl):
    if cl == 'TVHTML5': return {'clientName': 'TVHTML5', 'clientVersion': TVV['cv'], 'hl': 'fr', 'gl': 'FR'}, TVV['ua']
    if cl == 'WEB_REMIX':
        import ytm; c = ytm._cfg(); return {'clientName': 'WEB_REMIX', 'clientVersion': c['cv'], 'hl': 'fr', 'gl': 'FR'}, Y.UA
    c = Y._cfg(); return {'clientName': 'WEB', 'clientVersion': c['cv'], 'hl': 'fr', 'gl': 'FR'}, Y.UA
def _auth(cl):
    m = mode()
    if m == 'oauth':
        a = access()
        if not a: raise PermissionError('compte déconnecté')
        return {'Authorization': 'Bearer ' + a}
    if m == 'cookies':
        C = _cookies(); org = 'https://' + HOST[cl]; ts = int(time.time()); sid = C.get('SAPISID') or C.get('__Secure-3PAPISID')
        return {'Authorization': 'SAPISIDHASH %d_%s' % (ts, hashlib.sha1(('%d %s %s' % (ts, sid, org)).encode()).hexdigest()), 'X-Origin': org, 'X-Goog-AuthUser': '0',
                'Cookie': '; '.join('%s=%s' % kv for kv in C.items())}
    raise PermissionError('aucun compte')
def _fake(cl, ep, body):
    key = body.get('browseId') or body.get('playlistId') or body.get('videoId') or ('c' if body.get('continuation') else 'x')
    for n in ('%s_%s_%s' % (cl, ep.replace('/', '_'), key), '%s_%s' % (cl, ep.replace('/', '_'))):
        p = os.path.join(FAKE, n + '.json')
        if os.path.exists(p):
            time.sleep(float(os.environ.get('SAVTV_YTC_FAKE_DELAY') or 0.05)); return json.load(open(p, encoding='utf-8'))
    raise urllib.error.HTTPError('fake', 404, 'fixture absente ' + key, None, None)
def call(cl, ep, body, retry=1):
    """Requête Innertube avec le compte. Lève PermissionError (pas de compte) ou HTTPError (refus du client)."""
    if FAKE:
        r = _fake(cl, ep, body); DIAG.setdefault(cl, {})[ep + ' ' + str(body.get('browseId', ''))] = 200; return r
    ctx, ua = _ctx(cl); b = {'context': {'client': ctx}}; b.update(body)
    hd = {'Content-Type': 'application/json', 'User-Agent': ua, 'X-Youtube-Client-Name': NUM[cl], 'X-Youtube-Client-Version': ctx['clientVersion'], 'Origin': 'https://' + HOST[cl]}
    hd.update(_auth(cl))
    try:
        r = json.loads(Y._http('https://%s/youtubei/v1/%s?prettyPrint=false' % (HOST[cl], ep), json.dumps(b).encode(), hd))
        DIAG.setdefault(cl, {})[ep + ' ' + str(body.get('browseId', ''))] = 200; return r
    except urllib.error.HTTPError as e:
        DIAG.setdefault(cl, {})[ep + ' ' + str(body.get('browseId', ''))] = e.code
        if e.code == 401 and retry and mode() == 'oauth':
            d = _load()
            if d: _save(dict(d, exp=0))  # force le rafraîchissement
            return call(cl, ep, body, retry - 1)
        raise
def logged_in(r):
    for s in (r.get('responseContext') or {}).get('serviceTrackingParams') or []:
        for p in s.get('params') or []:
            if p.get('key') == 'logged_in': return p.get('value') == '1'
    return None
def probe(force=False):
    """Quels clients acceptent le jeton ? (TVHTML5 / WEB_REMIX / WEB) ; résultat gardé 24 h dans le fichier de jetons."""
    d = _load() or {}
    if FAKE:
        try: return json.load(open(os.path.join(FAKE, 'probe.json'), encoding='utf-8'))
        except Exception: return {'TVHTML5': True, 'WEB_REMIX': True, 'WEB': False}
    if not force and d.get('cl') and time.time() - d['cl'].get('t', 0) < 86400: return d['cl']
    res = {'t': time.time()}
    for cl, ep, body in (('TVHTML5', 'browse', {'browseId': 'FEwhat_to_watch'}), ('WEB_REMIX', 'browse', {'browseId': 'FEmusic_liked_playlists'}), ('WEB', 'browse', {'browseId': 'FEwhat_to_watch'})):
        try: r = call(cl, ep, body); res[cl] = logged_in(r) is not False
        except Exception as e: res[cl] = False; res[cl + '_err'] = str(e)[:80]
    log('ytc clients acceptés', {k: v for k, v in res.items() if k != 't'})
    if mode() == 'oauth':
        d = _load()
        if d: _save(dict(d, cl=res))
    return res
PRB = {'run': 0}
def _probe_bg():
    try: probe(True)
    except Exception as e: log('ytc probe', e)
    finally: PRB['run'] = 0
def ok(cl):
    """Le client `cl` accepte-t-il le compte ? Jamais bloquant : sans résultat connu, on suppose TVHTML5 seul et on teste en fond."""
    if mode() == 'cookies': return cl in ('WEB', 'WEB_REMIX')
    if FAKE: return bool(probe().get(cl))
    c = (_load() or {}).get('cl')
    if not c or time.time() - c.get('t', 0) > 86400:
        if not PRB['run']: PRB['run'] = 1; threading.Thread(target=_probe_bg, daemon=True).start()
        if not c: return cl == 'TVHTML5'
    return bool(c.get(cl))

# ---------- connexion par code ----------
DEV = {}; DL = threading.Lock()
def login_start():
    with DL:
        if DEV.get('code') and DEV['exp'] - time.time() > 90 and not DEV.get('done'):
            return {'code': DEV['code'], 'url': 'youtube.com/activate', 'url2': DEV['url2'], 'exp': int(DEV['exp'] - time.time()), 'iv': DEV['iv']}
        st, r = _post(OAUTH + 'device/code', {'client_id': CLIENT_ID, 'scope': SCOPE})
        if st != 200 or not r.get('user_code'):
            log('ytc device/code refusé', st, r.get('error')); return {'err': 'Google refuse la connexion (%s)' % (r.get('error') or st)}
        DEV.clear(); DEV.update({'dc': r['device_code'], 'code': r['user_code'], 'url2': re.sub(r'^https?://(www\.)?', '', r.get('verification_url') or 'google.com/device'),
                                 'exp': time.time() + int(r.get('expires_in') or 1800), 'iv': max(5, int(r.get('interval') or 5)), 'next': time.time() + 3})
        log('ytc code de connexion affiché'); return {'code': DEV['code'], 'url': 'youtube.com/activate', 'url2': DEV['url2'], 'exp': int(DEV['exp'] - time.time()), 'iv': DEV['iv']}
def login_poll():
    with DL:
        if not DEV.get('dc'): return {'st': 'none'}
        if DEV.get('done'): return {'st': 'ok', 'name': (_load() or {}).get('name', '')}
        if time.time() > DEV['exp']: DEV.clear(); return {'st': 'expired'}
        if time.time() < DEV['next']: return {'st': 'pending'}
        DEV['next'] = time.time() + DEV['iv']
        st, r = _post(OAUTH + 'token', {'client_id': CLIENT_ID, 'client_secret': CLIENT_SECRET, 'device_code': DEV['dc'], 'grant_type': 'urn:ietf:params:oauth:grant-type:device_code'})
        e = r.get('error')
        if st == 200 and r.get('refresh_token'):
            _save({'refresh': r['refresh_token'], 'access': r.get('access_token', ''), 'exp': time.time() + int(r.get('expires_in') or 3600), 't': int(time.time())})
            DEV['done'] = 1; _reset(); log('ytc compte connecté (code validé)')
            try: info()
            except Exception as x: log('ytc infos compte', x)
            threading.Thread(target=_after_login, daemon=True).start()
            return {'st': 'ok', 'name': (_load() or {}).get('name', '')}
        if e == 'authorization_pending': return {'st': 'pending'}
        if e == 'slow_down': DEV['iv'] += 5; return {'st': 'pending'}
        if e == 'access_denied': DEV.clear(); return {'st': 'denied'}
        if e == 'expired_token': DEV.clear(); return {'st': 'expired'}
        log('ytc token', st, e); return {'st': 'pending', 'err': e or st}
def _after_login():
    try: probe(True)
    except Exception as e: log('ytc probe', e)
    for k in ('home', 'subs', 'lib'):
        try: get(k, wait=0)
        except Exception: pass
def info():
    """Nom, @handle et photo du compte (account/accounts_list, client TV)."""
    if FAKE:
        try: return json.load(open(os.path.join(FAKE, 'compte.json'), encoding='utf-8'))
        except Exception: return {'name': 'Compte de test', 'h': '@test', 'av': ''}
    d = _load() or {}
    if d.get('name') and time.time() - d.get('it', 0) < 7 * 86400: return {'name': d['name'], 'h': d.get('h', ''), 'av': d.get('av', '')}
    r = call('TVHTML5', 'account/accounts_list', {})
    a = (Y.walk(r, 'accountItem') or Y.walk(r, 'accountItemRenderer') or [{}])[0]
    n = Y.tx(a.get('accountName')) or (Y.walk(r, 'accountName') and Y.tx(Y.walk(r, 'accountName')[0])) or 'Compte YouTube'
    h = Y.tx(a.get('channelHandle')) or ''
    av = Y.best_src((a.get('accountPhoto') or {}).get('thumbnails') or (Y.walk(r, 'accountPhoto') or [{}])[0].get('thumbnails'), 176)
    if mode() == 'oauth':
        d = _load()
        if d: _save(dict(d, name=n, h=h, av=av, it=time.time()))
    return {'name': n, 'h': h, 'av': av}
def logout():
    d = _load()
    if d and d.get('refresh') and not FAKE:
        try: st, _ = _post(OAUTH + 'revoke', {'token': d['refresh']}); log('ytc révocation', st)
        except Exception as e: log('ytc révocation', e)
    for f in (TOKF, CACHEF):
        try: os.remove(f)
        except OSError: pass
    TOK['d'] = None; _reset(); DEV.clear(); return {'ok': 1}
def status():
    m = mode(); d = _load() or {}
    o = {'on': bool(m), 'mode': m, 'err': d.get('err', '') if not m else ''}
    if m:
        try: o.update(info())
        except Exception as e: o.update({'name': d.get('name') or 'Compte YouTube', 'h': '', 'av': ''}); log('ytc info', str(e)[:120])
        cl = probe() if FAKE else (d.get('cl') or {}) if m == 'oauth' else {'TVHTML5': False, 'WEB_REMIX': True, 'WEB': True}  # jamais de test réseau ici
        o['cl'] = {k: v for k, v in cl.items() if k in ('TVHTML5', 'WEB_REMIX', 'WEB')}
    return o

# ---------- lecture des réponses (TV : tileRenderer ; WEB : videoRenderer / lockupViewModel) ----------
def _rp(o):
    p = Y.walk(o, 'percentDurationWatched') or Y.walk(o, 'startPercent')
    try: return int(p[0]) if p else 0
    except (TypeError, ValueError): return 0
def _lines(md):
    L = []
    for ln in md.get('lines') or []:
        parts = []
        for it in (ln.get('lineRenderer') or {}).get('items') or []:
            t = Y.tx((it.get('lineItemRenderer') or {}).get('text'))
            if t and t.strip() not in ('•', '·'): parts.append(((it.get('lineItemRenderer') or {}).get('text') or {}, t.strip()))
        L.append(parts)
    return L
def tile(t):
    ty = t.get('contentType', ''); md = (t.get('metadata') or {}).get('tileMetadataRenderer') or {}; hd = (t.get('header') or {}).get('tileHeaderRenderer') or {}
    title = Y.tx(md.get('title')); L = _lines(md); img = Y.best_src((hd.get('thumbnail') or {}).get('thumbnails'))
    flat = [p for ln in L for p in ln]
    if ty == 'TILE_CONTENT_TYPE_VIDEO':
        vid = t.get('contentId') or ((t.get('onSelectCommand') or {}).get('watchEndpoint') or {}).get('videoId', '')
        d = next((Y.tx(o.get('text')) for o in Y.walk(hd.get('thumbnailOverlays'), 'thumbnailOverlayTimeStatusRenderer')), '')
        ch = L[0][0][1] if L and L[0] else ''; be = Y.walk(L[0][0][0], 'browseEndpoint') if L and L[0] else []
        rest = [s for _, s in flat[1:]] if L and L[0] else [s for _, s in flat]
        v = next((s for s in rest if re.search(r'\d', s) and re.search(r'vue|view', s, re.I)), ''); p = next((s for s in rest if s.startswith('il y a') or 'Diffusé' in s), '')
        x = Y.vitem(vid, title, ch, (be[0].get('browseId') if be else ''), d, v, p, img)
        if x: x['rp'] = _rp(hd.get('thumbnailOverlays'))
        return x
    if ty == 'TILE_CONTENT_TYPE_PLAYLIST':
        bid = Y.walk(t.get('onSelectCommand'), 'browseId'); pid = (bid[0][2:] if bid and bid[0].startswith('VL') else '') or t.get('contentId', '')
        n = next((Y.tx(o.get('text')) for o in Y.walk(hd.get('thumbnailOverlays'), 'thumbnailOverlayTimeStatusRenderer')), '')
        return {'type': 'pl', 'id': pid, 't': title, 'n': n.replace('\xa0', ' '), 'ch': L[0][0][1] if L and L[0] else '', 'img': img} if PLID.fullmatch(pid or '') and title else None
    if ty == 'TILE_CONTENT_TYPE_CHANNEL':
        cid = t.get('contentId') or (Y.walk(t.get('onSelectCommand'), 'browseId') or [''])[0]
        S_ = [s for _, s in flat]
        return {'type': 'ch', 'id': cid, 'n': title, 'av': Y.best_src((hd.get('thumbnail') or {}).get('thumbnails'), 176), 'subs': next((s for s in S_ if 'abonn' in s), ''),
                'h': next((s for s in S_ if s.startswith('@')), '')} if UCID.fullmatch(cid or '') else None
    return None
def _web_pl(o):
    pid = o.get('playlistId') or ''
    if not PLID.fullmatch(pid): return None
    return {'type': 'pl', 'id': pid, 't': Y.tx(o.get('title')), 'n': Y.tx(o.get('videoCountShortText')) or Y.tx(o.get('videoCountText')), 'ch': Y.tx(o.get('shortBylineText')),
            'img': Y.best_src((Y.walk(o, 'thumbnails') or [[]])[0])}
def _lk_pl(l):
    if l.get('contentType') not in ('LOCKUP_CONTENT_TYPE_PLAYLIST', 'LOCKUP_CONTENT_TYPE_PODCAST'): return None
    md = (l.get('metadata') or {}).get('lockupMetadataViewModel') or {}; pid = l.get('contentId', '')
    srcs = Y.walk(l.get('contentImage'), 'sources'); n = next((b.get('text', '') for b in Y.walk(l.get('contentImage'), 'thumbnailBadgeViewModel')), '')
    return {'type': 'pl', 'id': pid, 't': Y.tx(md.get('title')), 'n': n, 'ch': '', 'img': Y.best_src(srcs[0] if srcs else [])} if PLID.fullmatch(pid) else None
def extract(o):
    """Vidéos, playlists et chaînes d'un morceau de réponse, dans l'ordre, sans doublon."""
    out = []; seen = set()
    def add(y):
        if y and (y.get('type', 'v'), y['id']) not in seen: seen.add((y.get('type', 'v'), y['id'])); out.append(y)
    def rec(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == 'tileRenderer': add(tile(v))
                elif k in ('videoRenderer', 'gridVideoRenderer', 'compactVideoRenderer', 'playlistVideoRenderer'):
                    y = Y.from_vr(v)
                    if y: y['rp'] = _rp(v.get('thumbnailOverlays'))
                    add(y)
                elif k == 'lockupViewModel':
                    y = Y.from_lk(v) if v.get('contentType') == 'LOCKUP_CONTENT_TYPE_VIDEO' else _lk_pl(v)
                    if y and y.get('type', 'v') == 'v': y['rp'] = _rp(v.get('contentImage'))
                    add(y)
                elif k in ('gridPlaylistRenderer', 'playlistRenderer'): add(_web_pl(v))
                elif k in ('channelRenderer', 'gridChannelRenderer'):
                    c = Y.from_ch(v)
                    if c.get('id'): add(c)
                elif k in ('menu', 'onLongPressCommand', 'engagementPanels', 'topbar', 'header'): continue
                else: rec(v)
        elif isinstance(x, list):
            for v in x: rec(v)
    rec(o); return out
def shelves(r):
    """Rangées titrées : shelfRenderer (TV) / richShelf / itemSection / richSection (WEB) ; sinon une seule rangée."""
    out = []
    def rec(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ('shelfRenderer', 'richShelfRenderer', 'reelShelfRenderer', 'itemSectionRenderer'):
                    t = Y.tx(v.get('title')) or next((Y.tx(z) for z in Y.walk(v.get('headerRenderer') or v.get('header') or {}, 'title')), '')
                    L = [y for y in extract(v.get('content') or v.get('contents') or {}) if k != 'reelShelfRenderer']
                    if L: out.append({'t': t, 'items': L})
                elif k == 'richGridRenderer':  # WEB (repli cookies) : grille de vidéos + rangées intercalées
                    L = extract([c for c in v.get('contents') or [] if 'richItemRenderer' in c])
                    if L: out.append({'t': '', 'items': L})
                    rec([c for c in v.get('contents') or [] if 'richItemRenderer' not in c])
                elif k in ('menu', 'engagementPanels', 'topbar'): continue
                else: rec(v)
        elif isinstance(x, list):
            for v in x: rec(v)
    rec(r)
    if not out:
        L = extract(r)
        if L: out.append({'t': '', 'items': L})
    return out
def _cont(r):
    c = Y.walk(r, 'nextContinuationData') or []
    if c and c[0].get('continuation'): return c[0]['continuation']
    c = Y.walk(r, 'continuationCommand') or []
    return c[0].get('token', '') if c else ''
def _browse(bid, pages=1):
    cl = 'TVHTML5' if ok('TVHTML5') or mode() == 'fake' else 'WEB'
    r = call(cl, 'browse', {'browseId': bid}); rows = shelves(r); c = _cont(r); n = 0
    while c and n < pages:
        n += 1
        try: r2 = call(cl, 'browse', {'continuation': c}); rows += shelves(r2); c = _cont(r2)
        except Exception as e: log('ytc suite', bid, str(e)[:100]); break
    return rows, r
def _merge_untitled(rows, title):
    for r in rows:
        if not r['t']: r['t'] = title
    return rows
def _vids(rows): return [x for r in rows for x in r['items'] if x.get('type', 'v') == 'v']

# ---------- pages perso ----------
def page_home():
    rows, _ = _browse('FEwhat_to_watch', 2)
    rows = [r for r in _merge_untitled(rows, 'Recommandations') if any(x.get('type', 'v') == 'v' for x in r['items'])]
    return {'rows': [{'t': r['t'], 'items': [x for x in r['items'] if x.get('type', 'v') in ('v', 'pl')][:30]} for r in rows][:14]}
def page_subs():
    rows, r = _browse('FEsubscriptions', 1); V = _vids(rows)
    C = [x for x in extract(r) if x.get('type') == 'ch']
    for tab in Y.walk(r, 'tabRenderer'):  # TV : une entrée de menu par chaîne abonnée
        bid = (Y.walk(tab.get('endpoint') or {}, 'browseId') or [''])[0]
        if UCID.fullmatch(bid) and not any(c['id'] == bid for c in C):
            C.append({'type': 'ch', 'id': bid, 'n': Y.tx(tab.get('title')), 'av': Y.best_src((Y.walk(tab.get('thumbnail') or {}, 'thumbnails') or [[]])[0], 176), 'subs': '', 'h': ''})
    if not C or len(C) < 3:
        try:
            r2 = call('WEB', 'browse', {'browseId': 'FEchannels'}) if ok('WEB') else call('TVHTML5', 'browse', {'browseId': 'FEchannels'})
            for c in extract(r2):
                if c.get('type') == 'ch' and not any(z['id'] == c['id'] for z in C): C.append(c)
        except Exception as e: log('ytc FEchannels', str(e)[:100])
    now = time.time(); G = [('Aujourd\'hui', 30), ('Cette semaine', 24 * 7), ('Plus tôt', 1e9)]; out = []; seen = set()
    for name, hmax in G:
        L = []
        for x in V:
            if x['id'] in seen: continue
            age = (now - x['ts']) / 3600 if x.get('ts') else 1e8
            if age <= hmax: L.append(x); seen.add(x['id'])
        if L: out.append({'t': 'Nouveautés · ' + name, 'items': L[:40]})
    return {'rows': out, 'chans': C[:200]}
def page_hist():
    rows, _ = _browse('FEhistory', 1)
    return {'rows': [{'t': r['t'], 'items': [x for x in r['items'] if x.get('type', 'v') == 'v'][:40]} for r in _merge_untitled(rows, 'Historique YouTube') if _vids([r])][:10]}
def pl_videos(pid, pages=2):
    rows, r = _browse('VL' + pid, pages); V = _vids(rows)
    hd = Y.walk(r, 'playlistHeaderRenderer') or Y.walk(r, 'pageHeaderViewModel') or [{}]
    t = Y.tx(hd[0].get('title')) or {'WL': 'À regarder plus tard', 'LL': 'Vidéos « J\'aime »', 'LM': 'Titres « J\'aime »'}.get(pid, 'Playlist')
    return {'id': pid, 't': t, 'items': V[:200]}
def page_lib():
    out = {'rows': []}
    for pid, t in (('WL', 'À regarder plus tard'), ('LL', 'Vidéos « J\'aime »')):
        try:
            p = pl_videos(pid, 1); MEMO[('pl', pid)] = (time.time(), p)
            if p['items']: out['rows'].append({'t': t, 'k': pid, 'items': p['items'][:40]})
        except Exception as e: log('ytc', pid, str(e)[:100])
    P = []
    for bid in ('FElibrary', 'FEplaylist_aggregation'):
        try:
            rows, r = _browse(bid, 0)
            for x in extract(r):
                if x.get('type') == 'pl' and x['id'] not in ('WL', 'LL') and not any(z['id'] == x['id'] for z in P): P.append(x)
            if P: break
        except Exception as e: log('ytc', bid, str(e)[:100])
    if P: out['rows'].append({'t': 'Playlists', 'k': 'pl', 'items': P[:60]})
    return out

# ---------- caches : mémoire + disque, jamais plus de 1,5 s d'attente ----------
TTL = {'home': 900, 'subs': 900, 'hist': 300, 'lib': 900, 'mhome': 1800, 'mlib': 1800}
FN = {}
MEMO = {}; ML = threading.Lock(); RUN = set(); DISK = {'loaded': 0}
def _reset():
    with ML: MEMO.clear()
    PRIV.clear()
def _disk_load():
    if DISK['loaded']: return
    DISK['loaded'] = 1
    try:
        d = json.load(open(CACHEF, encoding='utf-8'))
        if d.get('acct') == (_load() or {}).get('t', 'fake'):
            for k, v in d.get('c', {}).items(): MEMO.setdefault(k, (v[0], v[1]))
    except Exception: pass
def _disk_save():
    try:
        with ML: c = {k: v for k, v in MEMO.items() if isinstance(k, str)}
        tmp = CACHEF + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f: json.dump({'acct': (_load() or {}).get('t', 'fake'), 'c': c}, f, ensure_ascii=False)
        os.replace(tmp, CACHEF)
    except Exception as e: log('ytc cache disque', e)
def _run(k):
    try:
        v = FN[k]()
        with ML: MEMO[k] = (time.time(), v)
        _disk_save()
    except PermissionError: pass
    except Exception as e: log('ytc', k, str(e)[:160])
    finally: RUN.discard(k)
def get(k, wait=1.5):
    """Valeur en cache tout de suite (rafraîchie en fond si périmée) ; sinon on attend `wait` s au plus, puis {pend:1}."""
    _disk_load(); c = MEMO.get(k); stale = not c or time.time() - c[0] > TTL.get(k, 900)
    if stale and k not in RUN:
        RUN.add(k); th = threading.Thread(target=_run, args=(k,), daemon=True); th.start()
        if not c and wait: th.join(wait); c = MEMO.get(k)
    if c: return dict(c[1], age=int(time.time() - c[0]))
    return {'pend': 1, 'rows': []}
def _fresh_rows(d):
    if not isinstance(d, dict) or not d.get('rows'): return d
    return dict(d, rows=[dict(r, items=[Y.fresh(x) if x.get('type', 'v') == 'v' else x for x in r['items']]) for r in d['rows']])
FN.update({'home': page_home, 'subs': page_subs, 'hist': page_hist, 'lib': page_lib})
def warmer():
    """Tant qu'un compte est connecté et que YouTube a servi depuis moins de 3 h : accueil, abonnements, bibliothèque gardés frais."""
    time.sleep(20)
    while True:
        try:
            if connected() and time.time() - Y.ACT['t'] < 3 * 3600:
                for k in ('home', 'subs', 'lib', 'mhome'):
                    c = MEMO.get(k)
                    if (not c or time.time() - c[0] > TTL[k] * 0.8) and k not in RUN: RUN.add(k); _run(k); time.sleep(3)
        except Exception as e: log('ytc warmer', e)
        time.sleep(60)

# ---------- historique remonté à YouTube (comme l'appli officielle) ----------
WT = {}; WL_ = threading.Lock()
def _cpn(): return ''.join(random.choice(string.ascii_letters + string.digits + '-_') for _ in range(16))
def _ping(u, q):
    if FAKE: WT.setdefault('_fake', []).append(q); return 204
    sep = '&' if '?' in u else '?'; u = u + sep + urllib.parse.urlencode(q)
    try: Y._http(u, headers=_auth('TVHTML5'), timeout=8); return 204
    except urllib.error.HTTPError as e: return e.code
def watch(vid, ev, t, d):
    try:
        with WL_:
            w = WT.get(vid)
            if not w or time.time() - w['at'] > 6 * 3600:
                r = call('TVHTML5', 'player', {'videoId': vid}); pt = r.get('playbackTracking') or {}
                w = WT[vid] = {'pb': (pt.get('videostatsPlaybackUrl') or {}).get('baseUrl', ''), 'wt': (pt.get('videostatsWatchtimeUrl') or {}).get('baseUrl', ''),
                               'cpn': _cpn(), 'st': 0.0, 'at': time.time(), 'sent': 0}
                if len(WT) > 200:
                    for k in list(WT)[:50]: WT.pop(k, None)
        if not w['pb']: log('ytc historique : pas de playbackTracking', vid); return
        if not w['sent']:
            c = _ping(w['pb'], {'ver': 2, 'cpn': w['cpn'], 'cmt': round(t, 1), 'len': round(d, 1), 'el': 'leanback'}); w['sent'] = 1; log('ytc historique', vid, 'début', c)
        if ev != 'start' and w['wt']:
            q = {'ver': 2, 'cpn': w['cpn'], 'cmt': round(t, 1), 'st': round(w['st'], 1), 'et': round(t, 1), 'len': round(d, 1), 'state': 'paused' if ev == 'end' else 'playing',
                 'el': 'leanback', 'rt': round(time.time() - w['at'], 1)}
            if ev == 'end': q['final'] = 1
            c = _ping(w['wt'], q); w['st'] = t
            if ev == 'end' or c >= 400: log('ytc historique', vid, ev, int(t), c)
        with ML:
            for k in ('hist',): MEMO.pop(k, None)
    except PermissionError: pass
    except Exception as e: log('ytc watch', vid, str(e)[:120])

# ---------- YouTube Music avec le compte ----------
PRIV = set()  # playlists vues dans la bibliothèque (privées possibles) -> lues avec le compte
def _ytm(): import ytm; return ytm
def m_tile_track(x):
    return {'k': 't', 'id': x['id'], 't': x['t'], 'a': x.get('ch', ''), 'aid': x.get('cid', ''), 'al': '', 'alid': '', 'd': x.get('d', ''), 's': x.get('s', 0), 'v': '', 'img': x.get('img', '')}
def music_home_page():
    M = _ytm(); rows = []
    if ok('WEB_REMIX'):
        r = call('WEB_REMIX', 'browse', {'browseId': 'FEmusic_home'}); S_ = M.shelves(r); c = _cont(r); n = 0
        while c and n < 2 and len(S_) < 10:
            n += 1
            try: r2 = call('WEB_REMIX', 'browse', {'continuation': c}); S_ += M.shelves(r2); c = _cont(r2)
            except Exception as e: log('ytc mhome suite', str(e)[:100]); break
        for s in S_:
            if s['items']: rows.append({'t': s['t'], 'items': s['items'][:20]})
        for x in [y for r_ in rows for y in r_['items'] if y.get('k') == 'pl']: PRIV.add(x['id'])
    mix = [{'k': 'pl', 'id': 'RDMM', 't': 'Mon mix', 'a': 'Vos titres et des découvertes', 'img': ''},
           {'k': 'pl', 'id': 'LM', 't': 'Titres « J\'aime »', 'a': 'Votre bibliothèque', 'img': ''}]
    have = {x['id'] for r_ in rows for x in r_['items']}
    mix = [m for m in mix if m['id'] not in have]
    try:  # vignettes : 1er titre de chaque liste
        for m in mix:
            p = music_playlist(m['id']); T = p.get('tracks') or []
            if T: m['img'] = T[0]['img']
    except Exception as e: log('ytc mix', str(e)[:100])
    return {'t': int(time.time()), 'rows': [{'t': 'Pour vous', 'items': mix}] + rows, 'acct': 1}
def music_home(anon):
    """Crochet de ytm.home() : accueil perso (cache), sinon l'accueil sans compte (+ pend pour que l'appli réessaie)."""
    d = get('mhome', 1.5)
    if d.get('pend'):
        a = anon(); return dict(a, pend=1)
    if not ok('WEB_REMIX'):  # TV seulement : « Pour vous » (mix perso) + l'accueil Music sans compte
        a = anon(); return dict(a, rows=d['rows'][:1] + a.get('rows', []), acct=1)
    return d
def music_lib():
    M = _ytm(); out = []
    if ok('WEB_REMIX'):
        for bid, t in (('FEmusic_liked_playlists', 'Playlists'), ('FEmusic_liked_videos', 'Titres « J\'aime »'), ('FEmusic_liked_albums', 'Albums'),
                       ('FEmusic_library_corpus_artists', 'Artistes abonnés')):
            try:
                r = call('WEB_REMIX', 'browse', {'browseId': bid}); L = [x for s in M.shelves(r, True) for x in s['items']]
                if bid == 'FEmusic_liked_videos': L = [x for x in L if x.get('k') == 't'] or M._tracks(r)
                if L: out.append({'t': t, 'items': L[:80]})
                for x in L:
                    if x.get('k') == 'pl': PRIV.add(x['id'])
            except Exception as e: log('ytc mlib', bid, str(e)[:100])
    else:  # repli TVHTML5 : playlists de la bibliothèque, titres « J'aime » (LM), chaînes abonnées
        try:
            P = [{'k': 'pl', 'id': x['id'], 't': x['t'], 'a': x.get('n', ''), 'img': x['img']} for x in get('lib', 0).get('rows', [{}])[-1].get('items', []) if x.get('type') == 'pl']
            for x in P: PRIV.add(x['id'])
            if P: out.append({'t': 'Playlists', 'items': P})
        except Exception as e: log('ytc mlib tv', e)
        p = music_playlist('LM')
        if p.get('tracks'): out.append({'t': 'Titres « J\'aime »', 'items': p['tracks'][:80]})
        S_ = get('subs', 0).get('chans') or []
        if S_: out.append({'t': 'Chaînes abonnées', 'items': [{'k': 'ar', 'id': c['id'], 't': c['n'], 'sub': c.get('subs', ''), 'img': c.get('av', '')} for c in S_[:80]]})
    mix = [{'k': 'pl', 'id': 'RDMM', 't': 'Mon mix', 'a': 'Mix personnel', 'img': ''}]
    try: mix[0]['img'] = (music_playlist('RDMM').get('tracks') or [{}])[0].get('img', '')
    except Exception as e: log('ytc mix', str(e)[:100])
    hm = MEMO.get('mhome')
    if hm: mix += [x for r in hm[1].get('rows', []) for x in r['items'] if x.get('k') == 'pl' and x['id'].replace('VL', '', 1).startswith(('RDTMAK', 'RDMM')) and x['id'] != 'RDMM']
    out.insert(0, {'t': 'Vos mix', 'items': mix[:20]})
    return {'rows': out}
FN.update({'mhome': music_home_page, 'mlib': music_lib})
def is_priv(pid):
    pid = pid[2:] if (pid or '').startswith('VL') else (pid or '')
    return connected() and (pid in PRIV or ('VL' + pid) in PRIV or pid in ('LM', 'RDMM', 'WL', 'LL') or pid.startswith('RDTMAK'))
def music_playlist(pid):
    M = _ytm(); pid = pid[2:] if pid.startswith('VL') else pid
    c = MEMO.get(('mpl', pid))
    if c and time.time() - c[0] < 900: return c[1]
    if pid.startswith('RD'): v = music_radio('', pid); return v
    if ok('WEB_REMIX'):
        r = call('WEB_REMIX', 'browse', {'browseId': 'VL' + pid})
        hd = (Y.walk(r, 'musicResponsiveHeaderRenderer') or Y.walk(r, 'musicEditablePlaylistDetailHeaderRenderer') or Y.walk(r, 'musicDetailHeaderRenderer') or [{}])[0]
        im = M.img(M.thumbs_of(hd.get('thumbnail'))); T = M._tracks(r, None, im); cc = _cont(r); n = 0
        while cc and len(T) < 150 and n < 2:
            n += 1
            try: r2 = call('WEB_REMIX', 'browse', {'continuation': cc}); T += M._tracks(r2, None, im); cc = _cont(r2)
            except Exception as e: log('ytc mpl suite', str(e)[:100]); break
        out = {'head': {'id': pid, 't': Y.tx(hd.get('title')) or ('Titres « J\'aime »' if pid == 'LM' else 'Playlist'), 'a': Y.tx(hd.get('straplineTextOne')) or Y.tx(hd.get('subtitle')),
                        'sub': Y.tx(hd.get('subtitle')), 'n': Y.tx(hd.get('secondSubtitle')), 'img': im}, 'tracks': T[:150], 'list': pid}
    else:
        p = pl_videos(pid, 2); T = [m_tile_track(x) for x in p['items']]
        out = {'head': {'id': pid, 't': p['t'], 'a': '', 'sub': '', 'n': '%d titres' % len(T), 'img': T[0]['img'] if T else ''}, 'tracks': T[:150], 'list': pid}
    with ML: MEMO[('mpl', pid)] = (time.time(), out)
    return out
def music_radio(v='', lst='', c=''):
    M = _ytm(); key = ('mrd', v, lst, c); cc = MEMO.get(key)
    if cc and time.time() - cc[0] < 900: return cc[1]
    body = {'continuation': c} if c else {'playlistId': lst}
    if v and not c: body['videoId'] = v
    T = []; nc = ''
    if ok('WEB_REMIX'):
        if not c: body.update({'enablePersistentPlaylistPanel': True, 'isAudioOnly': True})
        r = call('WEB_REMIX', 'next', body)
        for p in Y.walk(r, 'playlistPanelVideoRenderer'):
            x = M.track(p.get('videoId', ''), Y.tx(p.get('title')), M.runs(p.get('longBylineText')), (p.get('thumbnail') or {}).get('thumbnails'), Y.tx(p.get('lengthText')))
            if x: T.append(x)
        nc = (Y.walk(r, 'nextRadioContinuationData') or Y.walk(r, 'nextContinuationData') or [{}])[0].get('continuation', '')
    else:
        r = call('TVHTML5', 'next', body); T = [m_tile_track(x) for x in extract(r) if x.get('type', 'v') == 'v']
    out = {'head': {'id': lst, 't': {'RDMM': 'Mon mix'}.get(lst, 'Mix'), 'a': T[0]['a'] if T else '', 'img': T[0]['img'] if T else ''}, 'tracks': T, 'c': nc, 'list': lst}
    with ML: MEMO[key] = (time.time(), out)
    return out

# ---------- routes ----------
WS = {'on': 0}
def handle(h, p):
    q = Y._q(h); g = lambda k, d='': (q.get(k) or [d])[0]; r = '/'.join(p)
    if not WS['on']: WS['on'] = 1; threading.Thread(target=warmer, daemon=True).start()
    try:
        Y.ACT['t'] = time.time()
        if r == 'status.json': return Y._j(h, status())
        if r == 'login/start.json': return Y._j(h, login_start())
        if r == 'login/poll.json': return Y._j(h, login_poll())
        if r == 'logout.json': return Y._j(h, logout())
        if r == 'diag.json': return Y._j(h, {'mode': mode(), 'cl': {k: v for k, v in (probe() if connected() else {}).items() if k != 't'}, 'http': DIAG, 'tv': TVV['cv']})
        if not connected(): return Y._j(h, {'off': 1, 'rows': []}, 200)
        if r in ('home.json', 'subs.json', 'hist.json', 'lib.json'): return Y._j(h, _fresh_rows(get(r[:-5])))
        if r == 'pl.json':
            i = g('id')
            if not PLID.fullmatch(i): return h.send(400)
            c = MEMO.get(('pl', i))
            if not (c and time.time() - c[0] < 600):
                v = pl_videos(i); c = (time.time(), v)
                with ML: MEMO[('pl', i)] = c
            return Y._j(h, dict(c[1], items=[Y.fresh(x) for x in c[1]['items']]))
        if r == 'watch':
            i = g('id'); ev = g('ev', 'prog')
            if not VID.fullmatch(i) or ev not in ('start', 'prog', 'end'): return h.send(400)
            try: t, d = float(g('t', '0') or 0), float(g('d', '0') or 0)
            except ValueError: return h.send(400)
            threading.Thread(target=watch, args=(i, ev, t, d), daemon=True).start(); return Y._j(h, {'ok': 1})
        if r == 'm/lib.json': return Y._j(h, _ytm().known_bad(get('mlib')))
        return h.send(404)
    except PermissionError: return Y._j(h, {'off': 1, 'rows': []})
    except Exception as e:
        log('ytc route', r, str(e)[:200]); return Y._j(h, {'err': str(e)[:200]}, 502)

if __name__ == '__main__':  # python ytc.py --diag : quels clients acceptent le jeton (après connexion)
    import sys
    if '--diag' in sys.argv:
        print('mode :', mode() or 'aucun compte')
        if connected():
            print('compte :', info()); print('clients :', {k: v for k, v in probe(True).items() if k != 't'}); print('codes HTTP :', DIAG)
