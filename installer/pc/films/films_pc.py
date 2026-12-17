r"""Sav TV — Films & séries pour PC (savtv_films_pc).
Appli Windows pensée pour la souris : serveur local http://127.0.0.1:8890 (ce fichier) + fenêtre d'appli
(pywebview / WebView2, sinon Edge ou Chrome en mode --app ; voir lancer()).

  python films_pc.py            ouvre l'appli (démarre le serveur en fond s'il ne tourne pas)
  python films_pc.py serve      serveur seul (s'arrête tout seul après 15 min sans fenêtre ni tâche)
  python films_pc.py --check    contrôle rapide (clé TMDB, Jellyfin, vidéothèque, relais) puis sortie

Réutilise cat.py (catalogue TMDB FR, recherche, fiches, Ma liste, abonnements, où regarder) avec une petite
façade « relais » (Jellyfin par jf.py, caches Pluto / replay lus au relais Sav TV en HTTP).
Données : <SAVTV_DATA ou %ProgramData%\SavTV>\catalogue.json (Ma liste + abonnements, le fichier que lit le relais)
État de l'appli (jeton télé, journal des ajouts) : %LOCALAPPDATA%\SavTV\films_pc\etat.json (SAVTV_FILMS_STATE pour un banc).
Télé : appairage par la télécommande du relais (/remote : code à 4 chiffres affiché par la télé) puis ordres
{t:'jf'} (Jellyfin, lecture directe), {t:'src'} (Pluto, replay, YouTube : après crochet) ou {t:'search'} (repli).
Vidéothèque : ajout d'un fichier du PC (copié, renommé « Titre (Année).ext » dans « Titre (Année) [tmdbid-N] »),
téléchargement depuis les sources gratuites officielles seulement (Arte, france.tv, YouTube gratuit officiel
d'après JustWatch, domaine public Internet Archive), puis scan Jellyfin (/Library/Media/Updated).
Aucune autre source de téléchargement n'existe dans ce fichier."""
import hashlib, http.server, importlib.util, io, json, os, re, shutil, socket, socketserver, subprocess, sys, threading, time, types
import unicodedata, urllib.error, urllib.parse, urllib.request, uuid

sys.dont_write_bytecode = True          # n'écrit rien dans le dossier du relais en important jf.py
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)   # Python embarqué (installeur, appli portable) : le dossier du script n'est pas dans sys.path
VERSION = '1.0.0'


def _data_dir():
    r"""Dossier de données de Sav TV, le même que celui du relais : SAVTV_DATA ; sinon l'appli rangée dans <données>\pc\films
    (installeur, appli portable) ; sinon %ProgramData%\SavTV (relais lancé à la main sur ce PC)."""
    if os.environ.get('SAVTV_DATA'): return os.environ['SAVTV_DATA']
    up = os.path.dirname(os.path.dirname(HERE))
    if os.path.isfile(os.path.join(up, 'config.json')) and os.path.isdir(os.path.join(up, 'tv-relais')): return up
    return os.path.join(os.environ.get('ProgramData') or r'C:\ProgramData', 'SavTV')


os.environ['SAVTV_DATA'] = _data_dir()     # avant d'importer jf.py et cat.py (jellyfin_key.json, catalogue.json)


def _relais_url():
    if os.environ.get('SAVTV_RELAIS'): return os.environ['SAVTV_RELAIS'].rstrip('/')
    try: port = int(json.load(open(os.path.join(os.environ['SAVTV_DATA'], 'config.json'), encoding='utf-8')).get('port') or 8899)
    except Exception: port = 8899
    return 'http://127.0.0.1:%d' % port


PORT = int(os.environ.get('SAVTV_FILMS_PORT') or 8890)
RELAIS = _relais_url()
LOCAL = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'SavTV', 'films_pc')
try: _PORTABLE = bool(json.load(open(os.path.join(os.environ['SAVTV_DATA'], 'config.json'), encoding='utf-8')).get('portable'))
except Exception: _PORTABLE = False
if _PORTABLE: LOCAL = os.path.join(os.environ['SAVTV_DATA'], 'films_pc')      # appli portable : rien hors de son dossier
STATE_DIR = os.environ.get('SAVTV_FILMS_STATE') or LOCAL
CACHE = os.path.join(STATE_DIR, 'cache'); IMGC = os.path.join(CACHE, 'img'); TMPD = os.path.join(STATE_DIR, 'tmp')
STATEF = os.path.join(STATE_DIR, 'etat.json'); LOGF = os.path.join(STATE_DIR, 'films_pc.log')
WEB = os.path.join(HERE, 'web')
VIDEO_EXT = ('.mp4', '.mkv', '.avi', '.mov', '.m4v', '.wmv', '.ts', '.m2ts', '.webm', '.mpg', '.mpeg', '.flv', '.ogv')
IMG_HOSTS = ('image.tmdb.org', 'images.justwatch.com', 'images.pluto.tv', 'pluto.tv', 'arte.tv', 'france.tv', 'francetelevisions.fr',
             'ytimg.com', 'archive.org', 'thetvdb.com')
UA = 'SavTV/1.0 (films PC du foyer)'
for d in (STATE_DIR, CACHE, IMGC, TMPD): os.makedirs(d, exist_ok=True)
_LL = threading.Lock()


def log(*a):
    s = time.strftime('%m-%d %H:%M:%S ') + ' '.join(str(x) for x in a)
    with _LL:
        try:
            if os.path.exists(LOGF) and os.path.getsize(LOGF) > 2_000_000: os.replace(LOGF, LOGF + '.1')
            with open(LOGF, 'a', encoding='utf-8') as f: f.write(s[:2000] + '\n')
        except OSError: pass


# ---------------------------------------------------------------- modules du relais (lecture seule)
def _relais_dirs():
    L = [HERE, os.path.join(os.environ['SAVTV_DATA'], 'tv-relais'), os.environ.get('SAVTV_RELAIS_DIR') or '']
    pd = os.environ.get('ProgramData') or r'C:\ProgramData'
    L += [os.path.join(pd, 'SavTV', 'code', 'tv-relais'), os.path.join(pd, 'SavTV', 'tv-relais'), os.path.join(pd, 'SavTV', 'relais'),
          os.path.join(os.path.expanduser('~'), 'tv-relais')]
    return [d for d in L if d]


def _load_mod(name, fname, dirs):
    for d in dirs:
        fp = os.path.join(d, fname)
        if os.path.isfile(fp):
            spec = importlib.util.spec_from_file_location(name, fp); m = importlib.util.module_from_spec(spec)
            sys.modules[name] = m; spec.loader.exec_module(m); return m
    return None


JFM = None
try:
    JFM = _load_mod('savtv_jf', 'jf.py', _relais_dirs())
    if JFM: JFM.log = lambda *a: log('jf', *a)          # jamais de journal dans le dossier du relais
except Exception as e: log('jf.py illisible', repr(e)[:200]); JFM = None


def relais_get(path, timeout=8, hdr=None, raw=False):
    """GET au relais Sav TV (prod 8899, ou relais de banc par SAVTV_RELAIS)."""
    h = {'User-Agent': UA}
    if os.environ.get('SAVTV_TOKEN'): h['X-SavTV-Token'] = os.environ['SAVTV_TOKEN']
    h.update(hdr or {})
    rq = urllib.request.Request(RELAIS + path, headers=h)
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            b = r.read(); return b if raw else (json.loads(b) if b[:1] in b'[{' else {})
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read() or b'{}')
        except Exception: d = {}
        d.setdefault('ok', 0); d.setdefault('err', 'relais : HTTP %d' % e.code); d['http'] = e.code; return d


class Relay:
    """Façade attendue par cat.py (log, JFM, FILMS, SER, RPLM, pluto_catalog, img_allowed, _get_img, IMGC)."""
    def __init__(self):
        self.JFM = JFM; self.FILMS = {'pluto': None}; self.SER = {'d': None}; self.RPLM = types.SimpleNamespace(B={'home': None})
        self.IMGC = IMGC; self.t = 0; self.busy = False; self.ok = None; self.cat = False
    def log(self, *a): log(*a)
    def refresh(self, force=False):
        if self.busy or (not force and time.time() - self.t < 1800): return
        self.busy = True
        try:
            p = relais_get('/films/pluto.json', 20); s = relais_get('/films/series.json', 25); r = relais_get('/replay/home.json', 20)
            if isinstance(p, list): self.FILMS['pluto'] = p
            if isinstance(s, list): self.SER['d'] = s
            if isinstance(r, dict) and r.get('home'): self.RPLM.B['home'] = r
            c = relais_get('/cat/etat.json', 8); self.cat = not c.get('http')      # catalogue installé au relais (rangée Ma liste de la télé)
            self.ok = True; self.t = time.time(); log('relais : caches pluto', len(p or []) if isinstance(p, list) else '-', 'replay', bool(isinstance(r, dict) and r.get('home')))
        except Exception as e: self.ok = False; self.t = time.time() - 1500; log('relais injoignable', repr(e)[:150])
        finally: self.busy = False
    def pluto_catalog(self): self.refresh(); return self.FILMS['pluto'] or []
    def pluto_series(self): return self.SER['d'] or []
    def img_allowed(self, u): return img_allowed(u)
    def _get_img(self, u): return get_img(u)



_DLK = {'d': None, 't': 0}
def _dl_keys():
    """dl_keys.json du relais (clés Radarr/Sonarr, compte qBittorrent) : jamais envoyé à la page."""
    if _DLK['d'] is None or time.time() - _DLK['t'] > 60:
        for d in _relais_dirs():
            try: _DLK['d'] = json.load(open(os.path.join(d, 'dl_keys.json'), encoding='utf-8')); _DLK['t'] = time.time(); break
            except Exception: pass
    return _DLK['d'] or {}

_QS = {'op': None}
def _qbt(path, data=None):
    import http.cookiejar
    c = _dl_keys().get('qbittorrent') or {}; base = c.get('url', 'http://127.0.0.1:8085')
    if not _QS['op']:   # qBittorrent de Sav TV : accès local sans mot de passe (pas de connexion ratée = pas de bannissement)
        try:
            r = urllib.request.urlopen(urllib.request.Request(base + '/api/v2/' + path, urllib.parse.urlencode(data).encode() if data is not None else None), timeout=8)
            b = r.read(); return json.loads(b) if b and b[:1] in b'[{' else b.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code != 403: raise
    for k in range(2):
        if not _QS['op'] or k:
            op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            op.open(base + '/api/v2/auth/login', urllib.parse.urlencode({'username': c.get('user', ''), 'password': c.get('pass', '')}).encode(), timeout=5)
            _QS['op'] = op
        try:
            r = _QS['op'].open(base + '/api/v2/' + path, urllib.parse.urlencode(data).encode() if data is not None else None, timeout=8)
            b = r.read(); return json.loads(b) if b and b[:1] in b'[{' else b.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 403 and not k: continue
            raise

def _arr(svc, path, method='GET', body=None, timeout=8):
    c = _dl_keys().get(svc) or {}
    if not c: return None
    rq = urllib.request.Request(c['url'] + '/api/v3/' + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                headers={'X-Api-Key': c['key'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            b = r.read(); return json.loads(b) if b and b[:1] in b'[{' else {}
    except Exception as e:
        log('arr', svc, path, repr(e)[:150]); return None

_AM = {'d': {}, 't': 0}
def _arr_map():
    """hash du torrent -> titre propre, affiche, épisode(s), ids Radarr/Sonarr (cache 10 s)."""
    if time.time() - _AM['t'] < 10: return _AM['d']
    m = {}
    for svc, q in (('radarr', 'queue?pageSize=500&includeMovie=true'), ('sonarr', 'queue?pageSize=500&includeSeries=true&includeEpisode=true')):
        for it in (_arr(svc, q) or {}).get('records') or []:
            h = (it.get('downloadId') or '').lower()
            if not h: continue
            o = it.get('movie') or it.get('series') or {}
            img = o.get('remotePoster') or next((i.get('remoteUrl') for i in o.get('images') or [] if i.get('coverType') == 'poster'), '')
            t = o.get('title') or it.get('title') or ''
            if svc == 'radarr' and o.get('year'): t += ' (%s)' % o['year']
            ep = it.get('episode') or {}
            e = m.setdefault(h, {'svc': svc, 'qid': [], 't': t, 'img': img, 'mid': it.get('movieId'), 'eps': [], 'ep': ep, 'ss': []})
            e['qid'].append(it['id'])
            if it.get('episodeId'): e['eps'].append(it['episodeId'])
            if ep.get('seasonNumber') is not None: e['ss'].append(ep['seasonNumber'])
    for e in m.values():
        ep = e.pop('ep'); ss = sorted(set(e.pop('ss')))
        sai = ('Saison %d' % ss[0]) if len(ss) == 1 else ('Saisons ' + ', '.join(map(str, ss)) if ss else '')
        if len(e['eps']) > 1: e['sub'] = sai + ' · %d épisodes' % len(e['eps'])
        else: e['sub'] = ('%s · épisode %d · %s' % (sai, ep.get('episodeNumber', 0), ep.get('title', ''))) if ep else ''
    _AM['d'] = m; _AM['t'] = time.time(); return m

_QST = {'downloading': 'dl', 'forcedDL': 'dl', 'metaDL': 'dl', 'stalledDL': 'dl', 'checkingDL': 'dl', 'moving': 'dl',
        'queuedDL': 'queue', 'stoppedDL': 'pause', 'pausedDL': 'pause', 'error': 'err', 'missingFiles': 'err'}
def _qbt_queue_direct():
    """File façon launcher : en cours, en attente, en pause, erreurs, terminés depuis 24 h."""
    try: L = _qbt('torrents/info')
    except Exception as e: log('qbt', repr(e)[:150]); return {'err': 'qBittorrent ne répond pas', 'items': []}
    am = _arr_map(); out = []; now = time.time()
    for t in L if isinstance(L, list) else []:
        p = t.get('progress', 0); s = t.get('state', '')
        if p >= 1:
            if now - (t.get('completion_on') or 0) > 86400: continue
            st = 'done'
        else: st = _QST.get(s, 'dl')
        a = am.get(t['hash'].lower()) or {}; eta = t.get('eta', 0)
        out.append({'h': t['hash'], 't': a.get('t') or t.get('name', '?'), 'raw': t.get('name', ''), 'sub': a.get('sub', ''), 'img': a.get('img', ''),
                    'st': st, 'stalled': s == 'stalledDL' or s == 'metaDL', 'pct': round(p * 100, 1), 'spd': t.get('dlspeed', 0),
                    'eta': eta if 0 < eta < 8640000 else 0, 'size': t.get('size') or t.get('total_size', 0), 'done': t.get('completed', 0), 'added': t.get('added_on', 0)})
    order = {'dl': 0, 'queue': 1, 'err': 2, 'pause': 3, 'done': 4}
    out.sort(key=lambda x: (order[x['st']], -x['added']))
    return {'items': out}

def _dl_root():
    """Dossier des téléchargements sur le PC (/downloads dans Docker ; chemin Windows avec la chaîne installée par Sav TV)."""
    return os.path.normcase(os.path.realpath(_dl_keys().get('downloads_host') or os.path.join(os.path.expanduser('~'), 'sav-tv', 'downloads')))

def _host_path(p):
    p = (p or '').replace('\\', '/')
    if re.match(r'^[A-Za-z]:/', p): hp = os.path.normcase(os.path.realpath(p))          # qBittorrent Windows (chaîne native de Sav TV)
    elif p.startswith('/downloads/'): hp = os.path.normcase(os.path.realpath(os.path.join(_dl_root(), *p[len('/downloads/'):].split('/'))))
    else: return None
    return hp if hp.startswith(_dl_root() + os.sep) else None      # jamais hors du dossier des téléchargements

def _disk_size(p):
    if os.path.isfile(p): return os.path.getsize(p)
    n = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try: n += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return n

def _dl_ctl(hs, action):
    hs = [h for h in hs if re.fullmatch(r'[0-9a-fA-F]{40}', h)] if hs != ['all'] else ['all']
    if not hs: return {'ok': 0, 'err': 'téléchargement inconnu'}
    if action in ('pause', 'resume'):
        for ep in (('stop', 'pause') if action == 'pause' else ('start', 'resume')):   # qBittorrent 5 : stop/start ; 4 : pause/resume
            try: _qbt('torrents/' + ep, {'hashes': '|'.join(hs)}); return {'ok': 1}
            except urllib.error.HTTPError as e:
                if e.code != 404: return {'ok': 0, 'err': 'qBittorrent %d' % e.code}
        return {'ok': 0, 'err': 'action refusée'}
    if action != 'delete' or hs == ['all']: return {'ok': 0, 'err': 'action inconnue'}
    # fichiers sur le disque AVANT (chemin réel côté PC + taille réelle)
    tor = {t['hash'].lower(): t for t in (_qbt('torrents/info') or []) if isinstance(t, dict)}
    hs = [h.lower() for h in hs]
    paths = {}
    for h in hs:
        hp = _host_path((tor.get(h) or {}).get('content_path'))
        if hp and os.path.exists(hp): paths[hp] = _disk_size(hp)
    keep = {_host_path(t.get('content_path')) for k, t in tor.items() if k not in hs}   # partagé avec un torrent gardé : on n'y touche pas
    # Radarr / Sonarr : retirés de la file et plus surveillés (pas de retéléchargement automatique)
    am = _arr_map(); qids = {'radarr': [], 'sonarr': []}; mids = []; eps = []
    for h in hs:
        x = am.get(h)
        if not x: continue
        qids[x['svc']] += x['qid']
        if x['svc'] == 'radarr' and x.get('mid'): mids.append(x['mid'])
        eps += x['eps']
    for svc, ids in qids.items():
        if ids and _arr(svc, 'queue/bulk?removeFromClient=true&blocklist=false', 'DELETE', {'ids': ids}) is None:
            for q in ids: _arr(svc, 'queue/%d?removeFromClient=true&blocklist=false' % q, 'DELETE')
    if mids: _arr('radarr', 'movie/editor', 'PUT', {'movieIds': sorted(set(mids)), 'monitored': False})
    if eps: _arr('sonarr', 'episode/monitor', 'PUT', {'episodeIds': sorted(set(eps)), 'monitored': False})
    _AM['t'] = 0
    try: _qbt('torrents/delete', {'hashes': '|'.join(hs), 'deleteFiles': 'true'})
    except Exception as e: log('qbt delete', repr(e)[:150])
    # APRÈS : on vérifie sur le disque ; ce qui reste est effacé ici
    for _ in range(16):
        if not any(os.path.exists(p) for p in paths): break
        time.sleep(0.5)
    left = []
    for p in paths:
        if os.path.exists(p) and p not in keep:
            try: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            except OSError as e: log('effacement', p, repr(e)[:120])
        if os.path.exists(p): left.append(p)
    freed = sum(s for p, s in paths.items() if not os.path.exists(p))
    log('dl supprimé', len(hs), 'torrent(s),', freed, 'octets effacés, restes', left)
    return {'ok': 1, 'n': len(hs), 'freed': freed, 'files': len(paths) - len(left), 'left': [os.path.basename(p) for p in left]}


# ---------------------------------------------------------------- téléchargement choisi : film, série / saison / épisode, VF ou VO
DLN = {'seq': 0, 'L': []}
def _dl_note(txt, kind='info'):
    DLN['seq'] += 1; DLN['L'].append({'k': DLN['seq'], 't': txt, 'kind': kind}); del DLN['L'][:-60]; log('dl', kind, txt)

_FR = re.compile(r'(?i)(?<![a-z])(true\s*french|french|vff|vfq|vfi|vf2|vf)(?![a-z])')
_VOST = re.compile(r'(?i)(?<![a-z])(vostfr|subfrench|vost)(?![a-z])')
_MULTI = re.compile(r'(?i)(?<![a-z])multi(?![a-z])(?![\s._-]*subs?(?![a-z]))')   # « Multi Subs » = sous-titres, pas la VF
def _lang_score(r, lang):
    t = r.get('title') or ''; langs = {(x.get('name') or '').lower() for x in r.get('languages') or []}
    vost, multi = bool(_VOST.search(t)), bool(_MULTI.search(t))
    fr = not vost and ('french' in langs or bool(_FR.search(t)))
    if lang == 'vf': return 3 if fr and not multi else (2 if multi else 0)
    if lang == 'vo': return 3 if vost else (2 if multi else (1 if not fr else 0))
    return 1

def _best(rels, lang):
    C = []
    for r in rels or []:
        if not isinstance(r, dict) or r.get('rejected') or r.get('protocol') not in (None, 'torrent'): continue
        sc, sd = _lang_score(r, lang), r.get('seeders') or 0
        if sc > 0 and sd >= 3: C.append(((sd >= 10, sc, sd), r))
    C.sort(key=lambda x: x[0], reverse=True)
    return C[0][1] if C else None

def _grab(svc, r):
    x = _arr(svc, 'release', 'POST', {'guid': r['guid'], 'indexerId': r['indexerId']}, timeout=30)
    if x is None: raise RuntimeError('le téléchargement a été refusé par ' + svc.capitalize())

def _radarr_movie(tmdb):
    L = _arr('radarr', 'movie?tmdbId=%d' % tmdb) or []
    if L: m = L[0]
    else:
        m = _arr('radarr', 'movie/lookup/tmdb?tmdbId=%d' % tmdb, timeout=25)
        if not m or not m.get('title'): raise RuntimeError('film introuvable dans Radarr')
        c = _dl_keys().get('radarr') or {}
        m.update(qualityProfileId=c.get('profile', 4), rootFolderPath=c.get('root', '/media/movies'), monitored=True, addOptions={'searchForMovie': False})
        m = _arr('radarr', 'movie', 'POST', m, timeout=25)
        if not m or 'id' not in m: raise RuntimeError("ajout impossible dans Radarr")
    if not m.get('monitored'): m['monitored'] = True; _arr('radarr', 'movie/%d' % m['id'], 'PUT', m)
    return m

def _sonarr_series(tmdb, title, year):
    tvdb = 0
    try: tvdb = int(CAT.tm('/tv/%d/external_ids' % tmdb, 86400).get('tvdb_id') or 0)
    except Exception as e: log('tvdb', repr(e)[:100])
    S = _arr('sonarr', 'series') or []
    s = next((x for x in S if (tvdb and x.get('tvdbId') == tvdb) or x.get('tmdbId') == tmdb), None)
    if not s:
        res = _arr('sonarr', 'series/lookup?term=' + urllib.parse.quote('tvdb:%d' % tvdb if tvdb else title), timeout=25) or []
        if not tvdb: res.sort(key=lambda x: ((x.get('title') or '').lower() != (title or '').lower(), abs((x.get('year') or 0) - int(year or 0))))
        if not res: raise RuntimeError('série introuvable dans Sonarr')
        c = _dl_keys().get('sonarr') or {}
        s = dict(res[0], qualityProfileId=c.get('profile', 4), rootFolderPath=c.get('root', '/media/tv'), monitored=True, seasonFolder=True,
                 addOptions={'monitor': 'none', 'searchForMissingEpisodes': False})
        s = _arr('sonarr', 'series', 'POST', s, timeout=25)
        if not s or 'id' not in s: raise RuntimeError('ajout impossible dans Sonarr')
    elif not s.get('monitored'): s['monitored'] = True; _arr('sonarr', 'series/%d' % s['id'], 'PUT', s)
    return s

def _episodes(sid):
    for _ in range(20):                       # série tout juste ajoutée : Sonarr charge ses épisodes
        E = _arr('sonarr', 'episode?seriesId=%d' % sid, timeout=20) or []
        if E: return E
        time.sleep(2)
    return []

def _aired(e):
    d = e.get('airDateUtc') or ''
    return bool(d) and d[:19] <= time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime())

def _dl_job(q):
    t, lang = q.get('title') or '?', q.get('lang') or 'any'
    L = {'vf': ' en VF', 'vo': ' en VO'}.get(lang, '')
    grab = (lambda svc, r: _dl_note('[essai] choisi : %s (%s sources)' % (r['title'][:90], r.get('seeders')))) if q.get('dry') else _grab
    try:
        if q['type'] == 'movie':
            m = _radarr_movie(int(q['tmdb']))
            if m.get('hasFile'): return _dl_note('« %s » est déjà dans Ma vidéothèque' % t, 'ok')
            if not (m.get('digitalRelease') or m.get('physicalRelease')) and m.get('status') in ('announced', 'inCinemas'):
                return _dl_note('« %s » est encore au cinéma, pas encore sorti en VOD ni en Blu-ray : il est en attente et se téléchargera tout seul dès qu\'une version existe' % t, 'info')
            if lang == 'any':
                _arr('radarr', 'command', 'POST', {'name': 'MoviesSearch', 'movieIds': [m['id']]}); return _dl_note('« %s » : recherche lancée' % t, 'ok')
            r = _best(_arr('radarr', 'release?movieId=%d' % m['id'], timeout=150), lang)
            if not r: return _dl_note('« %s » : aucune version%s bien partagée pour l\'instant%s' % (t, L, ' : réessaie avec « Peu importe »' if lang != 'any' else ''), 'err')
            grab('radarr', r); return _dl_note('« %s »%s : téléchargement lancé' % (t, L), 'ok')
        s = _sonarr_series(int(q['tmdb']), t, q.get('year'))
        sid, scope = s['id'], q.get('scope') or 'serie'
        E = [e for e in _episodes(sid) if e.get('seasonNumber', 0) > 0]
        sn, en = int(q.get('s') or 0), int(q.get('e') or 0)
        T = [e for e in E if e['seasonNumber'] == sn and e['episodeNumber'] == en] if scope == 'episode' else [e for e in E if e['seasonNumber'] == sn] if scope == 'saison' else E
        what = ('S%02dE%02d' % (sn, en)) if scope == 'episode' else ('saison %d' % sn) if scope == 'saison' else 'toute la série'
        if not T: return _dl_note('« %s » %s : Sonarr ne connaît pas encore cet épisode' % (t, what), 'err')
        if not q.get('dry'): _arr('sonarr', 'episode/monitor', 'PUT', {'episodeIds': [e['id'] for e in T], 'monitored': True})
        A = [e for e in T if not e.get('hasFile') and _aired(e)]
        if not A: return _dl_note('« %s » %s : déjà là ou pas encore diffusé' % (t, what), 'ok')
        if lang == 'any':
            cmd = {'name': 'EpisodeSearch', 'episodeIds': [e['id'] for e in A]} if scope == 'episode' else \
                  {'name': 'SeasonSearch', 'seriesId': sid, 'seasonNumber': sn} if scope == 'saison' else {'name': 'SeriesSearch', 'seriesId': sid}
            _arr('sonarr', 'command', 'POST', cmd); return _dl_note('« %s » %s : recherche lancée' % (t, what), 'ok')
        got, miss = 0, []
        for season in sorted({e['seasonNumber'] for e in A}):
            want = [e for e in A if e['seasonNumber'] == season]
            if scope == 'episode':
                rels = _arr('sonarr', 'release?episodeId=%d' % want[0]['id'], timeout=150) or []
                r = _best([x for x in rels if not x.get('fullSeason')], lang) or _best(rels, lang)
                if r: grab('sonarr', r); got += 1
                else: miss.append('S%02dE%02d' % (sn, en))
                continue
            _dl_note('« %s » : recherche de la saison %d%s…' % (t, season, L))
            r = _best([x for x in _arr('sonarr', 'release?seriesId=%d&seasonNumber=%d' % (sid, season), timeout=150) or [] if x.get('fullSeason')], lang)
            if r: grab('sonarr', r); got += 1; continue
            for e in want[:30]:                # pas de saison complète : épisode par épisode
                rr = _best(_arr('sonarr', 'release?episodeId=%d' % e['id'], timeout=150), lang)
                if rr: grab('sonarr', rr); got += 1
                else: miss.append('S%02dE%02d' % (season, e['episodeNumber']))
        if got and not miss: _dl_note('« %s » %s%s : téléchargement lancé' % (t, what, L), 'ok')
        elif got: _dl_note('« %s » %s%s : lancé, sauf %s (pas de version%s bien partagée)' % (t, what, L, ', '.join(miss[:6]) + ('…' if len(miss) > 6 else ''), L), 'ok')
        else: _dl_note('« %s » %s : aucune version%s bien partagée pour l\'instant%s' % (t, what, L, ' : réessaie avec « Peu importe »' if lang != 'any' else ''), 'err')
    except Exception as e:
        log('dl job', repr(e)[:300]); _dl_note('« %s » : %s' % (t, str(e)[:160] or 'erreur'), 'err')

def dl_add2(q):
    k = _dl_keys()
    if not (k.get('radarr') if q.get('type') == 'movie' else k.get('sonarr')):
        return {'ok': 0, 'err': "Les téléchargements ne sont pas prêts sur ce PC : ouvrez Sav TV — Réglages, carte « Téléchargements », bouton « Réparer » "
                                "(ou réinstallez Sav TV avec la case « Téléchargements » cochée). Le catalogue et « Lire sur la télé » marchent quand même."}
    if q.get('type') not in ('movie', 'serie') or not str(q.get('tmdb') or '').isdigit(): return {'ok': 0, 'err': 'titre inconnu'}
    if q.get('lang') not in ('vf', 'vo', 'any'): q['lang'] = 'any'
    if q.get('type') == 'serie' and q.get('scope') not in ('serie', 'saison', 'episode'): return {'ok': 0, 'err': 'choix inconnu'}
    threading.Thread(target=_dl_job, args=(q,), daemon=True).start()
    return {'ok': 1}

def relais_post(path, body, timeout=10):
    """POST au relais Sav TV."""
    h = {'User-Agent': UA, 'Content-Type': 'application/json'}
    if os.environ.get('SAVTV_TOKEN'): h['X-SavTV-Token'] = os.environ['SAVTV_TOKEN']
    data = json.dumps(body).encode()
    rq = urllib.request.Request(RELAIS + path, data=data, headers=h, method='POST')
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            b = r.read(); return json.loads(b) if b[:1] in b'[{' else {}
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read() or b'{}')
        except Exception: d = {}
        d.setdefault('err', 'relais %d' % e.code); return d
    except Exception as e:
        return {'err': str(e)[:200]}


def img_allowed(u):
    try: h = urllib.parse.urlsplit(u).hostname or ''
    except ValueError: return False
    return u.startswith('https://') and any(h == x or h.endswith('.' + x) for x in IMG_HOSTS)


def get_img(u):
    rq = urllib.request.Request(u, headers={'User-Agent': UA})
    with urllib.request.urlopen(rq, timeout=12) as r:
        if not img_allowed(r.geturl()): raise ValueError('redirection hors liste')
        b = r.read(10_000_001)
        if len(b) > 10_000_000: raise ValueError('image trop grosse')
        return b


R = Relay()
import cat as CAT    # noqa: E402  (cat.py de l'appli : même code que le relais)
CAT.bind(R)


# ---------------------------------------------------------------- état de l'appli
SL = threading.RLock()


def st_load():
    try:
        with open(STATEF, encoding='utf-8') as f: d = json.load(f)
    except Exception: d = {}
    d.setdefault('tv', {}); d.setdefault('ajouts', []); return d


def st_save(d):
    with SL:
        tmp = STATEF + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, STATEF)


# ---------------------------------------------------------------- Jellyfin : bibliothèques, scan, recherche par chemin
JB = {'t': 0, 'libs': [], 'map': [], 'err': ''}


def _docker_mounts():
    try:
        r = subprocess.run(['docker', 'inspect', 'jellyfin', '--format', '{{json .Mounts}}'], capture_output=True, text=True, timeout=20,
                           stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if r.returncode != 0: return []
        return [(m['Destination'].rstrip('/'), os.path.normpath(m['Source'].replace('/', os.sep))) for m in json.loads(r.stdout or '[]')
                if m.get('Type') == 'bind' and m.get('Source') and m.get('Destination')]
    except Exception: return []


def jf_libs(force=False):
    """Bibliothèques Jellyfin -> [{'n', 'type', 'cpath' (vu par Jellyfin), 'path' (sur ce PC), 'ok'}] (5 min)."""
    if not force and JB['libs'] and time.time() - JB['t'] < 300: return JB['libs']
    if not JFM or not JFM.cfg():
        JB['err'] = 'Jellyfin non configuré (jellyfin_key.json absent)'; return []
    try: vf = JFM.jget('/Library/VirtualFolders', timeout=10) or []
    except Exception as e: JB['err'] = 'Jellyfin injoignable : ' + str(e)[:80]; JB['t'] = time.time() - 240; return JB['libs']
    ov = os.environ.get('SAVTV_FILMS_LIB')      # banc : dossier de remplacement pour les films
    M = JB['map'] = [] if ov else _docker_mounts()
    libs = []
    for v in vf:
        for loc in v.get('Locations') or []:
            host = loc
            for dst, src in sorted(M, key=lambda x: -len(x[0])):
                if loc == dst or loc.startswith(dst + '/'): host = os.path.normpath(src + loc[len(dst):].replace('/', os.sep)); break
            libs.append({'n': v.get('Name') or '', 'type': v.get('CollectionType') or '', 'cpath': loc, 'path': host, 'ok': os.path.isdir(host), 'iid': v.get('ItemId') or ''})
    if ov:
        libs = [dict(l, path=ov, ok=os.path.isdir(ov)) if l['type'] == 'movies' else l for l in libs]
    JB['libs'] = libs; JB['t'] = time.time(); JB['err'] = '' if libs else 'aucune bibliothèque Jellyfin'
    return libs


def movie_lib():
    L = [l for l in jf_libs() if l['type'] == 'movies' and l['ok']] or [l for l in jf_libs() if l['type'] == 'movies']
    return L[0] if L else None


def to_cpath(host_path, lib):
    rel = os.path.relpath(host_path, lib['path']).replace(os.sep, '/')
    return lib['cpath'].rstrip('/\\') + ('/' if '/' in lib['cpath'] else '\\') + (rel if '/' in lib['cpath'] else rel.replace('/', '\\'))


def jf_notify(cpaths, kind='Created'):
    """Scan Jellyfin ciblé sur ces chemins (l'API de « Scanner la bibliothèque », limitée aux dossiers touchés)."""
    try:
        JFM.jpost('/Library/Media/Updated', {'Updates': [{'Path': p, 'UpdateType': kind} for p in cpaths]}, user=False, timeout=15); return True
    except Exception as e: log('jf scan ciblé', repr(e)[:150]); return False


def _jf_post(path):
    with JFM._req(path, method='POST', timeout=15) as r: r.read()
    return True


def jf_scan_lib(lib):
    """Scan de la seule bibliothèque Films (nouveaux fichiers et fichiers retirés ; métadonnées existantes gardées)."""
    if not lib.get('iid'): return jf_refresh_all()
    try: return _jf_post('/Items/%s/Refresh?Recursive=true&MetadataRefreshMode=Default&ImageRefreshMode=Default&ReplaceAllMetadata=false&ReplaceAllImages=false' % lib['iid'])
    except Exception as e: log('jf scan bibliothèque', repr(e)[:150]); return jf_refresh_all()


def jf_refresh_all():
    try: return _jf_post('/Library/Refresh')
    except Exception as e: log('jf refresh', repr(e)[:150]); return False


def jf_find(cpath):
    """Film Jellyfin dont le fichier est cpath (ou dans le dossier cpath) -> élément ou None."""
    try:
        j = JFM.jget('/Items?userId=%s&Recursive=true&IncludeItemTypes=Movie&Fields=Path,ProviderIds&SortBy=DateCreated&SortOrder=Descending&Limit=60'
                     % JFM.uid(), timeout=15)
    except Exception: return None
    for x in j.get('Items', []):
        p = x.get('Path') or ''
        if p == cpath or p.startswith(cpath.rstrip('/\\') + '/') or p.startswith(cpath.rstrip('/\\') + '\\'): return x
    return None


# ---------------------------------------------------------------- tâches (ajouts, téléchargements) avec progression
JOBS = {}; JL = threading.Lock()


def job_new(kind, id_, title, **kw):
    j = {'job': uuid.uuid4().hex[:12], 'kind': kind, 'id': id_, 't': title, 'etat': 'attente', 'pct': 0, 'done': 0, 'total': 0, 'msg': '',
         'debut': time.time(), 'fin': 0, 'cancel': False}
    j.update(kw)
    with JL:
        JOBS[j['job']] = j
        old = sorted(JOBS.values(), key=lambda x: x['debut'])[:-40]
        for o in old:
            if o['fin']: JOBS.pop(o['job'], None)
    return j


def _mo(b): return ('%.1f Go' % (b / 1e9) if b >= 1e9 else '%.1f Mo' % (b / 1e6) if b < 1e7 else '%d Mo' % (b / 1e6)).replace('.', ',')


def _duree(s):
    s = int(s or 0)
    return '%d h %02d' % (s // 3600, s // 60 % 60) if s >= 3600 else '%d min' % max(1, round(s / 60)) if s >= 60 else '%d s' % max(1, s)


def etape(j):
    """Étape en clair, la même sur le PC et sur la télé."""
    e, dl = j['etat'], j['kind'] == 'dl'
    if e in ('attente', 'prep'): return 'Préparation'
    if e == 'copie' and not dl: return 'Copie %d %%' % j.get('pct', 0)
    if e == 'telechargement':
        if not j.get('done'): return 'Téléchargement · connexion à ' + (j.get('src') or 'la source') + '…'
        x = ['Téléchargement %d %%' % j.get('pct', 0) if j.get('total') else 'Téléchargement · ' + _mo(j['done'])]
        if j.get('vit'): x.append(_mo(j['vit']) + '/s')
        if j.get('reste'): x.append('reste ' + _duree(j['reste']))
        return ' · '.join(x)
    if e in ('assemblage', 'copie', 'scan'): return 'Ajout à la vidéothèque'
    if e == 'ok': return 'Prêt sur la télé' if j.get('jid') else 'Dans la vidéothèque'
    if e == 'annule': return 'Annulé'
    return 'Erreur : ' + (j.get('msg') or 'échec')


def job_pub(j):
    d = {k: v for k, v in j.items() if k not in ('cancel', 'proc', 'part', 'final', 'dir', 'lib', 'hls', 'work', 'lg')}
    d['etape'] = etape(j)
    return d


def jobs_actifs(): return [j for j in JOBS.values() if not j['fin']]


def safe_name(s):
    s = unicodedata.normalize('NFC', str(s or '')).replace(':', ' -').replace('/', '-').replace('\\', '-')
    s = re.sub(r'[<>"|?*\x00-\x1f]', '', s); s = re.sub(r'\s+', ' ', s).strip().rstrip('. ')
    return s[:120] or 'Film'


def dest_for(fiche, ext, lib):
    base = safe_name(fiche['t']) + (' (%s)' % fiche['y'] if fiche.get('y') else '')
    folder = os.path.join(lib['path'], base + ' [tmdbid-%s]' % fiche['id'][1:])
    return folder, os.path.join(folder, base + ext.lower())


def _fiche_film(id_):
    if not re.fullmatch(r'm[1-9]\d{0,8}', id_ or ''): raise ValueError('choisis d\'abord la fiche du film')
    d = CAT.fiche(id_, light=True)
    if not d.get('t'): raise ValueError('fiche introuvable')
    return d


def prep_import(id_, name, size):
    """Contrôles avant copie : fiche, extension, place libre, doublon. -> (fiche, dossier, fichier final, bibliothèque)."""
    fi = _fiche_film(id_)
    ext = os.path.splitext(name or '')[1].lower()
    if ext not in VIDEO_EXT: raise ValueError('ce fichier n\'est pas une vidéo (%s)' % (ext or 'sans extension'))
    lib = movie_lib()
    if not lib: raise ValueError(JB['err'] or 'bibliothèque Films introuvable dans Jellyfin')
    if not lib['ok']: raise ValueError('dossier de la vidéothèque introuvable sur ce PC : ' + lib['path'])
    folder, final = dest_for(fi, ext, lib)
    if os.path.exists(final): raise ValueError('« %s » est déjà dans la vidéothèque' % os.path.basename(final))
    free = shutil.disk_usage(lib['path']).free
    if size and size + 500_000_000 > free: raise ValueError('pas assez de place : %.1f Go libres pour %.1f Go' % (free / 1e9, size / 1e9))
    return fi, folder, final, lib


def finish_into_lib(j, fi, folder, final, lib, part):
    """Fichier complet -> nom final, scan Jellyfin, attente de la fiche (affiche) dans Jellyfin."""
    os.replace(part, final)
    with SL:
        d = st_load(); d['ajouts'] = [a for a in d['ajouts'] if a.get('file') != final][-200:]
        d['ajouts'].append({'id': fi['id'], 't': fi['t'], 'y': fi.get('y', ''), 'file': final, 'dir': folder, 'cdir': to_cpath(folder, lib),
                            'src': j['kind'], 'job': j['job'], 'ts': int(time.time())})
        st_save(d)
    j.update(etat='scan', pct=100, msg='Jellyfin ajoute le film à la vidéothèque…', file=os.path.basename(final), dossier=folder)
    cdir = to_cpath(folder, lib); cfile = to_cpath(final, lib)
    jf_notify([cdir]); jf_scan_lib(lib); t0 = time.time(); full = False; x = None
    if os.environ.get('SAVTV_FILMS_LIB'):      # banc : dossier hors Jellyfin, pas d'attente
        j.update(etat='ok', msg='Copié (banc : dossier hors Jellyfin)', fin=time.time()); return
    while time.time() - t0 < 240 and not j['cancel']:
        time.sleep(2)
        x = jf_find(cfile) or jf_find(cdir)
        if x and (x.get('ImageTags') or {}).get('Primary'): break
        if not full and time.time() - t0 > 60: full = jf_scan_lib(lib)   # 2e scan de la bibliothèque Films
    if x:
        tid = (x.get('ProviderIds') or {}).get('Tmdb') or ''
        j.update(etat='ok', jid=x['Id'], msg='Dans la vidéothèque · visible sur la télé' + ('' if tid == fi['id'][1:] else ' (vérifie l\'affiche)'),
                 img='jf:%s/Primary/%s' % (x['Id'], (x.get('ImageTags') or {}).get('Primary', '')) if (x.get('ImageTags') or {}).get('Primary') else '')
        CAT.B['jf']['t'] = 0
    else:
        j.update(etat='ok', msg='Copié. Jellyfin l\'affichera après son prochain scan.')
    j['fin'] = time.time(); log('ajout terminé', fi['id'], final, j['etat'], j.get('jid'))


def import_stream(h, id_, name, size):
    """POST /api/import : le corps de la requête est le fichier (glisser-déposer ou Parcourir) -> vidéothèque."""
    fi, folder, final, lib = prep_import(id_, name, size)
    j = job_new('import', id_, fi['t'], total=size, src=os.path.basename(name), poster=fi.get('img', ''))
    j['etat'] = 'copie'; j['msg'] = 'Copie dans la vidéothèque…'
    os.makedirs(folder, exist_ok=True); part = final + '.partiel'
    n = 0; ok = False
    try:
        with open(part, 'wb') as f:
            left = size
            while left > 0:
                if j['cancel']: raise InterruptedError('annulé')
                b = h.rfile.read(min(4 << 20, left))
                if not b: break
                f.write(b); n += len(b); left -= len(b)
                j['done'] = n; j['pct'] = int(n * 100 / size) if size else 0
        ok = n == size and size > 0
        if not ok: raise IOError('copie incomplète (%d / %d octets)' % (n, size))
    except Exception as e:
        try: os.remove(part)
        except OSError: pass
        try: os.rmdir(folder)
        except OSError: pass
        j.update(etat='erreur', msg=str(e)[:200], fin=time.time()); log('import erreur', id_, repr(e)[:200]); return j
    threading.Thread(target=finish_into_lib, args=(j, fi, folder, final, lib, part), daemon=True).start()
    return j


def import_path(id_, path):
    """Copie d'un fichier du PC donné par son chemin (repli du glisser-déposer quand la fenêtre donne le chemin)."""
    path = os.path.abspath(path or '')
    if not os.path.isfile(path): raise ValueError('fichier introuvable')
    size = os.path.getsize(path)
    fi, folder, final, lib = prep_import(id_, path, size)
    j = job_new('import', id_, fi['t'], total=size, src=os.path.basename(path), poster=fi.get('img', ''))
    def run():
        j['etat'] = 'copie'; j['msg'] = 'Copie dans la vidéothèque…'; part = final + '.partiel'
        try:
            os.makedirs(folder, exist_ok=True); n = 0
            with open(path, 'rb') as a, open(part, 'wb') as b:
                while True:
                    if j['cancel']: raise InterruptedError('annulé')
                    x = a.read(8 << 20)
                    if not x: break
                    b.write(x); n += len(x); j['done'] = n; j['pct'] = int(n * 100 / size) if size else 100
            finish_into_lib(j, fi, folder, final, lib, part)
        except Exception as e:
            for p in (part,):
                try: os.remove(p)
                except OSError: pass
            try: os.rmdir(folder)
            except OSError: pass
            j.update(etat='erreur', msg=str(e)[:200], fin=time.time())
    threading.Thread(target=run, daemon=True).start()
    return j



def lib_supprimer(jid, cid='', ty='m'):
    """Supprime un titre de la vidéothèque : fichiers effacés par Jellyfin (DELETE /Items), puis retiré de Radarr/Sonarr
    (exclusion d'import) pour qu'il ne revienne pas tout seul. cid = 'm123' / 't456' (TMDB)."""
    if not re.fullmatch(r'[0-9a-f]{32}', jid or ''): raise ValueError('identifiant Jellyfin invalide')
    if not JFM or not JFM.cfg(): raise ValueError('Jellyfin non configuré')
    try: it = JFM.jget('/Items/%s?userId=%s' % (jid, JFM.uid())) or {}
    except Exception: it = {}
    nom = it.get('Name') or jid
    with JFM._req('/Items/%s' % jid, method='DELETE', timeout=60): pass
    arr = ''
    tm = re.fullmatch(r'[mt](\d+)', cid or '')
    if tm:
        svc, k = ('radarr', 'movie') if cid[0] == 'm' else ('sonarr', 'series')
        L = _arr(svc, k + ('?tmdbId=%s' % tm.group(1) if svc == 'radarr' else '')) or []
        for x in L if isinstance(L, list) else []:
            if str(x.get('tmdbId')) == tm.group(1):
                ex = 'addImportExclusion' if svc == 'radarr' else 'addImportListExclusion'
                ok = _arr(svc, '%s/%d?deleteFiles=true&%s=true' % (k, x['id'], ex), 'DELETE') is not None
                arr = svc if ok else ''; break
    try:   # retiré de l'index tout de suite (sinon la fiche le montre jusqu'au prochain rafraîchissement)
        J = CAT.B['jf']; J['m'] = {k: v for k, v in J['m'].items() if v.get('jid') != jid}
        J['L'] = [v for v in J['L'] if v.get('jid') != jid]; J['t'] = 0
    except Exception: pass
    try: JFM.bust()
    except Exception: pass
    log('vidéothèque : supprimé', nom, jid, cid, arr or '-')
    return {'ok': 1, 'nom': nom, 'arr': arr}

def undo_ajout(file_or_job):
    """Retire de la vidéothèque un film AJOUTÉ PAR CETTE APPLI (journal etat.json) : fichier, puis dossier s'il est vide ; scan Jellyfin."""
    with SL:
        d = st_load(); a = next((x for x in d['ajouts'] if x.get('job') == file_or_job or x.get('file') == file_or_job), None)
        if not a: raise ValueError('seuls les films ajoutés par cette appli peuvent être retirés ici')
        lib = movie_lib()
        if not lib or not os.path.normcase(os.path.abspath(a['file'])).startswith(os.path.normcase(os.path.abspath(lib['path'])) + os.sep):
            raise ValueError('fichier hors de la vidéothèque : refusé')
        if os.path.exists(a['file']): os.remove(a['file'])
        try:
            left = os.listdir(a['dir'])
            if not left: os.rmdir(a['dir'])
        except OSError: pass
        d['ajouts'] = [x for x in d['ajouts'] if x is not a]; st_save(d)
    j = JOBS.get(a.get('job'))
    if j: j.update(retire=1, msg='Retiré de la vidéothèque', img='')
    jf_notify([a['cdir']], 'Deleted'); jf_scan_lib(lib)
    def wait_gone():
        t0 = time.time(); full = False
        while time.time() - t0 < 180:
            time.sleep(2)
            if not jf_find(a['cdir']): CAT.B['jf']['t'] = 0; log('retiré de Jellyfin', a['file']); return
            if not full and time.time() - t0 > 45: full = jf_scan_lib(lib)
        log('retrait : Jellyfin garde encore la fiche', a['file'])
    threading.Thread(target=wait_gone, daemon=True).start()
    return {'ok': 1, 'retire': os.path.basename(a['file'])}


# ---------------------------------------------------------------- téléchargements : sources gratuites officielles seulement
JWQ = ('query S($q:String!){popularTitles(country:FR,first:12,filter:{searchQuery:$q}){edges{node{objectType '
       'content(country:FR,language:"fr"){title originalReleaseYear externalIds{tmdbId}} '
       'offers(country:FR,platform:WEB){monetizationType presentationType standardWebURL package{packageId clearName technicalName}}}}}}')
JW_OK = {'arte': ('arte', 'Arte', r'^https://www\.arte\.tv/'), 'francetv': ('francetv', 'france.tv', r'^https://www\.france\.tv/'),
         'youtube': ('youtube', 'YouTube (gratuit officiel)', r'^https://(www\.)?youtube\.com/watch\?v=[\w-]{11}')}
IA_COLL = ('feature_films',)    # collection « Feature Films » d'Internet Archive : films du domaine public


def _jw_offers(fi):
    out = []; seen = set()
    for q in [fi['t']] + ([fi['to']] if fi.get('to') else []):
        try:
            rq = urllib.request.Request('https://apis.justwatch.com/graphql', data=json.dumps({'query': JWQ, 'variables': {'q': q}}).encode(),
                                        headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(rq, timeout=8) as r: j = json.loads(r.read())
        except Exception as e: log('justwatch offres', repr(e)[:120]); continue
        for e in ((j.get('data') or {}).get('popularTitles') or {}).get('edges') or []:
            n = e.get('node') or {}; c = n.get('content') or {}
            if str((c.get('externalIds') or {}).get('tmdbId') or '') != fi['id'][1:] or {'MOVIE': 'm', 'SHOW': 't'}.get(n.get('objectType')) != fi['id'][0]: continue
            for o in n.get('offers') or []:
                pk = (o.get('package') or {}).get('technicalName') or ''; u = o.get('standardWebURL') or ''
                if o.get('monetizationType') not in ('FREE', 'ADS') or pk not in JW_OK or not re.match(JW_OK[pk][2], u): continue
                u = u.split('&')[0] if pk == 'youtube' else u
                if u in seen: continue
                seen.add(u); out.append({'src': JW_OK[pk][0], 'n': JW_OK[pk][1], 'url': u, 'q': (o.get('presentationType') or '').upper(), 'note': 'Gratuit · ' + JW_OK[pk][1]})
        if out: break
    return out


def _replay_offers(fi):
    out = []
    for f in CAT._free_match(fi['t'], fi.get('to') or '', fi.get('y') or '', fi['id'][0]):
        if f.get('k') != 'replay': continue
        k = (f.get('it') or {}).get('k') or ''
        m = re.fullmatch(r'a_(\d{6}-\d{3}-[A-Z])', k)
        if m: out.append({'src': 'arte', 'n': 'Arte', 'url': 'https://www.arte.tv/fr/videos/%s/' % m.group(1), 'note': 'Replay Arte'})
        m = re.fullmatch(r'f_([0-9a-f-]{36})', k)
        if m: out.append({'src': 'francetv', 'n': 'france.tv', 'url': 'francetv:' + m.group(1), 'note': 'Replay france.tv'})
    return out


def _ia_offers(fi):
    y = int(fi['y']) if str(fi.get('y') or '').isdigit() else 0
    if not y or y > time.localtime().tm_year - 40: return []      # domaine public : films anciens seulement
    out = []; seen = set()
    for t in [fi.get('to') or '', fi['t']]:
        t = re.sub(r'[^\w\s\'-]', ' ', t).strip()
        if not t: continue
        q = 'title:(%s) AND mediatype:(movies) AND collection:(%s) AND year:[%d TO %d]' % (t, ' OR '.join(IA_COLL), y - 1, y + 1)
        u = 'https://archive.org/advancedsearch.php?' + urllib.parse.urlencode([('q', q), ('fl[]', 'identifier'), ('fl[]', 'title'), ('fl[]', 'year'),
                                                                                ('fl[]', 'downloads'), ('rows', '6'), ('sort[]', 'downloads desc'), ('output', 'json')])
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=12) as r: docs = json.loads(r.read())['response']['docs']
        except Exception as e: log('archive.org', repr(e)[:120]); continue
        nt = CAT.norm(t)
        docs = [d for d in docs if d['identifier'] not in seen and nt in CAT.norm(d.get('title'))][:4]
        def meta(d):
            try:
                with urllib.request.urlopen(urllib.request.Request('https://archive.org/metadata/' + urllib.parse.quote(d['identifier']), headers={'User-Agent': UA}), timeout=12) as r:
                    return json.loads(r.read())
            except Exception: return {}
        for d, md in zip(docs, CAT.POOL.map(meta, docs)):
            seen.add(d['identifier'])
            V = [f for f in md.get('files', []) if f.get('name', '').lower().endswith('.mp4') and f.get('format') in ('h.264', 'h.264 HD', 'MPEG4', 'HiRes MPEG4', '512Kb MPEG4')]
            if not V: continue
            f = max(V, key=lambda f: (int(f.get('height') or 0), int(f.get('size') or 0)))
            out.append({'src': 'archive', 'n': 'Internet Archive', 'url': 'https://archive.org/download/%s/%s' % (d['identifier'], urllib.parse.quote(f['name'])),
                        'q': ('%sp' % f['height']) if f.get('height') else '', 'size': int(f.get('size') or 0), 'dur': _secs(f.get('length')),
                        'note': 'Domaine public · ' + (d.get('title') or '')[:60]})
            if len(out) >= 3: break
        if out: break
    return out


def _secs(v):
    """'596.48' ou '01:39:20' -> secondes."""
    try: return int(sum(float(x) * 60 ** i for i, x in enumerate(reversed(str(v).split(':')))))
    except (TypeError, ValueError): return 0


SRC_CACHE = {}


def dl_sources(id_):
    if not re.fullmatch(r'm[1-9]\d{0,8}', id_ or ''): return {'id': id_, 'L': [], 'film': id_[:1] == 'm'}
    c = SRC_CACHE.get(id_)
    if c and time.time() - c[0] < 1800: return c[1]
    fi = CAT.fiche(id_)
    L = []; seen = set()
    for x in _replay_offers(fi) + _jw_offers(fi) + _ia_offers(fi):
        if x['url'] not in seen: seen.add(x['url']); L.append(x)
    for i, x in enumerate(L): x['i'] = i
    d = {'id': id_, 'L': L, 'film': True}; SRC_CACHE[id_] = (time.time(), d); return d


def _ffmpeg():
    p = os.environ.get('SAVTV_FFMPEG') or shutil.which('ffmpeg')
    if p: return p
    for c in (r'C:\Program Files\Sav TV\jellyfin\ffmpeg.exe', r'C:\Program Files\Jellyfin\Server\ffmpeg.exe', os.path.join(os.path.expanduser('~'), 'jellyfin', 'jellyfin', 'ffmpeg.exe')):
        if os.path.isfile(c): return c
    return ''


def dl_start(id_, i):
    S = dl_sources(id_)['L']
    if not (0 <= i < len(S)): raise ValueError('source inconnue')
    s = S[i]
    if s['src'] not in ('arte', 'francetv', 'youtube', 'archive'): raise ValueError('source refusée')
    fi = _fiche_film(id_)
    ext = '.mp4'
    _, folder, final, lib = prep_import(id_, 'x' + ext, s.get('size') or 0)
    for j0 in jobs_actifs():
        if j0['id'] == id_ and j0['kind'] == 'dl': raise ValueError('déjà en cours de téléchargement')
    _tmp_menage()
    j = job_new('dl', id_, fi['t'], src=s['n'], url=s['url'], poster=fi.get('img', ''), bd=fi.get('bd', ''), y=fi.get('y', ''), dur=s.get('dur') or 0)
    j['etat'] = 'prep'; j['msg'] = 'Préparation du téléchargement…'
    threading.Thread(target=_dl_run, args=(j, s, fi, folder, final, lib), daemon=True).start()
    return j


def _tmp_menage():
    """Dossiers de travail laissés par une session précédente (plus d'une heure, aucune tâche en cours)."""
    vivants = {j['job'] for j in jobs_actifs()}
    for d in os.listdir(TMPD):
        p = os.path.join(TMPD, d)
        try:
            if d not in vivants and os.path.isdir(p) and time.time() - os.path.getmtime(p) > 3600: shutil.rmtree(p, ignore_errors=True)
        except OSError: pass


class _SansDirect(Exception):
    """Source non lisible au fil de l'eau : téléchargement classique (lecture à la fin seulement)."""


DLF = 'bv*[vcodec^=avc1][height<=1080]+ba[language^=fr]/bv*[vcodec^=avc1][height<=1080]+ba/b[vcodec^=avc1][height<=1080]/bv*[height<=1080]+ba/b'
DLS = 'lang,res:1080,vcodec:h264,acodec:aac'
NOPROTO = '[protocol!*=dash][protocol!*=f4][protocol!*=ism]'


def _ytdlp_env(): return dict(os.environ, PYTHONIOENCODING='utf-8')


def _ffprobe(url, hdr):
    """Durée et canaux audio d'une source directe (archive.org)."""
    fp = os.path.join(os.path.dirname(_ffmpeg()), 'ffprobe' + ('.exe' if os.name == 'nt' else ''))
    if not os.path.isfile(fp): return 0, 0, ''
    try:
        r = subprocess.run([fp, '-v', 'error', '-user_agent', hdr.get('User-Agent', UA), '-show_entries', 'format=duration:stream=codec_type,codec_name,channels',
                            '-of', 'json', url], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        d = json.loads(r.stdout or '{}'); a = next((x for x in d.get('streams', []) if x.get('codec_type') == 'audio'), {})
        return float((d.get('format') or {}).get('duration') or 0), int(a.get('channels') or 0), a.get('codec_name') or ''
    except Exception: return 0, 0, ''


def _entrees(j, s):
    """URL(s) que ffmpeg lit directement -> ([(url, en-têtes)], durée s, codec audio, canaux)."""
    if s['src'] == 'archive':
        rq = urllib.request.Request(s['url'], headers={'User-Agent': UA, 'Range': 'bytes=0-0'})
        with urllib.request.urlopen(rq, timeout=30) as r: fu = r.geturl()
        if not (urllib.parse.urlsplit(fu).hostname or '').endswith('archive.org'): raise ValueError('redirection hors archive.org')
        hd = {'User-Agent': UA}; du, ch, ac = _ffprobe(fu, hd)
        return [(fu, hd)], du or s.get('dur') or 0, ac or 'aac', ch
    f = DLF.replace('bv*', 'bv*' + NOPROTO).replace('+ba', '+ba' + NOPROTO).replace('/b[', '/b' + NOPROTO + '[')
    cmd = [sys.executable, '-m', 'yt_dlp', '--no-playlist', '--no-warnings', '-J', '-f', f, '-S', DLS, s['url']]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120, stdin=subprocess.DEVNULL, env=_ytdlp_env(),
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired: raise _SansDirect('yt-dlp trop lent')
    if r.returncode != 0:
        err = next((x for x in reversed(r.stderr.splitlines()) if 'ERROR' in x), '')
        if re.search(r'DRM', err, re.I): raise RuntimeError('vidéo protégée (DRM) : lecture sur la télé seulement')
        raise _SansDirect(err[:200] or 'yt-dlp -J')
    d = json.loads(r.stdout); F = d.get('requested_formats') or [d]
    if any(x.get('protocol') not in ('https', 'http', 'm3u8', 'm3u8_native') for x in F): raise _SansDirect('protocole ' + ','.join(str(x.get('protocol')) for x in F))
    a = F[-1]      # piste son (2e format) ou format unique ; acodec None = inconnu (Arte) -> réencodé en AAC
    j['lg'] = 'fre' if str(a.get('language') or '').startswith('fr') else ''
    return [(x['url'], x.get('http_headers') or {}) for x in F], float(d.get('duration') or 0), a.get('acodec') or '', int(a.get('audio_channels') or 0)


def _hls_segs(m3u8):
    """[(durée, fichier)] des segments terminés d'une playlist ffmpeg, et fin de flux."""
    try: t = open(m3u8, encoding='utf-8').read()
    except OSError: return [], False
    return [(float(m.group(1)), m.group(2)) for m in re.finditer(r'#EXTINF:([\d.]+),?[^\n]*\n(s\d{5}\.ts)', t)], '#EXT-X-ENDLIST' in t


def _dl_direct(j, s, work):
    """Téléchargement par ffmpeg en HLS (segments TS H.264 + AAC) : la télé peut regarder pendant le téléchargement ;
    à la fin, les segments sont réunis (copie, sans réencodage) en un MP4 « faststart » pour Jellyfin."""
    ff = _ffmpeg()
    if not ff: raise _SansDirect('ffmpeg absent')
    ins, du, ac, ch = _entrees(j, s)
    if j['cancel']: raise InterruptedError('annulé')
    test = bool(os.environ.get('SAVTV_FILMS_DL_TEST'))
    if test: du = min(du or 90, 90)
    j['dur'] = int(du or 0)
    hls = os.path.join(work, 'hls'); os.makedirs(hls, exist_ok=True); pl = os.path.join(hls, 'i.m3u8')
    cmd = [ff, '-hide_banner', '-nostdin', '-nostats', '-loglevel', 'info', '-progress', 'pipe:1']
    for u, hd in ins:
        if u.startswith('http') and '.m3u8' not in u: cmd += ['-reconnect', '1', '-reconnect_on_network_error', '1', '-reconnect_delay_max', '15']
        if hd.get('User-Agent'): cmd += ['-user_agent', hd['User-Agent']]
        hx = ''.join('%s: %s\r\n' % (k, v) for k, v in hd.items() if k.lower() not in ('user-agent', 'accept-encoding'))
        if hx: cmd += ['-headers', hx]
        if test: cmd += ['-readrate', os.environ.get('SAVTV_FILMS_DL_TEST_RATE') or '3']      # banc : 3x le temps réel, progression visible
        cmd += ['-i', u]
    cmd += ['-map', '0:v:0', '-map', ('1' if len(ins) > 1 else '0') + ':a:0?', '-c:v', 'copy']
    # son : AAC stéréo (Tizen 3 et Android lisent le HLS en AAC 2 canaux) ; copie quand c'est déjà le cas
    cmd += ['-c:a', 'copy'] if re.match(r'(aac|mp4a)', ac or '') and 0 < ch <= 2 else ['-c:a', 'aac', '-b:a', '192k', '-ac', '2']
    if test: cmd += ['-t', str(int(du))]
    cmd += ['-f', 'hls', '-hls_time', '6', '-hls_list_size', '0', '-hls_playlist_type', 'event', '-hls_flags', 'temp_file',
            '-hls_segment_filename', os.path.join(hls, 's%05d.ts'), pl]
    log('direct', j['job'], s['src'], ' '.join(c if len(c) < 120 else c[:60] + '…' for c in cmd[1:]))
    j.update(etat='telechargement', msg='Téléchargement depuis ' + s['n'] + '…', hls=hls, direct=1)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace',
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    j['proc'] = p; tail = []
    def err_reader():
        for line in p.stderr:
            line = line.strip(); tail.append(line); del tail[:-30]
            m = re.search(r'Duration: (\d+):(\d\d):(\d\d)\.(\d+)', line)
            if m and not j.get('dur'): j['dur'] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    threading.Thread(target=err_reader, daemon=True).start()
    kv = {}; t0 = time.time(); last = (t0, 0, 0.0); vit = rv = 0.0
    for line in p.stdout:
        if j['cancel']: p.kill(); raise InterruptedError('annulé')
        k, _, v = line.strip().partition('=')
        kv[k] = v
        if k != 'progress': continue
        try: pos = max(0, int(kv.get('out_time_us') or kv.get('out_time_ms') or 0)) / 1e6
        except ValueError: continue
        try: n = sum(e.stat().st_size for e in os.scandir(hls) if e.name.startswith('s'))      # total_size = N/A avec le muxer hls
        except OSError: n = j.get('done') or 0
        now = time.time(); du = j.get('dur') or 0
        segs, _ = _hls_segs(pl)
        j['pos_dl'] = int(sum(x[0] for x in segs)); j['nseg'] = len(segs); j['lisible'] = 1 if j['pos_dl'] >= 12 else 0
        j['done'] = n
        if du and pos > 1:
            j['pct'] = min(99, int(pos * 100 / du)); j['total'] = int(n * du / pos)
        dt = now - last[0]
        if dt >= 1.5:
            a, b = (n - last[1]) / dt, (pos - last[2]) / dt
            vit = a if not vit else vit * .7 + a * .3; rv = b if not rv else rv * .7 + b * .3; last = (now, n, pos)
            j['vit'] = int(vit)
            if du and rv > 0.05 and now - t0 > 4: j['reste'] = int((du - pos) / rv)
    p.wait()
    if j['cancel']: raise InterruptedError('annulé')
    if p.returncode != 0:
        err = next((x for x in reversed(tail) if re.search(r'error|failed|denied|forbidden|refused|not found', x, re.I)), tail[-1] if tail else 'échec')
        if not _hls_segs(pl)[0]: raise _SansDirect('ffmpeg : ' + err[:160])
        raise RuntimeError('téléchargement interrompu : ' + err[:200])
    segs, _ = _hls_segs(pl)
    if not segs: raise _SansDirect('aucun segment')
    j.update(etat='assemblage', msg='Assemblage du fichier final…', pct=100, reste=0, pos_dl=int(sum(x[0] for x in segs)), lisible=1)
    out = os.path.join(work, 'film.mp4')
    r = subprocess.run([ff, '-hide_banner', '-nostdin', '-loglevel', 'error', '-y', '-i', pl, '-map', '0', '-c', 'copy'] + (['-metadata:s:a:0', 'language=' + j['lg']] if j.get('lg') else []) + ['-movflags', '+faststart', out],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=3600, stdin=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if r.returncode != 0 or not os.path.isfile(out): raise RuntimeError('assemblage impossible : ' + (r.stderr.strip().splitlines() or ['?'])[-1][:200])
    return out


def _dl_classique(j, s, work):
    """Téléchargement d'un bloc (yt-dlp ou HTTP) : lisible seulement à la fin."""
    j.update(etat='telechargement', msg='Téléchargement depuis ' + s['n'] + '…', direct=0, lisible=0)
    if s['src'] == 'archive':
        rq = urllib.request.Request(s['url'], headers={'User-Agent': UA})
        if os.environ.get('SAVTV_FILMS_DL_TEST'): rq.add_header('Range', 'bytes=0-25000000')        # banc : 25 Mo seulement
        with urllib.request.urlopen(rq, timeout=30) as r:
            if not (urllib.parse.urlsplit(r.geturl()).hostname or '').endswith('archive.org'): raise ValueError('redirection hors archive.org')
            tot = int(r.headers.get('Content-Length') or s.get('size') or 0); j['total'] = tot; n = 0
            out = os.path.join(work, 'film.mp4'); t0 = time.time()
            with open(out, 'wb') as f:
                while True:
                    if j['cancel']: raise InterruptedError('annulé')
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b); n += len(b); j['done'] = n
                    if tot: j['pct'] = int(n * 100 / tot)
                    if os.environ.get('SAVTV_FILMS_DL_TEST'): time.sleep(0.4)      # banc : progression visible
                    el = time.time() - t0
                    if el > 1:
                        j['vit'] = int(n / el)
                        if tot and n: j['reste'] = int((tot - n) / max(1, j['vit']))
        return out
    out = os.path.join(work, 'film.%(ext)s')
    cmd = [sys.executable, '-m', 'yt_dlp', '--no-playlist', '--newline', '--no-colors', '--no-part', '-N', '4',
           # H.264 (lu sans conversion par la télé) en 1080p au plus, son français d'abord
           '-f', DLF, '-S', DLS, '--merge-output-format', 'mp4', '-o', out,
           '--progress-template', 'download:SAVTV %(progress.downloaded_bytes)s %(progress.total_bytes)s %(progress.total_bytes_estimate)s %(progress.speed)s %(info.format_id)s']
    ff = _ffmpeg()
    if ff: cmd += ['--ffmpeg-location', ff]
    if os.environ.get('SAVTV_FILMS_DL_TEST'): cmd += ['--download-sections', '*0:00-0:40', '--limit-rate', '300K']     # banc : 40 s seulement
    cmd.append(s['url'])
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace',
                         env=_ytdlp_env(), creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    j['proc'] = p; tail = []; parts = {}
    for line in p.stdout:
        if j['cancel']: p.kill(); raise InterruptedError('annulé')
        line = line.strip()
        if line.startswith('SAVTV '):
            z = line.split(' ')
            def num(v):
                try: return float(v)
                except ValueError: return 0.0
            parts[z[5] if len(z) > 5 else '?'] = (num(z[1]), num(z[2]) or num(z[3]))
            done = sum(a for a, b in parts.values()); tot = sum(b for a, b in parts.values())
            j['done'] = int(done); j['total'] = int(tot); j['pct'] = min(99, int(done * 100 / tot)) if tot else 0
            if num(z[4]):
                j['vit'] = int(num(z[4]))
                if tot > done: j['reste'] = int((tot - done) / j['vit'])
        else:
            tail.append(line); del tail[:-12]
            if '[Merger]' in line or 'Merging formats' in line: j.update(etat='assemblage', msg='Assemblage image + son…', reste=0)
    p.wait()
    if p.returncode != 0:
        err = next((x for x in reversed(tail) if 'ERROR' in x), tail[-1] if tail else 'échec')
        if re.search(r'DRM', err, re.I): err = 'vidéo protégée (DRM) : lecture sur la télé seulement'
        raise RuntimeError(err[:240])
    outs = [os.path.join(work, f) for f in os.listdir(work) if f.startswith('film.') and f.lower().endswith(VIDEO_EXT)]
    if not outs: raise RuntimeError('aucun fichier vidéo produit')
    return max(outs, key=os.path.getsize)


def _dl_run(j, s, fi, folder, final, lib):
    work = os.path.join(TMPD, j['job']); os.makedirs(work, exist_ok=True); part = final + '.partiel'; garder = False
    try:
        try: out = _dl_direct(j, s, work)
        except _SansDirect as e:
            log('téléchargement sans lecture directe', j['id'], str(e)[:200])
            shutil.rmtree(os.path.join(work, 'hls'), ignore_errors=True); j.pop('hls', None)
            j.update(done=0, total=0, pct=0, vit=0, reste=0, pos_dl=0, nseg=0)
            out = _dl_classique(j, s, work)
        garder = bool(j.get('hls'))
        if not out.lower().endswith('.mp4'):
            final = os.path.splitext(final)[0] + os.path.splitext(out)[1].lower(); part = final + '.partiel'
        if os.path.getsize(out) < 200_000: raise RuntimeError('fichier reçu trop petit')
        j.update(etat='copie', msg='Rangement dans la vidéothèque…', pct=100, reste=0)
        os.makedirs(folder, exist_ok=True); shutil.move(out, part)
        finish_into_lib(j, fi, folder, final, lib, part)
    except Exception as e:
        garder = False
        try:
            if os.path.exists(part): os.remove(part)
            if os.path.isdir(folder) and not os.listdir(folder): os.rmdir(folder)
        except OSError: pass
        j.update(etat='annule' if isinstance(e, InterruptedError) else 'erreur', msg=_err_lisible(e), fin=time.time(), lisible=0); log('téléchargement', j['id'], repr(e)[:240])
    finally:
        j.pop('proc', None)
        if garder:      # la télé peut encore lire les segments le temps de passer à Jellyfin
            threading.Timer(900, lambda: (shutil.rmtree(work, ignore_errors=True), j.update(lisible=0), j.pop('hls', None))).start()
        else:
            shutil.rmtree(work, ignore_errors=True)


def _err_lisible(e):
    """Message d'erreur compréhensible (PC et télé)."""
    if isinstance(e, InterruptedError): return 'annulé'
    t = str(e); c = getattr(e, 'code', 0) if isinstance(e, urllib.error.HTTPError) else 0
    m = re.search(r'(?:HTTP error|Server returned|HTTP Error) ?(\d{3})', t, re.I)
    c = c or (int(m.group(1)) if m else 0)
    if c in (404, 410): return 'Film introuvable chez la source (lien retiré). Essaie une autre source.'
    if c in (401, 403, 451): return 'La source refuse le téléchargement (accès réservé ou pays). Essaie une autre source.'
    if c == 429: return 'La source limite les téléchargements : réessaie dans quelques minutes.'
    if c >= 500: return 'La source est indisponible pour le moment (erreur %d) : réessaie plus tard.' % c
    if isinstance(e, (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError)) or re.search(r'timed out|getaddrinfo|connection (refused|reset)', t, re.I):
        return 'Connexion impossible à la source : vérifie Internet puis réessaie.'
    if getattr(e, 'errno', 0) == 28 or 'No space left' in t: return 'Disque plein : libère de la place puis réessaie.'
    return t[:240] or 'échec'


def tv_dl():
    """Téléchargements pour la télé (via le relais) : en cours, ou finis depuis moins de 10 min."""
    L = []
    for j in sorted(JOBS.values(), key=lambda x: -x['debut']):
        if j['kind'] != 'dl' or (j['fin'] and (time.time() - j['fin'] > 600 or j['etat'] == 'annule')): continue
        d = {k: j.get(k) for k in ('job', 'id', 't', 'y', 'poster', 'bd', 'etat', 'pct', 'reste', 'vit', 'done', 'total', 'dur', 'pos_dl', 'nseg', 'lisible', 'jid', 'src', 'fin', 'debut', 'direct')}
        d['etape'] = etape(j); d['msg'] = j['msg'] if j['etat'] == 'erreur' else ''; d['lisible'] = 1 if j.get('lisible') and j.get('hls') else 0
        L.append(d)
    return {'L': L[:12], 't': int(time.time())}


def flux(h, job, name):
    """Lecture pendant le téléchargement : playlist HLS « VOD » des segments déjà prêts (la télé la recharge pour avancer),
    et les segments TS eux-mêmes."""
    j = JOBS.get(job or '')
    if not j or not j.get('hls'): return h.send(404)
    if name == 'i.m3u8':
        segs, fin = _hls_segs(os.path.join(j['hls'], 'i.m3u8'))
        if not segs: return h.send(404)
        td = max(int(x[0] + 0.999) for x in segs)
        t = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:%d' % td, '#EXT-X-MEDIA-SEQUENCE:0', '#EXT-X-PLAYLIST-TYPE:VOD']
        for d, f in segs: t += ['#EXTINF:%.6f,' % d, f]
        t.append('#EXT-X-ENDLIST')
        return h.send(200, '\n'.join(t) + '\n', 'application/vnd.apple.mpegurl')
    if not re.fullmatch(r's\d{5}\.ts', name or ''): return h.send(404)
    fp = os.path.join(j['hls'], name)
    if not os.path.isfile(fp): return h.send(404)
    return h.send(200, open(fp, 'rb').read(), 'video/mp2t', 'max-age=3600')


# ---------------------------------------------------------------- télé : appairage et lecture (télécommande du relais)
def tv_tok(): return (st_load().get('tv') or {}).get('tok') or ''
def tv_cible(): return st_load().get('cible') or {}
PCH = {'X-SavTV-PC': '1'}


def tv_liste():
    d = relais_get('/remote/pc/tvs', 8, PCH)
    return {'ok': 1 if d.get('ok') else 0, 'tvs': d.get('tvs') or [], 'cible': tv_cible().get('id', ''), 'err': '' if d.get('ok') else 'Le relais Sav TV ne répond pas.'}


def tv_choisir(id_, nom=''):
    if not re.fullmatch(r'[A-Za-z0-9]{6,32}', id_ or ''): raise ValueError('id')
    with SL: s = st_load(); s['cible'] = {'id': id_, 'nom': (nom or '')[:60]}; st_save(s)
    log('télé choisie', id_, nom); return {'ok': 1}


def tv_etat():
    c = tv_cible()
    if c.get('id'):
        x = next((t for t in tv_liste()['tvs'] if t['id'] == c['id']), None)
        return {'paired': 1, 'cible': 1, 'nom': c.get('nom', ''), 'ecoute': bool(x and x.get('ecoute'))}
    tok = tv_tok()
    if not tok: return {'paired': 0}
    d = relais_get('/remote/api/etat', 5, {'X-Remote-Token': tok})
    if d.get('http') == 401:
        with SL: s = st_load(); s['tv'] = {}; st_save(s)
        return {'paired': 0, 'err': 'La télé a oublié ce PC : associe-le de nouveau.'}
    return {'paired': 1, 'nom': (st_load().get('tv') or {}).get('nom', ''), 'ecoute': bool(d.get('tv')), 'err': d.get('err', '') if not d.get('ok') else ''}


def tv_cmd(cmd):
    c = tv_cible()
    if c.get('id'):
        return relais_get('/remote/pc/cmd?' + urllib.parse.urlencode({'tv': c['id'], 'c': json.dumps(cmd, ensure_ascii=False)}), 8, PCH)
    tok = tv_tok()
    if not tok: return {'ok': 0, 'err': 'Associe d\'abord la télé (code à 4 chiffres).', 'pair': 1}
    return relais_get('/remote/api/cmd?' + urllib.parse.urlencode({'c': json.dumps(cmd, ensure_ascii=False)}), 8, {'X-Remote-Token': tok})


JFK = ('id', 't', 'ty', 'y', 'g', 'min', 'nep', 'img', 'th', 'bd', 'pct', 'pos')


def _jf_cmd(jid):
    x = JFM.card(JFM.jget('/Items/%s?userId=%s&Fields=%s' % (jid, JFM.uid(), JFM.FIELDS), timeout=10))
    return x, {'t': 'jf', 'x': {kk: x[kk] for kk in JFK if isinstance(x.get(kk), (str, int, float)) and len(str(x[kk])) <= 300}, 'p': 1}


def _src_cmd(s, it, title):
    x = {kk: it[kk] for kk in it if isinstance(it[kk], (str, int, float)) and len(str(it[kk])) <= 600}
    r = tv_cmd({'t': 'src', 's': s, 'x': x})
    if r.get('ok'): r['mode'] = 'lecture' if s == 'pluto' else 'fiche'; return r
    if r.get('http') != 400: return r
    r = tv_cmd({'t': 'search', 'q': (title or '')[:80]})      # repli (télé sans le crochet « src ») : la télé cherche le titre
    r['mode'] = 'recherche'; r['src'] = 'Recherche Sav TV'; return r


def tv_lire(id_, src='', s=0, e=0, k=0, jid='', pluto=''):
    """Lire maintenant sur la télé : Jellyfin d'abord (lecture directe), sinon source gratuite de Sav TV."""
    if jid:
        if not re.fullmatch(r'[0-9a-f]{32}', jid): raise ValueError('id')
        x, cmd = _jf_cmd(jid); r = tv_cmd(cmd); r['mode'] = 'lecture' if x.get('ty') != 'Series' else 'fiche'; r['src'] = 'Ma vidéothèque'; return r
    if pluto:
        it = json.loads(pluto)
        if not isinstance(it, dict) or not re.fullmatch(r'[0-9a-f]{24}', str(it.get('id', ''))): raise ValueError('id')
        r = _src_cmd('pluto', it, it.get('t', '')); r.setdefault('src', 'Pluto TV'); return r
    if not CAT.ID_RE.match(id_ or ''): raise ValueError('id')
    d = CAT.fiche(id_); W = d.get('where') or {}
    if src != 'free' and W.get('jf'):
        jid = W['jf']['jid']
        if d['ty'] == 't':
            eps = CAT.season(id_, s)['eps'] if s else []
            ep = next((x for x in eps if x['n'] == e and x.get('jf')), None)
            if s and e and not ep: return {'ok': 0, 'err': 'Cet épisode n\'est pas dans la vidéothèque.'}
            if ep: jid = ep['jf']['jid']
        x, cmd = _jf_cmd(jid)
        r = tv_cmd(cmd); r['mode'] = 'lecture' if x.get('ty') != 'Series' else 'fiche'; r['src'] = 'Ma vidéothèque'; return r
    F = W.get('free') or []
    f = F[k] if 0 <= k < len(F) else (F[0] if F else None)
    if f:
        r = _src_cmd(f['k'], f.get('it') or {}, d['t']); r.setdefault('src', f.get('n')); return r
    r = tv_cmd({'t': 'search', 'q': d['t'][:80]})      # repli : la télé cherche le titre (toutes ses sources)
    r['mode'] = 'recherche'; r['src'] = 'Recherche Sav TV'; return r


def resolve(t, y, ty):
    """Titre (Pluto TV…) -> fiche du catalogue : même titre normalisé, même type, année à ±1."""
    if not t: return {}
    nt = CAT.norm(t)
    for x in CAT.search(t).get('res', []):
        if x['id'][0] != (ty if ty in ('m', 't') else 'm') or CAT.norm(x['t']) != nt: continue
        if y and x.get('y') and str(y).isdigit() and x['y'].isdigit() and abs(int(x['y']) - int(y)) > 1: continue
        return {'id': x['id']}
    return {}


# ---------------------------------------------------------------- images (cache disque, redimensionnées)
def img_resized(u, w, h, mode):
    from PIL import Image, ImageFile
    ImageFile.LOAD_TRUNCATED_IMAGES = True      # quelques affiches Pluto arrivent tronquées de 2 octets
    w = max(16, min(1920, w)); h = max(16, min(1080, h)); mode = mode if mode in ('contain', 'cover', 'w') else 'cover'
    k = hashlib.sha1(('%s|%d|%d|%s' % (u, w, h, mode)).encode()).hexdigest()[:24]
    fp = os.path.join(IMGC, k + ('.png' if mode == 'contain' else '.jpg'))
    if os.path.exists(fp): return fp
    raw = JFM.img_bytes(u) if (u.startswith('jf:') and JFM) else get_img(u)
    im = Image.open(io.BytesIO(raw))
    if mode == 'contain':
        im = im.convert('RGBA'); im.thumbnail((w, h), Image.LANCZOS)
    elif mode == 'w':
        im = im.convert('RGB'); im.thumbnail((w, 10000), Image.LANCZOS)
    else:
        im = im.convert('RGB'); r = max(w / im.width, h / im.height)
        im = im.resize((max(w, int(round(im.width * r))), max(h, int(round(im.height * r)))), Image.LANCZOS)
        l, t = (im.width - w) // 2, (im.height - h) // 2; im = im.crop((l, t, l + w, t + h))
    tmp = fp + '.%d.tmp' % threading.get_ident()
    if mode == 'contain': im.save(tmp, 'PNG', optimize=True)
    else: im.save(tmp, 'JPEG', quality=86, progressive=True)
    os.replace(tmp, fp); return fp


# ---------------------------------------------------------------- HTTP
LAST = {'ping': time.time()}
MIME = {'.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml',
        '.png': 'image/png', '.ico': 'image/x-icon', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.json': 'application/json'}


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'SavTVFilms/' + VERSION

    def log_message(self, *a): pass

    def send(self, code, body=b'', ctype='text/plain; charset=utf-8', cache=None):
        if isinstance(body, str): body = body.encode()
        try:
            self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', cache or 'no-store'); self.send_header('X-Content-Type-Options', 'nosniff')
            if ctype.startswith('text/html'):
                self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                 "frame-src https://www.youtube-nocookie.com; connect-src 'self'; script-src 'self'")
            self.end_headers()
            if self.command != 'HEAD': self.wfile.write(body)
        except (ConnectionError, OSError): pass

    def js(self, d, code=200): return self.send(code, json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode(), 'application/json')

    def _host_ok(self):
        h = (self.headers.get('Host') or '').lower()
        return h in ('127.0.0.1:%d' % PORT, 'localhost:%d' % PORT)

    def _api_ok(self):   # requête de l'appli (en-tête ajouté par fetch) : un site web ne peut pas l'envoyer sans CORS
        return self.headers.get('X-SavTV') == '1'

    def do_HEAD(self): return self.do_GET()

    def do_GET(self):
        if not self._host_ok(): return self.send(403, 'hôte refusé')
        path = self.path.split('?', 1)[0]; qs = urllib.parse.parse_qs(self.path.split('?', 1)[1] if '?' in self.path else '')
        a = lambda k, d='': (qs.get(k) or [d])[0]
        p = [x for x in path.split('/') if x]
        try:
            if not p or p == ['index.html']:
                return self.send(200, open(os.path.join(WEB, 'index.html'), 'rb').read(), MIME['.html'])
            if p[0] == 'web' and len(p) == 2 and re.fullmatch(r'[\w.-]{1,60}', p[1]):
                fp = os.path.join(WEB, p[1]); ext = os.path.splitext(fp)[1]
                if ext in MIME and os.path.isfile(fp): return self.send(200, open(fp, 'rb').read(), MIME[ext], 'no-cache')
                return self.send(404)
            if p == ['favicon.ico']:
                fp = os.path.join(HERE, 'savtv_films.ico')
                return self.send(200, open(fp, 'rb').read(), MIME['.ico'], 'max-age=86400') if os.path.isfile(fp) else self.send(404)
            if p == ['img']:
                u = a('u')
                if not (img_allowed(u) or (u.startswith('jf:') and JFM and JFM.img_ok(u))): return self.send(400)
                fp = img_resized(u, int(a('w', '342') or 342), int(a('h', '513') or 513), a('m', 'cover'))
                return self.send(200, open(fp, 'rb').read(), 'image/png' if fp.endswith('.png') else 'image/jpeg', 'max-age=604800')
            if p == ['cat', 'logo']:
                fp = CAT.logo_png(a('u'), int(a('w', '600') or 600), int(a('h', '180') or 180))
                return self.send(200, open(fp, 'rb').read(), 'image/png', 'max-age=604800')
            if not self._api_ok(): return self.send(403, 'appli seulement')
            if not path.startswith(('/api/tv/dl.json', '/api/tv/flux/')): LAST['ping'] = time.time()      # la télé (via le relais) ne garde pas l'appli ouverte
            if p[0] == 'cat' and R.cat and (p[1:2] in (['liste'], ['abos'], ['liste.json'], ['abos.json'])):
                # catalogue installé au relais : Ma liste et les abonnements passent par lui (un seul écrivain de catalogue.json)
                d = relais_get(self.path, 10)
                if isinstance(d, (list, dict)) and not (isinstance(d, dict) and d.get('http')): return self.js(d)
            if p[0] == 'cat':
                if CAT.B['jf']['t'] == 0 and not CAT.B['jf']['busy'] and p[1:2] in (['home.json'], ['t'], ['liste.json']): CAT._jf_index(block=True)   # film ajouté : vidéothèque à jour
                return CAT.handle(self, p[1:])
            if p[0] == 'api': return self.api(p[1:], a)
            return self.send(404)
        except ValueError as e: return self.js({'ok': 0, 'err': str(e)[:200]}, 400)
        except urllib.error.HTTPError as e: return self.js({'ok': 0, 'err': 'source injoignable (%d)' % e.code}, 502)
        except Exception as e:
            log('GET', self.path[:200], repr(e)[:300]); return self.js({'ok': 0, 'err': 'erreur : ' + str(e)[:160]}, 500)

    def do_POST(self):
        if not self._host_ok() or not self._api_ok(): return self.send(403)
        path = self.path.split('?', 1)[0]; qs = urllib.parse.parse_qs(self.path.split('?', 1)[1] if '?' in self.path else '')
        a = lambda k, d='': (qs.get(k) or [d])[0]
        LAST['ping'] = time.time()
        try:
            if path == '/api/import':
                size = int(self.headers.get('Content-Length') or 0)
                try: j = import_stream(self, a('id'), a('name'), size)
                except ValueError as e:
                    self.close_connection = True; return self.js({'ok': 0, 'err': str(e)[:200]}, 400)
                return self.js({'ok': j['etat'] != 'erreur', 'job': job_pub(j), 'err': j['msg'] if j['etat'] == 'erreur' else ''})
            if path == '/api/dl/ctl':
                n = int(self.headers.get('Content-Length') or 0); bd = json.loads(self.rfile.read(n) or b'{}') if n else {}
                hs = bd.get('hs') if isinstance(bd.get('hs'), list) else [bd.get('h', '')]
                return self.js(_dl_ctl([str(x) for x in hs][:1000], str(bd.get('a', ''))))
            if path == '/api/dl/add2':
                n = int(self.headers.get('Content-Length') or 0); bd = json.loads(self.rfile.read(n) or b'{}') if n else {}
                return self.js(dl_add2(bd if isinstance(bd, dict) else {}))
            if path == '/api/dl/add':
                length = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(length)) if length else {}
                return self.js(relais_post('/dl/add', body))
            if path == '/api/lib/supprimer':
                n = int(self.headers.get('Content-Length') or 0); bd = json.loads(self.rfile.read(n) or b'{}') if n else {}
                try: return self.js(lib_supprimer(str(bd.get('jid', '')), str(bd.get('id', '')), str(bd.get('ty', 'm'))))
                except ValueError as e: return self.js({'ok': 0, 'err': str(e)}, 400)
            if path == '/api/dl/remove':
                length = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(length)) if length else {}
                return self.js(relais_post('/dl/remove', body))
            return self.send(404)
        except Exception as e:
            log('POST', path, repr(e)[:300]); self.close_connection = True; return self.js({'ok': 0, 'err': str(e)[:200]}, 500)

    def api(self, c, a):
        if c == ['dl', 'search']: return self.js(relais_get('/dl/search?' + urllib.parse.urlencode({'q': a('q'), 'type': a('type', 'movie')})))
        if c == ['dl', 'queue']: return self.js(_qbt_queue_direct())
        if c == ['dl', 'notes']:
            sn = int(a('since', '0') or 0) if a('since', '0').isdigit() else 0
            return self.js({'seq': DLN['seq'], 'L': [x for x in DLN['L'] if x['k'] > sn]})
        if c == ['admin']:   # réglages du serveur Sav TV (télés, vidéos, comptes, mises à jour) : fenêtre du PC si présente, sinon navigateur
            w = os.path.join(os.environ['SAVTV_DATA'], 'pc', 'savtv_window.py')
            if os.path.isfile(w):
                py = sys.executable; pw = os.path.join(os.path.dirname(py), 'pythonw.exe')
                subprocess.Popen([pw if os.path.isfile(pw) else py, w], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            else:
                import webbrowser; webbrowser.open(RELAIS + '/admin')
            return self.js({'ok': 1})
        if c == ['etat']:
            lib = movie_lib()
            return self.js({'v': VERSION, 'cle': bool(CAT.tmdb_key()), 'jf': {'ok': bool(lib), 'err': JB['err'], 'n': len(CAT.B['jf'].get('L') or []),
                            'lib': lib and {'n': lib['n'], 'path': lib['path'], 'ok': lib['ok'], 'free': shutil.disk_usage(lib['path']).free if lib['ok'] else 0}},
                            'relais': {'url': RELAIS, 'ok': R.ok, 'cat': R.cat}, 'tv': tv_etat(), 'jobs': len(jobs_actifs()), 'data': CAT.DATA})
        if c == ['ping']: return self.js({'ok': 1})
        if c == ['lib']:
            CAT._jf_index(block=CAT.B['jf']['t'] == 0 and not CAT.B['jf']['busy']); d = st_load()
            return self.js({'L': CAT.B['jf'].get('L') or [], 'ajouts': d['ajouts'][-50:][::-1], 'lib': movie_lib()})
        if c == ['jobs']: return self.js({'L': [job_pub(j) for j in sorted(JOBS.values(), key=lambda x: -x['debut'])]})
        if c == ['jobs', 'annuler']:
            j = JOBS.get(a('job'))
            if j and not j['fin']:
                j['cancel'] = True
                if j.get('proc'):
                    try: j['proc'].kill()
                    except Exception: pass
            return self.js({'ok': 1})
        if c == ['import', 'verifier']:
            fi, folder, final, lib = prep_import(a('id'), a('name'), int(a('size', '0') or 0))
            return self.js({'ok': 1, 'dest': final, 'nom': os.path.basename(final), 'lib': lib['path']})
        if c == ['import', 'chemin']: return self.js({'ok': 1, 'job': job_pub(import_path(a('id'), a('path')))})
        if c == ['import', 'retirer']: return self.js(undo_ajout(a('job') or a('file')))
        if c == ['dl', 'sources']: return self.js(dl_sources(a('id')))
        if c == ['dl', 'start']: return self.js({'ok': 1, 'job': job_pub(dl_start(a('id'), int(a('i', '-1') or -1)))})
        if c == ['tv', 'dl.json']: return self.js(tv_dl())
        if len(c) == 4 and c[:2] == ['tv', 'flux']: return flux(self, c[2], c[3])
        if c == ['tv', 'etat']: return self.js(tv_etat())
        if c == ['tvs']: return self.js(tv_liste())
        if c == ['tv', 'choisir']: return self.js(tv_choisir(a('id'), a('nom')))
        if c == ['tv', 'montrer']: return self.js(relais_get('/remote/pc/montrer?' + urllib.parse.urlencode({'tv': a('id')}), 8, PCH))
        if c == ['tv', 'nommer']:
            r = relais_get('/remote/pc/nommer?' + urllib.parse.urlencode({'tv': a('id'), 'nom': a('nom')}), 8, PCH)
            if tv_cible().get('id') == a('id'): tv_choisir(a('id'), a('nom'))
            return self.js(r)
        if c == ['tv', 'demande']: return self.js(relais_get('/remote/api/demande', 8))
        if c == ['tv', 'appairer']:
            d = relais_get('/remote/api/appairer?' + urllib.parse.urlencode({'code': a('code'), 'nom': 'PC · ' + (socket.gethostname()[:24] or 'Films')}), 8)
            if d.get('ok') and d.get('jeton'):
                with SL: s = st_load(); s['tv'] = {'tok': d['jeton'], 'nom': d.get('nom', ''), 't': int(time.time())}; st_save(s)
                return self.js({'ok': 1, 'nom': d.get('nom', '')})
            return self.js({'ok': 0, 'err': d.get('err') or 'appairage refusé', 'reste': d.get('reste')})
        if c == ['tv', 'oublier']:
            if tv_tok(): relais_get('/remote/api/oublier', 5, {'X-Remote-Token': tv_tok()})
            with SL: s = st_load(); s['tv'] = {}; s['cible'] = {}; st_save(s)
            return self.js({'ok': 1})
        if c == ['tv', 'lire']:
            return self.js(tv_lire(a('id'), a('src'), int(a('s', '0') or 0), int(a('e', '0') or 0), int(a('k', '0') or 0), a('jid'), a('pluto')))
        if c == ['resolve']: return self.js(resolve(a('t'), a('y'), a('ty', 'm')))
        return self.send(404)


class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = False


def serve():
    srv = Srv(('127.0.0.1', PORT), H)
    log('serveur', VERSION, 'port', PORT, 'données', CAT.DATA, 'relais', RELAIS, 'jf', bool(JFM))
    threading.Thread(target=R.refresh, daemon=True).start(); threading.Thread(target=jf_libs, daemon=True).start()
    def idle():
        while True:
            time.sleep(30)
            R.refresh()
            if os.environ.get('SAVTV_FILMS_KEEP') != '1' and time.time() - LAST['ping'] > 900 and not jobs_actifs():
                log('arrêt : aucune fenêtre depuis 15 min'); os._exit(0)
    threading.Thread(target=idle, daemon=True).start()
    srv.serve_forever()


def alive(timeout=1.5):
    try:
        rq = urllib.request.Request('http://127.0.0.1:%d/api/ping' % PORT, headers={'X-SavTV': '1'})
        with urllib.request.urlopen(rq, timeout=timeout) as r: return r.status == 200
    except Exception: return False


def check():
    k = CAT.tmdb_key(); L = jf_libs(force=True); R.refresh(force=True)
    print('clé TMDB :', 'oui (' + CAT.B['ksrc'] + ')' if k else 'NON')
    print('jf.py :', JFM.__file__ if JFM else 'ABSENT')
    for l in L: print('bibliothèque', l['n'], l['type'], l['cpath'], '->', l['path'], 'OK' if l['ok'] else 'INTROUVABLE')
    print('relais', RELAIS, ':', 'OK' if R.ok else 'injoignable', '; données :', CAT.DATA, '; état :', STATEF)
    return bool(k and L)


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--check' in a: sys.exit(0 if check() else 1)
    if 'serve' in a: serve()
    else:
        import lanceur
        lanceur.main()
