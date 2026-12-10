"""ytv.py : « YouTube sans pub » de Sav TV (routes /yt/*, montées par relay.py).

Données sans compte : Innertube (www.youtube.com/youtubei/v1, client WEB fr/FR) + suggestions publiques.
  home.json                accueil : Tendances (créateurs FR), Vos chaînes, Actualités, Sport, thèmes, Musique
  search.json?q=&c=        vidéos + chaînes (c = jeton de page suivante)
  suggest.json?q=          suggestions de recherche
  channel.json?id=&c=      en-tête + vidéos récentes d'une chaîne
  video.json?id=           infos + vidéos liées (« À suivre »)
  favs.json[?add=|del=]    chaînes favorites = chaînes YouTube du profil du foyer (foyer.py ; import Takeout côté foyer)
  warm?id=[&wait=1]        pré-résolution du flux (yt-dlp en mémoire, client tv_samsung) -> relay.YTU
  subs.json?id=            sous-titres FR (manuels, sinon automatiques / traduits) : [[début_ms, fin_ms, texte], ...]
Lecture : relay.py /tw/y_<hex>/start?t= puis index.m3u8 (inchangé). Débit vers YouTube : 1 requête / 0,4 s au plus,
caches mémoire + disque (ytv_cache.json), rafraîchissement d'une chaîne à la fois toutes les 2,5 s seulement si périmée."""
import html, json, os, re, threading, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHEF = os.path.join(ROOT, 'ytv_cache.json'); FAVF = os.path.join(ROOT, 'yt_favs.json') 
B = {'YTU': {}, 'log': lambda *a: None, 'music': None}
VID = re.compile(r'[A-Za-z0-9_-]{11}'); CID = re.compile(r'UC[A-Za-z0-9_-]{22}')
def ykey(vid): return 'y_' + vid.encode().hex()
def log(*a):
    try: B['log']('ytv', *a)
    except Exception: pass

# ---------- chaînes de départ (thèmes de l'accueil) ----------
THEMES = [
    ('Divertissement', ['UCWeg2Pkate69NFdBeuRFTAw', 'UCyWqModMQlbIo8274Wh_ZsQ', 'UCww2zZWg4Cf5xcRKG-ThmXQ', 'UCgvqvBoSHB1ctlyyhoHrGwQ', 'UCo3i0nUzZjjLuM7VjAVz4zA',
                        'UCL9aTJb0ur4sovxcppAopEw', 'UCpWaR3gNAQGsX48cIlQC0qw', 'UCDkl5M0WVaddTWE4rr2cSeA', 'UCow2IGnug1l3Xazkrc5jM_Q', 'UCAhaFPP6v3WCfK5Tjao0B7A',
                        'UCUl7mwOyySfZzUkq4H29nug', 'UCpGYnA2UNuDrurDt3iCe3VA', 'UCMH0-owIVpafycQkfTPO9YQ']),
    ('Jeux vidéo', ['UCwDeagCMN0rTg5-r3s9AINA', 'UC_yP2DpIgs5Y1uWC0T03Chw', 'UCY3Uw6Vdkk8KvY5fEq1iTpA', 'UCZ_oIYI9ZNpOfWbpZxWNuRQ', 'UCfAV0Lg4IPzZyRQq_Nh-5KA',
                    'UCQNvLb5XLkpm2knLFzY4InA', 'UCuTWiw7k-2Y5hANPDYrbhag', 'UCkJUmSaoChMDLv9cIX380Xw', 'UCNigJTVnMU8F3n08pYz0UYw']),
    ('Science et culture', ['UCWnfDPdZw6A23UtuBpYBbAg', 'UCP46_MXP_WG_auH88FnfS1A', 'UCaNlbnghtwlsGF-KzAFThqA', 'UCLXDNUOO3EQ80VmD9nQBHPg', 'UCofQxJWd4qkqc7ZgaLkZfcw',
                            'UCtqICqGbPSbTN09K1_7VZ3Q', 'UCS_7tplUgzJG4DhA16re5Yg', 'UC5Twj1Axp_-9HLsZ5o_cEQQ', 'UC5X4e8ScZI2AFd_vkjSoyoQ', 'UCSULDz1yaHLVQWHpm4g_GHA',
                            'UCYnvxJ-PKiGXo_tYXpWAC-w', 'UCWedHS9qKebauVIK2J7383g', 'UCQVaKQcp4OxSg1eC6SF3NTw', 'UC1EacOJoqsKaYxaDomTCTEQ', 'UCeR8BYZS7IHYjk_9Mh5JgkA']),
    ('Cuisine', ['UCgCEqjKOabA2_IvZ-agkQCQ', 'UCSLyEx8ISkp567AjOAHYN5Q', 'UC8AdLDn2gJf2sam4HJXGX3g', 'UC8xSEIanKcKHyvnYygZ6tAA', 'UCmKCpHH5ATFMURHTRC2jLyA', 'UCnp9rE2FX3LKf60beJGjNSA']),
    ('Infos', ['UCAcAnMF0OrCtUep3Y4M-ZPw', 'UCYpRDnhk5H8h16jpS84uqsA', 'UCSKdvgqdnj72_SLggp7BDTg', 'UCO6K_kkdP-lnSCiO3tPx7WA', 'UCCCPCZNChQdGa9EkATeye4g',
               'UCewhc0fvja891XkpIPGRMxQ', 'UCXwDLMDV86ldKoFVc_g8P0g', 'UCdnaDhU-LDQrIEEmSIfq0-Q']),
    ('Sport', ['UCyIV8rkza5Uk_sJIhqilBvQ', 'UC8ggH3zU61XO0nMskSQwZdA', 'UCfj4kQ6_mYO5r4hzX5KloVw', 'UCQsH5XtIc9hONE1BQjucM0g']),
    ('Musique', ['UCKS1HX4moHCcDBZnM9k4giw', 'UC3M7PU6wjl_5J0CBWkI5_NA', 'UCXdHJabqwLJ3NvPfx6XmS5Q', 'UC-69vhXlCa3XHbF8JHCQHfg', 'UC5M-zwNtSM_M2-J-wyRgl4g',
                 'UC3nGUU-1Vmx17Oh7vVhC4Lg', 'UChiUs5psdIs3ZFV-Nbl0n1w']),
]
DEST = {'news': 'UCYfdidRxbB8Qhf0Nx7ioOYw', 'sport': 'UCEgdi0XIXXZ-qJOFPf4JSKw'}  # chaînes « destination » YouTube (contenu FR avec gl=FR)
DEFAULT_FAVS = ['UCWeg2Pkate69NFdBeuRFTAw', 'UCL9aTJb0ur4sovxcppAopEw', 'UCo3i0nUzZjjLuM7VjAVz4zA', 'UCpWaR3gNAQGsX48cIlQC0qw', 'UCYpRDnhk5H8h16jpS84uqsA',
                'UCyWqModMQlbIo8274Wh_ZsQ', 'UCUl7mwOyySfZzUkq4H29nug', 'UCAcAnMF0OrCtUep3Y4M-ZPw', 'UCaNlbnghtwlsGF-KzAFThqA']

# ---------- Innertube : configuration, cadence, requêtes ----------
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
CFG = {'cv': '2.20261206.00.00', 'vd': '', 't': 0}
PACE = threading.Lock(); LAST = [0.0]; ACT = {'t': 0.0}
def _pace(gap=0.4):
    with PACE:
        w = LAST[0] + gap - time.time()
        if w > 0: time.sleep(w)
        LAST[0] = time.time()
_SSLC = []  # un seul contexte TLS : ssl.create_default_context() coûte 1,3-1,5 s ici (magasin de certificats Windows, PC chargé)
def _ssl_ctx():
    if not _SSLC:
        import ssl
        _SSLC.append(ssl.create_default_context())
    return _SSLC[0]
POOL = {}; POOLL = threading.Lock()  # connexions HTTPS gardées ouvertes (moins de DNS/TLS : 0,1-0,3 s gagnées par requête)
def _http(u, data=None, headers=None, timeout=15):
    import http.client, ssl, gzip
    h = {'User-Agent': UA, 'Accept-Language': 'fr-FR,fr;q=0.9', 'Accept-Encoding': 'gzip'}
    if headers: h.update(headers)
    pu = urllib.parse.urlsplit(u); host = pu.netloc; path = pu.path + ('?' + pu.query if pu.query else '')
    _pace()
    for attempt in (0, 1):
        c = None
        if not attempt:  # 2e essai : connexion neuve (une connexion gardée peut avoir été fermée par YouTube, et la suivante aussi)
            with POOLL: L = POOL.setdefault(host, []); c = L.pop() if L else None
        if c is None: c = http.client.HTTPSConnection(host, timeout=timeout, context=_ssl_ctx())
        try:
            c.request('POST' if data is not None else 'GET', path, body=data, headers=h); r = c.getresponse(); b = r.read(); st = r.status
            if r.getheader('Content-Encoding') == 'gzip': b = gzip.decompress(b)
        except (http.client.HTTPException, OSError):
            c.close()
            if attempt: raise
            continue
        except Exception:
            c.close(); raise
        with POOLL:
            if len(POOL[host]) < 3 and not r.will_close: POOL[host].append(c)
            else: c.close()
        if st >= 400: raise urllib.error.HTTPError(u, st, r.reason, r.headers, None)
        return b
def _cfg():
    if time.time() - CFG['t'] < 2 * 3600 and CFG['vd']: return CFG
    try:
        s = _http('https://www.youtube.com/sw.js_data').decode('utf-8', 'replace')
        m = re.search(r'"(2\.\d{8}\.\d\d\.\d\d)"', s); v = re.search(r'"(Cg[A-Za-z0-9_%=-]{20,})"', s)
        if m: CFG['cv'] = m.group(1)
        if v: CFG['vd'] = v.group(1)
        CFG['t'] = time.time()
    except Exception as e: log('cfg', e); CFG['t'] = time.time() - 5 * 3600
    return CFG
def it(ep, body, retry=1):
    c = _cfg(); b = {'context': {'client': {'clientName': 'WEB', 'clientVersion': c['cv'], 'hl': 'fr', 'gl': 'FR', 'visitorData': c['vd']}}}; b.update(body)
    hd = {'Content-Type': 'application/json', 'X-Youtube-Client-Name': '1', 'X-Youtube-Client-Version': c['cv'], 'Origin': 'https://www.youtube.com'}
    if c['vd']: hd['X-Goog-Visitor-Id'] = c['vd']
    try: return json.loads(_http('https://www.youtube.com/youtubei/v1/%s?prettyPrint=false' % ep, json.dumps(b).encode(), hd))
    except Exception as e:
        if retry: CFG['t'] = 0; time.sleep(1); return it(ep, body, retry - 1)
        raise

# ---------- lecture des réponses Innertube ----------
def walk(o, key, out=None):
    if out is None: out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key: out.append(v)
            else: walk(v, key, out)
    elif isinstance(o, list):
        for v in o: walk(v, key, out)
    return out
def tx(o):
    if not o: return ''
    if isinstance(o, str): return o
    if 'simpleText' in o: return o['simpleText']
    if 'runs' in o: return ''.join(r.get('text', '') for r in o['runs'])
    if 'content' in o: return o['content']
    return ''
def secs(d):
    try:
        n = 0
        for p in d.strip().split(':'): n = n * 60 + int(p)
        return n
    except Exception: return 0
UNIT = (('sem', 168), ('se', 1 / 3600), ('s', 1 / 3600), ('mi', 1 / 60), ('mo', 730), ('h', 1), ('j', 24), ('a', 8766))
def hours(p):
    m = re.search(r'(\d+)\s*(secondes?|s\b|minutes?|min|heures?|h\b|jours?|j\b|semaines?|sem|mois|ans?|a\b)', (p or '').replace('\xa0', ' ').replace('\u202f', ' '))
    if not m: return None
    u = m.group(2)
    return int(m.group(1)) * next(f for k, f in UNIT if u.startswith(k))
def views(v):
    m = re.search(r'([\d\s\u202f\xa0]+(?:,\d+)?)\s*(k|M|Md)?', (v or '').replace('\u202f', ' ').replace('\xa0', ' '))
    if not m: return 0
    try: n = float(m.group(1).replace(' ', '').replace(',', '.'))
    except ValueError: return 0
    return int(n * {'k': 1e3, 'M': 1e6, 'Md': 1e9}.get(m.group(2), 1))
def ago(ts):
    h = (time.time() - ts) / 3600
    if h < 1: return 'il y a %d min' % max(1, int(h * 60))
    if h < 24: return 'il y a %d h' % int(h)
    d = int(h / 24)
    if d < 7: return 'il y a %d jour%s' % (d, 's' if d > 1 else '')
    if d < 31: return 'il y a %d semaine%s' % (d // 7, 's' if d >= 14 else '')
    if d < 365: return 'il y a %d mois' % (d // 30)
    return 'il y a %d an%s' % (d // 365, 's' if d >= 730 else '')
def short_views(v):
    n = views(v)
    if not n: return v or ''
    if n >= 1e6: s = ('%.1f' % (n / 1e6)).rstrip('0').rstrip('.') + ' M'
    elif n >= 1e3: s = ('%.1f' % (n / 1e3)).rstrip('0').rstrip('.') + ' k'
    else: s = str(n)
    return s.replace('.', ',') + (' de vues' if n >= 1e6 else ' vues')
def av_url(u):
    if not u: return ''
    if u.startswith('//'): u = 'https:' + u
    return re.sub(r'^https://yt3\.googleusercontent\.com/', 'https://yt3.ggpht.com/', u)
def best_src(srcs, maxw=720):
    S = [s for s in (srcs or []) if s.get('url')]
    if not S: return ''
    ok = [s for s in S if (s.get('width') or 0) <= maxw] or S
    return av_url(max(ok, key=lambda s: s.get('width') or 0)['url'])
def vitem(vid, t, ch='', cid='', d='', v='', p='', img=''):
    if not vid or not t: return None
    s = secs(d) if re.fullmatch(r'\d+(:\d\d)+', d or '') else 0
    if not s: return None  # direct, première, Short : exclus (lecture par segments seulement pour les vidéos)
    h = hours(p); ts = time.time() - h * 3600 if h is not None else 0
    return {'id': vid, 't': t, 'ch': ch, 'cid': cid, 'd': d, 's': s, 'v': short_views(v), 'p': p, 'ts': int(ts),
            'img': thumb(img) or 'https://i.ytimg.com/vi/%s/hqdefault.jpg' % vid}
def from_vr(x, ch='', cid=''):
    o = x.get('ownerText') or x.get('longBylineText') or x.get('shortBylineText') or {}
    be = walk(o, 'browseEndpoint')
    d = tx(x.get('lengthText')) or ''.join(tx(b.get('text')) for b in walk(x.get('thumbnailOverlays'), 'thumbnailOverlayTimeStatusRenderer'))
    return vitem(x.get('videoId'), tx(x.get('title')), tx(o) or ch, (be[0].get('browseId') if be else '') or cid, d,
                 tx(x.get('viewCountText')) or tx(x.get('shortViewCountText')), tx(x.get('publishedTimeText')), best_src((x.get('thumbnail') or {}).get('thumbnails')))
def from_lk(l, ch='', cid=''):
    if l.get('contentType') != 'LOCKUP_CONTENT_TYPE_VIDEO': return None
    md = (l.get('metadata') or {}).get('lockupMetadataViewModel') or {}
    parts = [tx(p.get('text')) for r in walk(md.get('metadata'), 'metadataRows') for row in r for p in row.get('metadataParts', [])]
    pub = next((p for p in parts if p.startswith('il y a') or 'Diffusé' in p or 'Streamed' in p), '')
    v = next((p for p in parts if p != pub and re.search(r'\d', p) and re.fullmatch(r'[\d\s\u202f\xa0,.]+(k|M|Md)?\s*(de\s*)?(vues?|views?)?', p.strip())), '')
    oth = [p for p in parts if p and p != v and p != pub]
    be = walk(md.get('image'), 'browseEndpoint') or walk(md.get('metadata'), 'browseEndpoint')
    badges = [b.get('text', '') for b in walk(l.get('contentImage'), 'thumbnailBadgeViewModel')]
    d = next((b for b in badges if re.fullmatch(r'\d+(:\d\d)+', b or '')), '')
    img = best_src(walk(l.get('contentImage'), 'thumbnailViewModel')[0].get('image', {}).get('sources') if walk(l.get('contentImage'), 'thumbnailViewModel') else [])
    return vitem(l.get('contentId'), tx(md.get('title')), (oth[0] if oth else '') or ch, (be[0].get('browseId') if be else '') or cid, d, v, pub, img)
def from_ch(c):
    cnt = [tx(c.get(k)) for k in ('videoCountText', 'subscriberCountText')]
    return {'type': 'ch', 'id': c.get('channelId'), 'n': tx(c.get('title')), 'av': best_src((c.get('thumbnail') or {}).get('thumbnails'), 176),
            'subs': next((x for x in cnt if 'abonn' in x), ''), 'h': next((x for x in cnt if x.startswith('@')), '')}
def items(o, ch='', cid='', chans=False):
    """Vidéos (et chaînes) dans l'ordre du document, sans doublon."""
    out = []; seen = set()
    def rec(x):
        if isinstance(x, dict):
            for k, v in x.items():
                y = None
                if k in ('videoRenderer', 'gridVideoRenderer', 'compactVideoRenderer'): y = from_vr(v, ch, cid)
                elif k == 'lockupViewModel': y = from_lk(v, ch, cid)
                elif k == 'channelRenderer' and chans: y = from_ch(v)
                elif k in ('reelShelfRenderer', 'shortsLockupViewModel', 'gridShelfViewModel'): continue
                else: rec(v); continue
                if y and y.get('id') and y['id'] not in seen: seen.add(y['id']); out.append(y)
        elif isinstance(x, list):
            for v in x: rec(v)
    rec(o); return out
def cont(o):
    for ci in walk(o, 'continuationItemRenderer'):
        c = walk(ci, 'continuationCommand')
        if c and c[0].get('token'): return c[0]['token']
    return ''

# ---------- cache disque ----------
DB = {'ch': {}, 'dest': {}}; DBL = threading.Lock(); DIRTY = [0]
def db_load():
    try:
        d = json.load(open(CACHEF, encoding='utf-8')); DB['ch'] = d.get('ch', {}); DB['dest'] = d.get('dest', {})
    except Exception: pass
def db_save(force=False):
    if not DIRTY[0] or (not force and time.time() - DIRTY[0] < 30): return
    try:
        with DBL: s = json.dumps(DB, ensure_ascii=False)
        tmp = CACHEF + '.tmp'; open(tmp, 'w', encoding='utf-8').write(s); os.replace(tmp, CACHEF); DIRTY[0] = 0
    except Exception as e: log('save', e)

# ---------- chaînes ----------
def channel_fetch(cid, c=''):
    r = it('browse', {'continuation': c} if c else {'browseId': cid, 'params': 'EgZ2aWRlb3PyBgQKAjoA'})
    md = (walk(r, 'channelMetadataRenderer') or [{}])[0]; ph = (walk(r, 'pageHeaderViewModel') or [{}])[0]
    dt = walk(ph, 'dynamicTextViewModel'); name = md.get('title') or (tx(dt[0].get('text')) if dt else '')
    av = best_src((md.get('avatar') or {}).get('thumbnails'), 900) or best_src((walk(ph, 'avatarViewModel') or [{}])[0].get('image', {}).get('sources'), 900)
    parts = [tx(x.get('text')) for grp in walk(ph, 'metadataParts') for x in (grp if isinstance(grp, list) else [grp])]
    subs = next((p for p in parts if 'abonn' in p), ''); handle = next((p for p in parts if p.startswith('@')), '')
    ban = best_src((walk(ph, 'imageBannerViewModel') or [{}])[0].get('image', {}).get('sources'), 2120)
    L = items(r, name, cid)
    if not c and L:
        with DBL:
            DB['ch'][cid] = {'t': int(time.time()), 'n': name or (DB['ch'].get(cid) or {}).get('n', ''), 'av': av or (DB['ch'].get(cid) or {}).get('av', ''), 'subs': subs,
                             'ban': ban, 'items': L[:30]}
        DIRTY[0] = DIRTY[0] or time.time()
        _db_trim()
    return {'ch': {'id': cid, 'n': name, 'av': av, 'subs': subs, 'h': handle, 'ban': ban, 'desc': (md.get('description') or '')[:300]}, 'items': L, 'c': cont(r)}
CH_EXTRA = 150  # chaînes visitées (hors favoris et thèmes) gardées dans le cache disque, les plus récentes
def _db_trim():
    try: keep = set(all_ch()[0])
    except Exception: return
    with DBL:
        extra = [k for k in DB['ch'] if k not in keep]
        if len(extra) > CH_EXTRA:
            for k in sorted(extra, key=lambda k: (DB['ch'].get(k) or {}).get('t', 0))[:len(extra) - CH_EXTRA]: DB['ch'].pop(k, None)
def dest_fetch(k):
    r = it('browse', {'browseId': DEST[k]}); L = items(r)
    if L:
        with DBL: DB['dest'][k] = {'t': int(time.time()), 'items': L[:40]}
        DIRTY[0] = DIRTY[0] or time.time()
def all_ch():
    seen = []; F = [f['id'] for f in favs()]
    for c in F + [c for _, L in THEMES for c in L]:
        if c not in seen: seen.append(c)
    return seen, set(F)
def refresher():
    """Une chaîne à la fois, seulement si périmée (favorites 40 min, autres 90 min ; x4 si personne n'a ouvert YouTube depuis 3 h)."""
    db_load(); time.sleep(5)
    try:  # mise en route : yt-dlp + solveur deno chargés avant le premier clic (sinon ~3 s de plus à la 1re lecture)
        _ydl('play'); F0 = [x for f in favs()[:3] for x in (DB['ch'].get(f['id']) or {}).get('items', [])[:1]]
        if F0: prefetch(F0[0]['id'])
    except Exception as e: log('warmup', e)
    while True:
        try:
            idle = time.time() - ACT['t'] > 3 * 3600; k = 4 if idle else 1; now = time.time(); job = None
            for d in DEST:
                if now - (DB['dest'].get(d) or {}).get('t', 0) > 1800 * k: job = ('d', d); break
            if not job:
                L, F = all_ch(); best = None
                for cid in L:
                    age = now - (DB['ch'].get(cid) or {}).get('t', 0); ttl = (2400 if cid in F else 5400) * k
                    if age > ttl and (best is None or age - ttl > best[0]): best = (age - ttl, cid)
                if best: job = ('c', best[1])
            if job:
                try:
                    if job[0] == 'd': dest_fetch(job[1])
                    else: channel_fetch(job[1])
                except Exception as e:
                    log('refresh', job, str(e)[:120])
                    if job[0] == 'c':
                        with DBL: DB['ch'].setdefault(job[1], {'items': []})['t'] = int(time.time()) - 3000  # réessai plus tard
                db_save(); time.sleep(2.5)
            else: db_save(True); time.sleep(20)
        except Exception as e: log('refresher', e); time.sleep(30)

# ---------- favoris : profil du foyer (foyer.py, %ProgramData%\\SavTV\\profil.json) ; repli local yt_favs.json ----------
FL = threading.Lock(); NFAV = 60  # au plus 60 favoris rafraîchis/affichés (un import Takeout peut en contenir 500)
def _foy():
    import sys
    f = sys.modules.get('foyer')
    return f if f and hasattr(f, 'yt_ids') and hasattr(f, 'charge') else None
def favs():
    F = _foy()
    if F:
        try:
            L = [{'id': c['id'], 'n': c.get('nom', ''), 'av': c.get('img', '')} for c in (F.charge()['youtube'].get('chaines') or []) if CID.fullmatch(c.get('id', ''))]
            order = {cid: i for i, cid in enumerate(F.yt_ids())}; L.sort(key=lambda c: order.get(c['id'], 1e9))
        except Exception as e: log('foyer favs', e); L = []
    else:
        with FL:
            try: L = json.load(open(FAVF, encoding='utf-8'))
            except Exception: L = [{'id': c} for c in DEFAULT_FAVS]
    out = []
    for f in L[:NFAV]:
        c = DB['ch'].get(f['id']) or {}; it0 = (c.get('items') or [{}])[0]
        out.append({'id': f['id'], 'n': c.get('n') or f.get('n', ''), 'av': c.get('av') or f.get('av', ''), 'subs': c.get('subs', ''), 'img': it0.get('img', '')})
    return out
def favs_edit(add=None, dele=None):
    F = _foy()
    if F:
        if add and CID.fullmatch(add.get('id', '')): F.yt_ajouter(cid=add['id'], nom=(add.get('n') or '')[:80], img=(add.get('av') or '')[:400], src='tele')
        if dele and CID.fullmatch(dele): F.yt_retirer(dele)
        return favs()
    L = favs()
    with FL:
        if add and CID.fullmatch(add.get('id', '')):
            L = [f for f in L if f['id'] != add['id']]; L.insert(0, {'id': add['id'], 'n': add.get('n', '')[:80], 'av': add.get('av', '')[:400]})
        if dele: L = [f for f in L if f['id'] != dele]
        json.dump([{'id': f['id'], 'n': f.get('n', ''), 'av': f.get('av', '')} for f in L], open(FAVF, 'w', encoding='utf-8'), ensure_ascii=False)
    return favs()

# ---------- accueil ----------
def thumb(u):
    """Vignettes « *_custom_N » : URL signées qui expirent (404 au bout de quelques heures, vu 09/12) -> même vignette non signée."""
    return re.sub(r'(/vi/[A-Za-z0-9_-]{11}/)(hq720|hqdefault|sddefault|mqdefault)_custom_\d+\.jpg\?.*$', r'\1\2.jpg', u or '')
def fresh(x):
    x = dict(x)
    if x.get('ts'): x['p'] = ago(x['ts'])
    if x.get('img'): x['img'] = thumb(x['img'])
    return x
def home():
    if not B.get('bg'):  # banc : relit le cache écrit par le vrai relais
        try:
            m = os.path.getmtime(CACHEF)
            if m != B.get('dbm'): db_load(); B['dbm'] = m
        except OSError: pass
    ACT['t'] = time.time(); rows = []; F = favs(); fids = {f['id'] for f in F}
    with DBL: CH = dict(DB['ch']); DS = dict(DB['dest'])
    def latest(ids, per=2, n=24, maxh=24 * 30):
        L = []
        for cid in ids:
            c = CH.get(cid) or {}
            for x in [y for y in c.get('items', []) if y.get('ts')][:per]:
                if time.time() - x['ts'] < maxh * 3600: L.append(x)
        L.sort(key=lambda x: -x['ts']); return [fresh(x) for x in L[:n]]
    # tendances : vues par heure sur 4 jours, 2 vidéos max par chaîne, hors infos/sport
    pool = []; skip = set(dict(THEMES).get('Infos', []) + dict(THEMES).get('Sport', []))
    for cid, c in CH.items():
        if cid in skip: continue
        for x in c.get('items', [])[:12]:
            age = (time.time() - x['ts']) / 3600 if x.get('ts') else 999
            if age < 96: pool.append((views(x.get('v')) / (age + 2) ** 0.85, x))
    pool.sort(key=lambda p: -p[0]); per = {}; trend = []
    for sc, x in pool:
        if per.get(x['cid'], 0) >= 2: continue
        per[x['cid']] = per.get(x['cid'], 0) + 1; trend.append(fresh(x))
        if len(trend) >= 24: break
    fav = latest([f['id'] for f in F], per=3, n=30)
    if fav: rows.append({'t': 'Vos chaînes', 'k': 'favs', 'items': fav})
    if trend: rows.append({'t': 'Tendances en France', 'k': 'trend', 'items': trend})
    if (DS.get('news') or {}).get('items'): rows.append({'t': 'Actualités', 'k': 'news', 'items': [fresh(x) for x in DS['news']['items'][:24]]})
    for name, ids in THEMES:
        L = latest(ids, per=2, n=24)
        if name == 'Sport' and (DS.get('sport') or {}).get('items'):
            seen = {x['id'] for x in L}; L = ([fresh(x) for x in DS['sport']['items'] if x['id'] not in seen] + L)[:24]
        if name == 'Infos': name = 'Infos des créateurs'
        if L: rows.append({'t': name, 'k': 'theme', 'items': L})
    try:
        M = None
        if B.get('music'):  # music_json peut lancer yt-dlp (10 s et plus) quand son cache a expiré : jamais plus de 1,5 s ici
            box = []; th = threading.Thread(target=lambda: box.append(B['music']()), daemon=True); th.start(); th.join(1.5); M = box[0] if box else None
        if M and M.get('ytm'):
            L = [{'id': bytes.fromhex(m['k'][2:]).decode(), 't': m['t'], 'ch': m.get('a', ''), 'cid': '', 'd': '', 's': 0, 'v': '', 'p': '', 'img': m['img']} for m in M['ytm'][:20] if m.get('k', '').startswith('y_')]
            if L: rows.append({'t': 'Musique · top clips France', 'k': 'music', 'items': L})
    except Exception as e: log('home music', e)
    sug = []
    for name, ids in THEMES:
        for cid in ids:
            c = CH.get(cid)
            if c and c.get('n') and cid not in fids:
                sug.append({'id': cid, 'n': c['n'], 'av': c.get('av', ''), 'th': name, 'subs': c.get('subs', ''), 'img': ((c.get('items') or [{}])[0]).get('img', '')})
    return {'t': int(time.time()), 'rows': rows, 'favs': F, 'sug': sug, 'ready': len(CH), 'api': 2}  # api 2 = route /yt/hls présente

# ---------- recherche, suggestions, vidéo ----------
MC = {}; MCL = threading.Lock()
def memo(key, ttl, fn):
    with MCL:
        c = MC.get(key)
        if c and time.time() - c[0] < ttl: return c[1]
    v = fn()
    with MCL:
        MC[key] = (time.time(), v)
        if len(MC) > 400:
            for k in sorted(MC, key=lambda k: MC[k][0])[:100]: MC.pop(k, None)
    return v
def search(q, c=''):
    ACT['t'] = time.time()
    def f():
        r = it('search', {'continuation': c} if c else {'query': q})
        return {'items': items(r, chans=True), 'c': cont(r)}
    return memo(('s', q, c), 900, f)
def suggest(q):
    def f():
        s = _http('https://suggestqueries-clients6.youtube.com/complete/search?client=youtube&ds=yt&hl=fr&gl=fr&q=' + urllib.parse.quote(q), timeout=6).decode('utf-8', 'replace')
        m = re.search(r'\((\[.*\])\)\s*$', s, re.S)
        return [x[0] for x in json.loads(m.group(1))[1]][:8] if m else []
    return memo(('q', q.lower()), 3600, f)
def video(vid):
    def f():
        r = it('next', {'videoId': vid})
        p = (walk(r, 'videoPrimaryInfoRenderer') or [{}])[0]; s = (walk(r, 'videoSecondaryInfoRenderer') or [{}])[0]
        ow = (walk(s, 'videoOwnerRenderer') or [{}])[0]; be = walk(ow, 'browseEndpoint')
        sec = walk(r, 'secondaryResults')
        rel = items(sec[0] if sec else r)[:20]
        return {'id': vid, 't': tx(p.get('title')), 'v': tx((walk(p, 'videoViewCountRenderer') or [{}])[0].get('shortViewCount')) or tx((walk(p, 'videoViewCountRenderer') or [{}])[0].get('viewCount')),
                'p': tx(p.get('relativeDateText')) or tx(p.get('dateText')), 'ch': tx(ow.get('title')), 'cid': be[0].get('browseId') if be else '',
                'av': best_src((ow.get('thumbnail') or {}).get('thumbnails'), 176), 'subs': tx(ow.get('subscriberCountText')),
                'desc': (tx(s.get('attributedDescription')) or tx(s.get('description')))[:600], 'related': [fresh(x) for x in rel if x['id'] != vid]}
    return memo(('v', vid), 3600, f)

# ---------- résolution des flux (yt-dlp en mémoire) ----------
FMT = ('bv*[vcodec^=avc1][height<=1080][fps<=60]+ba[ext=m4a][format_id!*=drc][format_note*=original]/'
       'bv*[vcodec^=avc1][height<=1080][fps<=60]+ba[ext=m4a][format_id!*=drc]/bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[ext=mp4]')
INFO = {}; YD = {}; YDL = {'play': threading.Lock(), 'pre': threading.Lock(), 'slow': threading.Lock(), 'hls': threading.Lock()}
class _Q:
    def debug(self, m): pass
    info = warning = debug
    def error(self, m): log('yt-dlp', str(m)[:200])
# ---------- garde-fou « Sign in to confirm you're not a bot » ----------
# 08/12 03:33 : 76 pré-chargements d'un coup (relay.yt_warm, 4 fils) -> YouTube a demandé une vérification anti-robot sur ~50 % des
# appels du client tv_samsung (le repli 'slow' passait). Remède : pré-chargements espacés (1 toutes les 4 s, 10 s pendant une alerte),
# visitor_data renouvelé, et pendant 30 min après une alerte les pré-chargements passent seulement par 'slow'. La lecture n'attend jamais.
BOT = {'until': 0.0, 'n': 0, 'last': 0.0}; PACEL = threading.Lock()
def _pace_pre():
    with PACEL:
        gap = 10.0 if time.time() < BOT['until'] else 4.0
        w = BOT['last'] + gap - time.time()
        if w > 0: time.sleep(w)
        BOT['last'] = time.time()
def _bot_check(e, name):
    if not re.search(r"not a bot|Sign in to confirm|HTTP Error 429|Too Many Requests", str(e)): return
    first = time.time() >= BOT['until']
    BOT['until'] = time.time() + 1800; BOT['n'] += 1; CFG['t'] = 0  # visitor_data neuf au prochain client
    for k in ('play', 'pre'): YD.pop(k, None)
    if first: log('alerte anti-robot YouTube (client %s) : pré-chargements espacés et sans tv_samsung pendant 30 min' % name)
def _ydl(name):
    if name in YD and YD[name + '_vd'] != _cfg()['vd']: YD.pop(name, None)  # visitor_data renouvelé -> client neuf
    if name not in YD:
        import yt_dlp
        _patch_jsc()
        o = {'format': FMT, 'quiet': True, 'no_warnings': True, 'logger': _Q(), 'noplaylist': True, 'skip_download': True, 'socket_timeout': 15}
        if name != 'slow': o['extractor_args'] = {'youtube': {'player_client': ['tv_samsung'], 'player_skip': ['webpage', 'initial_data'], 'visitor_data': [_cfg()['vd']]}}
        YD[name] = yt_dlp.YoutubeDL(o); YD[name + '_vd'] = _cfg()['vd']
    return YD[name]
PEND = {}  # vid -> Event (résolution en cours : on la rejoint au lieu d'en lancer une 2e)
BAD = {}  # vid -> (t, raison) : titres illisibles sans compte (Premium, supprimés, privés) ; cache négatif 6 h (sinon 3-5 s perdus à chaque essai)
INDISPO = re.compile(r'Music Premium|Premium members|Video unavailable|Private video|has been removed|no longer available|not available in your country|members-only|Join this channel', re.I)
class Indispo(RuntimeError): pass
YTU_MAX = 400  # URL de lecture gardées dans relay.YTU (≈ 2 Ko chacune) : périmées (> 3 h) puis les plus anciennes retirées
def _ytu_trim():
    Y = B['YTU']
    if len(Y) <= YTU_MAX: return
    try:
        now = time.time()
        for k in [k for k, v in list(Y.items()) if now - v[0] > 3 * 3600]: Y.pop(k, None)
        if len(Y) > YTU_MAX:
            for k in sorted(list(Y), key=lambda k: (Y.get(k) or (0,))[0])[:len(Y) - YTU_MAX]: Y.pop(k, None)
    except Exception as e: log('ytu', e)
def _set_prog(vid):
    i = INFO.get(vid)
    if i and i.get('vu') and time.time() >= i.get('at', 0) - 0.2: B['YTU'][ykey(vid)] = (i['t'], i['vu'], i['au']); _ytu_trim()
def resolve(vid, who='play'):
    """Client tv_samsung (MP4 progressif lu par tranches, 1080p H.264). YouTube impose une attente = durée de la pub
    (available_at, souvent 5-8 s) avant que les URL répondent : les URL n'entrent dans relay.YTU qu'à cette heure-là."""
    i = INFO.get(vid)
    if i and time.time() - i['t'] < 2.5 * 3600: return i
    b = BAD.get(vid)
    if b and time.time() - b[0] < 6 * 3600: raise Indispo(b[1])
    ev = PEND.get(vid)
    if ev: ev.wait(15); i = INFO.get(vid)
    if i and time.time() - i['t'] < 2.5 * 3600: return i
    ev = PEND[vid] = threading.Event()
    try:
        t0 = time.time(); info = None
        order = (who, 'slow') if (who == 'play' or time.time() >= BOT['until']) else ('slow',)
        for name in order:
            try:
                if who != 'play': _pace_pre()
                with YDL[name]:
                    if name == 'slow': YD.pop('slow', None)
                    info = _ydl(name).extract_info('https://www.youtube.com/watch?v=' + vid, download=False)
                if info: break
            except Exception as e:
                log('resolve', vid, name, str(e)[:160]); YD.pop(name, None); _bot_check(e, name)
                if INDISPO.search(str(e)):  # inutile de réessayer avec un autre client
                    BAD[vid] = (time.time(), 'premium' if 'Premium' in str(e) else 'indisponible')
                    if len(BAD) > 2000: BAD.clear()
                    break
        if not info: raise Indispo(BAD[vid][1]) if vid in BAD and time.time() - BAD[vid][0] < 60 else RuntimeError('vidéo illisible')
        rf = info.get('requested_formats') or [info]
        lang = next((f.get('language') for f in rf if f.get('language')), None) or info.get('language') or ''
        sub = None; man = info.get('subtitles') or {}; aut = info.get('automatic_captions') or {}
        for kk in ('fr', 'fr-FR', 'fr-CA'):
            if kk in man: sub = (man[kk], 'manual'); break
        if not sub and 'fr' in aut: sub = (aut['fr'], 'asr' if (lang or '').startswith('fr') else 'trad')
        su = None
        if sub: su = next((x['url'] for x in sub[0] if x.get('ext') == 'srv1'), None) or next((x['url'] for x in sub[0] if x.get('ext') == 'json3'), None)
        at = max([f.get('available_at') or 0 for f in rf] + [0])
        i = INFO[vid] = {'t': time.time(), 'vu': rf[0]['url'], 'au': rf[1]['url'] if len(rf) > 1 else None, 'at': at, 'dur': info.get('duration') or 0,
                         'lang': lang, 'sub': su, 'skind': sub[1] if sub else '', 'h': rf[0].get('height'), 'fps': rf[0].get('fps'), 'vc': rf[0].get('vcodec'),
                         'ms': int((time.time() - t0) * 1000)}
        w = at - time.time()
        if w <= 0: _set_prog(vid)
        else: threading.Timer(w + 0.3, _set_prog, (vid,)).start()
        if len(INFO) > 300:
            for x in list(INFO)[:100]: INFO.pop(x, None)
        log('résolu', vid, '%sp%s' % (i['h'], i['fps'] or ''), i['vc'], lang, i['skind'] or 'sans-st', '%d ms' % i['ms'], 'attente %.1f s' % max(0, w), who)
        return i
    finally:
        ev.set(); PEND.pop(vid, None)
def hls(vid):
    """Client visionos : HLS (TS 1080p H.264 + audio AAC) sans attente de pub, mais démarrage ffmpeg plus lent (~4-5 s)."""
    i = INFO.get(vid) or {}
    if i.get('hls') and time.time() - i['hls'][0] < 2.5 * 3600: return i['hls'][1:]
    with YDL['hls']:
        if 'hls' not in YD:
            import yt_dlp
            YD['hls'] = yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'logger': _Q(), 'noplaylist': True, 'skip_download': True, 'socket_timeout': 15,
                                          'extractor_args': {'youtube': {'player_client': ['visionos'], 'player_skip': ['webpage', 'initial_data'], 'visitor_data': [_cfg()['vd']]}}})
        info = YD['hls'].extract_info('https://www.youtube.com/watch?v=' + vid, download=False, process=False)
    F = [f for f in info.get('formats') or [] if f.get('protocol') == 'm3u8_native' and f.get('url')]
    V = [f for f in F if (f.get('vcodec') or '').startswith('avc1') and (f.get('height') or 0) <= 1080]
    A = [f for f in F if (f.get('vcodec') or 'none') == 'none' and not f.get('height')]
    if not V or not A: return None
    v = max(V, key=lambda f: ((f.get('height') or 0), (f.get('fps') or 0), (f.get('tbr') or 0)))
    a = max(A, key=lambda f: ('original' in (f.get('format_note') or ''), f.get('format_id', '').startswith('234')))
    if vid in INFO: INFO[vid]['hls'] = (time.time(), v['url'], a['url'])
    return v['url'], a['url']
def ready(vid):
    """Prépare la lecture tout de suite : URL progressives si l'attente imposée est courte, sinon HLS visionos (puis bascule)."""
    k = ykey(vid); t0 = time.time(); i = resolve(vid, 'play'); w = i['at'] - time.time(); mode = 'prog'
    if w > 2.5:
        try:
            h = hls(vid)
            if h: B['YTU'][k] = (time.time(), h[0], h[1]); mode = 'hls'
        except Exception as e: log('hls', vid, str(e)[:120])
    if mode == 'prog':
        if w > 0: time.sleep(w + 0.2)
        _set_prog(vid)
    return dict({x: i[x] for x in ('dur', 'lang', 'skind', 'h', 'fps', 'vc')}, sub=bool(i.get('sub')), mode=mode, wait=round(max(0, w), 1), ms=int((time.time() - t0) * 1000), ok=1)
def relay_resolve(login, q='', now=True):
    """Pour relay.py (_yt_resolve) : clé y_<hex> ou q_… (recherche « artiste titre ») -> (url vidéo, url audio).
    now=True : lisible tout de suite (attente imposée écoulée ou HLS visionos) ; now=False : pré-chargement (URL valables plus tard)."""
    if login.startswith('y_'):
        try: vid = bytes.fromhex(login[2:]).decode()
        except ValueError: vid = ''
        if not VID.fullmatch(vid): raise ValueError('clé YouTube invalide')
    elif q: vid = next(x['id'] for x in search(q + ' clip officiel')['items'] if x.get('type') != 'ch')
    else: raise ValueError('clé YouTube inconnue')
    if now:
        ready(vid); c = B['YTU'].get(ykey(vid)); return c[1], c[2]
    i = resolve(vid, 'pre'); return i['vu'], i['au']
PQ = []; PQE = threading.Event(); PQL = threading.Lock()
def prefetch(vid):
    if vid in INFO and time.time() - INFO[vid]['t'] < 2.5 * 3600: return
    with PQL:
        try: PQ.remove(vid)
        except ValueError: pass  # déjà pris par pre_worker entre-temps
        PQ.insert(0, vid); del PQ[3:]
    PQE.set()
def pre_worker():
    while True:
        PQE.wait(); PQE.clear()
        while True:
            with PQL: vid = PQ.pop(0) if PQ else None
            if vid is None: break
            try: resolve(vid, 'pre')
            except Exception as e: log('pre', vid, e)
            time.sleep(0.5)
def subs(vid):
    i = INFO.get(vid) or resolve(vid)
    if not i.get('sub'): return {'kind': '', 'lang': i.get('lang', ''), 'cues': []}
    def f():
        s = _http(i['sub'], timeout=10).decode('utf-8', 'replace'); cues = []
        for m in re.finditer(r'<text start="([\d.]+)"(?: dur="([\d.]+)")?[^>]*>(.*?)</text>', s, re.S):
            t = html.unescape(html.unescape(m.group(3))).replace('\n', ' ').strip()
            if t: st = float(m.group(1)); cues.append([int(st * 1000), int((st + float(m.group(2) or 2)) * 1000), t])
        return cues
    try: return {'kind': i.get('skind', ''), 'lang': i.get('lang', ''), 'cues': memo(('st', vid), 3 * 3600, f)}
    except Exception as e:  # timedtext répond parfois 429 (limite par IP) : on le dit, l'appli pourra réessayer
        log('subs', vid, str(e)[:80]); return {'kind': i.get('skind', ''), 'lang': i.get('lang', ''), 'cues': [], 'err': 'indisponible'}

# ---------- solveur de défis persistant (évite ~1,2 s de deno par vidéo) ----------
JSCF = os.path.join(ROOT, 'ytv_jsc.js'); JS = {'p': None, 'known': set(), 'lock': threading.Lock(), 'timeout': 8.0, 'q': None}
def _jsc_kill():
    """Solveur muet, mort ou désynchronisé : on le tue (sinon deno orphelin, ~50 Mo) ; le prochain appel en relance un."""
    p = JS['p']; JS['p'] = None; JS['known'] = set()
    if p:
        try: p.kill()
        except Exception: pass
        for f in (p.stdin, p.stdout):
            try: f.close()
            except Exception: pass
def _jsc_reader(p, q):
    try:
        for line in iter(p.stdout.readline, b''): q.put(line)
    except Exception: pass
    q.put(b'')
def _jsc_proc():
    import subprocess, shutil, queue
    p = JS['p']
    if p and p.poll() is None: return p
    if p: _jsc_kill()
    deno = shutil.which('deno') or os.path.expandvars(r'%LOCALAPPDATA%\Microsoft\WinGet\Packages\DenoLand.Deno_Microsoft.Winget.Source_8wekyb3d8bbwe\deno.exe')
    JS['p'] = subprocess.Popen([deno, 'run', '--no-prompt', '--no-remote', '--no-npm', '--no-config', '--no-lock', JSCF], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name == 'nt' else 0)
    JS['q'] = queue.Queue(); threading.Thread(target=_jsc_reader, args=(JS['p'], JS['q']), daemon=True).start()
    JS['known'] = set(); return JS['p']
def _jsc_ask(player, reqs):
    import hashlib
    k = hashlib.sha1(player.encode()).hexdigest()[:16]
    with JS['lock']:
        p = _jsc_proc(); m = {'k': k, 'requests': reqs}
        if k not in JS['known']: m['pp'] = player
        try:  # jamais d'attente sans fin : ce verrou (et celui de yt-dlp) bloquerait toutes les lectures YouTube
            p.stdin.write((json.dumps(m) + '\n').encode()); p.stdin.flush()
            out = json.loads(JS['q'].get(timeout=JS['timeout']) or b'{"type":"error","error":"solveur arrete"}')
        except Exception:
            _jsc_kill(); raise
        if out.get('type') == 'result': JS['known'].add(k)
        return out
def _patch_jsc():
    """Lecteur prétraité en cache disque (désactivé par défaut dans yt-dlp) + solveur deno persistant pour les lecteurs déjà prétraités."""
    try:
        from yt_dlp.extractor.youtube.jsc._builtin import ejs, deno
        ejs.EJSBaseJCP._ENABLE_PREPROCESSED_PLAYER_CACHE = True
        if getattr(deno.DenoJCP, '_savtv', 0): return
        oc, orun = ejs.EJSBaseJCP._construct_stdin, deno.DenoJCP._run_js_runtime
        def cs(self, player, preprocessed, requests):
            self._savtv_req = (player, [{'type': r.type.value, 'challenges': r.input.challenges} for r in requests]) if preprocessed else None
            return oc(self, player, preprocessed, requests)
        def run(self, stdin):
            q = getattr(self, '_savtv_req', None); self._savtv_req = None
            if q:
                try:
                    out = _jsc_ask(*q)
                    if out.get('type') == 'result': return json.dumps(out)
                    log('jsc', str(out)[:160])
                except Exception as e: log('jsc', repr(e)[:120])  # _jsc_ask a déjà tué le solveur
            return orun(self, stdin)
        ejs.EJSBaseJCP._construct_stdin = cs; deno.DenoJCP._run_js_runtime = run; deno.DenoJCP._savtv = 1
    except Exception as e: log('patch jsc', e)

# ---------- playlist de lecture pour la télé (corrige le départ « en direct » du lecteur) ----------
HSEEN = {}
def hls_playlist(key, d=0.0, t0=0.0, s=''):
    """Relit /tw/<key>/index.m3u8 du relais et le présente comme une liste EVENT qui commence au début :
    1re réponse d'une lecture (clé s) = 3 premiers segments seulement (sinon le lecteur rejoint le « bord du direct » et saute
    6-12 s : bug Y3) ; ensuite liste complète ; #EXT-X-ENDLIST quand les segments couvrent la fin (durée d - départ t0) :
    le lecteur sait que c'est fini (événement ended, pas de blocage en fin : bug Y1)."""
    port = int(os.environ.get('SAVTV_PORT', '8899'))
    raw = urllib.request.urlopen('http://127.0.0.1:%d/tw/%s/index.m3u8' % (port, key), timeout=40).read().decode('utf-8', 'replace')
    head, segs, pend = [], [], None
    for l in raw.splitlines():
        l = l.strip()
        if not l: continue
        if l.startswith('#EXTINF'): pend = l
        elif not l.startswith('#'):
            if pend: segs.append((pend, '/tw/%s/%s' % (key, l.rsplit('/', 1)[-1]))); pend = None
        elif not segs and not l.startswith(('#EXT-X-PLAYLIST-TYPE', '#EXT-X-START', '#EXT-X-ENDLIST', '#EXT-X-DISCONTINUITY')): head.append(l)
    if (key, s) not in HSEEN:
        HSEEN[(key, s)] = time.time()
        if len(HSEEN) > 60:
            for k in sorted(list(HSEEN.items()), key=lambda kv: kv[1])[:20]: HSEEN.pop(k[0], None)
    first = time.time() - HSEEN.get((key, s), 0) < 1.5  # 1re demande (et ses doublons immédiats) : 3 segments seulement
    if first: segs = segs[:3]
    tot = sum(float((re.search(r'#EXTINF:([\d.]+)', e) or re.search('(0)', '0')).group(1)) for e, _ in segs)
    done = (not first) and d > 0 and tot >= max(0.0, d - t0) - 1.5
    if not head or head[0] != '#EXTM3U': head = ['#EXTM3U'] + [h for h in head if h != '#EXTM3U']
    out = [head[0], '#EXT-X-PLAYLIST-TYPE:EVENT', '#EXT-X-START:TIME-OFFSET=0,PRECISE=YES'] + head[1:]
    for e, u in segs: out += [e, u]
    if done: out.append('#EXT-X-ENDLIST')
    return '\n'.join(out) + '\n'

# ---------- routes ----------
def _q(h):
    return urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
def _j(h, o, code=200): return h.send(code, json.dumps(o, ensure_ascii=False).encode(), 'application/json')
def handle(h, p):
    q = _q(h); g = lambda k, d='': (q.get(k) or [d])[0]
    try:
        r = p[0] if p else ''
        if r == 'a':  # compte YouTube (ytc.py) : connexion par code, rangées perso, historique
            import ytc; return ytc.handle(h, p[1:])
        if r == 'm':  # YouTube Music (ytm.py)
            import ytm; return ytm.handle(h, p[1:])
        if r == 'home.json': return _j(h, home())
        if r == 'search.json':
            s = g('q').strip()[:100]
            return _j(h, search(s, g('c')[:2000]) if s else {'items': [], 'c': ''})
        if r == 'suggest.json':
            s = g('q').strip()[:60]
            return _j(h, suggest(s) if s else [])
        if r == 'channel.json':
            cid = g('id')
            if not CID.fullmatch(cid): return h.send(400)
            ACT['t'] = time.time(); c = g('c')[:2000]
            return _j(h, memo(('c', cid, c), 1200, lambda: channel_fetch(cid, c)))
        if r == 'video.json':
            v = g('id')
            if not VID.fullmatch(v): return h.send(400)
            return _j(h, video(v))
        if r == 'warm':
            v = g('id')
            if not VID.fullmatch(v): return h.send(400)
            ACT['t'] = time.time()
            b_ = BAD.get(v)
            if b_ and time.time() - b_[0] < 6 * 3600: return _j(h, {'ok': 0, 'np': 1, 'err': b_[1]}, 410)  # illisible : l'appli passe au suivant tout de suite
            if g('wait') == '1':
                try: return _j(h, ready(v))
                except Indispo as e: return _j(h, {'ok': 0, 'np': 1, 'err': str(e)}, 410)
            prefetch(v); return _j(h, {'ok': 1})
        if r == 'hls' and len(p) == 2 and re.fullmatch(r'y_[0-9a-f]{22}\.m3u8', p[1]):
            try: d, t0 = float(g('d', '0') or 0), float(g('t', '0') or 0)
            except ValueError: d = t0 = 0.0
            try: return h.send(200, hls_playlist(p[1][:-5], d, t0, g('s')[:40]).encode(), 'application/vnd.apple.mpegurl')
            except urllib.error.HTTPError as e: return h.send(e.code, b'')
        if r == 'subs.json':
            v = g('id')
            if not VID.fullmatch(v): return h.send(400)
            return _j(h, subs(v))
        if r == 'favs.json':
            if 'add' in q: return _j(h, favs_edit(add=json.loads(g('add'))))
            if 'del' in q: return _j(h, favs_edit(dele=g('del')))
            return _j(h, favs())
        return h.send(404)
    except Exception as e:
        log('route', p, str(e)[:200]); return _j(h, {'err': str(e)[:200]}, 502)

def _is_main_relay():
    """Rafraîchissement de fond seulement dans le vrai relais (python relay.py serve), pas dans les bancs qui importent relay.py
    (relais_test.py, bancs de dev) : sinon chaque banc interrogerait YouTube en double. SAVTV_YTV_BG=1/0 force."""
    import sys
    v = os.environ.get('SAVTV_YTV_BG')
    if v in ('0', '1'): return v == '1'
    return os.path.basename(getattr(sys.modules.get('__main__'), '__file__', '') or '') == 'relay.py' and sys.argv[1:] != ['ensure']
def bind(**kw):
    """Appelé par relay.py : YTU (cache des URL de lecture), log, music (fonction music_json)."""
    B.update(kw)
    if not B.get('started'):
        B['started'] = 1; B['bg'] = _is_main_relay()
        if B['bg']: threading.Thread(target=refresher, daemon=True).start()
        else: db_load(); B['dbm'] = os.path.getmtime(CACHEF) if os.path.exists(CACHEF) else 0
        threading.Thread(target=pre_worker, daemon=True).start()
        import sys
        if sys.argv[1:] != ['ensure']: log('ytv prêt', 'rafraîchissement de fond' if B['bg'] else 'sans fond (banc)')
