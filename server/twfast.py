"""twfast : lecture Twitch rapide pour le relais Sav TV.
Une session par chaîne, dans le processus du relais (pas de streamlink, pas de ffmpeg continu) :
jeton popout (repli embed/site si pré-pub) -> playlist média -> 3 derniers segments téléchargés en parallèle
-> playlist HLS TS servie à la télé (segments pub retirés).  Flux TS : segments Twitch tels quels.
Flux fMP4 (Enhanced Broadcasting, illisible sur Tizen 3) : chaque fragment remuxé en TS (ffmpeg -c copy, ~0,15 s),
compteurs de continuité recousus pour un flux continu.
/warm = pré-chauffage complet (carte sélectionnée > 0,8 s : segments prêts) ; /warm?l=1 = léger (jeton + playlist).
Une seule lecture et un seul préchauffage complet à la fois ; libérés après 60 s sans usage."""
import datetime, json, math, os, re, shutil, subprocess, threading, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import requests
from requests.adapters import HTTPAdapter

CID = 'kimne78kx3ncx6brgo4mv6wki5h1ko'
FF = shutil.which('ffmpeg') or 'ffmpeg'
NOWIN = 0x08000000 if os.name == 'nt' else 0
EDGE = int(os.environ.get('TWF_EDGE', '3'))   # segments (2 s) servis au départ
NREADY = int(os.environ.get('TWF_READY', '1'))   # segments déjà téléchargés avant de servir la playlist
WIN = 6           # segments listés dans la playlist servie
KEEP = 10         # segments gardés en mémoire
MAXH = 1080
WARM_TTL, PLAY_TTL, LIGHT_TTL, MAXS = 60, 40, 60, 8
PTYPES = ('popout', 'embed', 'site')
TQ = 'query PlaybackAccessToken_Template($login: String!, $isLive: Boolean!, $vodID: ID!, $isVod: Boolean!, $playerType: String!) {  streamPlaybackAccessToken(channelName: $login, params: {platform: "web", playerBackend: "mediaplayer", playerType: $playerType}) @include(if: $isLive) {    value    signature   __typename  }  videoPlaybackAccessToken(id: $vodID, params: {platform: "web", playerBackend: "mediaplayer", playerType: $playerType}) @include(if: $isVod) {    value    signature   __typename  }}'

# Cache DNS pour les hôtes Twitch : la box sature quand la ligne est pleine (échecs getaddrinfo) -> on garde la dernière réponse valable.
import socket
_GAI = socket.getaddrinfo; _DNS = {}
def _gai(host, *a, **k):
    h = host.decode() if isinstance(host, bytes) else str(host or '')
    if not h.endswith(('twitch.tv', 'ttvnw.net', 'live-video.net', 'cloudfront.net', 'jtvnw.net')): return _GAI(host, *a, **k)
    key = (h,) + tuple(a); c = _DNS.get(key)
    if c and time.time() - c[0] < 300: return c[1]
    try: r = _GAI(host, *a, **k)
    except OSError:
        if c: return c[1]
        raise
    _DNS[key] = (time.time(), r); return r
socket.getaddrinfo = _gai

HS = requests.Session()
HS.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'})
HS.mount('https://', HTTPAdapter(pool_connections=16, pool_maxsize=32)); HS.trust_env = False   # pas de recherche de proxy Windows à chaque requête
POOL = ThreadPoolExecutor(12, thread_name_prefix='twf')
SESS = {}; LOCK = threading.Lock(); LOGF = [None]
TOKC = {}    # (login, ptype) -> (sig, token, expires)
VARC = {}    # login -> (variant_url, ptype, t)

def log(*a):
    try:
        if LOGF[0]: LOGF[0]('twf', *a)
    except Exception: pass   # relay.log indisponible : ne jamais tuer un thread (reaper, hot_loop, sessions) pour une ligne de journal

class Offline(Exception): pass

def token(login, ptype):
    c = TOKC.get((login, ptype))
    if c and c[2] - time.time() > 120: return c[0], c[1]
    b = {'operationName': 'PlaybackAccessToken_Template', 'query': TQ, 'variables': {'isLive': True, 'login': login, 'isVod': False, 'vodID': '', 'playerType': ptype}}
    r = HS.post('https://gql.twitch.tv/gql', json=b, headers={'Client-ID': CID}, timeout=8); r.raise_for_status()
    t = (r.json().get('data') or {}).get('streamPlaybackAccessToken')
    if not t: raise Offline(login)
    try: exp = float(json.loads(t['value']).get('expires') or 0)
    except Exception: exp = time.time() + 600
    TOKC[(login, ptype)] = (t['signature'], t['value'], exp)
    return t['signature'], t['value']

BW = {'mbps': None, 't': 0}   # débit par connexion mesuré sur les derniers segments (ligne partagée avec qBittorrent...)
def bw_note(nbytes, secs):
    if secs <= 0.05 or nbytes < 200000: return
    v = nbytes * 8 / secs / 1e6
    BW['mbps'] = v if BW['mbps'] is None or time.time() - BW['t'] > 120 else 0.6 * BW['mbps'] + 0.4 * v
    BW['t'] = time.time()

def bw_cap():
    """Débit max de variante (bit/s) tenable : 1080p60 seulement si la ligne suit (sinon 720p60 : démarrage 2,4x plus court, pas de saccades)."""
    if BW['mbps'] is None or time.time() - BW['t'] > 180: return None
    return BW['mbps'] * 1e6 / 1.3

def master(login, ptype):
    sig, tok = token(login, ptype)
    u = 'https://usher.ttvnw.net/api/channel/hls/%s.m3u8?' % login + urllib.parse.urlencode({
        'sig': sig, 'token': tok, 'allow_source': 'true', 'allow_audio_only': 'true', 'fast_bread': 'true',
        'player_backend': 'mediaplayer', 'playlist_include_framerate': 'true', 'supported_codecs': 'h264', 'p': str(int(time.time() * 1000) % 9999999)})
    r = HS.get(u, timeout=8)
    if r.status_code == 404: raise Offline(login)
    r.raise_for_status()
    return pick(r.text, bw_cap())

def pick(m, cap=None):
    """Meilleure variante H.264 paysage <= 1080p (60 i/s de préférence), sous le plafond de débit `cap` s'il est connu."""
    L = m.splitlines(); best = None; bk = (0, 0); low = None; lk = (1e12,)
    for i, l in enumerate(L):
        if not l.startswith('#EXT-X-STREAM-INF') or i + 1 >= len(L) or not L[i + 1].startswith('http'): continue
        g = re.search(r'RESOLUTION=(\d+)x(\d+)', l)
        if not g: continue
        w, h = int(g.group(1)), int(g.group(2))
        cod = (re.search(r'CODECS="([^"]+)"', l) or [None, 'avc1'])[1]
        if h > w or h > MAXH or h < 480 or 'avc1' not in cod or 'portrait' in l.lower(): continue
        fr = float((re.search(r'FRAME-RATE=([\d.]+)', l) or [None, '30'])[1])
        bw = int((re.search(r'BANDWIDTH=(\d+)', l) or [None, '0'])[1])
        if h >= 480 and (bw,) < lk: lk, low = (bw,), L[i + 1]
        if cap and bw > cap: continue
        if (h, fr) > bk: bk, best = (h, fr), L[i + 1]
    best = best or low
    if not best: raise Offline('aucune variante')
    return best

def _dt(s):
    try: return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception: return None

def parse_media(txt):
    segs, ads, mapuri, cur, seq = [], [], None, {}, 0
    for l in txt.splitlines():
        if l.startswith('#EXT-X-MEDIA-SEQUENCE:'): seq = int(l.split(':')[1])
        elif l.startswith('#EXT-X-MAP:'): mapuri = re.search(r'URI="([^"]+)"', l).group(1)
        elif l.startswith('#EXT-X-DATERANGE:'):
            if 'twitch-stitched-ad' in l or 'ID="stitched-ad-' in l:
                a = dict(re.findall(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)', l[17:]))
                st = _dt(a.get('START-DATE', '').strip('"'))
                try: du = float(a.get('DURATION', a.get('PLANNED-DURATION', '0')).strip('"'))
                except ValueError: du = 0
                if st: ads.append((st, st + datetime.timedelta(seconds=du or 30)))
        elif l.startswith('#EXTINF:'):
            d, _, t = l[8:].partition(','); cur['dur'] = float(d); cur['title'] = t
        elif l.startswith('#EXT-X-PROGRAM-DATE-TIME:'): cur['date'] = _dt(l.split(':', 1)[1])
        elif l and not l.startswith('#'):
            cur['uri'] = l; cur['seq'] = seq; cur['map'] = mapuri; segs.append(cur); cur = {}; seq += 1
    for s in segs:
        d = s.get('date'); t = s.get('title') or ''
        s['ad'] = ('Amazon' in t) or bool(d and any(a <= d < b for a, b in ads))
    return segs

HLOCK = threading.Lock()
def _get1(uri, box, ev):
    for k in range(2):
        try:
            r = HS.get(uri, timeout=8)
            if r.status_code == 200:
                if box[0] is None: box[0] = r.content
                break
        except Exception: pass
    with HLOCK: box[1] -= 1
    ev.set()

def hedged(uri, after=1.0):
    """GET d'un segment ; si rien après `after` s, 2e requête en parallèle (connexion neuve) : la première gagne."""
    box = [None, 1]; ev = threading.Event()
    threading.Thread(target=_get1, args=(uri, box, ev), daemon=True).start()
    if not ev.wait(after) and box[0] is None:
        with HLOCK: box[1] += 1
        threading.Thread(target=_get1, args=(uri, box, ev), daemon=True).start()
    end = time.time() + 20
    while box[0] is None and box[1] > 0 and time.time() < end: ev.wait(0.5); ev.clear()
    return box[0]

# ---------- Nettoyage des segments TS Twitch (sans ffmpeg, ~10 ms) ----------
# Les TS Twitch portent un flux de métadonnées timed_id3 (stream_type 0x15) et listent l'audio avant la vidéo.
# Sur la télé (Tizen 3), ces segments bruts démarrent ~3 s plus tard que les mêmes segments repassés par ffmpeg
# (mesuré 07/12 : nisqyy brut 3,8 s playlist->image, domingo remuxé 0,6 s). On retire le flux ID3 du PMT et ses paquets
# et on met la vidéo en premier ; compteurs de continuité et horodatages inchangés.
_CRCT = []
for _i in range(256):
    _c = _i << 24
    for _ in range(8): _c = ((_c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if _c & 0x80000000 else (_c << 1) & 0xFFFFFFFF
    _CRCT.append(_c)
def _crc32(b):
    c = 0xFFFFFFFF
    for x in b: c = ((c << 8) & 0xFFFFFFFF) ^ _CRCT[((c >> 24) ^ x) & 0xFF]
    return c
KEEP_ST = (0x1b, 0x24, 0x02, 0x0f, 0x11, 0x03, 0x04, 0x81)
def ts_strip(data):
    """Renvoie le segment sans flux ID3 (PMT réécrit, vidéo d'abord) ou None si structure inattendue (repli ffmpeg)."""
    b = bytearray(data); n = len(b) - len(b) % 188
    if n < 188 or b[0] != 0x47: return None
    pmt = None; drop = set(); out = bytearray(); done = False
    for i in range(0, n, 188):
        pk = b[i:i + 188]
        if pk[0] != 0x47: return None
        pid = ((pk[1] & 0x1f) << 8) | pk[2]; pusi = pk[1] & 0x40; afc = (pk[3] >> 4) & 3
        off = 4 + (1 + pk[4] if afc & 2 else 0)
        if pid in drop: continue
        if pid == 0 and pusi and pmt is None and afc & 1:
            s = off + 1 + pk[off]; sl = ((pk[s + 1] & 0x0f) << 8) | pk[s + 2]
            for j in range(s + 8, s + 3 + sl - 4, 4):
                if (pk[j] << 8 | pk[j + 1]) != 0: pmt = ((pk[j + 2] & 0x1f) << 8) | pk[j + 3]; break
        elif pid == pmt and pmt is not None and pusi and afc & 1:
            s = off + 1 + pk[off]
            if pk[s] != 0x02: return None
            sl = ((pk[s + 1] & 0x0f) << 8) | pk[s + 2]; end = s + 3 + sl
            if end > 188: return None   # PMT sur plusieurs paquets : repli
            pil = ((pk[s + 10] & 0x0f) << 8) | pk[s + 11]; j = s + 12 + pil; es = []
            while j < end - 4:
                st = pk[j]; epid = ((pk[j + 1] & 0x1f) << 8) | pk[j + 2]; el = ((pk[j + 3] & 0x0f) << 8) | pk[j + 4]
                ent = bytes(pk[j:j + 5 + el]); j += 5 + el
                if st in KEEP_ST: es.append((0 if st in (0x1b, 0x24, 0x02) else 1, ent))
                else: drop.add(epid)
            if not es: return None
            pi = bytes(pk[s + 12:s + 12 + pil]); k = 0; npi = b''   # descripteurs de programme : on retire metadata_pointer (0x25) qui vise le flux ID3
            while k + 2 <= len(pi):
                if pi[k] != 0x25: npi += pi[k:k + 2 + pi[k + 1]]
                k += 2 + pi[k + 1]
            hdr = bytearray(pk[s:s + 12]); hdr[10] = (hdr[10] & 0xf0) | (len(npi) >> 8); hdr[11] = len(npi) & 0xff
            body = bytes(hdr) + npi + b''.join(e for _, e in sorted(es, key=lambda x: x[0]))
            nsl = len(body) - 3 + 4
            body = body[:1] + bytes([(body[1] & 0xf0) | (nsl >> 8), nsl & 0xff]) + body[3:]
            sec = body + _crc32(body).to_bytes(4, 'big')
            pk[s:s + len(sec)] = sec; pk[s + len(sec):] = b'\xff' * (188 - s - len(sec)); done = True
        out += pk
    return bytes(out) if done else None

TSMODE = os.environ.get('TWF_TS', 'strip')   # strip (défaut) | ffmpeg | raw : traitement des segments TS Twitch

def remux(init, frag):
    p = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-copyts', '-i', 'pipe:0', '-map', '0:v:0', '-map', '0:a:0?', '-c', 'copy',
                        '-muxdelay', '0', '-muxpreload', '0', '-f', 'mpegts', 'pipe:1'], input=init + frag, capture_output=True, timeout=20, creationflags=NOWIN)
    if p.returncode or not p.stdout: raise RuntimeError('remux: ' + p.stderr.decode('utf-8', 'replace')[:200])
    return p.stdout

def fix_cc(ts, ccs):
    """Recoud les compteurs de continuité MPEG-TS d'un segment à l'autre (remux segment par segment)."""
    b = bytearray(ts)
    for i in range(0, len(b) - 187, 188):
        if b[i] != 0x47: continue
        pid = ((b[i + 1] & 0x1f) << 8) | b[i + 2]
        if pid == 0x1fff or not (b[i + 3] & 0x10): continue
        c = (ccs.get(pid, -1) + 1) & 15; ccs[pid] = c
        b[i + 3] = (b[i + 3] & 0xf0) | c
    return bytes(b)

class Sess:
    def __init__(s, login, lvl=1):
        s.login, s.lvl = login, lvl; s.base = None
        s.born = s.touch = time.time(); s.alive = True; s.err = None
        s.var = s.ptype = None; s.fmp4 = None; s.init = None; s.map_uri = None
        s.out = []; s.n = 0; s.fin = 0; s.lost = False; s.last_seq = None; s.ccs = {}; s.disc_n = []; s.gap = False
        s.cond = threading.Condition(); s.kick = threading.Event()
        s.tm = {}; s.preroll = False; s.served = 0; s.p0 = None; s.plog = 0; s.rq = 0
        threading.Thread(target=s.run, daemon=True, name='twf-' + login).start()

    def mark(s, k):
        if k not in s.tm: s.tm[k] = round(time.time() - s.born, 2)

    # ---------- résolution : jeton + playlist sans pub ----------
    def resolve(s, fresh=False):
        c = VARC.get(s.login)
        if c and not fresh and time.time() - c[2] < 300:
            s.var, s.ptype = c[0], c[1]; s.mark('resolved'); return
        s.var = master(s.login, 'popout'); s.ptype = 'popout'
        VARC[s.login] = (s.var, s.ptype, time.time()); s.mark('resolved')

    def backup(s):
        """Pré-pub sur la session : on essaie d'autres types de lecteur en parallèle et on garde le premier sans pub."""
        def one(pt):
            try:
                TOKC.pop((s.login, pt), None)
                v = master(s.login, pt); r = HS.get(v, timeout=6)
                if r.status_code == 200 and any(not x['ad'] for x in parse_media(r.text)[-EDGE:]): return pt, v
            except Exception: pass
            return None
        for res in POOL.map(one, PTYPES):
            if res:
                s.ptype, s.var = res; VARC[s.login] = (s.var, s.ptype, time.time()); log(s.login, 'pré-pub évitée via', s.ptype); return True
        return False

    def run(s):
        tries = 0; backed = 0
        for k in range(4):
            try: s.resolve(); break
            except Offline: s.err = 'offline'; break
            except Exception as e:
                log(s.login, 'résolution', k, str(e)[:80])
                if k == 3: s.err = str(e)[:120]
                else: time.sleep(0.4)
        if s.err:
            with s.cond: s.cond.notify_all()
            return
        while s.alive:
            t0 = time.time()
            try:
                r = HS.get(s.var, timeout=6)
                if r.status_code != 200:
                    tries += 1; log(s.login, 'playlist', r.status_code)
                    if tries > 3: s.err = 'playlist %d' % r.status_code; break
                    s.resolve(fresh=True); continue
                tries = 0; s.mark('playlist')
                if s.lvl >= 1: s.ingest(parse_media(r.text))
                if s.preroll and backed < 2 and s.lvl >= 1:
                    backed += 1
                    if s.backup(): s.preroll = False; continue
            except Offline: s.err = 'offline'; break
            except Exception as e:
                tries += 1; log(s.login, 'err', e)
                if tries > 5: s.err = str(e)[:120]; break
                if tries >= 2:   # serveur Twitch (edge) muet, ex. euc12 le 28/12 : nouveau master = autre adresse ; le cache VARC (300 s) rendait l'adresse morte à chaque relance de la télé
                    VARC.pop(s.login, None)
                    try: s.resolve(fresh=True); log(s.login, 'adresse Twitch renouvelée')
                    except Offline: s.err = 'offline'; break
                    except Exception as e2: log(s.login, 'renouvellement', str(e2)[:80])
            per = (3.0, 1.2, 0.7)[s.lvl]
            s.kick.wait(max(0.05, per - (time.time() - t0))); s.kick.clear()
        with s.cond: s.cond.notify_all()

    def ingest(s, segs):
        if not segs: return
        if s.fmp4 is None: s.fmp4 = bool(segs[-1].get('map')); s.mark('fmp4' if s.fmp4 else 'ts')
        if s.fmp4 and segs[-1]['map'] != s.map_uri:
            s.map_uri = segs[-1]['map']; s.init = POOL.submit(lambda u: HS.get(u, timeout=8).content, s.map_uri)
        if s.last_seq is not None and segs[-1]['seq'] < s.last_seq - 5: s.last_seq = None; s.gap = True   # flux relancé
        if s.last_seq is None:
            live = [x for x in segs if not x['ad']]
            if not live or segs[-1]['ad']:
                if not s.preroll: log(s.login, 'pré-pub détectée (%s)' % s.ptype)
                s.preroll = True; return
            take = live[-EDGE:]
        else:
            if segs[0]['seq'] > s.last_seq + 1: s.gap = True
            take = []
            for x in segs:
                if x['seq'] <= s.last_seq: continue
                if x['ad']: s.gap = True; continue
                take.append(x)
        s.last_seq = segs[-1]['seq']
        for x in take:
            sg = {'n': s.n, 'dur': x['dur'], 'seq': x['seq'], 'raw': None, 'ts': None, 'disc': s.gap and s.n > 0, 'init': s.init}
            if sg['disc']: s.disc_n.append(s.n)
            s.gap = False; s.n += 1
            with s.cond: s.out.append(sg); del s.out[:-KEEP]
            POOL.submit(s.fetch, sg, x['uri'])

    def fetch(s, sg, uri):
        t0 = time.time(); data = hedged(uri); t1 = time.time()
        if data: bw_note(len(data), t1 - t0)
        try:
            if data is not None and s.fmp4: data = remux(sg['init'].result(10), data)
            elif data is not None and TSMODE == 'ffmpeg': data = remux(b'', data)
            elif data is not None and TSMODE == 'strip': data = ts_strip(data) or data
        except Exception as e: log(s.login, e); data = None
        if len(s.tm.setdefault('dl', [])) < 6: s.tm['dl'].append((sg['n'], round(t0 - s.born, 2), round(t1 - t0, 2), round(time.time() - t1, 2)))
        with s.cond:
            sg['raw'] = data if data is not None else b''
            s.finalize(); s.cond.notify_all()

    def finalize(s):
        for sg in s.out:
            if sg['n'] < s.fin: continue
            if sg['n'] != s.fin or sg['raw'] is None: break
            if not sg['raw']: sg['ts'] = b''; s.lost = True   # segment perdu : discontinuité sur le suivant
            else:
                sg['ts'] = fix_cc(sg['raw'], s.ccs) if (s.fmp4 or TSMODE == 'ffmpeg') else sg['raw']
                if s.lost and not sg['disc'] and sg['n'] > 0: sg['disc'] = True; s.disc_n.append(sg['n'])
                s.lost = False
            sg['raw'] = b''; s.fin += 1
            if s.fin >= EDGE: s.mark('ready')
        if s.out and s.out[0]['n'] > s.fin: s.fin = s.out[0]['n']

    def ready(s):
        return [sg for sg in s.out if sg['n'] < s.fin and sg['ts']]

    def listable(s):
        """Segments prêts + en cours de téléchargement (contigus) : la télé commence pendant que le relais télécharge."""
        return [sg for sg in s.out if sg['ts'] or sg['n'] >= s.fin]

    def playlist(s, wait=15):
        end = time.time() + wait
        with s.cond:
            while s.alive and not s.err and (len(s.listable()) < EDGE or len(s.ready()) < NREADY) and time.time() < end: s.cond.wait(0.25)
            R = s.listable()
            if R and (s.base is None or s.base > R[-1]['n']): s.base = R[-EDGE:][0]['n']   # nouveau lecteur : départ à EDGE segments du bord
            R = [x for x in R if x['n'] >= (s.base or 0)][-WIN:]
        if not R: return None
        if not s.served: s.mark('served')
        s.served += 1
        td = max(1, math.ceil(max(x['dur'] for x in R)))
        L = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:%d' % td, '#EXT-X-MEDIA-SEQUENCE:%d' % R[0]['n'],
             '#EXT-X-DISCONTINUITY-SEQUENCE:%d' % sum(1 for n in s.disc_n if n <= R[0]['n'])]
        for x in R:
            if x['disc'] and x is not R[0]: L.append('#EXT-X-DISCONTINUITY')
            L += ['#EXTINF:%.3f,' % x['dur'], 's%05d.ts' % (x['n'] % 100000)]
        return ('\n'.join(L) + '\n').encode()

    def segment(s, name):
        m = re.fullmatch(r's(\d{5})\.ts', name)
        if not m: return None
        k = int(m.group(1)); end = time.time() + 12
        with s.cond:
            while s.alive:
                sg = next((x for x in s.out if x['n'] % 100000 == k), None)
                if not sg: return None
                if sg['ts']:
                    if 'seg1' not in s.tm: s.mark('seg1')
                    if s.p0 and s.plog == 1: s.plog = 2; log(s.login, '1er segment servi à la télé +%.2f s après start' % (time.time() - s.p0))
                    return sg['ts']
                if sg['n'] < s.fin or time.time() > end: return None   # perdu
                s.cond.wait(0.25)
        return None

    def drop(s):
        """Redescend au niveau léger : plus de téléchargement de segments (bande passante)."""
        with s.cond: s.lvl = 0; s.out = []; s.last_seq = None; s.fin = s.n; s.ccs = {}; s.base = None; s.gap = True

    def stop(s):
        s.alive = False; s.kick.set()
        with s.cond: s.out = []; s.cond.notify_all()

# ---------- API pour le relais ----------
def get(login, lvl=2, new_player=False):
    with LOCK:
        s = SESS.get(login)
        if s and (not s.alive or s.err):
            if s.err and s.err != 'offline': VARC.pop(login, None)   # session morte sur erreur réseau : ne pas rejouer la même adresse Twitch
            s.stop(); SESS.pop(login, None); s = None
        if not s:
            s = SESS[login] = Sess(login, lvl)
            log(login, 'session', ('léger', 'préchauffage', 'lecture')[lvl])
        else:
            if new_player: s.tm['lvl0'] = ('léger', 'préchauffé', 'lecture')[s.lvl] + ' depuis %.0f s' % (time.time() - s.born)
            if lvl > s.lvl: s.lvl = lvl; s.kick.set()
        s.touch = time.time()
        if new_player: s.base = None; s.p0 = time.time(); s.plog = 0; s.rq = 0
        for o in list(SESS.values()):   # une seule lecture, un seul préchauffage complet à la fois
            if o is s or o.lvl < 1: continue
            if lvl == 2 or (lvl == 1 and (o.lvl == 1 or time.time() - o.touch > 5)): o.drop()   # lecture abandonnée (retour à la grille)
        _reap()
    return s

def _reap():
    now = time.time()
    for c in (TOKC, VARC):   # borne : une entrée par chaîne regardée
        if len(c) > 200: c.clear()
    for k, s in list(SESS.items()):
        ttl = (LIGHT_TTL, WARM_TTL, PLAY_TTL)[s.lvl]
        if now - s.touch > ttl or not s.alive: s.stop(); SESS.pop(k, None); log(k, 'libérée')
    extra = sorted([s for s in SESS.values() if s.lvl < 2], key=lambda x: x.touch)
    while len(SESS) > MAXS and extra:
        s = extra.pop(0); s.stop(); SESS.pop(s.login, None); log(s.login, 'évincée')

def reaper():
    while True:
        time.sleep(5)
        with LOCK: _reap()

HOT = [None]   # fourni par le relais : lives affichés à l'accueil -> jeton + variante résolus d'avance (VARC)
def hot_loop():
    time.sleep(15)
    while True:
        try:
            for lg in (HOT[0]() if HOT[0] else [])[:12]:
                c = VARC.get(lg)
                if not lg or lg in SESS or (c and time.time() - c[2] < 200): continue
                try: VARC[lg] = (master(lg, 'popout'), 'popout', time.time())
                except Exception: pass
            if time.time() - BW['t'] > 90 and not any(s.lvl >= 1 for s in SESS.values()):   # sonde : 1 segment/min, garde l'estimation de débit fraîche
                lg = next((x for x in (HOT[0]() if HOT[0] else []) if x in VARC), None)
                if lg:
                    segs = parse_media(HS.get(VARC[lg][0], timeout=6).text)
                    if segs:
                        t0 = time.time(); b = HS.get(segs[-1]['uri'], timeout=10).content; bw_note(len(b), time.time() - t0)
        except Exception as e: log('hot', e)
        time.sleep(60)

def playing():
    return any(s.lvl == 2 and time.time() - s.touch < 15 for s in SESS.values())

def status():
    return {'_bw_mbps': round(BW['mbps'] or 0, 1), **{k: {'lvl': s.lvl, 'var': (re.search(r'/v1/playlist/(.{12})', s.var or '') or [0, ''])[1], 'ptype': s.ptype, 'fmp4': s.fmp4, 'ready': len(s.ready()), 'err': s.err, 'tm': s.tm,
                'age': round(time.time() - s.born, 1), 'idle': round(time.time() - s.touch, 1)} for k, s in list(SESS.items())}}

def handle(h, login, f):
    """Route /tw/<login>/<f> : start | warm | index.m3u8 | sNNNNN.ts | stat.  Renvoie True si traité."""
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    if f == 'warm':
        get(login, 0 if qs.get('l', [''])[0] == '1' else 1); return h.send(200, b'ok')
    if f == 'start':
        get(login, 2, new_player=True); return h.send(200, b'ok')
    if f == 'stat':
        return h.send(200, json.dumps(status()).encode(), 'application/json')
    if f == 'index.m3u8':
        s = get(login, 2); tq = time.time()
        pl = s.playlist()
        if pl is None:
            log(login, 'playlist vide', s.err, s.tm); return h.send(404 if s.err == 'offline' else 504, (s.err or 'timeout').encode())
        if s.p0 and s.plog == 0:
            s.plog = 1; log(login, 'playlist servie +%.2f s après start' % (time.time() - s.p0), s.ptype, 'fmp4' if s.fmp4 else 'ts', 'lvl-avant', s.tm.get('lvl0', ''), {k: v for k, v in s.tm.items() if k != 'dl'})
        _trace(s, f, len(pl), tq); return h.send(200, pl, 'application/vnd.apple.mpegurl')
    s = SESS.get(login)
    if s:
        s.touch = time.time(); t0 = time.time(); b = s.segment(f)
        if b:
            r = h.send(200, b, 'video/mp2t'); _trace(s, f, len(b), t0); return r
    return h.send(404)

def _trace(s, f, size, t0):
    """Journal des 8 premières requêtes de la télé après un start : quand elle demande quoi, et combien de temps prend l'envoi (débit PC -> télé)."""
    if not s.p0 or s.rq >= 8: return
    s.rq += 1; now = time.time()
    log(s.login, 'tv %s +%.2f s (attente+envoi %.2f s, %.2f Mo)' % (f, now - s.p0, now - t0, size / 1e6))

threading.Thread(target=reaper, daemon=True).start()
threading.Thread(target=hot_loop, daemon=True).start()

if __name__ == '__main__':   # serveur de test autonome : python twfast.py 8897
    import sys
    from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
    LOGF[0] = lambda *a: print(time.strftime('%H:%M:%S'), *a, flush=True)
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def send(self, code, body=b'', ctype='text/plain'):
            self.send_response(code); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Content-Type', ctype)
            self.send_header('Cache-Control', 'no-cache'); self.send_header('Content-Length', str(len(body)))
            try: self.end_headers(); self.wfile.write(body)
            except OSError: pass
        def do_GET(self):
            p = self.path.split('?')[0].strip('/').split('/')
            if len(p) == 3 and p[0] == 'tw' and re.fullmatch(r'[a-z0-9_]{2,30}', p[1]): return handle(self, p[1], p[2])
            return self.send(404)
    ThreadingHTTPServer(('0.0.0.0', int(sys.argv[1]) if len(sys.argv) > 1 else 8897), H).serve_forever()
