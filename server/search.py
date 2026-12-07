"""search.py : recherche unifiée de Sav TV (onglet Recherche, appli search2.js). Monté par relay.py (crochets : search_hooks.py).
Jeton : la route passe après token_ok() du relais (jeton exigé dès que SAVTV_TOKEN est défini, comme toutes les routes).

  GET /search?q=&s=local|tw|yt|mus|jw|all|tw,mus...&b=   -> {'q', 'rows': [{'k', 't', 'items'}], 'ms': {source: ms}, 'sug' (local)}
        local = chaînes (nom + numéro), guide (en cours / à venir), Jellyfin (films, séries), tops musique : index mémoire, < 50 ms
        tw    = Twitch, chaînes en direct (GQL searchFor)          yt  = YouTube (ytv.search de savtv_youtube, mémo 15 min)
        mus   = titres Deezer (lus en clip YouTube via les clés q_ du relais)   jw = « Où regarder » (JustWatch, relay.where)
        all   = local + sources distantes en parallèle, budget b= (ms, 2500 par défaut) : ce qui n'est pas prêt est listé dans 'late'
  GET /search/suggest?q=                     -> ['...'] noms locaux d'abord, puis suggestions YouTube (si < 0,7 s)
Rien n'écrit sur le disque. Débit : 90 recherches distantes / min / adresse ; q <= 80 caractères."""
import hashlib, json, os, re, sys, threading, time, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FTimeout

ROOT = os.path.dirname(os.path.abspath(__file__))
B = globals().get('B') or {'R': None, 'jf': {'t': 0, 'L': [], 'busy': False}, 'files': {}, 'memo': {}, 'rate': {}}
ML = globals().get('ML') or threading.Lock()   # B['memo'] : partagé par les threads du POOL
QMAX = 2000   # clés q_z (titres Deezer cherchés) gardées dans relay.MUS['q'] : les plus anciennes partent
POOL = globals().get('POOL') or ThreadPoolExecutor(8, thread_name_prefix='srch')
CID = 'kimne78kx3ncx6brgo4mv6wki5h1ko'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
REMOTE = ('tw', 'yt', 'mus', 'jw')


def log(*a):
    try: B['R'].log('search', *a)
    except Exception: pass


def bind(relay):
    """Appelé par relay.py au chargement : référence du module relais (MUS, where, COLC, log) ; index Jellyfin préparé en fond."""
    B['R'] = relay; _jf_kick()
    threading.Thread(target=lambda: (_jload('chaines.json'), _jload('epg.json')), daemon=True).start()   # index prêt avant la 1re recherche


# ---------- normalisation et score ----------
def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', ' ', s.replace('\u2019', '').replace("'", ''))).strip()


def score(n, q, qt):
    """n : nom normalisé, q : requête normalisée, qt : ses mots. 0 = pas de correspondance."""
    if not n or not q: return 0
    if n == q: return 100
    if n.startswith(q): return 90 - min(len(n) - len(q), 40) * 0.1
    W = n.split()
    if all(any(w.startswith(t) for w in W) for t in qt): return 75 - min(len(W), 10) * 0.5
    if len(q) >= 3 and q.replace(' ', '') in n.replace(' ', ''): return 50
    return 0


# ---------- sources locales (fichiers du relais relus seulement s'ils changent) ----------
def _jload(name):
    fp = os.path.join(ROOT, name); c = B['files'].get(name)
    try: mt = os.path.getmtime(fp)
    except OSError: return {}
    if c and c[0] == mt: return c[1]
    try: d = json.load(open(fp, encoding='utf-8'))
    except Exception: return c[1] if c else {}
    if name == 'chaines.json':
        for x in d.get('list', []): x['_n'] = norm(x.get('n'))
    if name == 'epg.json':   # titres normalisés une fois pour toutes : [(num, programme, titre normalisé)]
        d['_ix'] = [(num, p, norm(p[2])) for num, P in (d.get('epg') or {}).items() for p in P if len(p) > 2]
    B['files'][name] = (mt, d); return d


def _colors():
    R = B['R']; return getattr(R, 'COLC', {}) if R else {}


def _names():
    L = _jload('chaines.json').get('list', []); c = B.get('names')
    if not c or c[0] is not L: c = B['names'] = (L, {str(x['num']): x for x in L})
    return c[1]


def src_chaines(q, qt):
    L = _jload('chaines.json').get('list', []); out = []; dig = q.replace(' ', '')
    for c in L:
        s = score(c['_n'], q, qt)
        if dig.isdigit():
            if c['num'] == int(dig): s = 101
            elif str(c['num']).startswith(dig): s = max(s, 60 - len(str(c['num'])))
        if s: out.append((s, -c['num'], c))
    out.sort(key=lambda x: (-x[0], -x[1]))
    C = _colors()
    return [{'num': c['num'], 'n': c['n'], 'l': c.get('l', ''), 'src': c.get('src', ''), 'col': C.get(c.get('l', ''), '#2a2a33')} for _, _, c in out[:24]]


def src_guide(q, qt):
    if q.replace(' ', '').isdigit() and len(q) <= 4: return []   # un numéro = une chaîne, pas un programme
    IX = _jload('epg.json').get('_ix') or []; now = time.time(); names = _names()
    out = []; seen = set()
    for num, p, n in IX:
        if p[1] <= now: continue
        s = score(n, q, qt)
        if not s: continue
        c = names.get(num); k = (num, p[2])
        if not c or k in seen: continue
        seen.add(k); live = p[0] <= now
        out.append((s + (5 if live else 0), p[0], {'num': c['num'], 'ch': c['n'], 'l': c.get('l', ''), 't': p[2], 's': int(p[0]), 'e': int(p[1]),
                                                   'img': p[3] if len(p) > 3 else '', 'live': live}))
    out.sort(key=lambda x: (-x[0], x[1]))
    return [x[2] for x in out[:24]]


def _jf_refresh():
    J = B['jf']
    try:
        M = sys.modules.get('jf')
        if M is None: import jf as M
        d = M.home(); L = []; seen = set()
        for k in ('movies', 'series', 'latest'):
            for x in d.get(k) or []:
                if x.get('ty') == 'Episode' or x['id'] in seen: continue
                seen.add(x['id']); y = dict(x); y['_n'] = norm(x.get('t')); L.append(y)
        J['L'] = L; J['t'] = time.time(); log('index jellyfin', len(L))
    except Exception as e: log('jf', str(e)[:120]); J['t'] = time.time() - 480   # nouvel essai dans 2 min
    finally: J['busy'] = False


def _jf_kick():
    J = B['jf']
    if not J['busy'] and time.time() - J['t'] > 600:
        J['busy'] = True; threading.Thread(target=_jf_refresh, daemon=True).start()


def src_jellyfin(q, qt):
    _jf_kick(); out = []
    if q.replace(' ', '').isdigit() and len(q) <= 4: return []
    for x in B['jf']['L']:
        s = score(x['_n'], q, qt)
        if s: out.append((s, x.get('y') or 0, x))
    out.sort(key=lambda z: (-z[0], -z[1]))
    return [{k: v for k, v in x.items() if k not in ('_n', 'd')} for _, _, x in out[:20]]


def src_musique_top(q, qt):
    R = B['R']; d = (getattr(R, 'MUS', {}) or {}).get('d') if R else None; out = []
    if not d: return []
    for key, nm in (('ytm', 'YouTube Music'), ('spotify', 'Spotify'), ('deezer', 'Deezer')):
        for i, s in enumerate(d.get(key) or []):
            sc = max(score(norm(s.get('t')), q, qt), score(norm(s.get('a')), q, qt))
            if sc: out.append((sc, {'k': s['k'], 't': s.get('t', ''), 'a': s.get('a', ''), 'img': s.get('img', ''), 'src': nm + ' · top n°%d' % (i + 1)}))
    out.sort(key=lambda z: -z[0])
    return [x for _, x in out[:12]]


# ---------- sources distantes ----------
def memo(key, ttl, fn):
    c = B['memo'].get(key)
    if c and time.time() - c[0] < ttl: return c[1]
    v = fn()
    with ML:
        M = B['memo']; M[key] = (time.time(), v)
        if len(M) > 500:
            for k in sorted(list(M), key=lambda k: (M.get(k) or (0,))[0])[:150]: M.pop(k, None)
    return v


def _get(u, data=None, headers=None, timeout=6):
    h = {'User-Agent': UA}; h.update(headers or {})
    return urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=timeout).read()


TWQ = ('query S($q:String!){searchFor(userQuery:$q,platform:"web",target:{index:CHANNEL,limit:20}){channels{items{login displayName '
       'profileImageURL(width:150) followers{totalCount} stream{title viewersCount game{displayName} previewImageURL(width:440,height:248)}}}}}')


def src_twitch(q):
    def f():
        j = json.loads(_get('https://gql.twitch.tv/gql', json.dumps({'query': TWQ, 'variables': {'q': q}}).encode(), {'Client-ID': CID, 'Content-Type': 'application/json'}))
        it = (((j.get('data') or {}).get('searchFor') or {}).get('channels') or {}).get('items') or []
        out = []
        for u in it:
            s = u.get('stream') or {}; lg = (u.get('login') or '').lower()
            if not re.fullmatch(r'[a-z0-9_]{2,30}', lg): continue
            out.append({'login': lg, 'name': u.get('displayName') or lg, 'live': bool(s), 'title': s.get('title') or '', 'viewers': s.get('viewersCount') or 0,
                        'game': (s.get('game') or {}).get('displayName') or '', 'img': s.get('previewImageURL') or '', 'av': u.get('profileImageURL') or '',
                        'fol': (u.get('followers') or {}).get('totalCount') or 0})
        live = sorted([x for x in out if x['live']], key=lambda x: -x['viewers'])
        off = sorted([x for x in out if not x['live']], key=lambda x: -x['fol'])
        return live[:16] + off[:max(0, 4 - len(live))]
    return memo(('tw', q), 60, f)


def _ytv():
    Y = sys.modules.get('ytv')
    if Y is None:
        import ytv as Y
    return Y


def src_youtube(q):
    d = _ytv().search(q) or {}; V = []; C = []
    for x in d.get('items') or []:
        if x.get('type') == 'ch':
            if len(C) < 6: C.append({'id': x.get('id'), 'n': x.get('n', ''), 'av': x.get('av', ''), 'subs': x.get('subs', ''), 'h': x.get('h', '')})
        elif x.get('id') and len(V) < 20: V.append(dict(x))   # champs de ytv tels quels : YTV.play(x) côté appli
    return {'v': V, 'c': C}


def qkey(a, t): return 'q_z' + hashlib.sha1(('%s|%s' % (a, t)).encode('utf-8')).hexdigest()[:12]


def src_musique(q):
    def f():
        j = json.loads(_get('https://api.deezer.com/search?limit=16&q=' + urllib.parse.quote(q)))
        out = []
        for x in j.get('data') or []:
            a = (x.get('artist') or {}).get('name', ''); t = x.get('title_short') or x.get('title', '')
            if not t: continue
            out.append({'k': qkey(a, t), 't': t, 'a': a, 'img': (x.get('album') or {}).get('cover_xl') or (x.get('album') or {}).get('cover_big') or '',
                        'alb': (x.get('album') or {}).get('title', ''), 'dur': x.get('duration') or 0, 'src': 'Deezer'})
        return out
    L = memo(('mus', q), 600, f); R = B['R']
    try:
        Q = R.MUS['q']
        for x in L: Q.pop(x['k'], None); Q[x['k']] = '%s %s' % (x['a'], x['t'])   # lecture : clip YouTube trouvé par le relais (route /tw/q_.../start) ; remis en fin = récent
        Z = [k for k in list(Q) if k.startswith('q_z')]
        for k in Z[:max(0, len(Z) - QMAX)]: Q.pop(k, None)   # sinon une entrée par titre cherché, pour toujours
    except Exception: pass
    return L


def src_where(q):
    return memo(('jw', q), 1800, lambda: B['R'].where(q)[:12])


# ---------- assemblage ----------
TITLES = {'chn': 'Chaînes TV', 'epg': 'Au programme', 'jf': 'Films et séries (Jellyfin)', 'yt': 'YouTube', 'ytc': 'Chaînes YouTube',
          'tw': 'Twitch en direct', 'mus': 'Musique', 'jw': 'Où regarder (streaming)'}


SCF = {'chn': lambda L, q, qt: 101 if q.replace(' ', '').isdigit() else max(score(norm(x['n']), q, qt) for x in L),
       'epg': lambda L, q, qt: max(score(norm(x['t']), q, qt) for x in L) * 0.9,
       'jf': lambda L, q, qt: max(score(norm(x.get('t')), q, qt) for x in L),
       'mus': lambda L, q, qt: max(max(score(norm(x['a']), q, qt), score(norm(x['t']), q, qt) * 0.7) for x in L)}


def local(q, qt, ms):
    rows = []
    for k, fn in (('chn', src_chaines), ('epg', src_guide), ('jf', src_jellyfin), ('mus', src_musique_top)):
        t = time.perf_counter()
        try: L = fn(q, qt)
        except Exception as e: log(k, str(e)[:120]); L = []
        ms[{'chn': 'chaines', 'epg': 'guide', 'jf': 'jellyfin', 'mus': 'musique_top'}[k]] = round((time.perf_counter() - t) * 1000, 1)
        if L: rows.append({'k': k, 't': TITLES[k], 'items': L, 'sc': SCF[k](L, q, qt)})
    return rows


def _best(L, f): return max([f(x) for x in L] or [0])


def remote(s, q, ms, raw):
    """Source distante -> rangées filtrées (les moteurs externes renvoient du flou) avec 'sc' (pertinence 0-100) pour l'ordre des rangées."""
    t = time.perf_counter(); rows = []; qt = q.split(); sc = lambda v: score(norm(v), q, qt)
    try:
        if s == 'tw':
            L = []
            for x in src_twitch(raw):
                v = max(sc(x['name']), sc(x['login']))
                if not v and x['live'] and (sc(x['title']) or sc(x['game'])): v = 40
                if v: y = dict(x); y['_v'] = v; L.append(y)
            L.sort(key=lambda x: (-(x['_v'] >= 75), -x['live'], -x['viewers']))
            for x in L: x.pop('_v', None)
            if L: rows.append({'k': 'tw', 't': TITLES['tw'] if any(x['live'] for x in L) else 'Twitch', 'items': L, 'sc': _best(L, lambda x: max(sc(x['name']), sc(x['login']), 40))})
        elif s == 'yt':
            d = src_youtube(raw)
            if d['v']: rows.append({'k': 'yt', 't': TITLES['yt'], 'items': d['v'], 'sc': 60})
            C = [x for x in d['c'] if sc(x['n'])]
            if C: rows.append({'k': 'ytc', 't': TITLES['ytc'], 'items': C, 'sc': _best(C, lambda x: sc(x['n'])) * 0.8})
        elif s == 'mus':
            L = [x for x in src_musique(raw) if sc(x['a']) or sc(x['t']) or sc(x['a'] + ' ' + x['t'])]
            if L: rows.append({'k': 'mus', 't': TITLES['mus'], 'items': L, 'sc': _best(L, lambda x: max(sc(x['a']), sc(x['t']) * 0.7))})
        elif s == 'jw':
            L = [x for x in src_where(raw) if sc(x.get('t'))]
            if L: rows.append({'k': 'jw', 't': TITLES['jw'], 'items': L, 'sc': _best(L, lambda x: sc(x.get('t'))) * 0.8})
    except Exception as e: log(s, str(e)[:160]); ms[s + '_err'] = str(e)[:80]
    ms[{'tw': 'twitch', 'yt': 'youtube', 'mus': 'musique', 'jw': 'ou_regarder'}[s]] = round((time.perf_counter() - t) * 1000, 1)
    return rows


def rate_ok(ip, n=90, per=60):
    now = time.time(); L = [t for t in B['rate'].get(ip, []) if now - t < per]
    if len(L) >= n: B['rate'][ip] = L; return False
    L.append(now); B['rate'][ip] = L
    if len(B['rate']) > 2000: B['rate'].clear()
    return True


def clean(raw): return re.sub(r'[\x00-\x1f\x7f]', ' ', raw or '').strip()[:80]


def search(raw, s='local', budget=2.5, ip='?'):
    """s : 'local', 'all', une source distante ou une liste « tw,mus » (sources lancées en parallèle, budget en secondes)."""
    t0 = time.perf_counter(); raw = clean(raw); q = norm(raw); qt = q.split(); ms = {}; out = {'q': raw, 'rows': [], 'ms': ms}
    S_ = [x for x in s.split(',') if x]
    if len(q) < 1: return out
    if 'local' in S_ or 'all' in S_:
        out['rows'] += local(q, qt, ms)
        t = time.perf_counter(); out['sug'] = suggest(raw, yt=False); ms['suggestions'] = round((time.perf_counter() - t) * 1000, 1)
    rem = list(REMOTE) if 'all' in S_ else [x for x in S_ if x in REMOTE]
    if rem:
        if len(q) < 2 or re.fullmatch(r'\d{1,4}', q): return out   # un numéro de chaîne ne part pas sur Internet
        if not rate_ok(ip): out['err'] = 'trop de recherches, réessaie dans une minute'; return out
        if len(rem) == 1: out['rows'] += remote(rem[0], q, ms, raw)
        else:
            fut = [(k, POOL.submit(remote, k, q, ms, raw)) for k in rem]; end = time.perf_counter() + budget; late = []
            for k, f in fut:
                try: out['rows'] += f.result(timeout=max(0.01, end - time.perf_counter()))
                except FTimeout: late.append(k); f.cancel()   # pas encore lancée : inutile de l'exécuter (DNS lent : la file du POOL grossirait)
            if late: out['late'] = late
    ms['total'] = round((time.perf_counter() - t0) * 1000, 1)
    return out


def suggest(raw, yt=True):
    raw = clean(raw); q = norm(raw); qt = q.split(); C = []
    if len(q) < 2: return []
    fy = None
    if yt:
        try: fy = POOL.submit(lambda: _ytv().suggest(raw))
        except Exception: fy = None
    for x in _jload('chaines.json').get('list', []):
        s = score(x['_n'], q, qt)
        if s: C.append((s + 3, x['n']))
    for x in B['jf']['L']:
        s = score(x['_n'], q, qt)
        if s: C.append((s + 2, x.get('t', '')))
    for x in src_guide(q, qt)[:8]: C.append((score(norm(x['t']), q, qt), x['t']))
    for x in src_musique_top(q, qt)[:6]:
        s = score(norm(x['a']), q, qt)
        C.append((s, x['a']) if s else (score(norm(x['t']), q, qt), x['t']))
    C.sort(key=lambda z: -z[0]); out = []; seen = set()
    for _, n in C:
        k = norm(n)
        if k and k not in seen: seen.add(k); out.append(n)
        if len(out) >= 5: break
    if fy is not None:
        try:
            for n in fy.result(timeout=0.7) or []:
                k = norm(n)
                if k and k not in seen and len(out) < 8: seen.add(k); out.append(n)
        except Exception: fy.cancel()
    return out


# ---------- route ----------
_MT = [os.path.getmtime(os.path.abspath(__file__)), 0.0]


def _fresh():
    """Rechargement à chaud si search.py a changé (pas besoin de redémarrer le relais)."""
    if time.time() - _MT[1] < 2: return sys.modules[__name__]
    _MT[1] = time.time()
    try:
        if os.path.getmtime(os.path.abspath(__file__)) != _MT[0]:
            import importlib; m = importlib.reload(sys.modules[__name__]); log('rechargé'); return m
    except Exception as e: log('reload', str(e)[:120])
    return sys.modules[__name__]


def handle(h, p):
    m = _fresh()
    if m is not sys.modules.get(__name__) or getattr(m, '_handle', None) is None: return h.send(503)
    return m._handle(h, p)


def _handle(h, p):
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    g = lambda k, d='': (qs.get(k) or [d])[0]
    try:
        if p == [] or p == ['']:
            s = g('s', 'local')[:40]
            if not s or any(x not in ('local', 'all') + REMOTE for x in s.split(',')): return h.send(400)
            try: b = max(0.3, min(6.0, float(g('b', '2500')) / 1000))
            except ValueError: b = 2.5
            d = search(g('q'), s, b, h.client_address[0])
        elif p == ['suggest']: d = suggest(g('q'))
        else: return h.send(404)
        return h.send(200, json.dumps(d, ensure_ascii=False).encode(), 'application/json')
    except Exception as e:
        log('route', str(e)[:200]); return h.send(502, json.dumps({'err': 'recherche indisponible'}).encode(), 'application/json')
