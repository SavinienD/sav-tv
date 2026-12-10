"""delegue.py — YouTube et Musique de Sav TV quand le relais tourne sur Oracle Cloud.

Pourquoi : depuis une IP de centre de données, YouTube refuse la lecture (« Sign in to confirm you're not a bot »,
672/672 le 07/12/2026) et les URL googlevideo sont liées à l'IP qui les a obtenues (403 ailleurs). La navigation
(Innertube : accueil, recherche, chaînes, fiches) marche, elle, depuis Oracle.

Oracle (SAVTV_CLOUD=1) :
  - relais du PC joignable (tunnel SSH du PC vers 127.0.0.1:SAVTV_DELEGATE_PORT, défaut 18899, secret SAVTV_DELEGATE) :
    la résolution ET les octets vidéo passent par le PC (IP résidentielle) ; ffmpeg d'Oracle lit
    http://127.0.0.1:18899/yd/ytp/v?k=..&q=..&dt=.. (MP4 progressif) ou, si YouTube impose une attente > 2,5 s
    (durée de la pub), le HLS visionos proxifié : /yd/hlsm/v.m3u8 (playlist réécrite) + /yd/hlss/seg.ts?u=.. (segments,
    googlevideo seulement) — même bascule que ytv.ready() sur le PC ; le reste (remux HLS, navigation) reste sur Oracle ;
  - sinon : YouTube et Musique masqués proprement (accueil YouTube, top musique et rangées de recherche vides avec
    'off': 1 et 'msg' ; /yt/warm et /tw/y_|q_/start -> {'err': msg} ; /version -> 'yt': 0). Plus aucun appel yt-dlp
    depuis l'IP d'Oracle (évite d'aggraver son blocage).
PC (relais PROD seulement : port 8899, ou SAVTV_DELEGATE_SERVE=1 ; les bancs n'ouvrent plus 8897) : si le secret existe
  (SAVTV_DELEGATE ou ~/.config/oracle/savtv_delegue.env), petit serveur séparé sur 127.0.0.1:SAVTV_DELEGATE_LISTEN
  (défaut 8897, nouvel essai toutes les 30 s si le port est pris), seul port exposé au tunnel ; routes /yd/ping|warm|resolve|ytp|hlsm|hlss|subs,
  toutes sous jeton (en-tête X-SavTV-Delegate ou ?dt=). Le tunnel ne donne donc PAS accès aux routes télé du PC (key, launch, st...).
Crochets dans relay.py : delegue_hooks.py (import + bind, et une ligne dans do_GET après token_ok)."""
import hashlib, hmac, json, os, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

CLOUD = os.environ.get('SAVTV_CLOUD') == '1'
DPORT = int(os.environ.get('SAVTV_DELEGATE_PORT', '18899'))       # Oracle : bout du tunnel
LISTEN = int(os.environ.get('SAVTV_DELEGATE_LISTEN', '8897'))     # PC : serveur délégué (127.0.0.1 seulement)
MSG = 'YouTube indisponible sur ce serveur'
VID = re.compile(r'[A-Za-z0-9_-]{11}'); KEY = re.compile(r'(y_[0-9a-f]{22}|q_[A-Za-z0-9_]{1,40})')
B = {'R': None}; ST = {'on': False, 't': 0.0}; DYTU = {}; DVID = {}; DHLS = {}; DL = threading.Lock()
HLS_MIN = 2.5   # attente imposée (s) au-delà de laquelle on passe en HLS visionos, comme ytv.ready()
GV = ('.googlevideo.com', '.youtube.com')  # seuls hôtes que /yd/hlss accepte de relayer

def _secret():
    s = os.environ.get('SAVTV_DELEGATE', '').strip()
    if not s:
        try:
            for l in open(os.path.expanduser('~/.config/oracle/savtv_delegue.env'), encoding='utf-8'):
                if l.startswith('SAVTV_DELEGATE='): s = l.split('=', 1)[1].strip()
        except OSError: pass
    return s
SECRET = _secret()
def log(*a):
    try: B['R'].log('delegue', *a)
    except Exception: pass
def _tok_ok(t): return bool(SECRET) and bool(t) and hmac.compare_digest(hashlib.sha256(t.encode()).digest(), hashlib.sha256(SECRET.encode()).digest())
def ykey(vid): return 'y_' + vid.encode().hex()

# ====================== côté Oracle ======================
def _call(route, params, timeout=90):
    u = 'http://127.0.0.1:%d/yd/%s?%s' % (DPORT, route, urllib.parse.urlencode(params))
    rq = urllib.request.Request(u, headers={'X-SavTV-Delegate': SECRET})
    with urllib.request.urlopen(rq, timeout=timeout) as r: return json.loads(r.read().decode('utf-8'))
def on():
    """Relais du PC joignable par le tunnel ? (mémo 15 s)"""
    if not (CLOUD and SECRET): return False
    if time.time() - ST['t'] < 15: return ST['on']
    try: ok = _call('ping', {}, timeout=3).get('ok') == 1
    except Exception: ok = False
    if ok != ST['on']: log('relais du PC', 'joignable' if ok else 'injoignable')
    ST['on'] = ok; ST['t'] = time.time(); return ok
def _proxy(k, q, has_a, mode='prog'):
    # une seule mise en forme : q encodé contient des « % » (accents : %C3%A9) -> pas de 2e « % » sur la chaîne (bug du 08/12 00:34)
    qs = urllib.parse.urlencode({'k': k, 'q': q, 'dt': SECRET})
    u = (lambda w: 'http://127.0.0.1:%d/yd/hlsm/%s.m3u8?%s' % (DPORT, w, qs)) if mode == 'hls' else (lambda w: 'http://127.0.0.1:%d/yd/ytp/%s?%s' % (DPORT, w, qs))
    return u('v'), (u('a') if has_a else None)
def cloud_resolve(login, now=True):
    """Remplace relay._yt_resolve sur Oracle : (url vidéo, url audio) servies par le PC, ou erreur propre."""
    if not KEY.fullmatch(login): raise ValueError('clé YouTube inconnue')
    if not on(): raise RuntimeError(MSG)
    q = (B['R'].MUS.get('q') or {}).get(login, '') if login.startswith('q_') else ''
    d = _call('resolve', {'k': login, 'q': q, 'now': 1 if now else 0}, timeout=120)
    if not d.get('ok'): raise RuntimeError(d.get('err') or 'relais du PC : échec')
    return _proxy(login, q, d.get('a'), d.get('mode'))
def _wrap_send(h, fn):
    orig = h.send
    def send(code, body=b'', ctype='text/plain'):
        if code == 200 and ctype.startswith('application/json'):
            try: body = json.dumps(fn(json.loads(body.decode('utf-8'))), ensure_ascii=False).encode()
            except Exception as e: log('filtre', e)
        return orig(code, body, ctype)
    h.send = send
def _j(h, o, code=200): h.send(code, json.dumps(o, ensure_ascii=False).encode(), 'application/json'); return True
def _no_yt_rows(d):
    if isinstance(d, dict) and isinstance(d.get('rows'), list): d['rows'] = [r for r in d['rows'] if r.get('k') not in ('yt', 'ytc', 'mus')]
    return d
def route(h, p):
    """Appelé par relay.do_GET juste après token_ok. True = réponse déjà envoyée. Sans effet hors Oracle."""
    if not CLOUD or not p: return False
    r0 = p[0]; sub = p[1] if len(p) > 1 else ''
    if p == ['version']: _wrap_send(h, lambda d: dict(d, yt=1 if on() else 0, **({} if on() else {'yt_msg': MSG}))); return False
    tw_yt = r0 == 'tw' and len(p) == 3 and p[1].startswith(('y_', 'q_'))
    if not (r0 in ('yt', 'music.json', 'home.json', 'search') or tw_yt): return False
    up = on()
    if tw_yt:
        if p[2] == 'start' and not up: return _j(h, {'err': MSG, 'off': 1}, 503)
        return False
    if r0 == 'yt' and sub == 'warm': return warm(h, up)
    if r0 == 'yt' and sub == 'subs.json':
        if not up: return _j(h, {'cues': [], 'kind': '', 'off': 1})
        return _forward(h, 'subs', {'id': (_qs(h).get('id') or [''])[0]})
    if up: return False
    if r0 == 'music.json': return _j(h, {'ytm': [], 'spotify': [], 'deezer': [], 'fav': [], 'pays': '', 'off': 1, 'msg': MSG})
    if r0 == 'home.json': _wrap_send(h, lambda d: dict(d, youtube=[])); return False
    if r0 == 'search' and sub != 'suggest': _wrap_send(h, _no_yt_rows); return False
    if r0 == 'yt' and sub == 'home.json': return _j(h, {'t': time.time(), 'rows': [], 'favs': [], 'sug': [], 'ready': 0, 'off': 1, 'msg': MSG})
    if r0 == 'yt' and sub == 'search.json': return _j(h, {'items': [], 'c': '', 'off': 1, 'msg': MSG})
    return False
def _qs(h): return urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
def warm(h, up):
    v = (_qs(h).get('id') or [''])[0]
    if not VID.fullmatch(v): h.send(400); return True
    if not up: return _j(h, {'err': MSG, 'off': 1}, 503)
    wait = (_qs(h).get('wait') or [''])[0] == '1'
    if not wait:
        threading.Thread(target=_quiet, args=(_call, 'warm', {'id': v, 'wait': 0}, 30), daemon=True).start(); return _j(h, {'ok': 1})
    try:
        d = _call('warm', {'id': v, 'wait': 1}, timeout=90)
        if d.get('ok'):
            k = ykey(v); vu, au = _proxy(k, '', d.get('a'), d.get('mode')); B['R'].YTU[k] = (time.time(), vu, au)
        return _j(h, d, 200 if d.get('ok') else 502)
    except Exception as e:
        log('warm', v, str(e)[:120]); return _j(h, {'err': 'relais du PC : ' + str(e)[:80]}, 502)
def _forward(h, route_, params):
    try:
        rq = urllib.request.Request('http://127.0.0.1:%d/yd/%s?%s' % (DPORT, route_, urllib.parse.urlencode(params)), headers={'X-SavTV-Delegate': SECRET})
        with urllib.request.urlopen(rq, timeout=60) as r: h.send(200, r.read(), 'application/json')
    except Exception as e: _j(h, {'cues': [], 'kind': '', 'err': str(e)[:80]}, 200)
    return True
def _quiet(f, *a):
    try: return f(*a)
    except Exception as e: log('fond', str(e)[:120])

# ====================== côté PC ======================
def pc_resolve(k, q, now):
    """Résout sur le PC (clé y_<hex>, ou q_… + recherche q), mémorise dans DYTU ; si now, attend l'heure imposée par YouTube.
    File « pre » de ytv (jamais « play » : la lecture de Savinien sur sa télé reste prioritaire)."""
    R = B['R']; Y = getattr(R, 'ytv', None); t0 = time.time()
    c = DYTU.get((k, q))
    if not c or time.time() - c[0] > 3 * 3600:
        if k.startswith('y_'): vid = bytes.fromhex(k[2:]).decode()
        elif q and Y: vid = next(x['id'] for x in Y.search(q + ' clip officiel')['items'] if x.get('type') != 'ch')
        elif q: vid = None
        else: raise ValueError('clé inconnue')
        if vid is not None and not VID.fullmatch(vid): raise ValueError('vidéo invalide')
        if Y and vid:
            i = Y.resolve(vid, 'pre')
            meta = {x: i.get(x) for x in ('dur', 'lang', 'skind', 'h', 'fps', 'vc')}; meta['sub'] = bool(i.get('sub'))
            c = (i['t'], i['vu'], i['au'], i.get('at') or 0, meta)
        else:  # sans ytv : yt-dlp en ligne de commande du relais
            if q: R.MUS['q'][k] = q
            vu, au = R._yt_resolve(k if not vid else ykey(vid)); c = (time.time(), vu, au, 0, {})
        with DL:
            DYTU[(k, q)] = c; DVID[(k, q)] = vid
            if len(DYTU) > 400:
                for x in sorted(DYTU, key=lambda z: DYTU[z][0])[:100]: DYTU.pop(x, None)
        log('résolu pour Oracle', k, q[:40], '%d ms' % ((time.time() - t0) * 1000))
    w = c[3] - time.time()
    if now and w > 0: time.sleep(min(w + 0.3, 15))
    return c
def pc_ready(k, q):
    """Lecture immédiate : (c, mode). Attente imposée courte -> MP4 progressif après l'attente ; longue -> HLS visionos
    (pas d'attente de pub ; URL mémorisées dans DHLS, servies par /yd/hlsm)."""
    c = pc_resolve(k, q, False); w = c[3] - time.time()
    Y = getattr(B['R'], 'ytv', None); vid = DVID.get((k, q))
    if w > HLS_MIN and Y and vid and hasattr(Y, 'hls'):
        h = DHLS.get((k, q))
        if h and time.time() - h[0] < 2.5 * 3600: return c, 'hls'
        try:
            r = Y.hls(vid)
            if r:
                with DL:
                    DHLS[(k, q)] = (time.time(), r[0], r[1])
                    if len(DHLS) > 200:
                        for x in sorted(DHLS, key=lambda z: DHLS[z][0])[:50]: DHLS.pop(x, None)
                log('HLS pour Oracle', k, 'attente évitée %.1f s' % w); return c, 'hls'
        except Exception as e: log('hls', k, str(e)[:120])
    if w > 0: time.sleep(min(w + 0.3, 15))
    return c, 'prog'
def _gv_ok(u):
    try: pu = urllib.parse.urlsplit(u)
    except Exception: return False
    h = (pu.hostname or '').lower()
    return pu.scheme == 'https' and not pu.username and pu.port in (None, 443) and any(h.endswith(d) for d in GV)
def _seg_name(u):
    n = urllib.parse.urlsplit(u).path.rsplit('/', 1)[-1]
    ext = n.rsplit('.', 1)[-1].lower() if '.' in n else ''
    return 'seg.' + (ext if ext in ('ts', 'aac', 'mp4', 'm4s', 'm4a', 'm4v') else 'ts')   # ffmpeg vérifie l'extension des segments
def _rewrite(text, base):
    """Playlist HLS googlevideo -> URI absolues-chemin servies par ce même serveur (via le tunnel côté Oracle)."""
    dt = urllib.parse.quote(SECRET, safe='')
    def seg(u):
        a = urllib.parse.urljoin(base, u)
        if not _gv_ok(a): raise ValueError('hôte refusé')
        if urllib.parse.urlsplit(a).path.endswith(('.m3u8', '.m3u')): return '/yd/hlsp.m3u8?u=%s&dt=%s' % (urllib.parse.quote(a, safe=''), dt)
        return '/yd/hlss/%s?u=%s&dt=%s' % (_seg_name(a), urllib.parse.quote(a, safe=''), dt)
    out = []
    for l in text.splitlines():
        s = l.strip()
        if not s: continue
        if s.startswith('#'): out.append(re.sub(r'URI="([^"]+)"', lambda m: 'URI="%s"' % seg(m.group(1)), s))
        else: out.append(seg(s))
    return '\n'.join(out) + '\n'
class PCH(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body=b'', ctype='application/json'):
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
        try: self.end_headers(); self.wfile.write(body)
        except (ConnectionError, OSError): pass
    def _json(self, o, code=200): self._send(code, json.dumps(o, ensure_ascii=False).encode())
    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/'); qs = urllib.parse.parse_qs(self.path.split('?', 1)[1] if '?' in self.path else '')
        g = lambda k_: (qs.get(k_) or [''])[0]
        if not _tok_ok(self.headers.get('X-SavTV-Delegate') or g('dt')): return self._send(401, b'{"err": "jeton"}')
        if p[:1] != ['yd'] or len(p) < 2: return self._send(404, b'{}')
        r = p[1]
        try:
            if r == 'ping': return self._json({'ok': 1, 'ytv': bool(getattr(B['R'], 'ytv', None))})
            if r == 'warm':
                v = g('id')
                if not VID.fullmatch(v): return self._send(400, b'{}')
                Y = getattr(B['R'], 'ytv', None)
                if g('wait') != '1':
                    if Y: Y.prefetch(v)
                    return self._json({'ok': 1})
                t0 = time.time(); c, mode = pc_ready(ykey(v), '')
                return self._json(dict(c[4], ok=1, a=bool(c[2]) or mode == 'hls', mode=mode, wait=round(max(0, c[3] - t0), 1), ms=int((time.time() - t0) * 1000)))
            if r == 'resolve':
                k, q = g('k'), g('q')[:200]
                if not KEY.fullmatch(k): return self._send(400, b'{}')
                if g('now') == '1':
                    c, mode = pc_ready(k, q); return self._json({'ok': 1, 'a': bool(c[2]) or mode == 'hls', 'mode': mode})
                c = pc_resolve(k, q, False); return self._json({'ok': 1, 'a': bool(c[2]), 'mode': 'prog'})
            if r == 'subs':
                v = g('id'); Y = getattr(B['R'], 'ytv', None)
                if not VID.fullmatch(v) or not Y: return self._json({'cues': [], 'kind': ''})
                return self._json(Y.subs(v))
            if r == 'ytp' and len(p) == 3 and p[2] in ('v', 'a'): return self._ytp(g('k'), g('q')[:200], p[2])
            if r == 'hlsm' and len(p) == 3 and p[2] in ('v.m3u8', 'a.m3u8'):
                k, q = g('k'), g('q')[:200]
                if not KEY.fullmatch(k): return self._send(400, b'{}')
                h = DHLS.get((k, q))
                if not h or time.time() - h[0] > 2.5 * 3600:
                    c, mode = pc_ready(k, q); h = DHLS.get((k, q))
                    if mode != 'hls' or not h: return self._send(404, b'{}')
                return self._playlist(h[1] if p[2] == 'v.m3u8' else h[2])
            if r == 'hlsp.m3u8':
                u = g('u')
                if not _gv_ok(u): return self._send(403, b'{}')
                return self._playlist(u)
            if r == 'hlss' and len(p) == 3 and re.fullmatch(r'seg\.[a-z0-9]{2,4}', p[2]): return self._seg(g('u'))
            return self._send(404, b'{}')
        except Exception as e:
            log('route', r, str(e)[:160]); return self._json({'err': str(e)[:160]}, 502)
    def _playlist(self, u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as r_:
            body = _rewrite(r_.read(4 * 1024 * 1024).decode('utf-8', 'replace'), r_.geturl())
        return self._send(200, body.encode(), 'application/vnd.apple.mpegurl')
    def _seg(self, u):
        if not _gv_ok(u): return self._send(403, b'{}')
        h = {'User-Agent': 'Mozilla/5.0'}
        if self.headers.get('Range'): h['Range'] = self.headers['Range']
        try: r_ = urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=20)
        except urllib.error.HTTPError as e: return self._send(e.code, b'')
        with r_:
            if not _gv_ok(r_.geturl()): return self._send(403, b'{}')
            self.send_response(r_.status); self.send_header('Content-Type', r_.headers.get('Content-Type') or 'video/mp2t')
            for k_ in ('Content-Length', 'Content-Range', 'Accept-Ranges'):
                if r_.headers.get(k_): self.send_header(k_, r_.headers[k_])
            self.end_headers()
            try:
                while True:
                    b_ = r_.read(256 * 1024)
                    if not b_: break
                    self.wfile.write(b_)
            except (ConnectionError, OSError): pass
    def _ytp(self, k, q, which):
        """Octets googlevideo par tranches de 10 Mo (Range compris : ffmpeg peut chercher)."""
        if not KEY.fullmatch(k): return self._send(400, b'{}')
        c = pc_resolve(k, q, True); u = c[1] if which == 'v' else c[2]
        if not u: return self._send(404, b'{}')
        m_ = re.search(r'[&?]clen=(\d+)', u); clen = int(m_.group(1)) if m_ else 0
        rg = re.match(r'bytes=(\d+)-', self.headers.get('Range') or ''); s0 = int(rg.group(1)) if rg else 0
        if not clen:  # pas de taille connue : flux tel quel
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as r_:
                self.send_response(200); self.send_header('Content-Type', 'application/octet-stream'); self.end_headers()
                try:
                    while True:
                        b_ = r_.read(256 * 1024)
                        if not b_: break
                        self.wfile.write(b_)
                except (ConnectionError, OSError): pass
            return
        self.send_response(206 if rg else 200); self.send_header('Content-Type', 'application/octet-stream'); self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(clen - s0))
        if rg: self.send_header('Content-Range', 'bytes %d-%d/%d' % (s0, clen - 1, clen))
        self.end_headers(); pos = s0; CH = 10 * 1024 * 1024
        try:
            while pos < clen:
                e_ = min(clen - 1, pos + CH - 1)
                with urllib.request.urlopen(urllib.request.Request(u + '&range=%d-%d' % (pos, e_), headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as r_:
                    while True:
                        b_ = r_.read(256 * 1024)
                        if not b_: break
                        self.wfile.write(b_); pos += len(b_)
                if pos <= e_: break
        except (ConnectionError, OSError, urllib.error.URLError): pass
class _Srv(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'
def _main_relay():
    """Relais PROD du PC seulement (port 8899) : un banc (copie de relay.py sur un autre port) n'ouvre jamais 8897,
    sinon il servirait Oracle à la place du vrai relais (vu le 08/12 00:05 : Temp\\rpl_banc). SAVTV_DELEGATE_SERVE=1/0 force."""
    v = os.environ.get('SAVTV_DELEGATE_SERVE')
    if v in ('0', '1'): return v == '1'
    m = sys.modules.get('__main__')
    if getattr(B['R'], 'PORT', None) != 8899: return False
    return os.path.basename(getattr(m, '__file__', '') or '') in ('relay.py', 'cloud_serve.py') and sys.argv[1:2] == ['serve']
def _serve_loop():
    """Ouvre 127.0.0.1:LISTEN ; si le port est pris (ancien relais, banc), nouvel essai toutes les 30 s au lieu d'abandonner."""
    n = 0
    while not B.get('srv'):
        try:
            B['srv'] = _Srv(('127.0.0.1', LISTEN), PCH); log('serveur délégué 127.0.0.1:%d' % LISTEN)
            B['srv'].serve_forever()
        except OSError as e:
            if n % 20 == 0: log('serveur délégué : port %d pris, nouvel essai dans 30 s' % LISTEN, e)
            n += 1; time.sleep(30)
def bind(relay):
    """Appelé par relay.py au chargement."""
    B['R'] = relay
    if CLOUD:
        relay._yt_resolve = cloud_resolve                      # yt_urls / yt_prefetch passent par le PC (ou échouent proprement)
        orig = relay.yt_prefetch
        relay.yt_prefetch = lambda keys: orig(keys) if on() else None
        Y = getattr(relay, 'ytv', None)
        if Y:  # pré-chargements de ytv (rafraîchissement de fond) : par le PC, jamais depuis l'IP d'Oracle
            Y.prefetch = lambda vid: threading.Thread(target=_quiet, args=(_call, 'warm', {'id': vid, 'wait': 0}, 30), daemon=True).start() if on() else None
        log('Oracle', 'secret présent' if SECRET else 'SANS secret : YouTube masqué')
    elif SECRET and _main_relay() and not B.get('loop'):
        B['loop'] = 1; threading.Thread(target=_serve_loop, daemon=True).start()
