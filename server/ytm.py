"""ytm.py : « YouTube Music » de Sav TV (routes /yt/m/*, montées par ytv.handle). Innertube music.youtube.com (client WEB_REMIX), sans compte.
  home.json                     accueil : classements, top artistes, nouveautés (albums, clips), humeurs, sélections
  search.json?q=                meilleur résultat + Titres / Artistes / Albums / Playlists / Clips
  suggest.json?q=               suggestions de recherche
  artist.json?id=UC…            artiste : titres populaires, albums, singles et EP, clips, similaires, playlists ; lecture aléatoire, mix
  album.json?id=MPREb_…         album : en-tête + titres
  playlist.json?id=PL…|VL…|OLAK…|RD…   playlist : en-tête + titres (150 max)
  radio.json?v=<vidéo>[&list=]  mix / radio (file d'attente sans fin : 50 titres, puis suite via c=)
  mood.json?p=<params>&t=       humeur / genre : playlists
Lecture : comme YouTube (/yt/warm, /tw/y_<hex>/start, /yt/hls). Même cadence et mêmes caches que ytv (1 requête / 0,4 s)."""
import json, re, threading, time, urllib.parse
import ytv as Y

CFG = {'cv': '1.20261206.14.00', 'vd': '', 't': 0}
def _cfg():
    if CFG['vd'] and time.time() - CFG['t'] < 2 * 3600: return CFG
    try:
        s = Y._http('https://music.youtube.com/sw.js_data').decode('utf-8', 'replace')
        m = re.search(r'"(1\.\d{8}\.\d\d\.\d\d)"', s); v = re.search(r'"(Cg[A-Za-z0-9_%=-]{20,})"', s)
        if m: CFG['cv'] = m.group(1)
        if v: CFG['vd'] = v.group(1)
        CFG['t'] = time.time()
    except Exception as e: Y.log('ytm cfg', e); CFG['t'] = time.time() - 1.5 * 3600
    return CFG
def it(ep, body, retry=1):
    c = _cfg(); b = {'context': {'client': {'clientName': 'WEB_REMIX', 'clientVersion': c['cv'], 'hl': 'fr', 'gl': 'FR', 'visitorData': c['vd']}}}; b.update(body)
    hd = {'Content-Type': 'application/json', 'Origin': 'https://music.youtube.com', 'X-Youtube-Client-Name': '67', 'X-Youtube-Client-Version': c['cv']}
    if c['vd']: hd['X-Goog-Visitor-Id'] = c['vd']
    try: return json.loads(Y._http('https://music.youtube.com/youtubei/v1/%s?prettyPrint=false' % ep, json.dumps(b).encode(), hd))
    except Exception:
        if retry: CFG['t'] = 0; time.sleep(1); return it(ep, body, retry - 1)
        raise
walk, tx, memo = Y.walk, Y.tx, Y.memo
VID = re.compile(r'[A-Za-z0-9_-]{11}'); UCID = re.compile(r'UC[A-Za-z0-9_-]{22}'); ALB = re.compile(r'MPREb_[A-Za-z0-9_-]{5,40}')
PLID = re.compile(r'(VL)?((PL|OLAK5uy_|RD|LM|UU|FL|OL|VM)[A-Za-z0-9_-]{2,80}|LM)')  # LM = titres « J'aime » du compte (ytc.py)
TYPES = {'Titre': 't', 'Song': 't', 'Vidéo': 'v', 'Video': 'v', 'Album': 'al', 'Single': 'al', 'EP': 'al', 'Artiste': 'ar', 'Artist': 'ar', 'Playlist': 'pl'}

def img(thumbs, size=544):
    T = [t for t in (thumbs or []) if t.get('url')]
    if not T: return ''
    u = max(T, key=lambda t: t.get('width') or 0)['url']
    if u.startswith('//'): u = 'https:' + u
    u = re.sub(r'^https://(lh\d|yt\d)\.googleusercontent\.com/', lambda m: 'https://%s.ggpht.com/' % m.group(1), u)  # hôte accepté par /img
    if re.search(r'=w\d+-h\d+', u): u = re.sub(r'=w\d+-h\d+(-[a-z0-9-]+)?$', '=w%d-h%d-l90-rj' % (size, size), u)
    elif re.search(r'=s\d+', u): u = re.sub(r'=s\d+(-[a-z0-9-]+)?$', '=s%d' % size, u)
    return u
def thumbs_of(o):
    for k in ('musicThumbnailRenderer', 'thumbnail', 'croppedSquareThumbnailRenderer'):
        L = walk(o, 'thumbnails')
        if L: return L[0]
    return []
def secs(d):
    try:
        n = 0
        for p in d.split(':'): n = n * 60 + int(p)
        return n
    except Exception: return 0
def runs(o): return (o or {}).get('runs') or []
def link(r):
    be = (r.get('navigationEndpoint') or {}).get('browseEndpoint') or {}
    pt = walk(be, 'pageType'); return be.get('browseId', ''), (pt[0] if pt else '')
def people(R):
    """runs d'une ligne « Artiste • Album • 3:45 » -> artistes, id du 1er artiste, album, id album, durée, année, vues."""
    A, aid, al, alid, d, y, v = [], '', '', '', '', '', ''
    for r in R:
        t = r.get('text', ''); bid, pt = link(r)
        if t.strip() in ('•', '', 'et', '&', ','): continue
        if pt == 'MUSIC_PAGE_TYPE_ARTIST' or pt == 'MUSIC_PAGE_TYPE_USER_CHANNEL' or UCID.fullmatch(bid or ''):
            A.append(t); aid = aid or bid
        elif pt == 'MUSIC_PAGE_TYPE_ALBUM' or ALB.fullmatch(bid or ''): al, alid = t, bid
        elif re.fullmatch(r'\d+(:\d\d)+', t.strip()): d = t.strip()
        elif re.fullmatch(r'(19|20)\d\d', t.strip()): y = t.strip()
        elif re.search(r'\d.*(vues|lectures|views|plays)', t): v = t.strip()
    return A, aid, al, alid, d, y, v
def track(vid, t, R=None, thumbs=None, d='', extra=None):
    if not VID.fullmatch(vid or '') or not t: return None
    A, aid, al, alid, d2, y, v = people(R or [])
    if not A and R:
        T = [r.get('text', '').strip() for r in R if r.get('text', '').strip() not in ('•', '')]
        T = [t for t in T if t not in TYPES and not re.fullmatch(r'\d+(:\d\d)+|(19|20)\d\d', t) and not re.search(r'\d.*(vues|lectures|views|plays)', t)]
        if T: A = [T[0]]
    x = {'k': 't', 'id': vid, 't': t, 'a': ', '.join(A[:3]), 'aid': aid, 'al': al, 'alid': alid, 'd': d or d2, 's': secs(d or d2), 'v': v, 'img': img(thumbs)}
    if extra: x.update(extra)
    return x
GREY = 'MUSIC_ITEM_RENDERER_DISPLAY_POLICY_GREY_OUT'
def two_row(o):
    """musicTwoRowItemRenderer -> album / playlist / artiste / clip."""
    t = tx(o.get('title')); ne = o.get('navigationEndpoint') or {}; sub = runs(o.get('subtitle')); th = thumbs_of(o.get('thumbnailRenderer'))
    we = ne.get('watchEndpoint')
    if we and VID.fullmatch(we.get('videoId', '')): return track(we['videoId'], t, sub, th, extra=dict({'clip': 1}, **({'np': 1} if o.get('musicItemRendererDisplayPolicy') == GREY else {})))
    bid, pt = (ne.get('browseEndpoint') or {}).get('browseId', ''), (walk(ne, 'pageType') or [''])[0]
    s = tx(o.get('subtitle'))
    if pt == 'MUSIC_PAGE_TYPE_ALBUM' or ALB.fullmatch(bid):
        A, aid, _, _, _, y, _ = people(sub); typ = (sub[0].get('text') if sub and sub[0].get('text') in ('Album', 'Single', 'EP') else 'Album')
        return {'k': 'al', 'id': bid, 't': t, 'a': ', '.join(A[:3]), 'aid': aid, 'y': y or (re.search(r'(19|20)\d\d', s).group(0) if re.search(r'(19|20)\d\d', s) else ''), 'typ': typ, 'img': img(th)}
    if pt == 'MUSIC_PAGE_TYPE_ARTIST' or UCID.fullmatch(bid): return {'k': 'ar', 'id': bid, 't': t, 'sub': s, 'img': img(th)}
    if pt == 'MUSIC_PAGE_TYPE_PLAYLIST' or PLID.fullmatch(bid): return {'k': 'pl', 'id': bid, 't': t, 'a': s, 'img': img(th)}
    return None
def list_item(o):
    """musicResponsiveListItemRenderer -> titre / album / artiste / playlist."""
    cols = [c.get('musicResponsiveListItemFlexColumnRenderer', {}).get('text', {}) for c in o.get('flexColumns', [])]
    t = tx(cols[0]) if cols else ''; sub = runs(cols[1]) if len(cols) > 1 else []
    if len(cols) > 2: sub = sub + [{'text': ' • '}] + runs(cols[2])
    if len(cols) > 3: sub = sub + [{'text': ' • '}] + runs(cols[3])
    fixed = [tx(c.get('musicResponsiveListItemFixedColumnRenderer', {}).get('text')) for c in o.get('fixedColumns', [])]
    th = thumbs_of(o.get('thumbnail')); typ = TYPES.get((sub[0].get('text') if sub else '').strip(), '')
    vid = (walk(o.get('playlistItemData') or {}, 'videoId') or walk(o.get('overlay') or {}, 'videoId') or [''])[0]
    ne = o.get('navigationEndpoint') or {}; bid = (ne.get('browseEndpoint') or {}).get('browseId', ''); pt = (walk(ne, 'pageType') or [''])[0]
    if vid and not bid:
        d = next((f for f in fixed if re.fullmatch(r'\d+(:\d\d)+', f or '')), '')
        x = track(vid, t, sub[2:] if typ in ('t', 'v') else sub, th, d)
        if x and typ == 'v': x['clip'] = 1
        if x and o.get('musicItemRendererDisplayPolicy') == GREY: x['np'] = 1  # réservé à YouTube Music Premium (grisé par YouTube)
        return x
    if pt == 'MUSIC_PAGE_TYPE_ARTIST' or UCID.fullmatch(bid): return {'k': 'ar', 'id': bid, 't': t, 'sub': ' '.join(r.get('text', '') for r in sub[2:] if r.get('text', '').strip() != '•').strip() or tx(cols[1]) if len(cols) > 1 else '', 'img': img(th)}
    if pt == 'MUSIC_PAGE_TYPE_ALBUM' or ALB.fullmatch(bid):
        A, aid, _, _, _, y, _ = people(sub)
        return {'k': 'al', 'id': bid, 't': t, 'a': ', '.join(A[:3]), 'aid': aid, 'y': y, 'typ': typ and sub[0].get('text', 'Album') or 'Album', 'img': img(th)}
    if pt == 'MUSIC_PAGE_TYPE_PLAYLIST' or PLID.fullmatch(bid):
        return {'k': 'pl', 'id': bid, 't': t, 'a': ' '.join(r.get('text', '') for r in sub[2:] if r.get('text', '').strip() != '•').strip(), 'img': img(th)}
    return None
def any_item(o):
    if 'musicTwoRowItemRenderer' in o: return two_row(o['musicTwoRowItemRenderer'])
    if 'musicResponsiveListItemRenderer' in o: return list_item(o['musicResponsiveListItemRenderer'])
    if 'musicNavigationButtonRenderer' in o:
        b = o['musicNavigationButtonRenderer']; be = (b.get('clickCommand') or {}).get('browseEndpoint') or {}
        col = (b.get('solid') or {}).get('leftStripeColor')
        return {'k': 'mood', 'id': be.get('params', ''), 'b': be.get('browseId', ''), 't': tx(b.get('buttonText')), 'col': '#%06x' % (col & 0xffffff) if isinstance(col, int) else ''}
    return None
def shelves(r, keep_empty=False):
    """Toutes les rangées (carrousels + listes) d'une page, dans l'ordre."""
    out = []
    def rec(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ('musicCarouselShelfRenderer', 'musicShelfRenderer', 'gridRenderer', 'musicPlaylistShelfRenderer'):
                    hd = v.get('header') or {}
                    t = tx((walk(hd, 'title') or [{}])[0]) if hd else tx(v.get('title'))
                    more = (walk(hd.get('musicCarouselShelfBasicHeaderRenderer', {}).get('moreContentButton', {}), 'browseId') or walk(v.get('bottomEndpoint', {}), 'browseId') or [''])[0]
                    L = [y for y in (any_item(c) for c in (v.get('contents') or v.get('items') or [])) if y]
                    if L or keep_empty: out.append({'t': t, 'items': L, 'more': more})
                else: rec(v)
        elif isinstance(o, list):
            for v in o: rec(v)
    rec(r); return out

# ---------- pages ----------
def home():
    def f():
        rows = []
        try:
            ch = it('browse', {'browseId': 'FEmusic_charts', 'formData': {'selectedValues': ['FR']}})
            for s in shelves(ch):
                if s['items']: rows.append({'t': {'Classements vidéo': 'Classements France', 'Top des artistes': 'Top des artistes en France'}.get(s['t'], s['t']), 'items': s['items'][:24]})
        except Exception as e: Y.log('ytm charts', e)
        try:
            nw = it('browse', {'browseId': 'FEmusic_new_releases'})
            for s in shelves(nw):
                if s['items'] and s['t']: rows.append({'t': 'Nouveautés · ' + s['t'], 'items': s['items'][:24]})
        except Exception as e: Y.log('ytm new', e)
        try:
            hm = it('browse', {'browseId': 'FEmusic_home'})
            for s in shelves(hm):
                if s['items']: rows.append({'t': s['t'], 'items': s['items'][:20]})
        except Exception as e: Y.log('ytm home', e)
        try:
            md = it('browse', {'browseId': 'FEmusic_moods_and_genres'})
            for s in shelves(md):
                if s['items']: rows.append({'t': s['t'], 'items': s['items'][:30]})
        except Exception as e: Y.log('ytm moods', e)
        return {'t': int(time.time()), 'rows': rows}
    try:  # compte YouTube connecté (ytc.py) : accueil YouTube Music perso (cache, jamais plus de 1,5 s), sinon celui-ci
        import ytc
        if ytc.connected(): return ytc.music_home(lambda: memo(('m', 'home'), 3 * 3600, f))
    except Exception as e: Y.log('ytc mhome', str(e)[:120])
    return memo(('m', 'home'), 3 * 3600, f)
LABEL = {'t': 'Titres', 'ar': 'Artistes', 'al': 'Albums', 'pl': 'Playlists', 'v': 'Clips'}
def search(q):
    def f():
        r = it('search', {'query': q}); top = None
        card = walk(r, 'musicCardShelfRenderer')
        if card:
            c = card[0]; tr = runs(c.get('title')); bid, pt = link(tr[0]) if tr else ('', '')
            th = thumbs_of(c.get('thumbnail')); sub = tx(c.get('subtitle'))
            we = walk(c.get('title'), 'watchEndpoint') or walk(c.get('onTap') or {}, 'watchEndpoint')
            if UCID.fullmatch(bid): top = {'k': 'ar', 'id': bid, 't': tx(c.get('title')), 'sub': sub.split('•', 1)[-1].strip(), 'img': img(th)}
            elif ALB.fullmatch(bid): top = {'k': 'al', 'id': bid, 't': tx(c.get('title')), 'a': sub, 'img': img(th), 'typ': 'Album'}
            elif we and VID.fullmatch(we[0].get('videoId', '')): top = track(we[0]['videoId'], tx(c.get('title')), runs(c.get('subtitle'))[2:], th)
        G = {'t': [], 'ar': [], 'al': [], 'pl': [], 'v': []}; seen = set()
        for o in walk(r, 'musicResponsiveListItemRenderer'):
            y = list_item(o)
            if not y or y['id'] in seen or (top and y['id'] == top['id'] and y['k'] != 't'): continue
            if top and top['k'] == 'ar' and y['k'] == 't' and not y['a']: y['a'], y['aid'] = top['t'], top['id']
            seen.add(y['id']); G['v' if y.get('clip') else y['k']].append(y)
        rows = [{'t': LABEL[k], 'k': k, 'items': G[k][:20]} for k in ('t', 'ar', 'al', 'pl', 'v') if G[k]]
        return {'q': q, 'top': top, 'rows': rows}
    return memo(('m', 's', q.lower()), 1800, f)
def suggest(q):
    def f():
        r = it('music/get_search_suggestions', {'input': q})
        return [tx(s.get('suggestion')) for s in walk(r, 'searchSuggestionRenderer')][:8]
    return memo(('m', 'q', q.lower()), 3600, f)
def artist(cid):
    def f():
        r = it('browse', {'browseId': cid})
        hd = (walk(r, 'musicImmersiveHeaderRenderer') or walk(r, 'musicVisualHeaderRenderer') or [{}])[0]
        pb = walk(hd.get('playButton') or {}, 'watchEndpoint'); rb = walk(hd.get('startRadioButton') or {}, 'watchEndpoint')
        head = {'id': cid, 't': tx(hd.get('title')), 'sub': tx(hd.get('monthlyListenerCount')) or tx((walk(hd, 'subscriberCountText') or [{}])[0]),
                'desc': tx(hd.get('description'))[:400], 'img': img(thumbs_of(hd.get('thumbnail')), 1280).replace('-l90-rj', '-p-l90-rj') if hd else '',
                'sq': img(thumbs_of(hd.get('thumbnail')), 400),
                'shuffle': {'v': pb[0].get('videoId'), 'list': pb[0].get('playlistId')} if pb else None,
                'radio': {'v': rb[0].get('videoId'), 'list': rb[0].get('playlistId')} if rb else None}
        rows = []
        for s in shelves(r):
            t = s['t']
            if t in ('Top des titres', 'Titres', 'Songs'): t = 'Titres populaires'
            rows.append({'t': t, 'items': s['items'], 'more': s['more']})
        return {'head': head, 'rows': rows}
    return memo(('m', 'ar', cid), 3 * 3600, f)
def _tracks(r, art=None, fallback_img=''):
    T = []
    for o in walk(r, 'musicResponsiveListItemRenderer'):
        y = list_item(o)
        if y and y['k'] == 't':
            if art and not y['a']: y['a'], y['aid'] = art.get('a', ''), art.get('aid', '')
            if art and not y['al'] and art.get('al'): y['al'], y['alid'] = art['al'], art.get('alid', '')
            if not y['img']: y['img'] = fallback_img
            T.append(y)
    return T
def album(bid):
    def f():
        r = it('browse', {'browseId': bid})
        hd = (walk(r, 'musicResponsiveHeaderRenderer') or walk(r, 'musicDetailHeaderRenderer') or [{}])[0]
        strap = runs(hd.get('straplineTextOne')); A, aid, _, _, _, _, _ = people(strap or runs(hd.get('subtitle')))
        sub = tx(hd.get('subtitle')); im = img(thumbs_of(hd.get('thumbnail')))
        head = {'id': bid, 't': tx(hd.get('title')), 'a': ', '.join(A) or tx(hd.get('straplineTextOne')), 'aid': aid, 'sub': sub, 'n': tx(hd.get('secondSubtitle')),
                'img': im, 'desc': tx((walk(hd, 'description') or [{}])[0])[:400] if walk(hd, 'description') else ''}
        lst = (walk(r, 'audioPlaylistId') or [''])[0] or next((p for p in walk(r, 'playlistId') if p.startswith('OLAK')), '')
        T = _tracks(r, {'a': head['a'], 'aid': aid, 'al': head['t'], 'alid': bid}, im)
        return {'head': head, 'tracks': T, 'list': lst}
    return memo(('m', 'al', bid), 6 * 3600, f)
def playlist(pid):
    bid = pid if pid.startswith('VL') else 'VL' + pid
    try:  # playlist du compte (privée, « J'aime », mix perso) : lue avec le compte (ytc.py)
        import ytc
        if ytc.is_priv(pid): return ytc.music_playlist(pid)
    except Exception as e: Y.log('ytc mpl', pid, str(e)[:120])
    def f():
        if pid.startswith('RD'): return radio('', pid)
        r = it('browse', {'browseId': bid})
        hd = (walk(r, 'musicResponsiveHeaderRenderer') or walk(r, 'musicEditablePlaylistDetailHeaderRenderer') or walk(r, 'musicDetailHeaderRenderer') or [{}])[0]
        im = img(thumbs_of(hd.get('thumbnail')))
        head = {'id': pid, 't': tx(hd.get('title')), 'a': tx(hd.get('straplineTextOne')) or tx(hd.get('subtitle')), 'sub': tx(hd.get('subtitle')), 'n': tx(hd.get('secondSubtitle')), 'img': im,
                'desc': tx((walk(hd, 'description') or [{}])[0])[:400] if walk(hd, 'description') else ''}
        T = _tracks(r, None, im)
        c = (walk(r, 'continuationCommand') or [{}])[0].get('token') or (walk(r, 'nextContinuationData') or [{}])[0].get('continuation')
        n = 0
        while c and len(T) < 150 and n < 2:
            n += 1
            try:
                r2 = it('browse', {'continuation': c}); T += _tracks(r2, None, im)
                c = (walk(r2, 'continuationCommand') or [{}])[0].get('token') or (walk(r2, 'nextContinuationData') or [{}])[0].get('continuation')
            except Exception as e: Y.log('ytm playlist suite', e); break
        return {'head': head, 'tracks': T[:150], 'list': bid[2:]}
    return memo(('m', 'pl', pid), 3 * 3600, f)
def radio(v='', lst='', c=''):
    try:  # mix perso (Mon mix RDMM, Supermix RDTMAK…) : avec le compte (ytc.py)
        import ytc
        if lst and ytc.is_priv(lst): return ytc.music_radio(v, lst, c)
    except Exception as e: Y.log('ytc radio', lst, str(e)[:120])
    def f():
        body = {'continuation': c} if c else {'enablePersistentPlaylistPanel': True, 'isAudioOnly': True, 'tunerSettingValue': 'AUTOMIX_SETTING_NORMAL'}
        if not c:
            if v: body['videoId'] = v
            body['playlistId'] = lst or ('RDAMVM' + v)
        r = it('next', body); T = []
        for p in walk(r, 'playlistPanelVideoRenderer'):
            x = track(p.get('videoId', ''), tx(p.get('title')), runs(p.get('longBylineText')), (p.get('thumbnail') or {}).get('thumbnails'), tx(p.get('lengthText')))
            if x: T.append(x)
        nc = (walk(r, 'nextRadioContinuationData') or walk(r, 'nextContinuationData') or [{}])[0].get('continuation', '')
        head = {'id': lst or ('RDAMVM' + v), 't': 'Mix', 'a': (T[0]['a'] if T else ''), 'img': T[0]['img'] if T else ''}
        return {'head': head, 'tracks': T, 'c': nc, 'list': body.get('playlistId', lst)}
    return memo(('m', 'rd', v, lst, c), 1800, f)
def mood(params, title=''):
    def f():
        r = it('browse', {'browseId': 'FEmusic_moods_and_genres_category', 'params': params})
        return {'t': title, 'rows': [dict(s, items=s['items'][:30]) for s in shelves(r) if s['items']]}
    return memo(('m', 'mo', params), 6 * 3600, f)

def known_bad(d):
    """Marque np=1 les titres que ytv sait illisibles (cache négatif ytv.BAD : Premium, supprimés…), sans toucher au cache mémoire."""
    B_ = getattr(Y, 'BAD', None)
    if not B_ or not isinstance(d, dict): return d
    now = time.time(); hit = lambda x: isinstance(x, dict) and x.get('k') == 't' and x.get('id') in B_ and now - B_[x['id']][0] < 6 * 3600
    if not any(hit(x) for x in (d.get('tracks') or []) + [y for r in (d.get('rows') or []) for y in r.get('items', [])] + [d.get('top')]): return d
    d = dict(d)
    if d.get('tracks'): d['tracks'] = [dict(x, np=1) if hit(x) else x for x in d['tracks']]
    if d.get('rows'): d['rows'] = [dict(r, items=[dict(x, np=1) if hit(x) else x for x in r.get('items', [])]) for r in d['rows']]
    if hit(d.get('top')): d['top'] = dict(d['top'], np=1)
    return d
def handle(h, p):
    q = Y._q(h); g = lambda k, d='': (q.get(k) or [d])[0]; r = p[0] if p else ''
    _j0 = Y._j; jj = lambda hh, o, code=200: _j0(hh, known_bad(o), code)
    try:
        Y.ACT['t'] = time.time()
        if r == 'home.json': return jj(h, home())
        if r == 'search.json':
            s = g('q').strip()[:100]; return jj(h, search(s) if s else {'q': '', 'top': None, 'rows': []})
        if r == 'suggest.json':
            s = g('q').strip()[:60]; return jj(h, suggest(s) if s else [])
        if r == 'artist.json':
            i = g('id'); return jj(h, artist(i)) if UCID.fullmatch(i) else h.send(400)
        if r == 'album.json':
            i = g('id')
            if ALB.fullmatch(i): return jj(h, album(i))
            return jj(h, playlist(i)) if PLID.fullmatch(i) else h.send(400)
        if r == 'playlist.json':
            i = g('id'); return jj(h, playlist(i)) if PLID.fullmatch(i) else h.send(400)
        if r == 'radio.json':
            v, l, c = g('v'), g('list'), g('c')[:600]
            if v and not VID.fullmatch(v): return h.send(400)
            if l and not PLID.fullmatch(l): return h.send(400)
            if not (v or l or c): return h.send(400)
            return jj(h, radio(v, l, c))
        if r == 'mood.json':
            pp = g('p')[:200]
            return jj(h, mood(pp, g('t')[:60])) if re.fullmatch(r'[A-Za-z0-9_%=-]{4,200}', pp) else h.send(400)
        return h.send(404)
    except Exception as e:
        Y.log('ytm route', p, str(e)[:200]); return jj(h, {'err': str(e)[:200]}, 502)
