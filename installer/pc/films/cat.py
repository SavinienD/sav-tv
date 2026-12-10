r"""cat.py — Catalogue Films & Séries de Sav TV (savtv_catalogue). Routes /cat/... montées par relay.py (crochets : cat_hooks.py).
Métadonnées : TMDB en français. Clé : SAVTV_TMDB_KEY, sinon <données>/catalogue_tmdb.json, sinon la clé que Jellyfin utilise déjà
(lue dans son installation : MediaBrowser.Providers.dll ; jamais envoyée à la télé). Images : URL TMDB, redimensionnées par /img du relais.
Où regarder : 1) Jellyfin du foyer (id TMDB) ; 2) sources gratuites déjà dans Sav TV (Pluto TV, replay Arte / france.tv) ;
3) plateformes FR (TMDB watch/providers) et abonnements du foyer. Aucune source de téléchargement.

  GET cat/home.json?f=all|movie|tv      à la une + rangées (Ma liste, vidéothèque, tendances, populaires, nouveautés, genres…)
  GET cat/search.json?q=                {'q', 'sug': [titres], 'res': [films et séries]}
  GET cat/t/<m|t><id>.json              fiche complète (+ 'where', 'inl' = dans Ma liste)
  GET cat/t/t<id>/s<n>.json             épisodes d'une saison (+ 'jf' quand l'épisode est dans Jellyfin)
  GET cat/liste.json                    Ma liste (+ 'new' : nouvel épisode pour une série)
  GET cat/liste/add?id= | del?id= | vu?id=
  GET cat/abos.json                     plateformes FR (logos) + abonnements du foyer ;  GET cat/abos?set=8,337
  GET cat/pc                            page téléphone / PC (recherche, fiche, Ma liste, abonnements)
Écrit seulement <données>/catalogue.json (Ma liste, abonnements) et catalogue_tmdb.json (clé trouvée)."""
import glob, json, os, re, ssl, subprocess, sys, tempfile, threading, time, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, wait as fwait

ROOT = os.path.dirname(os.path.abspath(__file__))
_G = globals()   # rechargement à chaud : l'état en mémoire survit
B = _G.get('B') or {'R': None, 'key': None, 'ksrc': '', 'kt': 0, 'cache': {}, 'jf': {'t': 0, 'm': {}, 'L': [], 'busy': False}, 'rate': {}, 'hb': {}}
CL = _G.get('CL') or threading.Lock()      # B['cache']
DL = _G.get('DL') or threading.RLock()     # catalogue.json
KL = _G.get('KL') or threading.Lock()      # recherche de la clé
POOL = _G.get('POOL') or ThreadPoolExecutor(6, thread_name_prefix='cat')
API = 'https://api.themoviedb.org/3'; IMG = 'https://image.tmdb.org/t/p/'
UA = 'SavTV/1.0 (catalogue du foyer)'
ID_RE = re.compile(r'^[mt][1-9]\d{0,8}$')
DATA = os.environ.get('SAVTV_DATA') or (os.path.join(os.environ.get('ProgramData') or r'C:\ProgramData', 'SavTV') if os.name == 'nt'
                                        else os.path.join(os.path.expanduser('~'), '.local', 'share', 'savtv'))
DATAF = os.path.join(DATA, 'catalogue.json'); KEYF = os.path.join(DATA, 'catalogue_tmdb.json')
MAXL = 300

# genres TMDB (fr-FR) : repli fixe, relu chez TMDB une fois par semaine
GEN = {28: 'Action', 12: 'Aventure', 16: 'Animation', 35: 'Comédie', 80: 'Policier', 99: 'Documentaire', 18: 'Drame', 10751: 'Familial',
       14: 'Fantastique', 36: 'Histoire', 27: 'Horreur', 10402: 'Musique', 9648: 'Mystère', 10749: 'Romance', 878: 'Science-fiction',
       10770: 'Téléfilm', 53: 'Thriller', 10752: 'Guerre', 37: 'Western', 10759: 'Action et aventure', 10762: 'Enfants', 10763: 'Info',
       10764: 'Téléréalité', 10765: 'Science-fiction et fantastique', 10766: 'Feuilleton', 10767: 'Talk-show', 10768: 'Guerre et politique'}

# plateformes FR -> appli de la télé (nom cherché dans les applis installées) ; 'sav' = lu dans Sav TV
PROV = {8: ('netflix', 'Netflix'), 1796: ('netflix', 'Netflix'), 119: ('prime video|amazon', 'Prime Video'), 337: ('disney', 'Disney+'),
        350: ('apple tv', 'Apple TV+'), 2: ('apple tv', 'Apple TV'), 381: ('canal', 'Canal+'), 345: ('canal', 'Canal+'), 58: ('canal', 'Canal VOD'),
        234: ('arte', 'Arte'), 236: ('france.tv|francetv|france tv', 'france.tv'), 300: ('pluto', 'Pluto TV'), 147: ('m6', 'M6+'),
        1754: ('tf1', 'TF1+'), 192: ('youtube', 'YouTube'), 188: ('youtube', 'YouTube Premium'), 283: ('crunchyroll', 'Crunchyroll'),
        531: ('paramount', 'Paramount+'), 1899: ('max', 'Max'), 61: ('orange', 'Orange VOD'), 35: ('rakuten', 'Rakuten TV'),
        68: ('microsoft', 'Microsoft Store'), 415: ('adn|animation digital', 'ADN'), 11: ('mubi', 'MUBI'), 2285: ('justwatch', 'JustWatch TV')}
FREE_SAV = {300: 'pluto', 234: 'replay', 236: 'replay'}


def log(*a):
    try: B['R'].log('cat', *a)
    except Exception: pass


def bind(relay):
    """Appelé par relay.py : référence du relais (log, JFM, RPLM, pluto_catalog, FILMS, SER). Index Jellyfin et clé préparés en fond."""
    B['R'] = relay
    threading.Thread(target=_warm, daemon=True).start()


def _warm():
    try:
        tmdb_key()
        _jf_index(block=True)
    except Exception as e: log('warm', str(e)[:150])


# ---------- clé TMDB : celle du foyer, sinon celle que Jellyfin utilise déjà ----------
def _dll_key(fp):
    """Clé TMDB intégrée à Jellyfin (chaîne UTF-16 de 32 hex près de « Tmdb » dans MediaBrowser.Providers.dll)."""
    try: b = open(fp, 'rb').read()
    except OSError: return None
    for off in (0, 1):
        s = b[off:].decode('utf-16le', 'ignore')
        for m in re.finditer(r'(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])', s):
            if 'mdb' in s[max(0, m.start() - 300):m.start()].lower(): return m.group(0)
    return None


def _dll_paths():
    L = []
    d = os.environ.get('SAVTV_JELLYFIN_DIR')
    if d: L.append(os.path.join(d, 'MediaBrowser.Providers.dll'))
    if os.name == 'nt':
        for base in (os.environ.get('ProgramFiles') or r'C:\Program Files', os.environ.get('ProgramFiles(x86)') or ''):
            if base: L += [os.path.join(base, 'Sav TV', 'jellyfin', 'MediaBrowser.Providers.dll'), os.path.join(base, 'Jellyfin', 'Server', 'MediaBrowser.Providers.dll')]
        L += glob.glob(r'C:\Users\*\jellyfin\jellyfin\MediaBrowser.Providers.dll') + glob.glob(r'C:\Users\*\SavTV-portable\**\MediaBrowser.Providers.dll', recursive=False)
    else:
        L += ['/usr/lib/jellyfin/bin/MediaBrowser.Providers.dll', '/usr/share/jellyfin/bin/MediaBrowser.Providers.dll', '/jellyfin/MediaBrowser.Providers.dll',
              '/opt/jellyfin/MediaBrowser.Providers.dll']
    return [p for p in L if os.path.isfile(p)]


def _docker_key():
    """Jellyfin en conteneur Docker « jellyfin » : copie du fichier dans le dossier temporaire (lecture seule)."""
    try:
        fd, tmp = tempfile.mkstemp(suffix='.dll'); os.close(fd)
        r = subprocess.run(['docker', 'cp', 'jellyfin:/jellyfin/MediaBrowser.Providers.dll', tmp], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        k = _dll_key(tmp) if r.returncode == 0 else None
        os.remove(tmp); return k
    except Exception: return None


def tmdb_key():
    if B['key']: return B['key']
    with KL:
        if B['key']: return B['key']
        if time.time() - B['kt'] < 300: return None          # échec récent : on ne refouille pas à chaque requête
        B['kt'] = time.time(); k = os.environ.get('SAVTV_TMDB_KEY', '').strip(); src = 'env'
        if not k:
            try: k = json.load(open(KEYF, encoding='utf-8')).get('key', ''); src = 'fichier'
            except Exception: k = ''
        if not k:
            for fp in _dll_paths():
                k = _dll_key(fp)
                if k: src = 'jellyfin ' + fp; break
        if not k:
            k = _docker_key(); src = 'jellyfin docker'
        if k and re.fullmatch(r'[0-9a-f]{32}', k):
            B['key'] = k; B['ksrc'] = src.split(' ')[0]; log('clé TMDB :', src)
            if src != 'fichier' and src != 'env':
                try:
                    os.makedirs(DATA, exist_ok=True); json.dump({'key': k, 'src': src.split(' ')[0], 't': int(time.time())}, open(KEYF, 'w', encoding='utf-8'))
                except Exception as e: log('clé non enregistrée', e)
            return k
        log('aucune clé TMDB (ni SAVTV_TMDB_KEY, ni Jellyfin)'); return None


# ---------- TMDB ----------
_CTX = _G.get('_CTX') or ssl.create_default_context()


def tm(path, ttl=3600, **q):
    """GET TMDB (fr-FR par défaut), mis en cache ttl secondes. Lève une exception si TMDB ne répond pas."""
    k = tmdb_key()
    if not k: raise RuntimeError('catalogue indisponible : aucune clé TMDB')
    q.setdefault('language', 'fr-FR')
    ck = path + '?' + urllib.parse.urlencode(sorted(q.items()))
    now = time.time(); c = B['cache'].get(ck)
    if c and now - c[0] < ttl: return c[1]
    url = API + path + '?' + urllib.parse.urlencode(dict(q, api_key=k))
    last = None
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'}), timeout=8, context=_CTX) as r:
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404: raise
            if e.code != 429 or i: raise
            time.sleep(1.2)
        except Exception as e:
            last = e
            if c: return c[1]                                  # TMDB injoignable : l'ancienne version reste servie
            if i: raise
            time.sleep(0.4)
    else: raise last
    with CL:
        B['cache'][ck] = (now, d)
        if len(B['cache']) > 3000:
            for kk in sorted(B['cache'], key=lambda x: B['cache'][x][0])[:800]: B['cache'].pop(kk, None)
    return d


def _im(p, size):
    return (IMG + size + p) if p else ''


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', ' ', s.replace('\u2019', '').replace("'", '').replace('&', ' et '))).strip()


def _genres():
    g = B.get('gen')
    if g and time.time() - g[0] < 7 * 86400: return g[1]
    D = dict(GEN)
    try:
        for kind in ('movie', 'tv'):
            for x in tm('/genre/%s/list' % kind, ttl=7 * 86400).get('genres', []): D[x['id']] = x['name']
        B['gen'] = (time.time(), D)
    except Exception: pass
    return D


def mini(x, ty=None, full=True):
    """Élément TMDB -> carte compacte (affiche w342, fond w1280)."""
    ty = ty or x.get('media_type')
    if ty not in ('movie', 'tv') or not x.get('id'): return None
    t = x.get('title') or x.get('name') or ''
    if not t or not x.get('poster_path'): return None
    G = _genres(); ids = x.get('genre_ids') or [g.get('id') for g in x.get('genres') or []]
    dt = x.get('release_date') or x.get('first_air_date') or ''
    d = {'id': ('m' if ty == 'movie' else 't') + str(x['id']), 't': t, 'y': dt[:4], 'img': _im(x.get('poster_path'), 'w342'),
         'bd': _im(x.get('backdrop_path'), 'w1280'), 'g': ', '.join([G[i] for i in ids if i in G][:2])}
    if (x.get('vote_count') or 0) >= 20 and x.get('vote_average'): d['n'] = round(x['vote_average'], 1)
    if full and x.get('overview'): d['d'] = x['overview'][:260]
    return d


def _list(path, ttl=3 * 3600, n=20, ty=None, **q):
    out = []; seen = set()
    for x in tm(path, ttl=ttl, **q).get('results', []):
        m = mini(x, ty or x.get('media_type'))
        if m and m['id'] not in seen: seen.add(m['id']); out.append(m)
    return out[:n]


DISC = {'sort_by': 'popularity.desc', 'vote_count.gte': 200, 'include_adult': 'false'}
ROWS = [  # (clé, titre, filtre f, chemin, type, paramètres)
    ('trend', 'Tendances de la semaine', 'all', '/trending/all/week', None, {}),
    ('trend_m', 'Films tendance', 'movie', '/trending/movie/week', 'movie', {}),
    ('trend_t', 'Séries tendance', 'tv', '/trending/tv/week', 'tv', {}),
    ('pop_m', 'Films populaires', 'all,movie', '/movie/popular', 'movie', {'region': 'FR'}),
    ('pop_t', 'Séries populaires', 'all,tv', '/tv/popular', 'tv', {}),
    ('new_m', 'Nouveautés au cinéma', 'all,movie', '/movie/now_playing', 'movie', {'region': 'FR'}),
    ('air_t', 'Nouveaux épisodes cette semaine', 'all,tv', '/tv/on_the_air', 'tv', {}),
    ('fr_m', 'Films français', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_original_language='fr', **{'vote_count.gte': 80})),
    ('fr_t', 'Séries françaises', 'all,tv', '/discover/tv', 'tv', dict(DISC, with_origin_country='FR', **{'vote_count.gte': 20})),
    ('g28', 'Action', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=28)),
    ('g35', 'Comédies', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=35)),
    ('g878', 'Science-fiction', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=878)),
    ('g16', 'Animation', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=16)),
    ('g53', 'Thrillers', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=53)),
    ('t80', 'Séries policières', 'all,tv', '/discover/tv', 'tv', dict(DISC, with_genres=80, **{'vote_count.gte': 100})),
    ('g27', 'Horreur', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=27)),
    ('g18', 'Drames', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=18)),
    ('t10765', 'Séries de science-fiction et fantastique', 'all,tv', '/discover/tv', 'tv', dict(DISC, with_genres=10765, **{'vote_count.gte': 100})),
    ('g10751', 'En famille', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=10751)),
    ('t16', "Séries d'animation", 'tv', '/discover/tv', 'tv', dict(DISC, with_genres=16, **{'vote_count.gte': 100})),
    ('g99', 'Documentaires', 'all,movie', '/discover/movie', 'movie', dict(DISC, with_genres=99, **{'vote_count.gte': 50})),
    ('top_m', 'Les films les mieux notés', 'all,movie', '/movie/top_rated', 'movie', {}),
    ('top_t', 'Séries cultes', 'all,tv', '/tv/top_rated', 'tv', {}),
]


def _pick_logo(L):
    """Logo du titre (PNG transparent), français puis anglais : (url w500, largeur/hauteur) ou ('', 0)."""
    for lg in ('fr', 'en', None):
        for x in L:
            if x.get('iso_639_1') == lg and x.get('file_path', '').endswith('.png'): return _im(x['file_path'], 'w500'), round(x.get('aspect_ratio') or 3, 3)
    return '', 0


def _logo(id_):
    kind = 'movie' if id_[0] == 'm' else 'tv'
    try: L = tm('/%s/%s/images' % (kind, id_[1:]), ttl=7 * 86400, language='', include_image_language='fr,en,null').get('logos', [])
    except Exception: return '', 0
    return _pick_logo(L)


def home(f='all', ip=''):
    f = f if f in ('all', 'movie', 'tv') else 'all'
    c = B['hb'].get(f)
    if not c or time.time() - c[0] > 3 * 3600:
        sel = [r for r in ROWS if f in r[2].split(',')]
        fut = [(r, POOL.submit(_list, r[3], 3 * 3600, 20, r[4], **r[5])) for r in sel]
        rows = []
        for r, fu in fut:
            try: L = fu.result(timeout=20)
            except Exception as e: log('rangée', r[0], str(e)[:120]); L = []
            if len(L) >= 6: rows.append({'k': r[0], 't': r[1], 'items': L})
        hero = []
        if rows:
            src = rows[0]['items']; hero = [dict(x) for x in src if x.get('bd')][:6]
            for x, lg in zip(hero, POOL.map(lambda x: _logo(x['id']), hero)): x['logo'], x['lar'] = lg
        if not rows and c: return _perso(c[1], f)
        c = (time.time(), {'hero': hero, 'rows': rows}); B['hb'][f] = c
    return _perso(c[1], f)


def _perso(base, f):
    """Ajoute les rangées du foyer (Ma liste, vidéothèque Jellyfin, gratuits de Sav TV) aux rangées TMDB communes."""
    pre = []; L = liste()
    if f != 'all': L = [x for x in L if x['id'][0] == f[0]]
    if L: pre.append({'k': 'liste', 't': 'Ma liste', 'items': L})
    J = [x for x in _jf_index().get('L', []) if f == 'all' or x.get('jty') == ('Movie' if f == 'movie' else 'Series')]
    if J: pre.append({'k': 'jf', 't': 'Disponible tout de suite · Ma vidéothèque', 'items': J[:40]})
    rows = list(base['rows']); free = _free_rows(f)
    if free: rows[3:3] = free
    rows = rows[:1] + pre + rows[1:]   # tendances (à la une, logos) puis Ma liste et la vidéothèque
    return {'hero': base['hero'], 'rows': rows, 'f': f, 'src': B['ksrc']}


def _free_rows(f):
    """Films et séries gratuits déjà lisibles dans Sav TV (Pluto TV), sans attendre le réseau (caches du relais)."""
    R = B['R']; out = []
    if not R: return out
    try:
        P = (R.FILMS.get('pluto') or []) if f in ('all', 'movie') else []
        it = []
        for r in P[:6]:
            for x in r['items']:
                if x.get('img') and x['id'] not in {y['pl']['id'] for y in it}: it.append({'id': 'p' + x['id'], 't': x['t'], 'y': x.get('y') or '', 'img': x['img'], 'bd': x.get('bg') or '', 'g': x.get('g') or '', 'd': (x.get('d') or '')[:260], 'pl': x})
        if len(it) >= 6: out.append({'k': 'pluto', 't': 'Gratuit sur Sav TV · films Pluto TV', 'items': it[:30]})
        S = (R.SER.get('d') or []) if f in ('all', 'tv') else []
        it = [{'id': 'p' + x['id'], 't': x['t'], 'y': '', 'img': x['img'], 'bd': x.get('bg') or '', 'g': x.get('g') or '', 'd': (x.get('d') or '')[:260], 'pl': x} for r in S[:3] for x in r['items'] if x.get('img')]
        if len(it) >= 6: out.append({'k': 'pluto_s', 't': 'Gratuit sur Sav TV · séries Pluto TV', 'items': it[:30]})
        if not P and not S and not B.get('plk'):
            B['plk'] = 1; threading.Thread(target=lambda: (R.pluto_catalog(), R.pluto_series()), daemon=True).start()
    except Exception as e: log('pluto', str(e)[:120])
    return out


# ---------- Jellyfin du foyer ----------
def _jf_index(block=False):
    """{'m': {'m123'|'t456': carte Jellyfin}, 'L': cartes pour la rangée vidéothèque}. Rafraîchi toutes les 5 min, en fond."""
    J = B['jf']
    if time.time() - J['t'] > 300 and not J['busy']:
        J['busy'] = True
        if block: _jf_load()
        else: threading.Thread(target=_jf_load, daemon=True).start()
    return J


def _jf_load():
    J = B['jf']
    try:
        R = B['R']; JFM = getattr(R, 'JFM', None) if R else None
        if not JFM: return
        u = JFM.uid()
        j = JFM.jget('/Items?userId=%s&Recursive=true&IncludeItemTypes=Movie,Series&Fields=ProviderIds,Overview,Genres&EnableImageTypes=Primary,Backdrop,Logo&ImageTypeLimit=1&SortBy=DateCreated&SortOrder=Descending&Limit=1500' % u, timeout=20)
        m = {}; L = []
        for x in j.get('Items', []):
            c = JFM.card(x); tid = (x.get('ProviderIds') or {}).get('Tmdb') or ''
            key = (('m' if x.get('Type') == 'Movie' else 't') + tid) if tid.isdigit() else ''
            c['jid'] = c['id']; c['jty'] = x.get('Type', '')
            if key: m[key] = c
            L.append({'id': key or 'j' + c['id'], 'j': c['id'], 'jty': c['jty'], 't': c['t'], 'y': str(c.get('y') or ''), 'img': c.get('img') or '', 'bd': c.get('bd') or '',
                      'g': c.get('g') or '', 'd': (c.get('d') or '')[:260], 'n': c.get('note'), 'pct': c.get('pct') or 0})
        J['m'] = m; J['L'] = L; J['t'] = time.time()
    except Exception as e: log('jellyfin', str(e)[:150]); J['t'] = time.time() - 240
    finally: J['busy'] = False


def _jf_eps(jid):
    R = B['R']; JFM = getattr(R, 'JFM', None) if R else None
    if not JFM: return {}
    try:
        E = JFM.jget('/Shows/%s/Episodes?userId=%s&Fields=Overview' % (jid, JFM.uid()), timeout=15).get('Items', [])
        return {(e.get('ParentIndexNumber'), e.get('IndexNumber')): JFM.card(e) for e in E}
    except Exception as e: log('jf épisodes', str(e)[:120]); return {}


# ---------- sources gratuites de Sav TV ----------
def _free_match(t, to, y, ty):
    R = B['R']; out = []
    if not R: return out
    keys = {norm(t), norm(to)} - {''}
    try:   # Pluto TV (films : FILMS['pluto'] ; séries : SER['d'], 1er épisode)
        src = (R.FILMS.get('pluto') or []) if ty == 'm' else (R.SER.get('d') or [])
        for r in src:
            for x in r['items']:
                if norm(x.get('t')) in keys and (ty == 't' or not x.get('y') or not y or abs(int(x['y'][:4]) - int(y)) <= 1):
                    out.append({'k': 'pluto', 'n': 'Pluto TV', 'it': x}); raise StopIteration
    except StopIteration: pass
    except Exception as e: log('libre pluto', str(e)[:100])
    try:   # replay Arte / france.tv (accueil du replay déjà en mémoire)
        RP = getattr(R, 'RPLM', None); H = (RP.B.get('home') or {}) if RP else {}
        for zone in ('home', 'flm'):
            for r in H.get(zone) or []:
                for x in r.get('items', []):
                    if norm(x.get('t')) in keys:
                        out.append({'k': 'replay', 'n': 'Arte' if str(x.get('k', '')).startswith('a') else 'france.tv', 'it': x}); return out
    except Exception as e: log('libre replay', str(e)[:100])
    return out


# ---------- données du foyer (Ma liste, abonnements) ----------
def _load():
    try: d = json.load(open(DATAF, encoding='utf-8'))
    except Exception: d = {}
    d.setdefault('liste', []); d.setdefault('abos', []); return d


def _save(d):
    os.makedirs(DATA, exist_ok=True); tmp = DATAF + '.tmp'
    json.dump(d, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False); os.replace(tmp, DATAF)


def _last_ep(tid):
    try: x = tm('/tv/%s' % tid, ttl=6 * 3600)
    except Exception: return None
    e = x.get('last_episode_to_air') or {}
    return {'s': e.get('season_number'), 'e': e.get('episode_number'), 'd': e.get('air_date') or '', 'nx': (x.get('next_episode_to_air') or {}).get('air_date') or ''} if e else None


def liste():
    with DL: L = [dict(x) for x in _load()['liste']]
    J = B['jf'].get('m') or {}
    ser = [x for x in L if x['id'][0] == 't']
    if ser:   # nouveaux épisodes : dernier épisode diffusé plus récent que celui noté à l'ajout / à la dernière visite (budget 3 s)
        fs = {x['id']: POOL.submit(_last_ep, x['id'][1:]) for x in ser}
        fwait(list(fs.values()), timeout=3)
        for x in ser:
            fu = fs[x['id']]; e = fu.result() if fu.done() and not fu.exception() else None
            v = x.get('vu') or {}
            if e and e.get('s') and (e['s'], e['e'] or 0) > (v.get('s') or 0, v.get('e') or 0):
                x['new'] = 'Nouvel épisode · S%d É%d' % (e['s'], e['e'] or 0)
            if e and e.get('nx'): x['nx'] = e['nx']
    for x in L:
        if x['id'] in J: x['jf'] = 1
    return L


def liste_add(id_):
    if not ID_RE.match(id_ or ''): raise ValueError('id')
    d = fiche(id_, light=True)
    it = {k: d.get(k) for k in ('id', 't', 'y', 'img', 'bd', 'g', 'n') if d.get(k)}; it['ts'] = int(time.time())
    if d.get('d'): it['d'] = d['d'][:260]
    if id_[0] == 't':
        e = _last_ep(id_[1:])
        if e: it['vu'] = {'s': e['s'], 'e': e['e']}
    with DL:
        D = _load(); D['liste'] = [it] + [x for x in D['liste'] if x['id'] != id_]; D['liste'] = D['liste'][:MAXL]; _save(D)
    return liste()


def liste_del(id_):
    with DL:
        D = _load(); D['liste'] = [x for x in D['liste'] if x['id'] != id_]; _save(D)
    return liste()


def liste_vu(id_):
    if not ID_RE.match(id_ or '') or id_[0] != 't': return {'ok': 0}
    e = _last_ep(id_[1:])
    with DL:
        D = _load(); n = 0
        for x in D['liste']:
            if x['id'] == id_ and e: x['vu'] = {'s': e['s'], 'e': e['e']}; n = 1
        if n: _save(D)
    return {'ok': n}


def abos():
    with DL: mine = set(_load()['abos'])
    try: P = tm('/watch/providers/movie', ttl=7 * 86400, watch_region='FR').get('results', [])
    except Exception: P = []
    P = sorted(P, key=lambda p: (p.get('display_priorities') or {}).get('FR', p.get('display_priority', 99)))[:40]
    return {'mine': sorted(mine), 'all': [{'id': p['provider_id'], 'n': PROV.get(p['provider_id'], ('', p['provider_name']))[1], 'logo': _im(p.get('logo_path'), 'w92'),
                                         'on': p['provider_id'] in mine} for p in P]}


def abos_set(s):
    ids = sorted({int(x) for x in re.findall(r'\d{1,6}', s or '')})[:60]
    with DL:
        D = _load(); D['abos'] = ids; _save(D)
    return abos()


# ---------- recherche ----------
JWQ = ('query S($q:String!){popularTitles(country:FR,first:16,filter:{searchQuery:$q}){edges{node{objectType '
       'content(country:FR,language:"fr"){title originalReleaseYear posterUrl shortDescription externalIds{tmdbId} scoring{tmdbScore}}}}}}')


def _jw(q):
    """Saisie partielle (« kaam » -> Kaamelott) : JustWatch cherche par début de mot et trie par popularité en France (sans compte)."""
    ck = 'jw?' + q; c = B['cache'].get(ck)
    if c and time.time() - c[0] < 3600: return c[1]
    rq = urllib.request.Request('https://apis.justwatch.com/graphql', data=json.dumps({'query': JWQ, 'variables': {'q': q}}).encode(),
                                headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(rq, timeout=5, context=_CTX) as r: j = json.loads(r.read())
    out = []
    for e in ((j.get('data') or {}).get('popularTitles') or {}).get('edges') or []:
        n = e.get('node') or {}; c_ = n.get('content') or {}; tid = str((c_.get('externalIds') or {}).get('tmdbId') or '')
        ty = {'MOVIE': 'm', 'SHOW': 't'}.get(n.get('objectType'))
        if not ty or not tid.isdigit() or not c_.get('posterUrl'): continue
        it = {'id': ty + tid, 't': c_.get('title') or '', 'y': str(c_.get('originalReleaseYear') or ''), 'g': '',
              'img': 'https://images.justwatch.com' + c_['posterUrl'].replace('{profile}', 's332').replace('{format}', 'jpg'), 'bd': ''}
        sc = (c_.get('scoring') or {}).get('tmdbScore')
        if sc: it['n'] = round(sc, 1)
        if c_.get('shortDescription'): it['d'] = c_['shortDescription'][:260]
        out.append(it)
    with CL: B['cache'][ck] = (time.time(), out)
    return out


def search(q, ip=''):
    q = re.sub(r'\s+', ' ', (q or '')).strip()[:80]
    if len(q) < 1: return {'q': q, 'sug': [], 'res': []}
    fj = POOL.submit(_jw, q); ft = POOL.submit(tm, '/search/multi', 3600, query=q, include_adult='false', page=1)
    try: J = fj.result(timeout=6)
    except Exception as e: J = []; log('justwatch', str(e)[:100])
    try: T = ft.result(timeout=8)
    except Exception as e:
        if not J: raise
        T = {}; log('tmdb recherche', str(e)[:100])
    res = list(J); seen = {m['id'] for m in res}; ppl = []; tres = []
    for x in T.get('results', []):
        if x.get('media_type') == 'person':
            if (x.get('popularity') or 0) > 3: ppl.append(x)
            continue
        m = mini(x)
        if not m: continue
        if m['id'] in seen:   # même titre chez TMDB : son fond, ses genres et son résumé complètent la carte JustWatch
            for z in res:
                if z['id'] == m['id']:
                    for k_ in ('bd', 'g', 'd'):
                        if m.get(k_) and not z.get(k_): z[k_] = m[k_]
            continue
        seen.add(m['id']); tres.append((x.get('popularity') or 0, m))
    nq = norm(q)
    def sc(pm):
        p, m = pm; n = norm(m['t'])
        return (0 if n.startswith(nq) or (' ' + nq) in (' ' + n) else 1, -p)
    res += [m for _, m in sorted(tres, key=sc)]
    for p in ppl[:2]:   # une personne (actrice, réalisateur) : ses titres connus
        for x in p.get('known_for') or []:
            m = mini(x)
            if m and m['id'] not in seen: seen.add(m['id']); res.append(m)
    sug = []
    for m in res:
        if m['t'] not in sug: sug.append(m['t'])
        if len(sug) >= 6: break
    for p in ppl[:1]:
        if p.get('name') and p['name'] not in sug and norm(p['name']).startswith(nq[:3]): sug.insert(min(2, len(sug)), p['name'])
    return {'q': q, 'sug': sug[:7], 'res': res[:40]}


# ---------- fiche ----------
def _dur(m):
    if not m: return ''
    return ('%d h %02d' % (m // 60, m % 60)) if m >= 60 else '%d min' % m


def _trailer(V):
    best = None; bs = -1
    for v in V:
        if v.get('site') != 'YouTube' or not v.get('key'): continue
        s = {'Trailer': 30, 'Teaser': 20, 'Clip': 5}.get(v.get('type'), 0) + {'fr': 10, 'en': 4}.get(v.get('iso_639_1'), 0) + (2 if v.get('official') else 0)
        if s > bs: bs = s; best = v
    return {'yt': best['key'], 't': best.get('name', 'Bande-annonce'), 'lg': best.get('iso_639_1', '')} if best else None


def fiche(id_, light=False):
    if not ID_RE.match(id_ or ''): raise ValueError('id')
    kind = 'movie' if id_[0] == 'm' else 'tv'; tid = id_[1:]
    app = 'credits,videos,images,recommendations,watch/providers,' + ('release_dates' if kind == 'movie' else 'content_ratings,aggregate_credits')
    x = tm('/%s/%s' % (kind, tid), ttl=12 * 3600, append_to_response=app, include_image_language='fr,en,null', include_video_language='fr,en,null')
    d = mini(x, kind) or {'id': id_, 't': x.get('title') or x.get('name') or '', 'y': '', 'img': '', 'bd': '', 'g': ''}
    d['ty'] = id_[0]; d['d'] = x.get('overview') or ''
    if not d['d'] and not light:
        try: d['d'] = tm('/%s/%s' % (kind, tid), ttl=12 * 3600, language='en-US').get('overview') or ''
        except Exception: pass
    if light: return d
    d['to'] = x.get('original_title') or x.get('original_name') or ''
    if norm(d['to']) == norm(d['t']): d['to'] = ''
    d['gl'] = [g['name'] for g in x.get('genres') or []][:4]; d['tag'] = x.get('tagline') or ''
    d['votes'] = x.get('vote_count') or 0
    if kind == 'movie':
        d['min'] = x.get('runtime') or 0; d['dur'] = _dur(d['min'])
        rel = [r for r in (x.get('release_dates') or {}).get('results', []) if r.get('iso_3166_1') == 'FR']
        cert = [z.get('certification') for r in rel for z in r.get('release_dates', []) if z.get('certification')]
        d['cert'] = cert[0] if cert else ''
        crew = (x.get('credits') or {}).get('crew', [])
        d['dir'] = ', '.join([c['name'] for c in crew if c.get('job') == 'Director'][:2])
        d['date'] = x.get('release_date') or ''
    else:
        d['ns'] = x.get('number_of_seasons') or 0; d['ne'] = x.get('number_of_episodes') or 0
        rt = x.get('episode_run_time') or []; d['min'] = rt[0] if rt else 0; d['dur'] = (_dur(d['min']) + ' / épisode') if d['min'] else ''
        cr = [r.get('rating') for r in (x.get('content_ratings') or {}).get('results', []) if r.get('iso_3166_1') == 'FR' and r.get('rating')]
        d['cert'] = cr[0] if cr else ''
        d['dir'] = ', '.join([c['name'] for c in x.get('created_by') or []][:2])
        d['st'] = {'Returning Series': 'En cours', 'Ended': 'Terminée', 'Canceled': 'Annulée', 'In Production': 'En production'}.get(x.get('status'), '')
        S = [s for s in x.get('seasons') or [] if (s.get('season_number') or 0) > 0 and (s.get('episode_count') or 0) > 0] or [s for s in x.get('seasons') or [] if (s.get('episode_count') or 0) > 0]
        d['seasons'] = [{'n': s['season_number'], 't': s.get('name') or 'Saison %d' % s['season_number'], 'ep': s.get('episode_count') or 0,
                         'y': (s.get('air_date') or '')[:4], 'img': _im(s.get('poster_path'), 'w342')} for s in S]
        le = x.get('last_episode_to_air') or {}; ne = x.get('next_episode_to_air') or {}
        if le: d['last'] = {'s': le.get('season_number'), 'e': le.get('episode_number'), 't': le.get('name') or '', 'd': le.get('air_date') or ''}
        if ne: d['next'] = {'s': ne.get('season_number'), 'e': ne.get('episode_number'), 't': ne.get('name') or '', 'd': ne.get('air_date') or ''}
    cast = ((x.get('aggregate_credits') if kind == 'tv' else None) or x.get('credits') or {}).get('cast', [])
    d['cast'] = [{'n': c.get('name', ''), 'r': (c.get('character') or ((c.get('roles') or [{}])[0].get('character')) or '')[:40], 'img': _im(c.get('profile_path'), 'w185')} for c in cast[:16]]
    d['logo'], d['lar'] = _pick_logo((x.get('images') or {}).get('logos', []))
    d['trailer'] = _trailer((x.get('videos') or {}).get('results', []))
    d['sim'] = [m for m in (mini(r, kind, full=False) for r in (x.get('recommendations') or {}).get('results', [])) if m][:20]
    d['where'] = where(d, (x.get('watch/providers') or {}).get('results', {}).get('FR') or {})
    with DL: d['inl'] = any(z['id'] == id_ for z in _load()['liste'])
    return d


def where(d, fr):
    """Où le regarder : vidéothèque Jellyfin, gratuit dans Sav TV, plateformes (abonnement du foyer d'abord)."""
    with DL: mine = set(_load()['abos'])
    J = _jf_index().get('m', {}).get(d['id'])
    W = {'jf': None, 'free': [], 'subs': [], 'rent': [], 'buy': [], 'link': fr.get('link') or ''}
    if J: W['jf'] = {k: J.get(k) for k in ('jid', 'jty', 'pos', 'pct', 'min', 'pl', 't')}
    W['free'] = _free_match(d['t'], d.get('to') or '', d.get('y') or '', d['ty'])
    def pv(p, typ):
        pid = p['provider_id']; a = PROV.get(pid, ('', p.get('provider_name', '')))
        return {'id': pid, 'n': a[1], 'logo': _im(p.get('logo_path'), 'w154'), 'app': a[0], 'typ': typ, 'mine': pid in mine,
                'sav': FREE_SAV.get(pid, '')}
    seen = set()
    def skip(p):   # variantes d'une même plateforme (« with Ads », chaînes Amazon / Apple) : une seule pastille par nom
        n = p.get('provider_name', ''); k = PROV.get(p['provider_id'], ('', n))[1].lower()
        if 'Channel' in n or re.search(r'with ads|standard with|basic with', n, re.I) or k in seen: return True
        seen.add(k); return False
    for typ, key in (('Abonnement', 'flatrate'), ('Gratuit', 'free'), ('Gratuit avec pub', 'ads')):
        for p in sorted(fr.get(key) or [], key=lambda p: p.get('display_priority', 99)):
            if not skip(p): W['subs'].append(pv(p, typ))
    W['subs'].sort(key=lambda z: (not z['mine'], z['typ'] == 'Abonnement'))
    for key in ('rent', 'buy'):
        W[key] = [pv(p, 'Location' if key == 'rent' else 'Achat') for p in sorted(fr.get(key) or [], key=lambda p: p.get('display_priority', 99))
                  if not re.search(r'Channel|with ads', p.get('provider_name', ''), re.I)][:6]
    W['cine'] = ''   # 'salle' : sorti depuis moins de 75 jours sans streaming ; 'futur' : sortie à venir (date dans W['sortie'])
    if d['ty'] == 'm' and d.get('date') and not W['subs']:
        try: age = time.time() - time.mktime(time.strptime(d['date'], '%Y-%m-%d'))
        except ValueError: age = None
        if age is not None and age < 0: W['cine'] = 'futur'; W['sortie'] = d['date']
        elif age is not None and age < 75 * 86400: W['cine'] = 'salle'
    W['none'] = not (W['jf'] or W['free'] or W['subs'] or W['rent'] or W['buy'])
    return W


def season(id_, n):
    if not ID_RE.match(id_ or '') or id_[0] != 't': raise ValueError('id')
    x = tm('/tv/%s/season/%d' % (id_[1:], n), ttl=12 * 3600)
    J = _jf_index().get('m', {}).get(id_); je = _jf_eps(J['jid']) if J else {}
    today = time.strftime('%Y-%m-%d'); E = []
    for e in x.get('episodes', []):
        z = {'n': e.get('episode_number'), 't': e.get('name') or '', 'd': (e.get('overview') or '')[:300], 'img': _im(e.get('still_path'), 'w500'),
             'min': e.get('runtime') or 0, 'date': e.get('air_date') or '', 'fut': bool(e.get('air_date') and e['air_date'] > today)}
        j = je.get((n, z['n']))
        if j: z['jf'] = {'jid': j['id'], 'pos': j.get('pos') or 0, 'pct': j.get('pct') or 0, 'pl': j.get('pl')}
        E.append(z)
    return {'n': n, 't': x.get('name') or 'Saison %d' % n, 'eps': E}


# ---------- logos des titres : bords transparents retirés (alignés à gauche à l'écran), mis en cache comme /img ----------
def logo_png(u, w, h):
    R = B['R']
    if not R or not R.img_allowed(u) or not u.startswith(IMG): raise ValueError('logo')
    import hashlib, io
    from PIL import Image
    w = max(40, min(900, w)); h = max(20, min(400, h))
    fp = os.path.join(R.IMGC, 'lg_' + hashlib.sha1(('%s|%d|%d' % (u, w, h)).encode()).hexdigest()[:20] + '.png')
    if not os.path.exists(fp):
        im = Image.open(io.BytesIO(R._get_img(u))).convert('RGBA'); bb = im.getchannel('A').getbbox()
        if bb: im = im.crop(bb)
        im.thumbnail((w, h), Image.LANCZOS); tmp = fp + '.tmp'; im.save(tmp, 'PNG', optimize=True); os.replace(tmp, fp)
    return fp


# ---------- route ----------
_MT = [os.path.getmtime(os.path.abspath(__file__)), 0.0]


def _fresh():
    """Rechargement à chaud si cat.py a changé (pas besoin de redémarrer le relais)."""
    if time.time() - _MT[1] < 2: return sys.modules[__name__]
    _MT[1] = time.time()
    try:
        if os.path.getmtime(os.path.abspath(__file__)) != _MT[0]:
            import importlib; m = importlib.reload(sys.modules[__name__]); log('rechargé'); return m
    except Exception as e: log('reload', str(e)[:120])
    return sys.modules[__name__]


def handle(h, p):
    m = _fresh()
    if getattr(m, '_handle', None) is None: return h.send(503)
    return m._handle(h, p)


def _rate(ip, n=150, per=60):
    now = time.time(); L = [t for t in B['rate'].get(ip, []) if now - t < per]
    if len(B['rate']) > 2000: B['rate'].clear()
    if len(L) >= n: B['rate'][ip] = L; return False
    L.append(now); B['rate'][ip] = L; return True


def _js(h, d, code=200):
    return h.send(code, json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode(), 'application/json')


def _handle(h, p):
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    a = lambda k, dflt='': (qs.get(k) or [dflt])[0]
    ip = h.client_address[0]
    try:
        if p == ['pc'] or p == ['pc', 'catalogue.html']:
            fp = os.path.join(ROOT, 'pc', 'catalogue.html')
            return h.send(200, open(fp, 'rb').read(), 'text/html; charset=utf-8') if os.path.exists(fp) else h.send(404)
        if p == ['home.json']: return _js(h, home(a('f', 'all'), ip))
        if p == ['search.json']:
            if not _rate(ip): return _js(h, {'err': 'trop de recherches'}, 429)
            return _js(h, search(a('q'), ip))
        if p == ['liste.json']: return _js(h, liste())
        if p == ['logo']:
            fp = logo_png(a('u'), int(a('w', '600') or 600), int(a('h', '180') or 180))
            return h.send(200, open(fp, 'rb').read(), 'image/png')
        if p[:1] == ['liste'] and len(p) == 2:
            i = a('id')
            if not ID_RE.match(i): return h.send(400)
            if p[1] == 'add': return _js(h, liste_add(i))
            if p[1] == 'del': return _js(h, liste_del(i))
            if p[1] == 'vu': return _js(h, liste_vu(i))
        if p == ['abos.json']: return _js(h, abos())
        if p == ['abos']: return _js(h, abos_set(a('set')))
        if len(p) == 2 and p[0] == 't' and p[1].endswith('.json') and ID_RE.match(p[1][:-5]):
            if a('jf') == '1' and not B['jf']['busy']: B['jf']['t'] = 0; _jf_index(block=True)   # retour du lecteur Jellyfin : reprise à jour
            return _js(h, fiche(p[1][:-5]))
        if len(p) == 3 and p[0] == 't' and ID_RE.match(p[1]) and re.fullmatch(r's\d{1,3}\.json', p[2]): return _js(h, season(p[1], int(p[2][1:-5])))
        if p == ['etat.json']: return _js(h, {'cle': bool(tmdb_key()), 'src': B['ksrc'], 'jf': len(B['jf'].get('m') or {}), 'cache': len(B['cache'])})
        return h.send(404)
    except urllib.error.HTTPError as e:
        return _js(h, {'err': 'introuvable' if e.code == 404 else 'TMDB %d' % e.code}, 404 if e.code == 404 else 502)
    except ValueError: return h.send(400)
    except Exception as e:
        log('route', p, str(e)[:200]); return _js(h, {'err': 'catalogue indisponible'}, 502)
