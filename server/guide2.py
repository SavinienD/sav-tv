"""Guide TV façon Apple TV (savtv_guide) : grille chaînes x heures, rangée « Ce soir à la télé », rappels du foyer.
Données : guide2.json (construit ici, toutes les 3 h, fenêtre -3 h .. +36 h, genre / vignette / résumé quand la source les donne).
Sources gratuites (les mêmes que epg.py) : i.mjh.nz Samsung TV Plus / Pluto (.channels.json), Plex (fr.xml), TNT xmltvfr.fr (xmltv_tnt).
Routes GET (sous /guide2/, jeton du relais comme partout) :
  grid.json?b=<début epoch, multiple de 3 h>&h=<1..6>  -> {b, h, t, p: {num: [[début min, durée min, titre, genre], ...]}}
  prog.json?num=&s=                                  -> détail d'un programme {t, s, e, cat, desc, img}
  cesoir.json?j=0|1                                  -> prime time 21:00 (chaînes TNT 1-27) : [{num, n, l, col, t, s, e, cat, img}]
  rappels.json | rappels/ajouter?num=&s=&e=&t=&n= | rappels/retirer?num=&s=   (stockés dans le profil du foyer : clé « rappels »)
  python guide2.py [--out fichier]   -> construit guide2.json et affiche le bilan"""
import calendar, gzip, html, json, os, re, sys, threading, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('SAVTV_GUIDE2') or os.path.join(ROOT, 'guide2.json')
AVANT, APRES, CADENCE = 3 * 3600, 36 * 3600, 3 * 3600
REL = {'m': None}; _C = {'m': None, 'd': None, 'idx': None}; _B = {'busy': False}
LOCK = threading.RLock()


def log(*a):
    try:
        if REL['m'] is not None: REL['m'].log('guide2', *a)
        else: print('guide2', *a)
    except Exception: pass


def get(u, t=90): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=t).read()


def ts(s):
    m = re.match(r'(\d{14})\s*([+-]\d{4})?', s); t = calendar.timegm(time.strptime(m.group(1), '%Y%m%d%H%M%S'))
    if m.group(2): o = int(m.group(2)); t -= (abs(o) // 100 * 3600 + abs(o) % 100 * 60) * (1 if o > 0 else -1)
    return t


def _txt(r, body):
    m = re.search(r, body, re.S)
    return html.unescape(m.group(1)).strip() if m else ''


def xmltv(x):
    """{canal: [[début, fin, titre, genre, vignette, résumé], ...]}"""
    D = {}
    for m in re.finditer(r'<programme([^>]*)>(.*?)</programme>', x, re.S):
        a, b = m.group(1), m.group(2)
        ch = re.search(r'channel="([^"]+)"', a); st = re.search(r'start="([^"]+)"', a); sp = re.search(r'stop="([^"]+)"', a)
        ti = _txt(r'<title[^>]*>([^<]*)', b)
        if not (ch and st and ti): continue
        ic = re.search(r'<icon src="([^"]+)"', b); sub = _txt(r'<sub-title[^>]*>([^<]*)', b)
        de = _txt(r'<desc[^>]*>([^<]*)', b)
        if sub and sub.lower() != ti.lower(): de = (sub + ' — ' + de) if de else sub
        D.setdefault(ch.group(1), []).append([ts(st.group(1)), ts(sp.group(1)) if sp else 0, ti, _txt(r'<category[^>]*>([^<]*)', b)[:30],
                                              ic.group(1).replace('http://', 'https://', 1) if ic else '', de[:320]])
    return D


def build(out=OUT):
    import chaines
    now = time.time(); lo, hi = now - AVANT, now + APRES; L = chaines.load().get('list', []); E = {}

    def put(num, progs):
        progs = sorted((list(p) + ['', '', ''])[:6] for p in progs if p[0] < hi)
        for i, p in enumerate(progs):
            if not p[1]: p[1] = progs[i + 1][0] if i + 1 < len(progs) else p[0] + 3600
        progs = [[int(p[0]), int(p[1])] + p[2:] for p in progs if p[1] > lo and p[1] > p[0]]
        if progs: E[str(num)] = progs
    for sub, pat in (('SamsungTVPlus', r'stvp-([^/?.]+)'), ('PlutoTV', r'plu-([^/?.]+)')):
        try:
            j = json.loads(gzip.decompress(get('https://i.mjh.nz/%s/.channels.json.gz' % sub)))
            P = {}
            for reg in j['regions'].values():
                for k, v in reg.get('channels', {}).items():
                    if v.get('programs'): P[k] = v['programs']
            for c in L:
                m = re.search(pat, c['u'])
                if m and m.group(1) in P: put(c['num'], [[int(a), 0, t] for a, t in P[m.group(1)]])
        except Exception as e: log(sub, repr(e)[:120])
    try:
        D = xmltv(gzip.decompress(get('https://i.mjh.nz/Plex/fr.xml.gz')).decode('utf8', 'replace'))
        for c in L:
            m = re.search(r'plex-([^/?]+)\.m3u8', c['u'])
            if m and m.group(1) in D: put(c['num'], D[m.group(1)])
    except Exception as e: log('plex', repr(e)[:120])
    try:
        x = gzip.decompress(get('https://xmltvfr.fr/xmltv/xmltv_tnt.xml.gz')).decode('utf8', 'replace'); D = xmltv(x)
        names = {chaines.norm(html.unescape(n)): i for i, n in re.findall(r'<channel id="([^"]+)">\s*<display-name[^>]*>([^<]*)', x)}
        alias = {'tfx': 'tfx', 'c star': 'cstar', 'lequipe': 'la chaine lequipe', 'rmc story': 'rmc story', 'franceinfo': 'franceinfo',
                 'tf1 series films': 'tf1 seriesfilms', 'rmc decouverte': 'rmc decouverte', 'rmc life': 'rmc life'}
        for c in L:
            n = chaines.norm(c['n']); cid = names.get(n) or names.get(alias.get(n, '#')) or names.get(n.replace(' ', ''))
            if cid and cid in D and (str(c['num']) not in E or c['num'] < 30): put(c['num'], D[cid])   # TNT : xmltvfr d'abord (genre, vignette)
    except Exception as e: log('tnt', repr(e)[:120])
    if not E: raise RuntimeError('aucune source de guide')
    tmp = out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump({'t': now, 'ch': E}, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, out); return E


def data():
    """guide2.json en mémoire (relu si le fichier change) + liste des chaînes {num: (nom, logo)}."""
    with LOCK:
        try: m = os.path.getmtime(OUT)
        except OSError: m = None
        if m != _C['m']:
            try:
                with open(OUT, encoding='utf-8') as f: _C['d'] = json.load(f)
            except Exception: _C['d'] = {'t': 0, 'ch': {}}
            _C['m'] = m
        return _C['d']


def chans():
    try:
        import chaines
        return {c['num']: c for c in chaines.load().get('list', [])}
    except Exception: return {}


def maybe_build():
    if _B['busy']: return
    try: age = time.time() - (os.path.getmtime(OUT) if os.path.exists(OUT) else 0)
    except OSError: age = 1e9
    if age < CADENCE: return
    _B['busy'] = True

    def run():
        try: t = time.time(); n = len(build()); log('construit', n, 'chaînes en', round(time.time() - t), 's')
        except Exception as e: log('construction', repr(e)[:160])
        finally: _B['busy'] = False
    threading.Thread(target=run, daemon=True).start()


def loop():
    time.sleep(30)
    while True:
        maybe_build(); time.sleep(600)


def bind(relay):
    """Appelé une fois par relay.py : référence du relais (log, COLC) + construction en fond toutes les 3 h."""
    REL['m'] = relay
    if not os.environ.get('SAVTV_GUIDE2_NOLOOP'): threading.Thread(target=loop, daemon=True).start()


# ---------------------------------------------------------------- vues
def grid(b, h):
    h = max(1, min(6, h)); b = int(b) // 3600 * 3600; e = b + h * 3600; P = {}
    for k, L in data().get('ch', {}).items():
        R = [[(p[0] - b) // 60, max(1, (p[1] - p[0]) // 60), p[2], p[3]] for p in L if p[1] > b and p[0] < e]
        if R: P[k] = R
    return {'b': b, 'h': h, 't': int(data().get('t') or 0), 'p': P}


def prog(num, s):
    for p in data().get('ch', {}).get(str(num), []):
        if p[0] <= s < p[1]: return {'num': num, 's': p[0], 'e': p[1], 't': p[2], 'cat': p[3], 'img': p[4], 'desc': p[5]}
    return {}


def _col(l):
    try: return REL['m'].dom_color(l) if REL['m'] is not None and hasattr(REL['m'], 'COLC') else '#2a2a33'
    except Exception: return '#2a2a33'


def cesoir(j=None):
    """Prime time (≈ 21:00 heure locale du relais) des chaînes TNT 1-27 ; après 23:30, celui du lendemain."""
    now = time.time(); lt = time.localtime(now)
    if j is None: j = 1 if (lt.tm_hour, lt.tm_min) >= (23, 30) else 0
    d0 = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + j, 21, 0, 0, 0, 0, -1))
    C = chans(); out = []
    for num in sorted(int(k) for k in data().get('ch', {}) if k.isdigit() and int(k) <= 27):
        L = data()['ch'][str(num)]
        cand = [p for p in L if d0 - 15 * 60 <= p[0] < d0 + 50 * 60 and p[1] - p[0] >= 35 * 60] or [p for p in L if p[0] <= d0 + 10 * 60 < p[1]]
        if not cand or num not in C: continue
        p = cand[0]; c = C[num]
        out.append({'num': num, 'n': c['n'], 'l': c.get('l', ''), 'col': _col(c.get('l', '')), 't': p[2], 's': p[0], 'e': p[1], 'cat': p[3], 'img': p[4]})
    return {'j': j, 'd0': int(d0), 'items': out}


# ---------------------------------------------------------------- rappels (profil du foyer)
LOCALF = os.path.join(ROOT, 'guide2_rappels.json')


def _foy(): return sys.modules.get('foyer')


def rappels():
    F = _foy(); now = time.time()
    if F is not None: L = list(F.charge().get('rappels') or [])
    else:
        try: L = json.load(open(LOCALF, encoding='utf-8'))
        except Exception: L = []
    return [r for r in L if r.get('e', 0) > now]


def _maj(fn):
    F = _foy()
    if F is not None:
        def f(d):
            d['rappels'] = fn([r for r in (d.get('rappels') or []) if r.get('e', 0) > time.time()])
        F.maj(f)
    else:
        with LOCK:
            L = fn(rappels()); tmp = LOCALF + '.tmp'
            json.dump(L, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False); os.replace(tmp, LOCALF)
    return rappels()


def rappel_ajouter(num, s, e, t, n):
    if not (0 < num < 10000) or e <= time.time() or e <= s: raise ValueError('programme terminé ou invalide')
    it = {'num': num, 's': s, 'e': e, 't': t[:120], 'n': n[:60], 'k': '%d_%d' % (num, s)}
    return _maj(lambda L: sorted([r for r in L if r.get('k') != it['k']] + [it], key=lambda r: r['s'])[:100])


def rappel_retirer(num, s):
    k = '%d_%d' % (num, s); return _maj(lambda L: [r for r in L if r.get('k') != k])


# ---------------------------------------------------------------- HTTP
_MT = os.path.getmtime(os.path.abspath(__file__))


def _fresh():
    try:
        if os.path.getmtime(os.path.abspath(__file__)) != _MT:
            import importlib
            rel = REL['m']; m = importlib.reload(sys.modules[__name__]); m.REL['m'] = rel; log('rechargé'); return m
    except Exception as e: log('rechargement impossible', repr(e)[:120])
    return None


def _json(h, d, code=200): return h.send(code, json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode(), 'application/json')


def handle(h, p):
    m = _fresh()
    if m is not None: return m.handle(h, p)
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    a = lambda k, dflt='': (qs.get(k) or [dflt])[0]
    try:
        maybe_build()
        if p == ['grid.json']: return _json(h, grid(int(a('b', '0') or time.time() // 10800 * 10800), int(a('h', '6'))))
        if p == ['prog.json']: return _json(h, prog(int(a('num')), int(a('s'))))
        if p == ['cesoir.json']: return _json(h, cesoir(int(a('j')) if a('j') in ('0', '1') else None))
        if p == ['rappels.json']: return _json(h, rappels())
        if p == ['rappels', 'ajouter']: return _json(h, rappel_ajouter(int(a('num')), int(a('s')), int(a('e')), a('t'), a('n')))
        if p == ['rappels', 'retirer']: return _json(h, rappel_retirer(int(a('num')), int(a('s'))))
        return h.send(404)
    except ValueError as e: return _json(h, {'ok': 0, 'err': str(e)[:120]}, 400)
    except Exception as e:
        log('erreur', p, repr(e)[:200]); return _json(h, {'ok': 0, 'err': 'guide indisponible'}, 502)


if __name__ == '__main__':
    if '--out' in sys.argv: OUT = sys.argv[sys.argv.index('--out') + 1]
    sys.path.insert(0, ROOT)
    t = time.time(); E = build(OUT); n = sum(len(v) for v in E.values())
    print(len(E), 'chaînes,', n, 'programmes en', round(time.time() - t), 's ->', OUT, os.path.getsize(OUT) // 1024, 'Ko')
