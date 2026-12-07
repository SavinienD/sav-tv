"""Catalogue des chaînes (portable Windows / Linux arm64). Une seule liste numérotée :
TNT dans l'ordre des numéros, puis infos FR, Arte / France 24, puis Samsung TV Plus FR, Pluto TV FR, Plex FR, puis internationales (UK/US).
Sources : flux TNT déjà en place (chaines_base.json), playlists FAST publiques i.mjh.nz / jmp2.uk. Chaînes mortes retirées au contrôle."""
import gzip, urllib.error, json, os, re, threading, time, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(ROOT, 'chaines.json')
TNT = ['tf1', 'france 2', 'france 3', 'france 5', 'm6', 'arte', 'w9', 'tmc', 'tfx', 'lcp', 'france 4', 'bfm tv', 'cnews', 'c star', 'gulli',
       'tf1 series films', 'lequipe', '6ter', 'rmc story', 'rmc decouverte', 'lci', 'franceinfo']
UA = {'User-Agent': 'Mozilla/5.0'}; MAX = 500
def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]', '', s.replace('\u2019', "'").replace("'", '')).strip()
SEM = threading.BoundedSemaphore(3)  # jmp2.uk limite le débit (429)
def _open(u, h=None, t=12):
    for k in range(4):
        try:
            if 'jmp2.uk' in u:
                with SEM: r = urllib.request.urlopen(urllib.request.Request(u, headers=h or UA), timeout=t); time.sleep(0.3); return r
            return urllib.request.urlopen(urllib.request.Request(u, headers=h or UA), timeout=t)
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == 3: raise
            time.sleep(3 * (k + 1))
def get(u, h=None, t=12):
    return _open(u, h, t).read()
def mjh(sub):
    return json.loads(gzip.decompress(get('https://i.mjh.nz/%s/.channels.json.gz' % sub, t=60)))
def build():
    L = []
    for c in json.load(open(os.path.join(ROOT, 'chaines_base.json'), encoding='utf-8')):
        L.append({'n': c['n'], 'u': c['u'], 'l': c['l'], 'src': 'TNT' if c['c'] == 'TNT' else 'FR'})
    L.append({'n': 'Arte', 'u': 'arte:', 'l': 'asset:logo_arte.png', 'src': 'TNT'})
    L.append({'n': 'France 24', 'u': 'https://live.france24.com/hls/live/2037179/F24_FR_HI_HLS/master_5000.m3u8', 'l': 'https://upload.wikimedia.org/wikipedia/commons/thumb/8/8a/France24.png/500px-France24.png', 'src': 'FR'})
    def tnt_rank(c):
        n = norm(c['n']); return TNT.index(n) if n in TNT else 99
    L.sort(key=lambda c: (tnt_rank(c), 0 if c['src'] == 'TNT' else 1))
    try:
        s = mjh('SamsungTVPlus'); ua = s.get('headers') or {}
        for reg in ('fr', 'gb', 'us'):
            for k, v in sorted((s['regions'].get(reg) or {}).get('channels', {}).items(), key=lambda kv: kv[1].get('chno', 9999)):
                L.append({'n': v['name'], 'u': 'https://jmp2.uk/stvp-' + k, 'l': v.get('logo', ''), 'src': 'Samsung TV Plus' + ('' if reg == 'fr' else ' ' + reg.upper()), 'ua': ua.get('user-agent'), 'g': v.get('group', '')})
    except Exception as e: print('samsung', e)
    try:
        p = mjh('PlutoTV')
        for reg in ('fr', 'gb', 'us'):
            for k, v in sorted((p['regions'].get(reg) or {}).get('channels', {}).items(), key=lambda kv: kv[1].get('chno', 9999)):
                L.append({'n': v['name'], 'u': 'https://jmp2.uk/plu-%s.m3u8' % k, 'l': v.get('logo', ''), 'src': 'Pluto TV' + ('' if reg == 'fr' else ' ' + reg.upper()), 'g': v.get('group', '')})
    except Exception as e: print('pluto', e)
    try:
        x = gzip.decompress(get('https://i.mjh.nz/Plex/fr.xml.gz', t=60)).decode('utf8', 'replace')
        for k, n, l in re.findall(r'<channel id="([^"]+)">\s*<display-name>([^<]*)</display-name>\s*(?:<icon src="([^"]*)"\s*/>)?', x):
            L.append({'n': n.replace('&amp;', '&'), 'u': 'https://jmp2.uk/plex-%s.m3u8' % k, 'l': l, 'src': 'Plex'})
    except Exception as e: print('plex', e)
    L.sort(key=lambda c: 0 if c['src'] in ('TNT', 'FR') else (1 if c['src'] in ('Samsung TV Plus', 'Pluto TV', 'Plex') else 2))
    seen, out = set(), []
    for c in L:
        k = norm(c['n'])
        if k and k not in seen: seen.add(k); out.append(c)
    return out
TNTNUM = {'tf1': 1, 'france 2': 2, 'france 3': 3, 'france 5': 5, 'm6': 6, 'arte': 7, 'w9': 9, 'tmc': 10, 'tfx': 11, 'nrj 12': 12, 'nrj12': 12,
          'lcp': 13, 'france 4': 14, 'bfm tv': 15, 'bfmtv': 15, 'cnews': 16, 'c star': 17, 'cstar': 17, 'gulli': 18, 'tf1 series films': 20,
          'lequipe': 21, 'la chaine lequipe': 21, '6ter': 22, 'rmc story': 23, 'rmc decouverte': 24, 'cherie 25': 25, 'rmc life': 25, 'lci': 26, 'franceinfo': 27}
def renum(L):
    """Vrais numéros TNT (trous gardés), puis à partir de 30 : France 24 et infos FR, puis le reste dans l'ordre."""
    used = set(); tnt = []; rest = []
    for c in L:
        n = TNTNUM.get(norm(c['n']))
        if n and n not in used: c['num'] = n; used.add(n); tnt.append(c)
        else: rest.append(c)
    rest.sort(key=lambda c: (0 if norm(c['n']) == 'france 24' else 1 if c['src'] == 'FR' else 2))
    for i, c in enumerate(rest): c['num'] = 30 + i
    return sorted(tnt, key=lambda c: c['num']) + rest
def best_variant(c):
    """Rend (url_variante, hauteur, master_reecrit) ou lève. Préfère H.264 <= 1080p, MPEG-TS (pas fMP4)."""
    if c['u'] == 'arte:':
        a = json.loads(get('https://api.arte.tv/api/player/v2/config/fr/LIVE'))['data']['attributes']
        mu = [x['url'] for x in a['streams'] if 'artelive_fr' in x['url']][0]
    else: mu = c['u']
    h = {'User-Agent': c.get('ua') or 'Mozilla/5.0'}
    r = _open(mu, h); base = r.geturl(); M = r.read().decode('utf8', 'replace')
    if '#EXTM3U' not in M: raise ValueError('pas HLS')
    Ls = M.splitlines(); best = None
    for i, l in enumerate(Ls):
        if l.startswith('#EXT-X-STREAM-INF') and i + 1 < len(Ls):
            res = re.search(r'RESOLUTION=\d+x(\d+)', l); bw = re.search(r'BANDWIDTH=(\d+)', l); cod = re.search(r'CODECS="([^"]+)"', l)
            hgt = int(res.group(1)) if res else 0; codecs = cod.group(1) if cod else 'avc1'
            if re.search(r'hvc1|hev1|av01|vp09', codecs) or hgt > 1080: continue
            sc = (hgt, int(bw.group(1)) if bw else 0)
            if not best or sc > best[0]: best = (sc, l, urllib.parse.urljoin(base, Ls[i + 1].strip()))
    if not best:  # déjà une playlist de médias
        if '#EXTINF' not in M: raise ValueError('aucune variante')
        var, line, hgt = base, None, 0; body = M
    else:
        var, line, hgt = best[2], best[1], best[0][0][0] if isinstance(best[0][0], tuple) else best[0][0]
        body = get(var, h).decode('utf8', 'replace')
    if '#EXT-X-MAP' in body: raise ValueError('fMP4')
    if line is None: return var, hgt, None
    media = []
    grp = re.search(r'AUDIO="([^"]+)"', line)
    for l in Ls:
        if l.startswith('#EXT-X-MEDIA') and 'TYPE=AUDIO' in l and (not grp or 'GROUP-ID="%s"' % grp.group(1) in l):
            media.append(re.sub(r'URI="([^"]+)"', lambda m: 'URI="%s"' % urllib.parse.urljoin(base, m.group(1)), l))
    master = '#EXTM3U\n#EXT-X-VERSION:5\n' + '\n'.join(media) + ('\n' if media else '') + line + '\n' + var + '\n'
    return var, hgt, master
def check(c):
    try:
        _, hgt, _ = best_variant(c); c['h'] = hgt; c['ok'] = True
    except Exception as e:
        c['ok'] = False; c['err'] = str(e)[:60]
        if re.search(r'429|timed out|timeout|5\d\d', c['err']) and c['u'] in PREV: c['ok'] = True; c['h'] = PREV[c['u']]

    return c
PREV = {}
def refresh():
    PREV.clear(); PREV.update({c['u']: c.get('h', 0) for c in load().get('list', [])})
    L = build()
    with ThreadPoolExecutor(10) as ex: L = list(ex.map(check, L))
    ok = renum([c for c in L if c['ok']][:MAX])
    json.dump({'t': time.time(), 'total': len(L), 'ok': len(ok), 'list': ok}, open(CACHE + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(CACHE + '.tmp', CACHE); return ok
def load():
    try: return json.load(open(CACHE, encoding='utf-8'))
    except Exception: return {'list': []}
if __name__ == '__main__':
    t = time.time(); ok = refresh(); print(len(ok), 'en', round(time.time() - t), 's')
