"""Sav TV - Téléchargements (Radarr + Sonarr) : catalogue, ajout, file d'attente, état.
Routes :
  GET  /dl/search?q=&type=movie|serie    lookup TMDB / TVDB
  GET  /dl/list                           films+séries suivis (état hasFile, monitored)
  GET  /dl/queue                          file active (en cours de téléchargement)
  POST /dl/add    {type,id,title}         ajouter à Radarr ou Sonarr
  POST /dl/remove {type,rid}             retirer de la surveillance (deleteFiles=false)
"""
import json, os, threading, time, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
KEYSF = os.path.join(ROOT, 'dl_keys.json')
_CFG = {'d': None, 't': 0}
_LOCK = threading.Lock()

def _cfg():
    with _LOCK:
        if not _CFG['d'] or time.time() - _CFG['t'] > 60:
            try: _CFG['d'] = json.load(open(KEYSF, encoding='utf-8')); _CFG['t'] = time.time()
            except Exception: pass
    return _CFG['d'] or {}

def _req(svc, path, method='GET', body=None):
    """Appel API Radarr v3 ou Sonarr v3."""
    c = _cfg().get(svc)
    if not c: return None
    url = c['url'] + '/api/v3/' + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
          headers={'X-Api-Key': c['key'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        return {'_err': e.code, '_msg': e.read().decode('utf-8', 'replace')[:400]}
    except Exception as e:
        return {'_err': str(e)}

# ---------- helpers ----------

def _search_movies(q):
    res = _req('radarr', 'movie/lookup?term=' + urllib.request.quote(q))
    if not res or isinstance(res, dict): return []
    out = []
    for m in res[:12]:
        out.append({
            'type': 'movie',
            'id': m.get('tmdbId'),
            'title': m.get('title', ''),
            'year': m.get('year'),
            'overview': (m.get('overview') or '')[:200],
            'img': m.get('remotePoster') or m.get('images', [{}])[0].get('remoteUrl', ''),
            'rid': m.get('id'),          # None si pas encore dans Radarr
            'has_file': m.get('hasFile', False),
            'monitored': m.get('monitored', False),
            'status': m.get('status', ''),
        })
    return out

def _search_series(q):
    res = _req('sonarr', 'series/lookup?term=' + urllib.request.quote(q))
    if not res or isinstance(res, dict): return []
    out = []
    for s in res[:12]:
        out.append({
            'type': 'serie',
            'id': s.get('tvdbId'),
            'title': s.get('title', ''),
            'year': s.get('year'),
            'overview': (s.get('overview') or '')[:200],
            'img': s.get('remotePoster') or (s.get('images') or [{}])[0].get('remoteUrl', ''),
            'rid': s.get('id'),
            'has_file': (s.get('statistics') or {}).get('episodeFileCount', 0) > 0,
            'monitored': s.get('monitored', False),
            'status': s.get('status', ''),
        })
    return out

def _list_movies():
    res = _req('radarr', 'movie')
    if not res or isinstance(res, dict): return []
    out = []
    for m in sorted(res, key=lambda x: x.get('added', ''), reverse=True)[:60]:
        st = 'ok' if m.get('hasFile') else ('dl' if m.get('monitored') else 'paused')
        out.append({
            'type': 'movie', 'rid': m['id'], 'id': m.get('tmdbId'),
            'title': m.get('title', ''), 'year': m.get('year'),
            'img': m.get('remotePoster') or '',
            'st': st,
        })
    return out

def _list_series():
    res = _req('sonarr', 'series')
    if not res or isinstance(res, dict): return []
    out = []
    for s in sorted(res, key=lambda x: x.get('added', ''), reverse=True)[:60]:
        stat = s.get('statistics') or {}
        ep_total = stat.get('totalEpisodeCount', 0)
        ep_have = stat.get('episodeFileCount', 0)
        st = 'ok' if ep_have == ep_total and ep_total > 0 else ('dl' if s.get('monitored') else 'paused')
        out.append({
            'type': 'serie', 'rid': s['id'], 'id': s.get('tvdbId'),
            'title': s.get('title', ''), 'year': s.get('year'),
            'img': s.get('remotePoster') or '',
            'st': st, 'ep': '%d/%d ép.' % (ep_have, ep_total),
        })
    return out

def _qbt_session():
    """Session qBittorrent avec cookie de login."""
    import http.cookiejar, urllib.parse
    c = _cfg().get('qbittorrent', {})
    if not c: return None
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    try:
        data = urllib.parse.urlencode({'username': c.get('user',''), 'password': c.get('pass','')}).encode()
        opener.open(c['url'] + '/api/v2/auth/login', data, timeout=6)
        return opener, c['url']
    except Exception:
        return None

def _queue():
    out = []
    # 1. qBittorrent (source de vérité pour la progression)
    qbt = _qbt_session()
    if qbt:
        opener, base = qbt
        try:
            r = opener.open(base + '/api/v2/torrents/info?filter=downloading', timeout=8)
            torrents = json.loads(r.read())
            for t in torrents:
                state = t.get('state', '')
                if 'download' not in state.lower() and t.get('dlspeed', 0) == 0: continue
                pct = int(t.get('progress', 0) * 100)
                speed = t.get('dlspeed', 0)
                eta_s = t.get('eta', 0)
                if eta_s and eta_s < 864000:
                    h, m = divmod(eta_s // 60, 60)
                    eta = ('%dh%02d' % (h, m)) if h else ('%d min' % m)
                else:
                    eta = ''
                out.append({
                    'type': 'torrent',
                    'title': t.get('name', '?'),
                    'pct': pct,
                    'status': 'téléchargement',
                    'speed_kb': speed // 1024,
                    'eta': eta,
                    'size_mb': int(t.get('total_size', 0) / 1e6),
                })
        except Exception:
            pass
    # 2. Radarr / Sonarr queue (fallback si qbt ne retourne rien)
    if not out:
        for svc, label in (('radarr', 'movie'), ('sonarr', 'serie')):
            res = _req(svc, 'queue?pageSize=20&includeUnknownMovieItems=false')
            if not res or isinstance(res, dict): continue
            for item in (res.get('records') or []):
                title = (item.get('movie') or item.get('series') or {}).get('title', item.get('title', '?'))
                size = item.get('size', 0); left = item.get('sizeleft', 0)
                pct = int((size - left) * 100 / size) if size else 0
                out.append({'type': label, 'title': title, 'pct': pct,
                            'status': item.get('status', ''), 'eta': (item.get('estimatedCompletionTime') or '')[:16],
                            'size_mb': int(size / 1e6), 'speed_kb': 0})
    return out

def _add_movie(tmdb_id, title=''):
    cfg = _cfg().get('radarr', {})
    # Chercher d'abord si déjà dans Radarr
    existing = _req('radarr', 'movie?tmdbId=%d' % tmdb_id)
    if existing and not isinstance(existing, dict) and len(existing) > 0:
        m = existing[0]
        if not m.get('monitored'):
            _req('radarr', 'movie/%d' % m['id'], 'PUT', dict(m, monitored=True))
        # Lancer la recherche immédiatement
        _req('radarr', 'command', 'POST', {'name': 'MoviesSearch', 'movieIds': [m['id']]})
        return {'ok': True, 'rid': m['id'], 'existed': True}
    # Lookup pour récupérer toutes les métadonnées
    results = _req('radarr', 'movie/lookup?term=tmdb:%d' % tmdb_id)
    if not results or isinstance(results, dict) or not results:
        return {'ok': False, 'err': 'film introuvable dans TMDB'}
    m = results[0]
    m['qualityProfileId'] = cfg.get('profile', 4)
    m['rootFolderPath'] = cfg.get('root', '/media/movies')
    m['monitored'] = True
    m['addOptions'] = {'searchForMovie': True}
    res = _req('radarr', 'movie', 'POST', m)
    if res and isinstance(res, dict) and 'id' in res:
        return {'ok': True, 'rid': res['id']}
    return {'ok': False, 'err': (res or {}).get('_msg', str(res))[:200]}

def _add_serie(tmdb_id, title=''):
    cfg = _cfg().get('sonarr', {})
    # 1. Déjà dans Sonarr ?
    all_series = _req('sonarr', 'series')
    if all_series and not isinstance(all_series, dict):
        for s in all_series:
            if s.get('tmdbId') == tmdb_id or (title and s.get('title', '').lower() == title.lower()):
                if not s.get('monitored'):
                    _req('sonarr', 'series/%d' % s['id'], 'PUT', dict(s, monitored=True))
                _req('sonarr', 'command', 'POST', {'name': 'SeriesSearch', 'seriesId': s['id']})
                return {'ok': True, 'rid': s['id'], 'existed': True}
    # 2. Lookup par tvdb:<id> puis par titre
    results = _req('sonarr', 'series/lookup?term=tvdb:%d' % tmdb_id)
    if not results or isinstance(results, dict) or not results:
        if title:
            results = _req('sonarr', 'series/lookup?term=' + urllib.request.quote(title))
        if not results or isinstance(results, dict) or not results:
            return {'ok': False, 'err': 'série introuvable (%s)' % (title or str(tmdb_id))}
    # Prendre le résultat le plus proche du titre
    if title:
        tl = title.lower()
        results = sorted(results, key=lambda x: 0 if x.get('title','').lower()==tl else 1)
    s = results[0]
    s['qualityProfileId'] = cfg.get('profile', 4)
    s['rootFolderPath'] = cfg.get('root', '/media/tv')
    s['monitored'] = True
    s['seasonFolder'] = True
    s['addOptions'] = {'searchForMissingEpisodes': True, 'monitor': 'all'}
    res = _req('sonarr', 'series', 'POST', s)
    if res and isinstance(res, dict) and 'id' in res:
        return {'ok': True, 'rid': res['id']}
    return {'ok': False, 'err': (res or {}).get('_msg', str(res))[:200]}

def _remove(type_, rid):
    if type_ == 'movie':
        res = _req('radarr', 'movie/%d?deleteFiles=false&addImportExclusion=false' % rid, 'DELETE')
    else:
        res = _req('sonarr', 'series/%d?deleteFiles=false&addImportListExclusion=false' % rid, 'DELETE')
    return {'ok': res is not None and not (isinstance(res, dict) and '_err' in res)}

# ---------- handle (GET) ----------

def handle(handler, p):
    qs = {}
    if '?' in handler.path:
        import urllib.parse
        qs = urllib.parse.parse_qs(handler.path.split('?', 1)[1])

    def send(obj): handler.send(200, json.dumps(obj, ensure_ascii=False).encode(), 'application/json')

    path = '/'.join(p)

    if path == 'search':
        q = (qs.get('q', [''])[0])[:80].strip()
        typ = qs.get('type', ['movie'])[0]
        if not q: return send([])
        if typ == 'serie': return send(_search_series(q))
        if typ == 'both':
            return send({'movies': _search_movies(q), 'series': _search_series(q)})
        return send(_search_movies(q))

    if path == 'list':
        return send({'movies': _list_movies(), 'series': _list_series()})

    if path == 'queue':
        return send(_queue())

    handler.send(404)

# ---------- handle_post (POST) ----------

def handle_post(handler, p):
    path = '/'.join(p)
    try:
        length = int(handler.headers.get('Content-Length', 0))
        body = json.loads(handler.rfile.read(length)) if length else {}
    except Exception:
        body = {}
    def send(obj): handler.send(200, json.dumps(obj, ensure_ascii=False).encode(), 'application/json')

    if path == 'add':
        typ = body.get('type', 'movie')
        tid = body.get('id')
        title = body.get('title', '')
        if not tid: return send({'ok': False, 'err': 'id manquant'})
        if typ == 'serie': return send(_add_serie(int(tid), title))
        return send(_add_movie(int(tid), title))

    if path == 'remove':
        typ = body.get('type', 'movie')
        rid = body.get('rid')
        if not rid: return send({'ok': False, 'err': 'rid manquant'})
        return send(_remove(typ, int(rid)))

    handler.send(404)
