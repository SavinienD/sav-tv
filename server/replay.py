"""replay.py : replay gratuit Arte (arte.tv) et France Télévisions (france.tv) pour Sav TV. Monté par relay.py (crochets : replay_hooks.py).
Sources officielles publiques : Arte = api.arte.tv (emac v4 + player v2), France TV = api-mobile.yatta.francetv.fr + k7.ftven.fr (lecteur officiel, jeton hdfauth).
Lecture en flux seulement : ffmpeg -c copy (sans réencodage) lit le HLS officiel (Arte = CMAF fMP4, France TV = TS AES-128 + audio séparé)
et le remet en HLS MPEG-TS H.264/AAC lisible par Tizen 3, à vitesse de lecture (-readrate) ; segments effacés à l'arrêt. Vidéos DRM -> appli officielle.

  GET /replay/home.json            -> {'home': [rangées], 'flm': [rangées], 't', 'ms'}  (cache 30 min, rafraîchi en fond, jamais bloquant s'il existe)
  GET /replay/item.json?k=         -> fiche (+ 'eps' pour une série / émission)       (cache 30 min)
  GET /replay/start?k=&t=          -> {'ok', 'url', 'dur', 't'} ou {'ok': False, 'app': 'arte'|'francetv', 'why'}
  GET /replay/hls/<gen>/index.m3u8 -> playlist (attend 3 segments, 25 s max) ; /replay/hls/<gen>/sNNNNN.ts
  GET /replay/stop                 -> arrête ffmpeg ;  GET /replay/stat -> état (banc)
Clés : a_<id Arte> (vidéo), ac_RC-<n> (collection Arte), f_<si_id> (vidéo France TV), fp_<program_path> (programme France TV)."""
import json, os, re, shutil, subprocess, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.abspath(__file__))
OUTR = os.path.join(ROOT, 'out_replay')
B = globals().get('B') or {'R': None, 'home': None, 'ht': 0, 'hbusy': False, 'items': {}, 'P': {'proc': None, 'gen': 0, 'dir': None, 'k': None, 't': 0, 'last': 0, 'rgen': None, 'err': ''}}
P = B['P']
POOL = globals().get('POOL') or ThreadPoolExecutor(6, thread_name_prefix='rpl')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
UAM = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
TTL = 1800; TO = 8          # cache 30 min ; délai réseau court (DNS lent : l'ancienne version reste servie)
YM = 'https://api-mobile.yatta.francetv.fr'
EMAC = 'https://api.arte.tv/api/emac/v4/fr/web'
APL = 'https://api.arte.tv/api/player/v2'
KEY_RE = re.compile(r'^(a_\d{6}-\d{3}-[A-Z]|ac_RC-\d{6}|f_[0-9a-f-]{36}|fp_[a-z0-9_-]{3,120})$')
FTV_CH = ('france-2', 'france-3', 'france-5')


def log(*a):
    try: B['R'].log('replay', *a)
    except Exception: pass


def bind(relay):
    """Appelé par relay.py : référence du relais (log, lock, cur, stop, FFMPEG, IMG_HOSTS) ; images france.tv autorisées dans /img ; cache préparé en fond."""
    B['R'] = relay
    try:
        add = tuple(h for h in ('france.tv', 'francetelevisions.fr') if h not in relay.IMG_HOSTS)
        if add: relay.IMG_HOSTS = relay.IMG_HOSTS + add
    except Exception as e: log('img hosts', e)
    if not B.get('wd'):
        B['wd'] = 1; threading.Thread(target=_watch, daemon=True).start()
    _kick()


def _get(u, ua=UA, to=TO):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': ua, 'Accept': 'application/json, */*'}), timeout=to) as r:
        return r.read()


def _j(u, ua=UA, to=TO): return json.loads(_get(u, ua, to))


# ---------- France TV ----------
def _fimg(imgs, kinds=('vignette_16x9', 'background_16x9', 'lt_16x9'), want=800):
    for kd in kinds:
        for im in imgs or []:
            if im.get('type') == kd and im.get('urls'):
                U = im['urls']; ks = sorted(U, key=lambda s: abs(int(re.sub(r'\D', '', s) or 0) - want))
                return U[ks[0]]
    return ''


def _fdate(ts):
    try: return time.strftime('%d/%m', time.localtime(int(ts)))
    except Exception: return ''


def f_item(x, ch=''):
    ty = x.get('type')
    if ty in ('integrale', 'unitaire') and x.get('si_id'):
        pg = x.get('program') if isinstance(x.get('program'), dict) else None
        chn = ((x.get('channel') or {}).get('label') if isinstance(x.get('channel'), dict) else '') or ch
        t = (pg or {}).get('label') or x.get('title') or ''
        st = x.get('title') if pg and x.get('title') and x.get('title') != t else (x.get('headline_title') or '')
        if x.get('season') and x.get('episode'): st = ('S%s E%s · ' % (x['season'], x['episode'])) + (st or '')
        return {'k': 'f_' + x['si_id'], 'src': 'ftv', 't': t, 'st': st or '', 'd': (x.get('description') or '')[:600], 'min': int((x.get('duration') or 0) / 60),
                'img': _fimg(x.get('images')), 'bd': _fimg(x.get('images'), ('background_16x9', 'lt_16x9', 'vignette_16x9'), 1280),
                'ch': chn, 'date': _fdate(x.get('broadcast_begin_date') or x.get('begin_date')), 'end': x.get('end_date') or 0, 'g': ((x.get('category') or {}).get('label') or '') if isinstance(x.get('category'), dict) else '',
                'kind': 'video', 'csa': x.get('rating_csa') or ''}
    if ty == 'program' and x.get('program_path'):
        return {'k': 'fp_' + x['program_path'], 'src': 'ftv', 't': x.get('label') or x.get('title') or '', 'st': x.get('headline_title') or '', 'd': (x.get('description') or '')[:600],
                'img': _fimg(x.get('images')), 'bd': _fimg(x.get('images'), ('background_16x9', 'lt_16x9', 'vignette_16x9'), 1280), 'ch': ch, 'kind': 'serie',
                'g': ((x.get('category') or {}).get('label') or '') if isinstance(x.get('category'), dict) else ''}
    return None


def ftv_channel(ch):
    j = _j(YM + '/apps/channels/%s?platform=apps' % ch)
    lab = {'france-2': 'France 2', 'france-3': 'France 3', 'france-5': 'France 5'}.get(ch, ch)
    out = {}
    for c in j.get('collections') or []:
        if c.get('type') == 'live': continue
        L = [y for y in (f_item(x, lab) for x in c.get('items') or []) if y and y['t'] and y['img']]
        if L: out[c.get('label') or c.get('type') or ''] = L
    return out


def ftv_program(path):
    j = _j(YM + '/apps/program/%s?platform=apps' % path, to=12)
    it = j.get('item') or {}; eps = []; seen = set()
    for c in j.get('collections') or []:
        if c.get('type') not in ('mise_en_avant', 'playlist_video', 'playlist_to_discover'): continue
        for x in c.get('items') or []:
            y = f_item(x, '')
            if y and y['kind'] == 'video' and y['k'] not in seen: seen.add(y['k']); eps.append(y)
    head = f_item(dict(it, type='program'), '') or {'k': 'fp_' + path, 't': it.get('label', ''), 'src': 'ftv', 'kind': 'serie'}
    head['eps'] = eps[:80]; return head


def ftv_stream(si):
    """URL signée du lecteur officiel (k7 + hdfauth). Renvoie (master, durée s, erreur)."""
    try: j = _j('https://k7.ftven.fr/videos/%s?device_type=mobile&browser=safari&domain=www.france.tv' % si, UAM)
    except urllib.error.HTTPError as e:
        try: j = json.loads(e.read())
        except Exception: return None, 0, 'http %d' % e.code
    v = j.get('video') or {}
    if j.get('code') in (2015, 2017, 2019) or v.get('drm'): return None, 0, 'drm'
    if j.get('code') == 2009: return None, 0, 'geo'
    if not v.get('url') or v.get('format') not in ('hls', None): return None, 0, 'format %s' % v.get('format')
    u = v['url']; tk = (v.get('token') or {}).get('akamai') if isinstance(v.get('token'), dict) else v.get('token')
    if tk:
        t = _j(tk + ('&' if '?' in tk else '?') + urllib.parse.urlencode({'format': 'json', 'url': u}))
        u = t.get('url') or u
    return u, int(v.get('duration') or 0), ''


# ---------- Arte ----------
def _aimg(u, size='940x530'):
    return (u or '').replace('__SIZE__', size).split('?')[0]


def a_item(x):
    k = x.get('kind') or {}; pid = x.get('programId') or ''
    if not pid or not x.get('title'): return None
    av = x.get('availability') or {}
    if k.get('isCollection') and pid.startswith('RC-'):
        return {'k': 'ac_' + pid, 'src': 'arte', 't': x['title'], 'st': x.get('subtitle') or '', 'd': (x.get('shortDescription') or x.get('teaserText') or '')[:600],
                'img': _aimg(x['mainImage']['url'], '720x406'), 'bd': _aimg(x['mainImage']['url'], '1920x1080'), 'kind': 'serie', 'g': k.get('label') or '', 'ch': 'Arte'}
    if re.fullmatch(r'\d{6}-\d{3}-[A-Z]', pid) and not k.get('isCollection'):
        if av.get('type') not in (None, 'VOD', 'LIVESTREAM_TV') or av.get('hasVideoStreams') is False: return None
        return {'k': 'a_' + pid, 'src': 'arte', 't': x['title'], 'st': x.get('subtitle') or '', 'd': (x.get('shortDescription') or x.get('teaserText') or '')[:600],
                'img': _aimg(x['mainImage']['url'], '720x406'), 'bd': _aimg(x['mainImage']['url'], '1920x1080'), 'min': int((x.get('duration') or 0) / 60), 'kind': 'video',
                'g': (x.get('genre') or {}).get('itemLabel') or '', 'ch': 'Arte', 'end': av.get('end') or ''}
    return None


def arte_home():
    j = _j(EMAC + '/pages/HOME/'); out = {}
    for z in j.get('zones') or []:
        t = (z.get('title') or '').strip(); data = (z.get('content') or {}).get('data') or []
        if not t or not data or (z.get('displayOptions') or {}).get('template', '').startswith(('event', 'text', 'slider')): continue
        L = [y for y in (a_item(x) for x in data) if y]
        if len(L) >= 3: out[z.get('code')] = {'t': t, 'items': L}
    return out


def arte_coll(rc):
    j = _j(APL + '/playlist/fr/%s' % rc); a = (j.get('data') or {}).get('attributes') or {}; m = a.get('metadata') or {}
    eps = []
    for x in a.get('items') or []:
        pid = x.get('providerId') or ''
        if not re.fullmatch(r'\d{6}-\d{3}-[A-Z]', pid): continue
        im = ((x.get('images') or [{}])[0].get('url') or '')
        eps.append({'k': 'a_' + pid, 'src': 'arte', 't': x.get('title') or '', 'st': x.get('subtitle') or '', 'd': (x.get('description') or '')[:600],
                    'img': re.sub(r'/\d+x\d+$', '/720x406', im), 'bd': re.sub(r'/\d+x\d+$', '/1920x1080', im), 'min': int(((x.get('duration') or {}).get('seconds') or 0) / 60), 'kind': 'video', 'ch': 'Arte'})
    im = ((m.get('images') or [{}])[0].get('url') or '')
    return {'k': 'ac_' + rc, 'src': 'arte', 't': m.get('title') or '', 'st': m.get('subtitle') or '', 'd': (m.get('description') or '')[:600], 'kind': 'serie', 'ch': 'Arte',
            'img': re.sub(r'/\d+x\d+$', '/720x406', im), 'bd': re.sub(r'/\d+x\d+$', '/1920x1080', im), 'eps': eps[:80]}


def arte_video(pid):
    a = _j(APL + '/config/fr/%s' % pid)['data']['attributes']; m = a.get('metadata') or {}
    st = [s for s in a.get('streams') or [] if s.get('url') and '.m3u8' in s['url']]
    pref = [s for s in st if ((s.get('versions') or [{}])[0].get('code') or '') in ('VF', 'VOF', 'VF-STF', 'VOF-STF', 'VOSTF', 'VO-STF')]
    s = (pref or st or [None])[0]
    im = ((m.get('images') or [{}])[0].get('url') or '')
    info = {'k': 'a_' + pid, 'src': 'arte', 't': m.get('title') or '', 'st': m.get('subtitle') or '', 'd': (m.get('description') or '')[:900], 'kind': 'video', 'ch': 'Arte',
            'min': int(((m.get('duration') or {}).get('seconds') or 0) / 60), 'img': re.sub(r'/\d+x\d+$', '/720x406', im), 'bd': re.sub(r'/\d+x\d+$', '/1920x1080', im),
            'end': ((a.get('rights') or {}).get('end') or '')}
    return info, (s or {}).get('url'), int(((m.get('duration') or {}).get('seconds') or 0))


# ---------- accueil (cache 30 min, rafraîchi en fond) ----------
def _mix(lists, n=24):
    out, seen = [], set(); L = [list(x) for x in lists if x]; i = 0
    while L and len(out) < n:
        x = L[i % len(L)]
        if x:
            y = x.pop(0)
            if y['k'] not in seen and y['t'] not in seen: seen.add(y['k']); seen.add(y['t']); out.append(y)
        if not x: L.remove(x)
        else: i += 1
    return out


def build_home():
    t0 = time.time(); ms = {}
    def timed(name, f, *a):
        t = time.time()
        try: return f(*a)
        finally: ms[name] = int((time.time() - t) * 1000)
    futs = {'arte': POOL.submit(timed, 'arte', arte_home)}
    for ch in FTV_CH: futs[ch] = POOL.submit(timed, ch, ftv_channel, ch)
    got = {}
    for k, f in futs.items():
        try: got[k] = f.result(timeout=TO + 6)
        except Exception as e: log('home', k, str(e)[:120]); got[k] = None
    old = B['home'] or {}
    A = got['arte']; F = [got[c] for c in FTV_CH if got.get(c)]
    def fsel(*labs):
        return [L for d in F for lb, L in d.items() if any(s in lb.lower() for s in labs)]
    home, flm = [], []
    if F:
        sel = fsel('sélection', 'selection'); vids = [[y for y in L if y['kind'] == 'video'] for L in fsel('documentaire', 'info', 'magazine', 'nouveau')]
        home.append({'t': 'Replay France TV', 'src': 'ftv', 'items': _mix(sel + vids, 24)})
        for t, labs in (('France TV · Séries et fictions', ('série', 'serie', 'fiction')), ('France TV · Documentaires', ('documentaire',)),
                        ('France TV · Magazines et info', ('magazine', 'info')), ('France TV · Divertissements', ('divertissement', 'jeux'))):
            L = _mix(fsel(*labs), 30)
            if len(L) >= 4: flm.append({'t': t, 'src': 'ftv', 'items': L})
    else:
        home += [r for r in old.get('home', []) if r.get('src') == 'ftv']; flm += [r for r in old.get('flm', []) if r.get('src') == 'ftv']
    if A:
        def z(*codes):
            for c in codes:
                for k, v in A.items():
                    if k == c or v['t'].lower().startswith(c): return v['items']
            return []
        nouv = z('les nouveautés'); doc = z('documentaires'); ser = z('series'); emi = z('emissions'); fil = z('films')
        home.append({'t': 'Arte', 'src': 'arte', 'items': _mix([nouv, doc, ser, emi], 24)})
        for t, L in (('Arte · Les nouveautés', nouv), ('Arte · Documentaires', doc), ('Arte · Séries', ser), ('Arte · Films', fil), ('Arte · Émissions', emi)):
            if len(L) >= 3: flm.append({'t': t, 'src': 'arte', 'items': L})
    else:
        home += [r for r in old.get('home', []) if r.get('src') == 'arte']; flm += [r for r in old.get('flm', []) if r.get('src') == 'arte']
    for r in home + flm:
        for y in r['items']: B['items'][y['k']] = (time.time(), y)
    d = {'t': int(time.time()), 'home': [r for r in home if r['items']], 'flm': flm, 'ms': dict(ms, total=int((time.time() - t0) * 1000))}
    def lite(y): z = dict(y); z['d'] = (z.get('d') or '')[:160]; return z     # la fiche relit item.json : description courte dans les rangées (JSON léger pour la télé)
    d['home'] = [dict(r, items=[lite(y) for y in r['items']]) for r in d['home']]; d['flm'] = [dict(r, items=[lite(y) for y in r['items']]) for r in d['flm']]
    if d['home']: B['home'] = d; B['ht'] = time.time()
    log('home', d['ms'], sum(len(r['items']) for r in d['home'] + d['flm']), 'items')
    return d


def _kick():
    if B['hbusy']: return
    B['hbusy'] = True
    def run():
        try: build_home()
        except Exception as e: log('home err', str(e)[:200])
        finally: B['hbusy'] = False
    threading.Thread(target=run, daemon=True).start()


def home():
    if B['home'] and time.time() - B['ht'] < TTL: return B['home']
    if B['home']: _kick(); return B['home']          # périmé : servi tout de suite, rafraîchi en fond
    for _ in range(int((TO + 8) / 0.1)):             # premier chargement : on attend la construction en cours
        if not B['hbusy']: break
        time.sleep(0.1)
    return B['home'] or build_home()


def item(k):
    c = B['items'].get('I' + k)
    if c and time.time() - c[0] < TTL: return c[1]
    if k.startswith('ac_'): d = arte_coll(k[3:])
    elif k.startswith('fp_'): d = ftv_program(k[3:])
    elif k.startswith('a_'): d = arte_video(k[2:])[0]
    else:
        c2 = B['items'].get(k); d = dict(c2[1]) if c2 else {'k': k, 'src': 'ftv', 'kind': 'video', 't': ''}
        if not d.get('t'):
            try:
                j = _j('https://k7.ftven.fr/videos/%s?device_type=mobile&browser=safari&domain=www.france.tv' % k[2:], UAM); m = j.get('meta') or {}
                d.update({'t': m.get('title') or '', 'st': m.get('additional_title') or '', 'd': (m.get('description') or '')[:900], 'img': m.get('image_url') or '', 'bd': m.get('image_url') or '',
                          'min': int(((j.get('video') or {}).get('duration') or 0) / 60)})
            except Exception as e: log('k7 meta', str(e)[:100])
    c3 = B['items'].get(k)
    if c3:   # complète avec la carte de la rangée (sous-titre, chaîne, date...)
        for q, v in c3[1].items():
            if v and not d.get(q): d[q] = v
    for y in d.get('eps') or []: B['items'][y['k']] = (time.time(), y)
    B['items']['I' + k] = (time.time(), d)
    if len(B['items']) > 4000: B['items'].clear()
    return d


# ---------- lecture : ffmpeg -c copy -> HLS TS (un seul flux à la fois) ----------
def _attr(l, a):
    m = re.search(a + r'="([^"]*)"', l) or re.search(a + r'=([^,]*)', l); return m.group(1) if m else ''


def pick(master_url):
    """Meilleure variante H.264 <= 1080p + piste audio française (hors audiodescription) du HLS officiel."""
    L = _get(master_url, UAM).decode('utf-8', 'replace').splitlines()
    best = None; bk = (-1, -1); auds = []
    for i, l in enumerate(L):
        if l.startswith('#EXT-X-MEDIA:') and 'TYPE=AUDIO' in l and _attr(l, 'URI'): auds.append(l)
        if l.startswith('#EXT-X-STREAM-INF') and i + 1 < len(L) and not L[i + 1].startswith('#'):
            cod = _attr(l, 'CODECS'); h = int((re.search(r'RESOLUTION=\d+x(\d+)', l) or [0, 0])[1]) if 'RESOLUTION=' in l else 0
            if cod and 'avc1' not in cod: continue
            if h > 1080: continue
            bw = int(_attr(l, 'BANDWIDTH') or 0); key = (h, bw)
            if key > bk: bk = key; best = (urllib.parse.urljoin(master_url, L[i + 1].strip()), _attr(l, 'AUDIO'), h)
    if not best: raise ValueError('aucune variante H.264')
    au = None
    cand = [a for a in auds if not best[1] or _attr(a, 'GROUP-ID') == best[1]]
    def sc(a):
        n = (_attr(a, 'NAME') + ' ' + _attr(a, 'CHARACTERISTICS')).lower()
        return ((_attr(a, 'LANGUAGE') or '').lower().startswith('fr'), 'descri' not in n and 'qad' not in (_attr(a, 'LANGUAGE') or '').lower(), _attr(a, 'DEFAULT') == 'YES')
    if cand: au = urllib.parse.urljoin(master_url, _attr(max(cand, key=sc), 'URI'))
    return best[0], au, best[2]


def stop():
    p = P.get('proc'); P['proc'] = None
    if p and p.poll() is None:
        p.kill()
        try: p.wait(5)
        except Exception: pass


def _clean(keep=None):
    try:
        for old in os.listdir(OUTR):
            if old != keep: shutil.rmtree(os.path.join(OUTR, old), ignore_errors=True)
    except OSError: pass


def start(k, t=0):
    t0 = time.time(); R = B['R']
    if k.startswith('a_'):
        info, master, dur = arte_video(k[2:])
        if not master: return {'ok': False, 'app': 'arte', 'why': 'indisponible ici'}
    elif k.startswith('f_'):
        master, dur, why = ftv_stream(k[2:])
        if not master: return {'ok': False, 'app': 'francetv', 'why': {'drm': 'vidéo protégée (DRM)', 'geo': 'hors de France'}.get(why, why or 'indisponible')}
    else: return {'ok': False, 'why': 'clé'}
    vu, au, h = pick(master); tr = int(time.time() - t0)
    try:   # un seul flux à la fois : on coupe Twitch / film du relais
        with R.lock:
            if R.cur.get('proc'): R.stop(); R.cur['login'] = None
    except Exception as e: log('relay stop', e)
    stop(); P['gen'] += 1; g = '%d_%d' % (os.getpid() % 1000, P['gen'])
    d = os.path.join(OUTR, g); os.makedirs(d, exist_ok=True); _clean(g)
    ss = ['-ss', str(int(t))] if t else []
    rd = ['-readrate', '1.6', '-readrate_initial_burst', '24']          # flux : 24 s d'avance au démarrage puis 1,6 x temps réel
    net = ['-rw_timeout', '15000000', '-user_agent', UAM]
    cmd = [R.FFMPEG, '-hide_banner', '-loglevel', 'error'] + net + rd + ss + ['-i', vu]
    cmd += (net + rd + ss + ['-i', au, '-map', '0:v:0', '-map', '1:a:0']) if au else ['-map', '0:v:0', '-map', '0:a:0?']
    cmd += ['-c', 'copy', '-max_muxing_queue_size', '2048', '-f', 'hls', '-hls_time', '4', '-hls_list_size', '0', '-hls_playlist_type', 'event',
            '-hls_flags', 'independent_segments', '-hls_segment_type', 'mpegts', '-hls_segment_filename', os.path.join(d, 's%05d.ts'), os.path.join(d, 'index.m3u8')]
    elog = open(os.path.join(ROOT, 'replay_ffmpeg.log'), 'ab')
    P.update(proc=subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=elog, creationflags=getattr(R, 'NOWIN', 0)),
             dir=d, g=g, k=k, t=int(t), last=time.time(), rgen=R.cur.get('gen'), st=time.time(), h=h)
    log('start', k, 't=%d' % t, '%dp' % h, 'résolu en %d s' % tr, 'audio séparé' if au else '')
    return {'ok': True, 'url': 'replay/hls/%s/index.m3u8' % g, 'dur': dur, 't': int(t), 'h': h}


def _watch():
    while True:
        time.sleep(5)
        try:
            R = B['R']; p = P.get('proc')
            if not p: continue
            idle = time.time() - P['last']
            other = R.cur.get('gen') != P.get('rgen') and R.cur.get('proc') is not None      # le relais a lancé autre chose (Twitch, film...)
            tw = False
            try: tw = R.twfast.playing() and idle > 15
            except Exception: pass
            if idle > 900 or other or tw:
                log('arrêt', P.get('k'), 'inactif %d s' % idle if idle > 900 else 'autre flux'); stop(); _clean(None)
        except Exception as e: log('watch', str(e)[:100])


# ---------- route ----------
_MT = [os.path.getmtime(os.path.abspath(__file__)), 0.0]


def _fresh():
    """Rechargement à chaud si replay.py a changé (pas besoin de redémarrer le relais)."""
    if time.time() - _MT[1] < 2: return sys.modules[__name__]
    _MT[1] = time.time()
    try:
        if os.path.getmtime(os.path.abspath(__file__)) != _MT[0]:
            import importlib; m = importlib.reload(sys.modules[__name__]); log('rechargé'); return m
    except Exception as e: log('reload', str(e)[:120])
    return sys.modules[__name__]


def handle(h, p):
    m = _fresh()
    return m._handle(h, p)


def _js(h, d, code=200): return h.send(code, json.dumps(d, ensure_ascii=False).encode(), 'application/json')


def _handle(h, p):
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    g = lambda k, d='': (qs.get(k) or [d])[0]
    try:
        if p == ['home.json']: return _js(h, home())
        if p == ['item.json']:
            k = g('k')
            if not KEY_RE.match(k): return h.send(400)
            return _js(h, item(k))
        if p == ['start']:
            k = g('k')
            if not KEY_RE.match(k): return h.send(400)
            try: t = max(0, int(float(g('t', '0'))))
            except ValueError: t = 0
            return _js(h, start(k, t))
        if p == ['stop']: stop(); _clean(None); return _js(h, {'ok': True})
        if p == ['stat']:
            pr = P.get('proc')
            return _js(h, {'k': P.get('k'), 'g': P.get('g'), 'on': bool(pr and pr.poll() is None), 'rc': pr.poll() if pr else None, 'idle': int(time.time() - P['last']) if P['last'] else None,
                           'segs': len([f for f in os.listdir(P['dir']) if f.endswith('.ts')]) if P.get('dir') and os.path.isdir(P['dir']) else 0, 'home_age': int(time.time() - B['ht']) if B['ht'] else None,
                           'cache': len(B['items'])})
        if len(p) == 3 and p[0] == 'hls' and p[1] == P.get('g'):
            P['last'] = time.time(); fp = os.path.join(P['dir'], p[2])
            if p[2] == 'index.m3u8':
                tok = g('tok'); end = time.time() + 25
                while time.time() < end:
                    try:
                        t = open(fp, encoding='utf-8').read()
                        if t.count('.ts') >= 3 or '#EXT-X-ENDLIST' in t:
                            if tok: t = re.sub(r'^(s\d{5}\.ts)$', lambda m_: m_.group(1) + '?tok=' + urllib.parse.quote(tok), t, flags=re.M)
                            return h.send(200, t.encode(), 'application/vnd.apple.mpegurl')
                    except OSError: pass
                    pr = P.get('proc')
                    if pr is None or (pr.poll() is not None and not os.path.exists(fp)): break
                    time.sleep(0.25)
                return h.send(504, b'timeout')
            if re.fullmatch(r's\d{5}\.ts', p[2]) and os.path.exists(fp): return h.send(200, open(fp, 'rb').read(), 'video/mp2t')
            return h.send(404)
        return h.send(404)
    except Exception as e:
        log('route', p, str(e)[:200]); return _js(h, {'err': 'replay indisponible', 'why': str(e)[:120]}, 502)
