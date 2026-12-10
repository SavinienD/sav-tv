"""Sav TV — Jellyfin (conteneur Docker « jellyfin », 127.0.0.1:8096) servi à la télé à travers le relais.
Routes /jf/... en lecture seule (+ remontée de la progression de lecture à Jellyfin). Les clés restent ici :
jellyfin_key.json (non versionné) n'est jamais envoyé à la télé ; les URL de Jellyfin sont nettoyées de tout ApiKey.
  jf/home.json                     rangées : reprendre, récents, films, séries
  jf/item/<id>.json                fiche (film, série + saisons, épisode)
  jf/episodes/<serie>.json?s=<id>  épisodes d'une saison
  jf/play/<id>.json?t=&sub=&hls=   décision de lecture (directe si H.264<=1080p + AAC en MP4, sinon HLS H.264+AAC)
  jf/v/<id>/...                    flux proxifié (stream.mp4 avec Range, master/main.m3u8, hls1/main/N.ts)
  jf/sub/<id>/<ms>/<i>.json        sous-titres texte -> [[début, fin, texte], ...]
  jf/prog?ev=start|progress|stop&id=&ms=&ps=&pos=&pause=&m=   progression -> /Sessions/Playing
Images : u=jf:<id>/<Primary|Backdrop|Thumb|Logo>/<tag> dans la route /img du relais (img_ok / img_bytes)."""
import hashlib, hmac, json, math, os, re, sys, threading, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
CFGF = os.path.join(ROOT, 'jellyfin_key.json')
def _cfgf():
    """jellyfin_key.json : dossier de données (SAVTV_DATA, appli PC : survit aux mises à jour de tv-relais) puis à côté de jf.py."""
    d = os.environ.get('SAVTV_DATA')
    if d and os.path.exists(os.path.join(d, 'jellyfin_key.json')): return os.path.join(d, 'jellyfin_key.json')
    return CFGF
_C = {'m': 0, 'c': None}
_CACHE = {}
_LOCK = threading.Lock()
_CL = threading.Lock()   # _CACHE : partagé par les threads du relais
HEX = re.compile(r'^[0-9a-f]{32}$')
IMG_RE = re.compile(r'^jf:([0-9a-f]{32})/(Primary|Backdrop|Thumb|Logo)(?:/([0-9a-f]{1,40}))?$')
VPATH = re.compile(r'^([0-9a-f]{32}|[0-9a-f-]{36})/(master\.m3u8|main\.m3u8|stream\.(?:mp4|m4v)|hls1/main/-?\d{1,6}\.(?:ts|mp4))$')
TOKQ = re.compile(r'(?i)(^|[?&])tok=[^&\s#]*&?')   # jeton de l'appli (mode serveur public) : jamais transmis à Jellyfin
KEYQ = re.compile(r'(?i)(^|[?&])(api_?key|ApiKey)=[^&\s#]*&?')   # ^ : clé en tête d'une chaîne de requête sans « ? » (TranscodingUrl, proxy)
LANGS = {'fre': 'Français', 'fra': 'Français', 'fr': 'Français', 'eng': 'Anglais', 'en': 'Anglais', 'spa': 'Espagnol', 'ger': 'Allemand', 'deu': 'Allemand', 'ita': 'Italien', 'jpn': 'Japonais', 'por': 'Portugais'}
PROFILE = {
    'Name': 'SavTV Tizen 3', 'MaxStreamingBitrate': 20000000, 'MaxStaticBitrate': 120000000, 'MusicStreamingTranscodingBitrate': 192000,
    'DirectPlayProfiles': [{'Container': 'mp4,m4v', 'Type': 'Video', 'VideoCodec': 'h264', 'AudioCodec': 'aac,mp3'}],
    'TranscodingProfiles': [{'Container': 'ts', 'Type': 'Video', 'VideoCodec': 'h264', 'AudioCodec': 'aac', 'Protocol': 'hls', 'Context': 'Streaming',
                             'MaxAudioChannels': '2', 'MinSegments': 1, 'BreakOnNonKeyFrames': False}],
    'ContainerProfiles': [],
    'CodecProfiles': [{'Type': 'Video', 'Codec': 'h264', 'Conditions': [
        {'Condition': 'LessThanEqual', 'Property': 'Width', 'Value': '1920', 'IsRequired': False},
        {'Condition': 'LessThanEqual', 'Property': 'Height', 'Value': '1080', 'IsRequired': False},
        {'Condition': 'LessThanEqual', 'Property': 'VideoBitDepth', 'Value': '8', 'IsRequired': False},
        {'Condition': 'LessThanEqual', 'Property': 'VideoLevel', 'Value': '51', 'IsRequired': False},
        {'Condition': 'EqualsAny', 'Property': 'VideoProfile', 'Value': 'high|main|baseline|constrained baseline', 'IsRequired': False},
        {'Condition': 'NotEquals', 'Property': 'IsInterlaced', 'Value': 'true', 'IsRequired': False}]}],
    'SubtitleProfiles': [{'Format': f, 'Method': 'External'} for f in ('vtt', 'srt', 'subrip', 'ass', 'ssa', 'mov_text', 'webvtt')]
                      + [{'Format': f, 'Method': 'Encode'} for f in ('pgssub', 'pgs', 'dvdsub', 'dvbsub', 'vobsub')],
    'ResponseProfiles': [],
}
FIELDS = 'Overview,Genres,MediaSources,ProviderIds,DateCreated,OfficialRating,CommunityRating,ChildCount,RecursiveItemCount'


def log(*a):
    try:
        with open(os.path.join(ROOT, 'relay.log'), 'a', encoding='utf-8') as f: f.write(time.strftime('%m-%d %H:%M:%S ') + 'jf ' + ' '.join(map(str, a)) + '\n')
    except OSError: pass


def cfg():
    f = _cfgf()
    try: m = (f, os.path.getmtime(f))
    except OSError: return None
    if m != _C['m']:
        try: _C['c'] = json.load(open(f, encoding='utf-8')); _C['m'] = m
        except Exception: return None
    return _C['c']


def _auth(user=False):
    c = cfg()
    tok = c.get('user_token') if user and c.get('user_token') else c['api_key']
    return 'MediaBrowser Client="SavTV", Device="Sav TV", DeviceId="%s", Version="1.0", Token="%s"' % (c.get('device_id', 'savtv-relais'), tok)


def _req(path, body=None, method=None, user=False, timeout=15, hdrs=None):
    c = cfg()
    if not c: raise RuntimeError('jellyfin_key.json absent')
    data = json.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(c['url'] + path, data=data, method=method or ('POST' if data is not None else 'GET'))
    rq.add_header('Authorization', _auth(user))
    if data is not None: rq.add_header('Content-Type', 'application/json')
    for k, v in (hdrs or {}).items(): rq.add_header(k, v)
    return urllib.request.urlopen(rq, timeout=timeout)


def jget(path, user=False, timeout=15):
    with _req(path, user=user, timeout=timeout) as r:
        b = r.read()
        return json.loads(b) if b else None


def jpost(path, body, user=True, timeout=20):
    with _req(path, body=body, user=user, timeout=timeout) as r:
        b = r.read()
        return json.loads(b) if b and b[:1] in b'[{' else None


def cached(k, ttl, fn):
    now = time.time(); v = _CACHE.get(k)
    if v and now - v[0] < ttl: return v[1]
    d = fn()
    with _CL:
        _CACHE[k] = (now, d)
        if len(_CACHE) > 300:
            for kk in sorted(list(_CACHE), key=lambda x: (_CACHE.get(x) or (0,))[0])[:100]: _CACHE.pop(kk, None)
    return d


def bust():
    with _CL:
        for k in [k for k in list(_CACHE) if k.startswith(('home', 'item', 'eps'))]: _CACHE.pop(k, None)


def uid(): return cfg()['user_id']


# ---------- mise en forme ----------
def _im(iid, typ, tag): return 'jf:%s/%s/%s' % (iid, typ, tag) if iid and tag else ''


def _epoch(s):
    if not s: return None
    try: return int(time.mktime(time.strptime(s[:19], '%Y-%m-%dT%H:%M:%S')) - time.timezone)
    except Exception: return None


def card(x):
    """Élément Jellyfin -> carte compacte pour la télé."""
    t = x.get('Type'); it = x.get('ImageTags') or {}; ud = x.get('UserData') or {}; iid = x['Id']
    run = (x.get('RunTimeTicks') or 0) / 1e7; pos = (ud.get('PlaybackPositionTicks') or 0) / 1e7
    d = {'id': iid, 'ty': t, 't': x.get('Name', ''), 'y': x.get('ProductionYear'), 'd': x.get('Overview') or '',
         'min': int(round(run / 60)) if run else 0, 'g': ', '.join((x.get('Genres') or [])[:3]), 'pos': int(pos),
         'pct': int(min(100, pos * 100 / run)) if run and pos else 0, 'pl': bool(ud.get('Played')),
         'r': x.get('OfficialRating') or '', 'note': round(x['CommunityRating'], 1) if x.get('CommunityRating') else None,
         'lp': _epoch(ud.get('LastPlayedDate'))}
    bdt = x.get('BackdropImageTags') or []
    d['img'] = _im(iid, 'Primary', it.get('Primary'))
    d['bd'] = _im(iid, 'Backdrop', bdt[0]) if bdt else (_im(x.get('ParentBackdropItemId'), 'Backdrop', (x.get('ParentBackdropImageTags') or [None])[0]))
    d['th'] = _im(iid, 'Thumb', it.get('Thumb')) or _im(x.get('ParentThumbItemId'), 'Thumb', x.get('ParentThumbImageTag'))
    d['logo'] = _im(iid, 'Logo', it.get('Logo')) or _im(x.get('ParentLogoItemId'), 'Logo', x.get('ParentLogoImageTag'))
    if t == 'Episode':
        d['ser'] = x.get('SeriesName', ''); d['sid'] = x.get('SeriesId'); d['sn'] = x.get('ParentIndexNumber'); d['en'] = x.get('IndexNumber')
        d['se'] = ('S%d · É%d' % (d['sn'] or 0, d['en'] or 0)) if d['en'] is not None else ''
        d['still'] = d['img']; d['img'] = _im(x.get('SeriesId'), 'Primary', x.get('SeriesPrimaryImageTag')) or d['img']
    if t == 'Series':
        d['nep'] = x.get('RecursiveItemCount') or 0; d['unp'] = ud.get('UnplayedItemCount') or 0
        d['end'] = x.get('EndDate', '')[:4] if x.get('Status') == 'Ended' and x.get('EndDate') else ''
    if t == 'Season': d['sn'] = x.get('IndexNumber'); d['sid'] = x.get('SeriesId')
    return {k: v for k, v in d.items() if v not in ('', None)}


def _items(path):
    j = jget(path); L = j.get('Items', j) if isinstance(j, dict) else j
    return [card(x) for x in (L or [])]


def home():
    u = uid(); f = '&Fields=' + FIELDS + '&EnableImageTypes=Primary,Backdrop,Thumb,Logo&ImageTypeLimit=1'
    Q = {'resume': '/UserItems/Resume?userId=%s&Limit=20&MediaTypes=Video%s' % (u, f),
         'next': '/Shows/NextUp?userId=%s&Limit=12&EnableResumable=false%s' % (u, f),
         'latest': '/Items/Latest?userId=%s&Limit=24&IncludeItemTypes=Movie,Episode,Video&GroupItems=true%s' % (u, f),
         'movies': '/Items?userId=%s&Recursive=true&IncludeItemTypes=Movie,Video&SortBy=DateCreated,SortName&SortOrder=Descending&Limit=300%s' % (u, f),
         'series': '/Items?userId=%s&Recursive=true&IncludeItemTypes=Series&SortBy=DateCreated,SortName&SortOrder=Descending&Limit=300%s' % (u, f)}
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(5) as ex:
        fut = {k: ex.submit(_items, q) for k, q in Q.items()}
        R = {}
        for k, fu in fut.items():
            try: R[k] = fu.result()
            except Exception as e:
                if k != 'next': raise
                R[k] = []
    resume = R['resume']; seen = set(x.get('sid') for x in resume if x.get('sid'))
    resume += [x for x in R['next'] if x.get('sid') not in seen]
    return {'ok': 1, 'resume': resume, 'latest': R['latest'], 'movies': R['movies'], 'series': R['series'], 't': int(time.time())}


def _tech(ms):
    v = next((s for s in ms.get('MediaStreams', []) if s.get('Type') == 'Video'), None)
    a = next((s for s in ms.get('MediaStreams', []) if s.get('Type') == 'Audio' and s.get('IsDefault')), None) or next((s for s in ms.get('MediaStreams', []) if s.get('Type') == 'Audio'), None)
    out = []
    if v:
        h = v.get('Height') or 0; w = v.get('Width') or 0
        out.append('4K' if w >= 3200 else '1080p' if w >= 1800 or h >= 1000 else '720p' if w >= 1200 or h >= 700 else 'SD')
    if a:
        ch = a.get('Channels') or 2; out.append({1: 'Mono', 2: 'Stéréo', 6: '5.1', 8: '7.1'}.get(ch, '%d canaux' % ch))
    return out


def _subs(ms):
    L = []
    for s in ms.get('MediaStreams', []):
        if s.get('Type') != 'Subtitle': continue
        lg = (s.get('Language') or '').lower()
        L.append({'i': s['Index'], 'lg': lg, 'l': LANGS.get(lg, s.get('DisplayTitle') or lg or 'Inconnu') + (' (forcés)' if s.get('IsForced') else '') + (' (SME)' if s.get('IsHearingImpaired') else ''),
                  'txt': bool(s.get('IsTextSubtitleStream')), 'forced': bool(s.get('IsForced'))})
    return L


def _lgeq(a, b):
    """Même langue (codes ISO 639-1/639-2 mélangés : fre/fra/fr, eng/en, ger/deu/de...)."""
    N = {'fre': 'fr', 'fra': 'fr', 'eng': 'en', 'spa': 'es', 'ger': 'de', 'deu': 'de', 'ita': 'it', 'jpn': 'ja', 'por': 'pt', 'dut': 'nl', 'nld': 'nl', 'chi': 'zh', 'zho': 'zh', 'kor': 'ko', 'rus': 'ru', 'ara': 'ar'}
    a = (a or '').lower(); b = (b or '').lower()
    return bool(a and b) and N.get(a, a) == N.get(b, b)


def _auds(ms):
    """Pistes audio pour le panneau « Audio et sous-titres » du lecteur (lecteur.js)."""
    L = []
    for s in ms.get('MediaStreams', []):
        if s.get('Type') != 'Audio': continue
        lg = (s.get('Language') or '').lower(); ch = s.get('Channels') or 2
        L.append({'i': s['Index'], 'lg': lg, 'l': LANGS.get(lg, s.get('DisplayTitle') or lg or 'Inconnue'), 'ch': {1: 'Mono', 2: 'Stéréo', 6: '5.1', 8: '7.1'}.get(ch, '%d canaux' % ch),
                  't': (s.get('Title') or '')[:40], 'def': bool(s.get('IsDefault'))})
    return L


def item(iid):
    u = uid(); x = jget('/Items/%s?userId=%s&Fields=%s,People,Studios,Taglines' % (iid, u, FIELDS))
    d = card(x)
    ppl = x.get('People') or []
    d['dir'] = ', '.join(p['Name'] for p in ppl if p.get('Type') == 'Director')[:80]
    d['cast'] = ', '.join([p['Name'] for p in ppl if p.get('Type') == 'Actor'][:4])
    if x.get('Taglines'): d['tag'] = x['Taglines'][0]
    if d['ty'] in ('Movie', 'Episode', 'Video'):
        ms = (x.get('MediaSources') or [{}])[0]; d['tech'] = _tech(ms); d['subs'] = _subs(ms); d['ms'] = ms.get('Id')
        a = [s for s in ms.get('MediaStreams', []) if s.get('Type') == 'Audio']
        d['alang'] = (next((s for s in a if s.get('IsDefault')), a[0] if a else {}) or {}).get('Language') or ''
    if d['ty'] == 'Series':
        d['seasons'] = [card(s) for s in (jget('/Shows/%s/Seasons?userId=%s&Fields=ChildCount' % (iid, u)) or {}).get('Items', [])]
        try: nx = _items('/Shows/NextUp?userId=%s&SeriesId=%s&Limit=1&EnableResumable=true&Fields=%s' % (u, iid, FIELDS))
        except Exception: nx = []
        d['next'] = nx[0] if nx else None
    return d


def episodes(sid, season=None):
    q = '/Shows/%s/Episodes?userId=%s&Fields=%s' % (sid, uid(), FIELDS) + ('&seasonId=%s' % season if season else '')
    return _items(q)


def play(iid, t=0, sub='fr', hls=False, aud=''):
    """Décision de lecture pour Tizen 3.0 : directe si compatible, sinon HLS transcodé H.264 + AAC <= 1080p."""
    u = uid(); c = cfg()
    body = {'DeviceProfile': PROFILE, 'MaxStreamingBitrate': 20000000, 'StartTimeTicks': int(t * 1e7), 'EnableDirectPlay': not hls, 'EnableDirectStream': not hls,
            'EnableTranscoding': True, 'AllowVideoStreamCopy': True, 'AllowAudioStreamCopy': True, 'AutoOpenLiveStream': False}
    pi = jpost('/Items/%s/PlaybackInfo?userId=%s' % (iid, u), body)
    ms = pi['MediaSources'][0]; subs = _subs(ms)
    a = [s for s in ms.get('MediaStreams', []) if s.get('Type') == 'Audio']
    alang = ((next((s for s in a if s.get('IsDefault')), a[0] if a else {}) or {}).get('Language') or '').lower()
    auds = _auds(ms); adef = next((s['i'] for s in auds if s['def']), auds[0]['i'] if auds else None); ai = None
    if re.fullmatch(r'\d{1,3}', aud or ''): ai = next((s['i'] for s in auds if str(s['i']) == aud), None)
    elif re.fullmatch(r'[a-z]{2,3}', aud or ''): ai = next((s['i'] for s in auds if _lgeq(s['lg'], aud)), None)
    aforce = ai is not None and ai != adef   # autre piste que celle par défaut : lecture directe impossible (MP4 statique) -> flux HLS
    if aforce:
        alang = next(s['lg'] for s in auds if s['i'] == ai)
        body.update({'AudioStreamIndex': ai, 'EnableDirectPlay': False})
        pi = jpost('/Items/%s/PlaybackInfo?userId=%s' % (iid, u), body); ms = pi['MediaSources'][0]
    else: ai = adef
    pick = None
    if sub == 'fr':
        fr = [s for s in subs if s['lg'] in ('fre', 'fra', 'fr')]
        if alang in ('fre', 'fra', 'fr'): fr = [s for s in fr if s['forced']]
        fr.sort(key=lambda s: (not s['txt'], 'SME' in s['l']))
        pick = fr[0] if fr else None
    elif sub not in ('none', '', None):
        pick = next((s for s in subs if str(s['i']) == str(sub)), None)
        if pick is None and re.fullmatch(r'[a-z]{2,3}', sub):   # langue préférée (ex. eng) choisie dans le lecteur
            L_ = sorted([s for s in subs if _lgeq(s['lg'], sub) and not s['forced']], key=lambda s: (not s['txt'], 'SME' in s['l']))
            pick = L_[0] if L_ else None
    burn = bool(pick and not pick['txt'])
    if burn:  # sous-titres image (PGS...) : incrustés par Jellyfin -> transcodage obligatoire
        body.update({'SubtitleStreamIndex': pick['i'], 'EnableDirectPlay': False, 'EnableDirectStream': False})
        pi = jpost('/Items/%s/PlaybackInfo?userId=%s' % (iid, u), body); ms = pi['MediaSources'][0]
    psid = pi.get('PlaySessionId'); dev = c.get('device_id', 'savtv-relais')
    if ms.get('SupportsDirectPlay') and not hls and not burn and not aforce:
        url = 'jf/v/%s/stream.%s?Static=true&MediaSourceId=%s&DeviceId=%s&PlaySessionId=%s&Tag=%s' % (iid, 'mp4', ms['Id'], dev, psid, ms.get('ETag') or '')
        meth = 'DirectPlay'
    else:
        tu = ms.get('TranscodingUrl') or ''
        m = re.match(r'^/videos/([0-9a-f-]{32,36})/master\.m3u8\?(.*)$', tu, re.I)
        if not m: raise RuntimeError('pas d\'URL de transcodage')
        q = KEYQ.sub(r'\1', m.group(2)).rstrip('&')
        url = 'jf/v/%s/master.m3u8?%s' % (m.group(1).replace('-', ''), q)
        meth = 'Transcode'
    out = {'id': iid, 'url': url, 'm': meth, 'ps': psid, 'ms': ms['Id'], 'dur': int((ms.get('RunTimeTicks') or 0) / 1e7), 't': int(t),
           'subs': subs, 'sub': pick['i'] if pick else -1, 'burn': burn, 'alang': alang, 'auds': auds, 'aud': ai}
    if pick and pick['txt']: out['subu'] = 'jf/sub/%s/%s/%d.json' % (iid, ms['Id'], pick['i'])
    log('play', iid, meth, 'sub', out['sub'], 'burn' if burn else '', 't', int(t))
    return out


def _ts(s):
    p = s.strip().replace(',', '.').split(':')
    p = [float(x) for x in p]
    return p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]


def subs_json(iid, ms, idx):
    with _req('/Videos/%s/%s/Subtitles/%d/0/Stream.vtt' % (iid, ms, idx), timeout=30) as r: vtt = r.read().decode('utf-8', 'replace')
    out = []
    for blk in re.split(r'\r?\n\r?\n', vtt):
        lines = blk.strip().splitlines()
        for i, l in enumerate(lines):
            if '-->' in l:
                a, b = l.split('-->')[:2]
                txt = '\n'.join(re.sub(r'<[^>]+>|\{\\[^}]*\}', '', x).strip() for x in lines[i + 1:]).strip()
                if txt:
                    try: out.append([round(_ts(a), 3), round(_ts(b.split()[0]), 3), txt])
                    except Exception: pass
                break
    return out


def prog(q):
    ev = q.get('ev', [''])[0]; iid = q.get('id', [''])[0]; ms = q.get('ms', [''])[0]; ps = q.get('ps', [''])[0]
    if ev not in ('start', 'progress', 'stop') or not HEX.match(iid) or (ms and not HEX.match(ms)) or (ps and not HEX.match(ps)): return {'ok': 0}
    try: pos = max(0.0, float(q.get('pos', ['0'])[0] or 0))
    except ValueError: return {'ok': 0}
    if not math.isfinite(pos): return {'ok': 0}
    body = {'ItemId': iid, 'MediaSourceId': ms or iid, 'PlaySessionId': ps or None, 'PositionTicks': int(pos * 1e7), 'IsPaused': q.get('pause', ['0'])[0] == '1',
            'IsMuted': False, 'CanSeek': True, 'PlayMethod': 'DirectPlay' if q.get('m', [''])[0] == 'DirectPlay' else 'Transcode'}
    sub = q.get('sub', [''])[0]
    if re.fullmatch(r'-?\d{1,3}', sub or ''): body['SubtitleStreamIndex'] = int(sub)
    path = {'start': '/Sessions/Playing', 'progress': '/Sessions/Playing/Progress', 'stop': '/Sessions/Playing/Stopped'}[ev]
    if ev == 'progress': body['EventName'] = 'timeupdate'
    jpost(path, body, user=True)
    if ev == 'stop':
        bust()
        if ps:
            try: _req('/Videos/ActiveEncodings?deviceId=%s&playSessionId=%s' % (cfg().get('device_id', ''), ps), method='DELETE', user=True, timeout=5).close()
            except Exception: pass
    return {'ok': 1}


# ---------- images (route /img du relais) ----------
def img_ok(u): return IMG_RE.match(u or '') is not None


def img_bytes(u):
    m = IMG_RE.match(u)
    if not m: raise ValueError('image jf invalide')
    q = 'quality=90&maxWidth=1920' + ('&tag=' + m.group(3) if m.group(3) else '')
    with _req('/Items/%s/Images/%s?%s' % (m.group(1), m.group(2), q), timeout=20) as r:
        b = r.read(12_000_001)
        if len(b) > 12_000_000: raise ValueError('image trop grosse')
        return b


# ---------- proxy des flux ----------
def _tok_ok(h, query):
    """Jeton reçu en ?tok= s'il est EXACTEMENT celui du relais (mode jeton), encodé pour une URL ; sinon ''."""
    t = (urllib.parse.parse_qs(query or '').get('tok') or [''])[0]
    if not t: return ''
    g = getattr(getattr(type(h), 'do_GET', None), '__globals__', None) or vars(sys.modules.get(type(h).__module__) or sys)  # espace du relais (même importé sans nom)
    app = g.get('APP_TOKEN', '') or os.environ.get('SAVTV_TOKEN', '')
    if not app or not hmac.compare_digest(hashlib.sha256(t.encode()).digest(), hashlib.sha256(app.encode()).digest()): return ''
    return urllib.parse.quote(t, safe='')


def _addtok(txt, t):
    """Ajoute tok= à chaque URI d'une playlist HLS (lignes d'URL et attributs URI=\"...\") : la télé ne l'envoie pas d'elle-même."""
    if not t: return txt
    one = lambda u: u + ('&' if '?' in u else '?') + 'tok=' + t
    out = []
    for l in txt.splitlines():
        s = l.strip()
        if s and not s.startswith('#'): l = one(s)
        elif s.startswith('#') and 'URI="' in s: l = re.sub(r'URI="([^"]*)"', lambda m_: 'URI="%s"' % one(m_.group(1)), l)
        out.append(l)
    return '\n'.join(out) + '\n'


def proxy(h, rest, query):
    m = VPATH.match(rest)
    if not m: return h.send(404)
    q = TOKQ.sub(r'\1', KEYQ.sub(r'\1', query or '')).rstrip('&?')
    hd = {}
    if h.headers.get('Range'): hd['Range'] = h.headers['Range']
    try: r = _req('/videos/%s/%s%s' % (m.group(1), m.group(2), ('?' + q) if q else ''), user=True, timeout=120, hdrs=hd)
    except urllib.error.HTTPError as e: r = e
    except Exception as e: log('proxy err', rest[:60], e); return h.send(502)
    try:
        code = getattr(r, 'status', None) or r.code
        ct = r.headers.get('Content-Type') or 'application/octet-stream'
        if rest.endswith('.m3u8'):
            b = _addtok(KEYQ.sub(r'\1', r.read().decode('utf-8', 'replace')), _tok_ok(h, query)).encode()
            return h.send(code, b, 'application/vnd.apple.mpegurl')
        h.send_response(code)
        for k in ('Content-Type', 'Content-Length', 'Content-Range', 'Accept-Ranges', 'Last-Modified', 'ETag'):
            if r.headers.get(k): h.send_header(k, r.headers[k])
        h.send_header('Access-Control-Allow-Origin', '*'); h.send_header('Cache-Control', 'no-cache'); h.end_headers()
        if h.command == 'HEAD': return
        while True:
            b = r.read(262144)
            if not b: break
            h.wfile.write(b)
    except (ConnectionError, OSError): pass
    finally:
        try: r.close()
        except Exception: pass


def _json(h, d, code=200): return h.send(code, json.dumps(d, ensure_ascii=False).encode(), 'application/json')


_MT = os.path.getmtime(os.path.abspath(__file__))


def _fresh():
    """Si jf.py a changé sur le disque, le recharge dans le même module (le relais garde sa référence JFM)."""
    try:
        if os.path.getmtime(os.path.abspath(__file__)) != _MT:
            import importlib, sys
            m = importlib.reload(sys.modules[__name__]); log('rechargé'); return m
    except Exception as e: log('rechargement impossible', repr(e)[:120])
    return None


def handle(h, p):
    """Appelé par relay.py pour /jf/... (p = segments après 'jf')."""
    m = _fresh()
    if m is not None: return m.handle(h, p)
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    try:
        if not cfg(): return _json(h, {'ok': 0, 'err': 'jellyfin non configuré'}, 503)
        if p == ['home.json']: return _json(h, cached('home', 15, home))
        if len(p) == 2 and p[0] == 'item' and HEX.match(p[1][:-5]) and p[1].endswith('.json'):
            return _json(h, cached('item' + p[1], 10, lambda: item(p[1][:-5])))
        if len(p) == 2 and p[0] == 'episodes' and p[1].endswith('.json') and HEX.match(p[1][:-5]):
            s = qs.get('s', [''])[0]; s = s if HEX.match(s) else None
            return _json(h, cached('eps%s%s' % (p[1], s), 10, lambda: episodes(p[1][:-5], s)))
        if len(p) == 2 and p[0] == 'play' and p[1].endswith('.json') and HEX.match(p[1][:-5]):
            t = float(qs.get('t', ['0'])[0] or 0); sub = qs.get('sub', ['fr'])[0][:6]
            if not math.isfinite(t): return _json(h, {'ok': 0, 'err': 't invalide'}, 400)
            r = play(p[1][:-5], max(0, t), sub, qs.get('hls', ['0'])[0] == '1', qs.get('aud', [''])[0][:3]); log('lecture demandée par', h.client_address[0]); return _json(h, r)
        if len(p) == 4 and p[0] == 'sub' and HEX.match(p[1]) and HEX.match(p[2]) and re.fullmatch(r'\d{1,3}\.json', p[3]):
            return _json(h, cached('sub' + '/'.join(p[1:]), 3600, lambda: subs_json(p[1], p[2], int(p[3][:-5]))))
        if p == ['prog']: return _json(h, prog(qs))
        if len(p) >= 3 and p[0] == 'v': return proxy(h, '/'.join(p[1:]), h.path.split('?', 1)[1] if '?' in h.path else '')
        return h.send(404)
    except urllib.error.HTTPError as e:
        log('http', e.code, '/'.join(p)[:80]); return _json(h, {'ok': 0, 'err': 'jellyfin %d' % e.code}, 502)
    except Exception as e:
        log('err', '/'.join(p)[:80], repr(e)[:200]); return _json(h, {'ok': 0, 'err': str(e)[:160]}, 502)
