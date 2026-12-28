"""Relais Twitch pour la télé (Sav TV) : remuxe un live Twitch fMP4 en HLS MPEG-TS (copie, sans réencodage).
GET http://<pc>:8899/tw/<login>/index.m3u8  -> lance ffmpeg pour <login> (un seul à la fois), sert la playlist TS.
Arrêt automatique de ffmpeg après 40 s sans requête.  `python relay.py ensure` = démarre le serveur s'il ne tourne pas."""
import http.client
import json, os, re, shutil, socket, subprocess, sys, threading, time, urllib.parse, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
PORT = int(os.environ.get('SAVTV_PORT', '8899'))
NOWIN = 0x08000000 if os.name == 'nt' else 0
ROOT = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(ROOT, 'out'); LOG = os.path.join(ROOT, 'relay.log')
FFMPEG = shutil.which('ffmpeg') or 'ffmpeg'
CID = 'kimne78kx3ncx6brgo4mv6wki5h1ko'
TQ = 'query PlaybackAccessToken_Template($login: String!, $isLive: Boolean!, $vodID: ID!, $isVod: Boolean!, $playerType: String!) {  streamPlaybackAccessToken(channelName: $login, params: {platform: "web", playerBackend: "mediaplayer", playerType: $playerType}) @include(if: $isLive) {    value    signature   __typename  }  videoPlaybackAccessToken(id: $vodID, params: {platform: "web", playerBackend: "mediaplayer", playerType: $playerType}) @include(if: $isVod) {    value    signature   __typename  }}'
sys.path.insert(0, ROOT)
HOSTIP = {'ip': os.environ.get('SAVTV_HOST', '127.0.0.1')}
APPDIR = os.environ.get('SAVTV_APP') or os.path.join(os.path.dirname(ROOT), 'tv-iptv')
lock = threading.Lock(); cur = {'login': None, 'proc': None, 'last': 0, 'gen': 0}

def log(*a):
    try:
        with open(LOG, 'a', encoding='utf-8') as f: f.write(time.strftime('%m-%d %H:%M:%S ') + ' '.join(map(str, a)) + '\n')
    except Exception: pass   # journal indisponible : ne tue aucun thread (data_loop, watchdog, ch_loop, twfast)

import dnsguard; dnsguard.install()  # DNS borné (revue 07/12) : avant twfast, qui chaîne son propre cache
import twfast  # lives Twitch rapides (sessions en mémoire, pré-chauffage) : voir twfast.py
twfast.LOGF[0] = lambda *a: log(*a)
twfast.HOT[0] = lambda: [h.get('login') for h in ((HOMEC.get('d') or {}).get('twitch') or HERO.get('items', []))]   # lives de l'accueil (streamers du foyer d'abord) : jeton + variante résolus d'avance

def variant(login, maxh=1080):
    b = json.dumps({'operationName': 'PlaybackAccessToken_Template', 'query': TQ, 'variables': {'isLive': True, 'login': login, 'isVod': False, 'vodID': '', 'playerType': 'popout'}}).encode()
    r = urllib.request.Request('https://gql.twitch.tv/gql', data=b, headers={'Client-ID': CID, 'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    t = json.load(urllib.request.urlopen(r, timeout=15))['data']['streamPlaybackAccessToken']
    u = 'https://usher.ttvnw.net/api/channel/hls/%s.m3u8?' % login + urllib.parse.urlencode({'sig': t['signature'], 'token': t['value'], 'allow_source': 'true', 'p': str(int(time.time()) % 999999)})
    m = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=15).read().decode()
    L = m.splitlines(); best = None; bh = 0
    for i, l in enumerate(L):
        g = re.search(r'RESOLUTION=\d+x(\d+)', l)
        if g and i + 1 < len(L) and L[i + 1].startswith('http'):
            h = int(g.group(1))
            if bh < h <= maxh: bh, best = h, L[i + 1]
    return best

def stop():
    s = cur.get('sl'); cur['sl'] = None
    if s and s.poll() is None: s.kill()
    p = cur['proc']; cur['proc'] = None
    if p and p.poll() is None:
        p.kill()
        try: p.wait(5)
        except Exception: pass

SL = shutil.which('streamlink') or 'streamlink'

def start(login, t=0):
    """Twitch : streamlink best -> ffmpeg -c copy -> HLS TS.  p_<id> : film Pluto (vidéo + audio séparés, -ss t).  arte : Arte en direct."""
    stop(); cur['gen'] += 1
    d = os.path.join(OUT, str(cur['gen'])); os.makedirs(d, exist_ok=True)
    elog = open(os.path.join(ROOT, 'ffmpeg.log'), 'ab'); vod = login.startswith(('p_', 'y_', 'q_'))
    out = (['-hls_playlist_type', 'event'] if login.startswith(('y_', 'q_')) else []) + ['-f', 'hls', '-hls_time', '2' if login.startswith(('y_', 'q_')) else '4', '-hls_list_size', '0' if vod else '10',
           '-hls_flags', ('independent_segments' if login.startswith(('y_', 'q_')) else 'omit_endlist+independent_segments' if vod else 'delete_segments+omit_endlist+independent_segments'),
           '-hls_segment_type', 'mpegts', '-hls_segment_filename', os.path.join(d, 's%05d.ts'), os.path.join(d, 'index.m3u8')]
    if vod:
        vu, au = pluto_urls(login[2:]) if login.startswith('p_') else yt_urls(login); ss = ['-ss', str(int(t))] if t else []
        if not login.startswith('p_') and 'clen=' in vu and (not au or 'clen=' in au):
            vu = 'http://127.0.0.1:%d/ytp/%s/v' % (PORT, login); au = au and 'http://127.0.0.1:%d/ytp/%s/a' % (PORT, login)
        if au: cmd = [FFMPEG, '-hide_banner', '-loglevel', 'error'] + ss + ['-i', vu] + ss + ['-i', au, '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy'] + out
        else: cmd = [FFMPEG, '-hide_banner', '-loglevel', 'error'] + ss + ['-i', vu, '-map', '0:v:0', '-map', '0:a:0?', '-c', 'copy'] + out
        cur['proc'] = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=elog, creationflags=NOWIN); cur['sl'] = None
    elif login == 'arte':
        m = arte_live()[0]; L = _get(m).decode().splitlines(); best = m; bh = 0
        for i, l in enumerate(L):
            g = re.search(r'RESOLUTION=\d+x(\d+)', l)
            if g and i + 1 < len(L) and bh < int(g.group(1)) <= 1080: bh = int(g.group(1)); best = urllib.parse.urljoin(m, L[i + 1])
        cmd = [FFMPEG, '-hide_banner', '-loglevel', 'error', '-i', best, '-map', '0:v:0', '-map', '0:a:0?', '-c', 'copy'] + out
        cur['proc'] = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=elog, creationflags=NOWIN); cur['sl'] = None
    else:
        sl = subprocess.Popen([SL, '--stdout', '--loglevel', 'warning', '--hls-live-edge', '4', '--stream-segment-threads', '2',
                               '--twitch-api-header', 'Client-ID=kimne78kx3ncx6brgo4mv6wki5h1ko', 'https://www.twitch.tv/' + login, 'best'],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=elog, creationflags=NOWIN)
        cmd = [FFMPEG, '-hide_banner', '-loglevel', 'error', '-fflags', '+genpts', '-i', 'pipe:0', '-map', '0:v:0', '-map', '0:a:0?', '-c', 'copy'] + out
        cur['proc'] = subprocess.Popen(cmd, stdin=sl.stdout, stdout=subprocess.DEVNULL, stderr=elog, creationflags=NOWIN)
        sl.stdout.close(); cur['sl'] = sl
    cur['login'] = login; cur['dir'] = d; cur['t'] = t; log('start', login, 't=%d' % t)
    for old in os.listdir(OUT):
        if old != str(cur['gen']): shutil.rmtree(os.path.join(OUT, old), ignore_errors=True)


# ---------- Découverte de la télé par MAC (repli : dernière IP connue) ----------
TV_MAC = os.environ.get('SAVTV_TV_MAC', ''); LASTF = os.path.join(ROOT, 'tv_ip.txt')
def _probe(ip):
    try:
        d = json.loads(urllib.request.urlopen('http://%s:8001/api/v2/' % ip, timeout=1.5).read())['device']
        return d.get('wifiMac', '').lower().replace(':', '-') == TV_MAC
    except Exception: return False
def find_tv(scan=True):
    last = open(LASTF).read().strip() if os.path.exists(LASTF) else ''
    cands = [last]
    try:
        arp = subprocess.run(['arp', '-a'], capture_output=True, text=True, encoding='cp850', errors='replace', timeout=10, creationflags=NOWIN).stdout.lower()
        cands = [m.group(1) for m in re.finditer(r'(\d+\.\d+\.\d+\.\d+)\)?\s+(?:at\s+)?' + TV_MAC.replace('-', '[-:]'), arp)] + cands
    except Exception: pass
    for ip in cands:
        if _probe(ip): break
    else:
        ip = None
        if scan:
            from concurrent.futures import ThreadPoolExecutor
            base = '.'.join(last.split('.')[:3]) + '.'
            ips = [base + str(i) for i in range(1, 255)]
            with ThreadPoolExecutor(64) as ex:
                for cand, ok in zip(ips, ex.map(_probe, ips)):
                    if ok: ip = cand; break
        if not ip: return last
    if ip != last: open(LASTF, 'w').write(ip); log('tv ip', ip)
    return ip

# ---------- Télécommande réseau (API Samsung 8002, jeton mémorisé ; 1re fois : la télé demande « Autoriser ») ----------
import base64, ssl
TV = None; TOKF = os.path.join(ROOT, 'tv_token.txt'); APPID = 'SavTVlive1.savtv'
rlock = threading.Lock(); RWS = {'ws': None}
def _ws():
    import websocket
    if RWS['ws']:
        return RWS['ws']
    tok = open(TOKF).read().strip() if os.path.exists(TOKF) else ''
    u = 'wss://%s:8002/api/v2/channels/samsung.remote.control?name=%s' % (tvip(), base64.b64encode(b'Sav TV').decode()) + ('&token=' + tok if tok else '')
    w = websocket.create_connection(u, sslopt={'cert_reqs': ssl.CERT_NONE}, timeout=30)
    for _ in range(5):
        m = json.loads(w.recv())
        if m.get('event') == 'ms.channel.connect':
            t = (m.get('data') or {}).get('token')
            if t: open(TOKF, 'w').write(str(t))
            break
        if m.get('event') == 'ms.channel.unauthorized': w.close(); raise RuntimeError('refusé sur la télé')
    w.settimeout(5); RWS['ws'] = w; return w
def _send(obj):
    with rlock:
        for k in range(2):
            try: _ws().send(json.dumps(obj)); return True
            except Exception as e:
                log('ws err', e); RWS['ws'] = None
                if k: raise
TVS = {'ip': None, 't': 0}
def tvip(refresh=False):
    if refresh or not TVS['ip'] or time.time() - TVS['t'] > 600:
        TVS['ip'] = find_tv(); TVS['t'] = time.time()
    return TVS['ip']
def tv_key(key):
    return _send({'method': 'ms.remote.control', 'params': {'Cmd': 'Click', 'DataOfCmd': key, 'Option': 'false', 'TypeOfRemote': 'SendRemoteKey'}})
def tv_launch(appid, web=True):
    return _send({'method': 'ms.channel.emit', 'params': {'event': 'ed.apps.launch', 'to': 'host', 'data': {'appId': appid, 'action_type': 'DEEP_LINK' if web else 'NATIVE_LAUNCH'}}})
def tv_on():
    if _probe(tvip()): return True
    if time.time() - TVS.get('scan', 0) > 60:
        TVS['scan'] = time.time(); return _probe(tvip(True))
    return False
SLEEP = {'at': 0}
def tv_watch():
    """Démarrage auto : quand la télé s'allume, lance Sav TV. Minuterie veille : KEY_POWER à l'échéance."""
    was = tv_on(); off = 0 if was else time.time()
    while True:
        time.sleep(4)
        on = tv_on()
        if was and not on: off = time.time()
        if on and not was:
            time.sleep(8); RWS['ws'] = None
            # changement d'IP (DHCP) ou micro-coupure : la télé n'était pas éteinte, ne rien relancer par-dessus (27/12)
            if time.time() - SEEN['tv'] < 60 or time.time() - off < 120: log('autostart ignoré : télé déjà allumée')
            else:
                try: log('autostart Sav TV via', launch_sav())
                except Exception as e: log('autostart err', e)
        if not on: RWS['ws'] = None
        was = on
        if SLEEP['at'] and time.time() >= SLEEP['at']:
            SLEEP['at'] = 0
            try: tv_key('KEY_POWER'); log('veille: extinction')
            except Exception as e: log('veille err', e)


# ---------- SmartThings (jeton ~/.config/smartthings/token.env, reste sur le PC) ----------
ST_DEV = os.environ.get('SAVTV_ST_DEVICE', '')
ST_OK = {('custom.picturemode', 'setPictureMode'), ('custom.soundmode', 'setSoundMode'), ('samsungvd.mediaInputSource', 'setInputSource'),
         ('audioVolume', 'setVolume'), ('audioVolume', 'volumeUp'), ('audioVolume', 'volumeDown'), ('audioMute', 'mute'), ('audioMute', 'unmute'),
         ('mediaPlayback', 'play'), ('mediaPlayback', 'pause'), ('mediaPlayback', 'stop'), ('switch', 'off')}
def st_req(path, body=None):
    tok = open(os.path.expanduser('~/.config/smartthings/token.env')).read().split('=', 1)[1].strip()
    rq = urllib.request.Request('https://api.smartthings.com/v1/devices/' + ST_DEV + path, data=json.dumps(body).encode() if body is not None else None,
                                method='POST' if body is not None else 'GET', headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(rq, timeout=15))
def st_state():
    c = st_req('/status')['components']['main']
    g = lambda cap, att: ((c.get(cap) or {}).get(att) or {}).get('value')
    return {'power': g('switch', 'switch'), 'volume': g('audioVolume', 'volume'), 'mute': g('audioMute', 'mute'),
            'picture': g('custom.picturemode', 'pictureMode'), 'pictures': g('custom.picturemode', 'supportedPictureModes'),
            'sound': g('custom.soundmode', 'soundMode'), 'sounds': g('custom.soundmode', 'supportedSoundModes'),
            'input': g('samsungvd.mediaInputSource', 'inputSource'), 'inputs': g('samsungvd.mediaInputSource', 'supportedInputSourcesMap')}

# ---------- Retour automatique dans Sav TV quand une appli est quittée ----------
APPS = ['RN1MCdNq8t.Netflix', 'org.tizen.netflixlowmem', '9Ur5IzDKqV.TizenYouTube', 'xvvl3S1TT1.TizenTubeStandalone', 'Y6A54cEa22.AppleTV',
        'aLlph042JZ.arte', 'tisT7SVUug.tunein', '4fGePcdHle.Playzer', 'r4Ea5HgN2v.Artcast', 'dJWPCtw5Ca.Tetris', 'M4UT1lus24.nutWar',
        'M4UT1lus12.tacks', 'h831r85d4f.EdenSports', 'AGJFlEOkBo.emanual']
AUTOF = os.path.join(ROOT, 'auto_return.txt')  # contenu « off » pour désactiver
def app_state(aid):
    try: return json.loads(urllib.request.urlopen('http://%s:8001/api/v2/applications/%s' % (tvip(), aid), timeout=1.5).read())
    except Exception: return {}
def launch_sav():
    try:
        urllib.request.urlopen(urllib.request.Request('http://%s:8001/api/v2/applications/%s' % (tvip(), APPID), data=b'', method='POST'), timeout=3); return 'rest'
    except Exception as e:
        log('launch rest err', e); tv_launch(APPID); return 'ws'
def app_watch():
    prev = set()
    while True:
        time.sleep(1.5)
        try:
            if os.path.exists(AUTOF) and open(AUTOF).read().strip() == 'off': prev = set(); continue
            if not _probe(tvip()): prev = set(); continue
            vis = {a for a in APPS + [APPID] if app_state(a).get('visible')}
            if prev - {APPID} and not vis:
                time.sleep(1.0)
                if not any(app_state(a).get('visible') for a in APPS + [APPID]):
                    log('retour auto (quitté : %s) via %s' % (','.join(prev), launch_sav()))
            prev = vis
        except Exception as e:
            log('app_watch err', e); time.sleep(5)

# ---------- Données pour l'interface : chiffres, météo, « à la une », images redimensionnées ----------
import hashlib, io
TOP = {'data': {}, 't': 0}; HERO = {'items': [], 't': 0}; IMGC = os.path.join(ROOT, 'imgcache'); os.makedirs(IMGC, exist_ok=True)
def _get(u, timeout=15, headers=None):
    return urllib.request.urlopen(urllib.request.Request(u, headers=headers or {'User-Agent': 'Mozilla/5.0'}), timeout=timeout).read()
def top_refresh():
    d = dict(TOP['data'])
    if not os.path.isdir(os.environ.get('SAVTV_WIDGET', '')): TOP['t'] = time.time(); return
    try:
        r = subprocess.run([sys.executable, '-c', 'import os,sys,json;sys.path.insert(0,os.environ.get("SAVTV_WIDGET",""));import etat_widget as E;print(json.dumps(E.etat()))'],
                           capture_output=True, text=True, timeout=120, cwd=os.environ.get('SAVTV_WIDGET', ''), creationflags=NOWIN, stdin=subprocess.DEVNULL)
        e = json.loads(r.stdout.strip().splitlines()[-1]); d.update({k: e.get(k) for k in ('abos', 'obj', 'vues_hier', 'jour_pari')})
    except Exception as ex: log('top etat err', ex)
    try:
        w = json.loads(_get('https://api.open-meteo.com/v1/forecast?latitude=48.85&longitude=2.35&current=temperature_2m,weather_code&timezone=Europe%2FParis'))['current']
        d['temp'] = round(w['temperature_2m']); d['wcode'] = w['weather_code']
    except Exception as ex: log('meteo err', ex)
    TOP['data'] = d; TOP['t'] = time.time()
def blur_bg(src_bytes, out):
    from PIL import Image, ImageFilter, ImageEnhance
    im = Image.open(io.BytesIO(src_bytes)).convert('RGB').resize((480, 270))
    im = im.filter(ImageFilter.GaussianBlur(10)); im = ImageEnhance.Brightness(im).enhance(0.85); im = ImageEnhance.Color(im).enhance(1.25)
    im = im.resize((1920, 1080), Image.BILINEAR)
    # dégradé vers le fond (#0b0b10) à gauche et en bas, pré-calculé
    g = Image.new('L', (1920, 1080)); px = g.load()
    for x in range(0, 1920, 8):
        for y in range(0, 1080, 8):
            a = max(0.0, min(1.0, 1.25 - x / 1300.0)) * 0.85 + max(0.0, (y - 560) / 520.0) * 0.9
            v = int(255 * min(1.0, a))
            for dx in range(8):
                for dy in range(8): px[x + dx, y + dy] = v
    im = Image.composite(Image.new('RGB', (1920, 1080), (11, 11, 16)), im, g.filter(ImageFilter.GaussianBlur(20)))
    im.save(out, 'JPEG', quality=80, optimize=True, progressive=False)
def hero_refresh():
    try:
        q = 'query{streams(first:14,options:{broadcasterLanguages:[' + (FOY.langue() if FOY else 'fr').upper() + ']}){edges{node{broadcaster{login displayName profileImageURL(width:150)} title viewersCount game{name} previewImageURL(width:1280,height:720)}}}}'
        b = json.dumps({'query': q}).encode()
        r = json.load(urllib.request.urlopen(urllib.request.Request('https://gql.twitch.tv/gql', data=b, headers={'Client-ID': CID, 'Content-Type': 'application/json'}), timeout=15))
        items = []
        for i, e in enumerate(r['data']['streams']['edges'][:12]):
            n = e['node']; raw = _get(n['previewImageURL'] + '?t=%d' % int(time.time()))
            if i < 4: blur_bg(raw, os.path.join(IMGC, 'hero%d.jpg' % i))
            from PIL import Image
            Image.open(io.BytesIO(raw)).convert('RGB').resize((768, 432), Image.LANCZOS).save(os.path.join(IMGC, 'heros%d.jpg' % i), 'JPEG', quality=82)
            items.append({'login': n['broadcaster']['login'], 'name': n['broadcaster']['displayName'], 'title': n['title'], 'viewers': n['viewersCount'],
                          'game': (n.get('game') or {}).get('name', ''), 'bg': '/imgc/hero%d.jpg?v=%d' % (i, int(time.time())), 'thumb': '/imgc/heros%d.jpg?v=%d' % (i, int(time.time()))})
        HERO['items'] = items; HERO['t'] = time.time()
    except Exception as ex: log('hero err', ex)
def data_loop():
    while True:
        try:
            if time.time() - TOP['t'] > 1800: top_refresh()
            if time.time() - HERO['t'] > 180: hero_refresh()
            if not TOP.get('cols'): TOP['cols'] = 1; threading.Thread(target=colors_bg, daemon=True).start()
            if time.time() - HOMEC.get('t', 0) > 90: HOMEC['d'] = home_json(); HOMEC['t'] = time.time()
            if not TOP.get('warm') or time.time() - TOP['warm'] > 1800:
                TOP['warm'] = time.time()
                for fn_ in (yt_warm, pluto_series): threading.Thread(target=fn_, daemon=True).start()
            if time.time() - TOP.get('purge', 0) > 900:
                TOP['purge'] = time.time()
                for f in os.listdir(IMGC):
                    fp = os.path.join(IMGC, f)
                    if not f.startswith('hero') and time.time() - os.path.getmtime(fp) > 7200: os.remove(fp)
        except Exception as ex: log('data_loop err', ex)
        time.sleep(20)
# ---------- Sécurité : /img sur liste blanche, débit par IP, jeton (mode serveur public) ----------
IMG_HOSTS = ('images.pluto.tv', 'samsungcloud.tv', 'plex.tv', 'static-cdn.tv.sfr.net', 'ytimg.com', 'ggpht.com', 'imgur.com', 'dzcdn.net', 'scdn.co',
             'spotifycdn.com', 'wikimedia.org', 'oqee.net', 'jtvnw.net', 'image.tmdb.org', 'images.justwatch.com', 'arte.tv', 'mjh.nz', 'xmltvfr.fr',
             'pluto.tv', 'alloforfait.fr', 'github.io', 'githubusercontent.com')
IMG_MAX = 8 * 1024 * 1024; IMG_TIMEOUT = 10; RATE = {}
APP_TOKEN = os.environ.get('SAVTV_TOKEN', '')
if os.environ.get('SAVTV_HOST'): HOSTIP['ip'] = os.environ['SAVTV_HOST']  # défini sur Oracle -> routes de commande protégées
def img_allowed(u):
    if u.startswith('jf:'): return bool(JFM) and JFM.img_ok(u)
    if u.startswith('asset:'): return re.fullmatch(r'asset:[A-Za-z0-9_.-]{1,80}', u) is not None
    try: pu = urllib.parse.urlsplit(u)
    except Exception: return False
    h = (pu.hostname or '').lower()
    if pu.scheme not in ('http', 'https') or not h or pu.username or pu.password: return False
    if pu.port not in (None, 80, 443): return False
    return any(h == d or h.endswith('.' + d) for d in IMG_HOSTS)
def rate_ok(ip, n=240, per=60):
    now = time.time(); L = [t for t in RATE.get(ip, []) if now - t < per]
    if len(L) >= n: RATE[ip] = L; return False
    L.append(now); RATE[ip] = L
    if len(RATE) > 5000: RATE.clear()
    return True
class _NoBadRedirect(urllib.request.HTTPRedirectHandler):  # chaque redirection est contrôlée AVANT d'être suivie (pas de SSRF)
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        if not img_allowed(newurl): raise ValueError('redirection hors liste')
        return super().redirect_request(req, fp, code, msg, hdrs, newurl)
_IMG_OPENER = urllib.request.build_opener(_NoBadRedirect)
def _get_img(u):
    rq = urllib.request.Request(u, headers={'User-Agent': 'SavTV/1.0 (relais Sav TV)'})
    with _IMG_OPENER.open(rq, timeout=IMG_TIMEOUT) as r:
        if not img_allowed(r.geturl()): raise ValueError('redirection hors liste')
        if int(r.headers.get('Content-Length') or 0) > IMG_MAX: raise ValueError('image trop grosse')
        b = r.read(IMG_MAX + 1)
        if len(b) > IMG_MAX: raise ValueError('image trop grosse')
        return b
APP_EXT = ('.html', '.js', '.css', '.png', '.jpg', '.jpeg', '.woff', '.woff2', '.svg', '.ico', '.webp')
PUBLIC_RE = re.compile(r'^(app(/.*)?|ch/\d{1,4}\.m3u8|img|imgc/heros?\d{1,2}\.jpg|tw/[a-z0-9_]{2,40}/(index\.m3u8|s\d{5}\.ts)|favicon\.ico)$')
def token_ok(handler, path):
    if not APP_TOKEN: return True
    if handler.client_address[0].startswith('127.') and path.startswith('ytp/'): return True
    if PUBLIC_RE.match(path): return True
    qs = urllib.parse.parse_qs(handler.path.split('?', 1)[1] if '?' in handler.path else '')
    t = handler.headers.get('X-SavTV-Token') or (qs.get('tok') or [''])[0]
    return bool(t) and hashlib.sha256(t.encode()).digest() == hashlib.sha256(APP_TOKEN.encode()).digest()
def img_resized(u, w, h, mode):
    from PIL import Image
    w = max(16, min(1920, w)); h = max(16, min(1080, h)); mode = mode if mode in ('contain', 'cover') else 'cover'
    k = hashlib.sha1(('%s|%d|%d|%s' % (u, w, h, mode)).encode()).hexdigest()[:20]
    fp = os.path.join(IMGC, k + ('.png' if mode == 'contain' else '.jpg'))
    if not os.path.exists(fp):
        im = Image.open(os.path.join(APPDIR, 'assets', os.path.basename(u[6:]))) if u.startswith('asset:') else Image.open(io.BytesIO(JFM.img_bytes(u) if u.startswith('jf:') else _get_img(u))); 
        if mode == 'contain':
            im = im.convert('RGBA'); im.thumbnail((w, h), Image.LANCZOS)
            c = Image.new('RGBA', (w, h), (0, 0, 0, 0)); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2), im); c.save(fp, 'PNG', optimize=True)
        else:
            im = im.convert('RGB'); r = max(w / im.width, h / im.height); im = im.resize((max(w, int(im.width * r)), max(h, int(im.height * r))), Image.LANCZOS)
            l, t = (im.width - w) // 2, (im.height - h) // 2; im.crop((l, t, l + w, t + h)).save(fp, 'JPEG', quality=82)
    return fp
FPS = []
SEEN = {'tv': 0, 'up': time.time()}

# ---------- Films gratuits (Pluto TV VOD, Arte direct), « où regarder » (JustWatch FR), liste « À voir » ----------
import uuid
FILMS = {'pluto': None, 't': 0, 'boot': None, 'bt': 0}; WATCHF = os.path.join(ROOT, 'a_voir.json')
def pluto_boot(force=False):
    if force or not FILMS['boot'] or time.time() - FILMS['bt'] > 3000:
        FILMS['boot'] = json.loads(_get('https://boot.pluto.tv/v4/start?appName=web&appVersion=9.0.0&deviceVersion=120.0.0&deviceModel=web&deviceMake=chrome&deviceType=web&clientID='
                                        + str(uuid.uuid4()) + '&clientModelNumber=1.0.0&serverSideAds=false&country=FR')); FILMS['bt'] = time.time()
    return FILMS['boot']
def _pimg(x):
    for c in x.get('covers') or []:
        if c.get('aspectRatio') == '347:500': return c['url'].split('?')[0]
    return ((x.get('featuredImage') or {}).get('path') or '').split('?')[0]
def pluto_catalog():
    if FILMS['pluto'] and time.time() - FILMS['t'] < 3600: return FILMS['pluto']
    b = pluto_boot()
    j = json.loads(_get(b['servers']['vod'] + '/v4/vod/categories?includeItems=true&offset=1000&page=1&sort=number%3Aasc',
                        headers={'Authorization': 'Bearer ' + b['sessionToken'], 'User-Agent': 'Mozilla/5.0'}))
    rows = []
    for c in j.get('categories', []):
        if c.get('name') in ('Hero Carousel',): continue
        items = []
        for x in c.get('items', [])[:40]:
            if x.get('type') != 'movie': continue
            fi = ((x.get('featuredImage') or {}).get('path') or '').split('?')[0]
            items.append({'bg': fi if 'default' not in fi else '', 'id': x['_id'], 't': x.get('name', ''), 'd': x.get('description') or x.get('summary') or '', 'g': x.get('genre', ''),
                          'min': int(int(x.get('duration') or 0) / 60000), 'img': _pimg(x),
                          'y': ((x.get('clip') or {}).get('originalReleaseDate') or '')[:4]})
        if len(items) >= 6: rows.append({'t': c['name'], 'items': items})
    FILMS['pluto'] = rows[:14]; FILMS['t'] = time.time(); return FILMS['pluto']
def pluto_urls(eid):
    b = pluto_boot()
    m = b['servers']['stitcher'] + '/v2/stitch/hls/episode/%s/master.m3u8?' % eid + b['stitcherParams'] + '&jwt=' + b['sessionToken'] + '&masterJWTPassthrough=true'
    L = _get(m).decode().splitlines(); best = None; bw = 0; aud = None
    for i, l in enumerate(L):
        g = re.search(r'BANDWIDTH=(\d+)', l)
        if l.startswith('#EXT-X-STREAM-INF') and g and int(g.group(1)) > bw: bw = int(g.group(1)); best = urllib.parse.urljoin(m, L[i + 1])
        if l.startswith('#EXT-X-MEDIA:TYPE=AUDIO') and aud is None: aud = urllib.parse.urljoin(m, re.search(r'URI="([^"]+)"', l).group(1))
    return best, aud
def arte_live():
    s = json.loads(_get('https://api.arte.tv/api/player/v2/config/fr/LIVE'))['data']['attributes']
    return [x['url'] for x in s['streams'] if 'artelive_fr' in x['url']][0], s['metadata'].get('title', '')
JWQ = 'query S($q:String!){popularTitles(country:FR,first:8,filter:{searchQuery:$q}){edges{node{objectType content(country:FR,language:"fr"){title originalReleaseYear posterUrl shortDescription} offers(country:FR,platform:WEB){monetizationType presentationType package{clearName shortName}}}}}}'
def where(q):
    j = json.loads(_get('https://apis.justwatch.com/graphql', headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'}) if False else
                   urllib.request.urlopen(urllib.request.Request('https://apis.justwatch.com/graphql', data=json.dumps({'query': JWQ, 'variables': {'q': q}}).encode(),
                                                                 headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'}), timeout=15).read())
    out = []
    for e in j['data']['popularTitles']['edges']:
        n = e['node']; c = n['content']; offers = {}
        for o in n['offers']:
            k = o['package']['clearName']; offers.setdefault(k, {'name': k, 'code': o['package']['shortName'], 'types': []})
            if o['monetizationType'] not in offers[k]['types']: offers[k]['types'].append(o['monetizationType'])
        pu = c.get('posterUrl') or ''
        out.append({'t': c['title'], 'y': c.get('originalReleaseYear'), 'kind': n['objectType'], 'd': c.get('shortDescription') or '',
                    'img': ('https://images.justwatch.com' + pu.replace('{profile}', 's592').replace('{format}', 'jpg')) if pu else '', 'offers': list(offers.values())})
    return out
def _jf_fix(d):
    d['items'] = sum(len(r['items']) for r in d['rows'][1:3]); return d if d['items'] else {'items': 0}
def jf_home():
    """Jellyfin portable (8097) : compte + rangées Reprendre / Ajoutés récemment. Jeton dans ~/.config/jellyfin/savtv.env."""
    try: E = dict(l.strip().split('=', 1) for l in open(os.path.expanduser('~/.config/jellyfin/savtv.env')) if '=' in l)
    except Exception: return {'items': 0}
    H = {'Authorization': 'MediaBrowser Client="SavTV", Device="relais", DeviceId="savtv-relay", Version="1.0", Token="%s"' % E['JELLYFIN_TOKEN']}
    u = E['JELLYFIN_URL']; uid = E['JELLYFIN_USERID']; PUB = 'http://%s:%s' % (HOSTIP['ip'], u.rsplit(':', 1)[1])
    try:
        c = json.loads(_get(u + '/Items/Counts', headers=H, timeout=5)); n = c.get('MovieCount', 0) + c.get('EpisodeCount', 0)
        if not n: return {'items': 0}
        def rows(path):
            j = json.loads(_get(u + path, headers=H, timeout=10)); L = j.get('Items', j) if isinstance(j, dict) else j
            return [{'id': x['Id'], 't': x.get('Name', ''), 'y': x.get('ProductionYear'), 'd': x.get('Overview', ''), 'min': int((x.get('RunTimeTicks') or 0) / 6e8),
                     'pos': int(((x.get('UserData') or {}).get('PlaybackPositionTicks') or 0) / 1e7),
                     'img': PUB + '/Items/%s/Images/Primary?maxWidth=440' % x['Id'], 'g': ', '.join(x.get('Genres') or [])[:40]} for x in L if not x.get('Name', '').startswith("Enregistrement de l'écran")]
        R = None
        return _jf_fix({'items': n, 'tok': E['JELLYFIN_TOKEN'], 'base': PUB,
                'rows': [{'t': 'Reprendre', 'items': rows('/Users/%s/Items/Resume?Limit=20&MediaTypes=Video' % uid)},
                         {'t': 'Ajoutés récemment', 'items': rows('/Users/%s/Items/Latest?Limit=30&IncludeItemTypes=Movie,Episode' % uid)},
                         {'t': 'Films', 'items': rows('/Users/%s/Items?Recursive=true&IncludeItemTypes=Movie&SortBy=SortName&Limit=200' % uid)},
                         {'t': 'Séries', 'items': rows('/Users/%s/Items?Recursive=true&IncludeItemTypes=Episode&SortBy=SeriesSortName&Limit=200' % uid)}]})

    except Exception as e: log('jf err', e); return {'items': 0}
def watch_get():
    try: return json.load(open(WATCHF, encoding='utf-8'))
    except Exception: return []

# ---------- Chaînes TV (catalogue unique numéroté, contrôle des chaînes mortes toutes les 6 h) ----------
import chaines
CH = {'t': 0, 'busy': False}
def ch_loop():
    while True:
        try:
            age = time.time() - (chaines.load().get('t') or 0)
            if age > 6 * 3600 and not CH['busy']:
                CH['busy'] = True; n = len(chaines.refresh()); log('chaines refresh', n)
                if n and age > 7 * 24 * 3600: CH['epg_now'] = True  # 1er démarrage (pas de liste) : guide tout de suite
        except Exception as e: log('chaines err', e)
        finally: CH['busy'] = False
        time.sleep(600)
import epg as EPGM
try:
    import remote as RMT  # télécommande sur téléphone : /remote (page du téléphone), /remote/api/..., /remote/tv/... (réseau local seulement)
    RMT.bind(sys.modules[__name__])
except Exception as e_: RMT = None; log('remote absent', e_)
try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)
except Exception as e_: JFM = None; log('jf absent', e_)
try: import fdl as FDLM  # téléchargements gratuits de l'appli PC Films (films_pc) : /fdl/jobs.json, /fdl/v/<job>/...
except Exception as e_: FDLM = None; log('fdl absent', e_)
try: import dl as DLM  # Telechargements Radarr/Sonarr (routes /dl/...)
except Exception as e_: DLM = None; log('dl absent', e_)
try:
    import search as SRCHM  # recherche unifiée : /search?q=&s=local|tw|yt|mus|jw|all, /search/suggest (jeton : token_ok comme partout)
    SRCHM.bind(sys.modules[__name__])
except Exception as e_: SRCHM = None; log('search absent', e_)
try: import foyer as FOY  # profil du foyer : routes /foyer/..., chaînes YouTube, streamers Twitch, pays du top musique
except Exception as e_: FOY = None; log('foyer absent', e_)
try:
    import guide2 as G2M  # Guide TV : /guide2/grid.json, prog.json, cesoir.json, rappels (profil du foyer)
    G2M.bind(sys.modules[__name__])
except Exception as e_: G2M = None; log('guide2 absent', e_)
def epg_loop():
    while True:
        try:
            if chaines.load().get('list') and (time.time() - (EPGM.load().get('t') or 0) > 7200 or CH.get('epg_now')):
                CH['epg_now'] = False; log('epg', len(EPGM.build()))
        except Exception as e: log('epg err', e)
        time.sleep(60 if CH.get('epg_now') or not chaines.load().get('list') else 300)
def ch_find(num):
    for c in chaines.load().get('list', []):
        if c['num'] == num: return c

# ---------- Accueil façon Apple TV : données agrégées + couleur dominante des logos ----------
COLF = os.path.join(ROOT, 'colors.json')
try: COLC = json.load(open(COLF, encoding='utf-8'))
except Exception: COLC = {}
def dom_color(u):
    if not u: return '#2a2a33'
    if u in COLC: return COLC[u]
    try:
        from PIL import Image
        im = Image.open(os.path.join(APPDIR, 'assets', os.path.basename(u[6:]))) if u.startswith('asset:') else Image.open(io.BytesIO(_get(u, timeout=8)))
        im = im.convert('RGBA').resize((48, 48)); best = {}; lum = []; n = 0
        for r, g, b, a in im.getdata():
            if a < 128: continue
            n += 1; lum.append(0.3 * r + 0.59 * g + 0.11 * b)
            if (r > 225 and g > 225 and b > 225) or (r < 25 and g < 25 and b < 25): continue
            k = (r // 32, g // 32, b // 32); s = best.setdefault(k, [0, 0, 0, 0]); s[0] += r; s[1] += g; s[2] += b; s[3] += 1
        sat = [v for v in best.values() if max(v[:3]) - min(v[:3]) > 40 * v[3]]
        if best and sum(v[3] for v in sat) > 0.25 * max(1, n):
            s = max(sat, key=lambda v: v[3]); r, g, b = [int(v / s[3] * 0.62) for v in s[:3]]; c = '#%02x%02x%02x' % (r, g, b)
        else:
            m = sorted(lum)[len(lum) // 2] if lum else 0
            c = '#ececf0' if m < 110 else '#1c1c22'
    except Exception: c = '#2a2a33'
    COLC[u] = c
    if len(COLC) % 20 == 0:
        try: json.dump(COLC, open(COLF, 'w', encoding='utf-8'))
        except Exception: pass
    return c
def colors_bg():
    for c in chaines.load().get('list', []):
        if c.get('l') and c['l'] not in COLC: dom_color(c['l'])
    json.dump(COLC, open(COLF, 'w', encoding='utf-8'))
HOMEC = {}
# ---------- YouTube (créateurs FR, RSS) + Musique (classements publics) + séries Pluto ----------
YTDLP = shutil.which('yt-dlp') or ('yt-dlp' if os.name == 'nt' else 'yt-dlp')
YT_CH = ['UCWeg2Pkate69NFdBeuRFTAw', 'UCL9aTJb0ur4sovxcppAopEw', 'UCo3i0nUzZjjLuM7VjAVz4zA', 'UCpWaR3gNAQGsX48cIlQC0qw', 'UCYpRDnhk5H8h16jpS84uqsA',
         'UCyWqModMQlbIo8274Wh_ZsQ', 'UCUl7mwOyySfZzUkq4H29nug', 'UCCFqUJYKT97UerMmb6DM0bw', 'UCwkYvTKKpAV5532Tuu9BLGw']
YTC = {'t': 0, 'd': []}; MUS = {'t': 0, 'd': None, 'q': {}}; SER = {'t': 0, 'd': []}
def ykey(vid): return 'y_' + vid.encode().hex()
def yt_chaines(): return FOY.yt_ids(40) if FOY else []  # chaînes YouTube du foyer (profil.json), 40 au plus pour les flux RSS
def yt_rows():
    CH_ = yt_chaines()
    if YTC['d'] and time.time() - YTC['t'] < 1800 and YTC.get('ids') == CH_: return YTC['d']
    import xml.etree.ElementTree as ET
    ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015', 'm': 'http://search.yahoo.com/mrss/'}
    def one(ch):
        try:
            r = ET.fromstring(_get('https://www.youtube.com/feeds/videos.xml?channel_id=' + ch)); out = []
            for e in r.findall('a:entry', ns)[:15]:
                vid = e.find('yt:videoId', ns).text; lk = e.find('a:link', ns).get('href', '')
                if '/shorts/' in lk: continue
                out.append({'k': ykey(vid), 'id': vid, 't': e.find('a:title', ns).text, 'ch': e.find('a:author/a:name', ns).text,
                            'p': e.find('a:published', ns).text, 'img': 'https://i.ytimg.com/vi/%s/hqdefault.jpg' % vid})
                if len(out) >= 3: break
            return out
        except Exception as ex: log('yt rss', ch, ex); return []
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(6) as ex: L = [x for r in ex.map(one, CH_) for x in r]
    L.sort(key=lambda x: x['p'], reverse=True)
    if L or not CH_: YTC['d'] = L[:20]; YTC['t'] = time.time(); YTC['ids'] = CH_
    return YTC['d']
def mus_perso(d):  # favoris musique du foyer : clé y_… (vidéo YouTube) ou q_f… (recherche « artiste titre »)
    d = dict(d); F = []
    for x in (FOY.mus_fav() if FOY else []):
        if x.get('y'): k = ykey(x['y'])
        else: k = 'q_f' + hashlib.md5(x.get('q', '').encode()).hexdigest()[:10]; MUS['q'][k] = x.get('q', '')
        F.append({'k': k, 'id': x.get('id', ''), 't': x.get('t', ''), 'a': x.get('a', ''), 'img': x.get('img', '')})
    d['fav'] = F; return d
MUSL = threading.Lock()  # qa_musique : un seul calcul du top musique à la fois
def music_json():
    with MUSL: return _music_json_calc()
def _music_json_calc():
    SRC_ = FOY.mus_sources() if FOY else {'pays': 'FR', 'nom': 'France', 'ytm': None, 'deezer': 1109890291, 'spotify': '37i9dQZEVXbIPWwFssbupI'}
    if MUS['d'] and time.time() - MUS['t'] < 3 * 3600 and MUS.get('c') == SRC_['pays']: return mus_perso(MUS['d'])
    d = {'ytm': [], 'spotify': [], 'deezer': [], 'pays': SRC_['nom']}; Q = {}
    try:
        r = subprocess.run([YTDLP, '--flat-playlist', '-J', '--playlist-end', '20', 'https://www.youtube.com/playlist?list=' + (SRC_['ytm'] or 'PL4fGSI1pDJn4jkpIghTDva5AhM3tkkwc9')],
                           capture_output=True, text=True, encoding='utf-8', timeout=120, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        for e in json.loads(r.stdout)['entries']:
            d['ytm'].append({'k': ykey(e['id']), 't': e.get('title', ''), 'a': e.get('channel') or e.get('uploader') or '', 'img': 'https://i.ytimg.com/vi/%s/hqdefault.jpg' % e['id']})
    except Exception as ex: log('music ytm', ex)
    try:
        for i, x in enumerate(json.loads(_get(('https://api.deezer.com/playlist/%s/tracks?limit=20' % SRC_['deezer']) if SRC_['deezer'] else 'https://api.deezer.com/chart/0/tracks?limit=20'))['data'][:20]):
            k = 'q_d%d' % i; Q[k] = '%s %s' % (x['artist']['name'], x['title'])
            d['deezer'].append({'k': k, 't': x['title'], 'a': x['artist']['name'], 'img': x['album']['cover_xl']})
    except Exception as ex: log('music deezer', ex)
    try:
        t = _get('https://open.spotify.com/embed/playlist/' + (SRC_['spotify'] or '37i9dQZEVXbMDoHDwVN2tF')).decode('utf-8', 'replace')
        ent = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S).group(1))['props']['pageProps']['state']['data']['entity']
        def th(tr):
            try: return json.loads(_get('https://open.spotify.com/oembed?url=' + urllib.parse.quote(tr['uri'])))['thumbnail_url']
            except Exception: return ''
        T = ent['trackList'][:20]
        import concurrent.futures as cf
        with cf.ThreadPoolExecutor(6) as ex: imgs = list(ex.map(th, T))
        for i, (tr, im) in enumerate(zip(T, imgs)):
            a = (tr.get('subtitle') or '').replace('\xa0', ' '); k = 'q_s%d' % i; Q[k] = '%s %s' % (a, tr['title'])
            d['spotify'].append({'k': k, 't': tr['title'], 'a': a, 'img': im})
    except Exception as ex: log('music spotify', ex)
    MUS['q'].update(Q)
    if d['ytm'] or d['deezer'] or d['spotify']: MUS['d'] = d; MUS['t'] = time.time(); MUS['c'] = SRC_['pays']
    return mus_perso(d)
def pluto_series():
    if SER['d'] and time.time() - SER['t'] < 6 * 3600: return SER['d']
    b = pluto_boot(); hd = {'Authorization': 'Bearer ' + b['sessionToken'], 'User-Agent': 'Mozilla/5.0'}
    j = json.loads(_get(b['servers']['vod'] + '/v4/vod/categories?includeItems=true&offset=1000&page=1&sort=number%3Aasc', headers=hd))
    cats = []; seen = set()
    for c in j.get('categories', []):
        if c.get('name') in ('Hero Carousel',): continue
        it = [x for x in c.get('items', []) if x.get('type') == 'series' and x['_id'] not in seen][:14]
        if len(it) >= 6:
            for x in it: seen.add(x['_id'])
            cats.append((c['name'], it))
        if len(cats) >= 4: break
    def ep1(x):
        try:
            s = json.loads(_get(b['servers']['vod'] + '/v4/vod/series/%s/seasons?offset=1000&page=1' % x['_id'], headers=hd))
            e = s['seasons'][0]['episodes'][0]; fi = ((x.get('featuredImage') or {}).get('path') or '').split('?')[0]
            return {'id': e['_id'], 'series': 1, 't': x.get('name', ''), 'ep': 'S%s É%s · %s' % (e.get('season', 1), e.get('number', 1), e.get('name', '')),
                    'd': x.get('description') or x.get('summary') or '', 'g': x.get('genre', ''), 'min': int(int(e.get('duration') or 0) / 60000),
                    'img': _pimg(x), 'bg': fi if 'default' not in fi else '', 'y': ''}
        except Exception: return None
    import concurrent.futures as cf
    rows = []
    with cf.ThreadPoolExecutor(8) as ex:
        for n, it in cats:
            L = [y for y in ex.map(ep1, it) if y]
            if L: rows.append({'t': n, 'items': L})
    if rows: SER['d'] = rows; SER['t'] = time.time()
    return SER['d']
YTU = {}  # clé -> (t, vu, au) : URL googlevideo résolues à l'avance (valables ~6 h, gardées 3 h)
def yt_prefetch(keys):
    import concurrent.futures as cf
    todo = [k for k in keys if k not in YTU or time.time() - YTU[k][0] > 3 * 3600]
    def one(k):
        try: YTU[k] = (time.time(),) + _yt_resolve(k, False)
        except Exception as e: log('yt prefetch', k, str(e)[:120])
    with cf.ThreadPoolExecutor(1) as ex: list(ex.map(one, todo))  # antibot (antibot_hooks) : ytv sérialise, pas de rafale
    if todo: log('yt prefetch', len(todo), 'résolues')
def yt_warm():
    try:
        K = [x['k'] for x in yt_rows()]
        M = music_json(); K += [x['k'] for c in ('ytm', 'spotify', 'deezer') for x in (M.get(c) or [])]
        yt_prefetch(K)
    except Exception as e: log('yt warm', e)
def yt_urls(login):
    c = YTU.get(login)
    if c and time.time() - c[0] < 3 * 3600: return c[1], c[2]
    r = _yt_resolve(login); YTU[login] = (time.time(),) + r; return r
def _yt_resolve(login, now=True):
    if ytv:
        try: return ytv.relay_resolve(login, MUS['q'].get(login, ''), now)
        except Exception as e:
            log('ytv resolve', login, str(e)[:120])
            if not now: raise  # antibot (antibot_hooks) : pas de 2e yt-dlp en pré-chargement
    if login.startswith('y_'): src = 'https://www.youtube.com/watch?v=' + bytes.fromhex(login[2:]).decode()
    else: src = 'ytsearch1:' + MUS['q'].get(login, '') + ' clip officiel'
    r = subprocess.run([YTDLP, '-g', '-f', 'bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[ext=mp4]', src], capture_output=True, text=True, timeout=90,
                       stdin=subprocess.DEVNULL, creationflags=NOWIN)
    L = [l for l in r.stdout.splitlines() if l.startswith('http')]
    if not L: raise Exception('yt-dlp: ' + r.stderr[-200:])
    return L[0], (L[1] if len(L) > 1 else None)

try:
    import ytv; ytv.bind(YTU=YTU, log=log, music=music_json)
except Exception as e_: ytv = None; log('ytv absent', e_)
try:
    import delegue as DLG  # YouTube sur Oracle : lecture par le relais du PC (tunnel SSH), sinon YouTube/Musique masqués ; serveur délégué 127.0.0.1 sur le PC
    DLG.bind(sys.modules[__name__])
except Exception as e_: DLG = None; log('delegue absent', e_)
try:
    import replay as RPLM  # replay Arte / france.tv : /replay/home.json, item.json, start, hls/... (voir replay.py)
    RPLM.bind(sys.modules[__name__])
except Exception as e_: RPLM = None; log('replay absent', e_)
try:
    import delegue as DLG  # YouTube sur Oracle : lecture par le relais du PC (tunnel SSH), sinon YouTube/Musique masqués ; serveur délégué 127.0.0.1 sur le PC
    DLG.bind(sys.modules[__name__])
except Exception as e_: DLG = None; log('delegue absent', e_)
def home_json():
    now = time.time(); E = EPGM.load().get('epg', {}); L = chaines.load().get('list', []); live = []
    for c in L:
        if c['num'] >= 30 and len(live) >= 12: break
        P = [p for p in E.get(str(c['num']), []) if p[1] > now and p[0] <= now + 60]
        if not P: continue
        p = P[0]; nx = P[1] if len(P) > 1 else None
        if c['num'] < 30 or len(p) > 3:
            live.append({'num': c['num'], 'n': c['n'], 'l': c.get('l', ''), 'col': dom_color(c.get('l', '')), 't': p[2], 's': p[0], 'e': p[1],
                         'img': p[3] if len(p) > 3 else '', 'nx': nx[2] if nx else ''})
    films = []
    try:
        for r in pluto_catalog()[:4]: films.append({'t': r['t'], 'items': [x for x in r['items'] if x.get('bg')][:16]})
    except Exception as e: log('home films', e)
    tw = [{'login': h['login'], 'name': h['name'], 'title': h['title'], 'viewers': h['viewers'], 'game': h['game'], 'img': h['thumb']} for h in HERO['items']]
    try:  # streamers du foyer en direct d'abord (profil.json), puis les tops
        F_ = FOY.tw_live() if FOY else []
        if F_:
            lg_ = {x['login'] for x in F_}
            tw = [{'login': x['login'], 'name': x['name'], 'title': x['title'], 'viewers': x['viewers'], 'game': x['game'], 'fav': 1,
                   'img': '/img?m=cover&w=768&h=432&u=' + urllib.parse.quote(x['preview'] + '?t=%d' % int(time.time() // 120), safe='')} for x in F_] + [x for x in tw if x['login'] not in lg_]
    except Exception as e: log('home tw foyer', e)
    try: yt = yt_rows()
    except Exception as e: yt = []; log('home yt', e)
    return {'t': now, 'live': live, 'youtube': yt, 'twitch': tw, 'films': films}

def watchdog():
    while True:
        time.sleep(5)
        with lock:
            if cur['proc'] and time.time() - cur['last'] > (1200 if (cur['login'] or '').startswith(('p_', 'y_', 'q_')) else 40): log('idle stop', cur['login']); stop(); cur['login'] = None

_REL = {'t': 0, 'v': ''}
def app_rel():
    """Identifiant de la version servie (/version 'rel', appli : rechargement sur les menus) : pc\\version.txt + empreinte du code de l'appli."""
    if time.time() - _REL['t'] < 30: return _REL['v']
    import hashlib
    h = hashlib.sha1()
    try: v = open(os.path.join(os.path.dirname(ROOT), 'pc', 'version.txt'), encoding='utf-8').read().strip()
    except OSError: v = ''
    try:
        for f in sorted(os.listdir(APPDIR)):
            if os.path.splitext(f)[1].lower() in ('.html', '.js', '.css'):
                st = os.stat(os.path.join(APPDIR, f)); h.update(('%s:%d:%d;' % (f, st.st_size, st.st_mtime_ns)).encode())
    except OSError: pass
    _REL.update(t=time.time(), v=(v + '-' if v else '') + h.hexdigest()[:10])
    return _REL['v']

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body=b'', ctype='text/plain'):
        self.send_response(code); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'max-age=86400' if ctype.startswith('image/') else 'no-cache'); self.send_header('Content-Length', str(len(body)))
        try: self.end_headers(); self.wfile.write(body)
        except (ConnectionError, OSError): pass
    def do_OPTIONS(self):
        self.send_response(204); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-SavTV-Token'); self.send_header('Content-Length', '0'); self.end_headers()
    def do_POST(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if not token_ok(self, '/'.join(p)): return self.send(401, b'jeton requis')
        if p and p[0] == 'foyer' and FOY: return FOY.handle_post(self, p[1:])
        if p and p[0] == 'dl' and DLM: return DLM.handle_post(self, p[1:])
        return self.send(404)
    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        hh_ = (self.headers.get('Host') or '').split(':')[0]
        if is_tv(self.client_address[0]) and p != ['fps'] and p[:2] != ['remote', 'tv']: SEEN['tv'] = time.time()  # seulement la Samsung (voir is_tv)
        if not token_ok(self, '/'.join(p)): return self.send(401, b'jeton requis')
        if re.fullmatch(r'\d+\.\d+\.\d+\.\d+', hh_) and not hh_.startswith('127.') and not APP_TOKEN: HOSTIP['ip'] = hh_  # Oracle : jamais depuis un en-tête Host anonyme (SAVTV_HOST)
        if DLG and DLG.route(self, p): return  # Oracle : YouTube/Musique par le PC ou masqués proprement (delegue.py)

        if len(p) == 3 and p[0] == 'ytp' and self.client_address[0].startswith('127.'):  # googlevideo par tranches de 10 Mo (sinon bridé à ~0,8 Mo/s)
            c = YTU.get(p[1])
            if not c or p[2] not in ('v', 'a'): return self.send(404)
            u = c[1] if p[2] == 'v' else c[2]
            if not u: return self.send(404)
            m_ = re.search(r'[&?]clen=(\d+)', u); clen = int(m_.group(1)) if m_ else 0
            rg = re.match(r'bytes=(\d+)-', self.headers.get('Range') or ''); s0 = int(rg.group(1)) if rg else 0
            if not clen: return self.send(502)
            self.send_response(206 if rg else 200); self.send_header('Content-Type', 'application/octet-stream'); self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(clen - s0))
            if rg: self.send_header('Content-Range', 'bytes %d-%d/%d' % (s0, clen - 1, clen))
            self.end_headers(); pos = s0; CH = 10 * 1024 * 1024
            try:
                tries = 0
                while pos < clen:  # une tranche coupée avant sa fin (googlevideo « partial file ») est redemandée depuis pos, 3 fois au plus
                    e_ = min(clen - 1, pos + CH - 1)
                    try:
                        with urllib.request.urlopen(urllib.request.Request(u + '&range=%d-%d' % (pos, e_), headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as r_:
                            while True:
                                b_ = r_.read(256 * 1024)
                                if not b_: break
                                self.wfile.write(b_); pos += len(b_)
                    except (urllib.error.URLError, TimeoutError, http.client.IncompleteRead) as ex_:
                        if isinstance(ex_, http.client.IncompleteRead) and ex_.partial: self.wfile.write(ex_.partial); pos += len(ex_.partial)
                    if pos <= e_:
                        tries += 1
                        if tries > 3: break
                    else: tries = 0
            except (ConnectionError, OSError, urllib.error.URLError): pass
            return
        if p == ['idle']: return self.send(200, json.dumps({'tv_s': int(time.time() - SEEN['tv']), 'stream_s': int(time.time() - cur['last']) if cur['last'] else 99999, 'up_s': int(time.time() - SEEN['up']), 'stream_on': bool(cur['proc'] and cur['proc'].poll() is None) or twfast.playing()}).encode(), 'application/json')
        if p == ['ping']: return self.send(200, b'ok')
        if p == ['perf_flags.json']:  # PERF_FLAGS (perf_hooks.py) : variante A/B de l'accueil, relue à chaque requête
            try: return self.send(200, open(os.path.join(ROOT, 'perf_flags.json'), 'rb').read(), 'application/json')
            except Exception: return self.send(200, b'{"v":"A","flags":[]}', 'application/json')
        if p and p[0] == 'remote': return RMT.handle(self, p[1:]) if RMT else self.send(404)
        if p == ['version']:
            try: av = re.search(r'<widget[^>]*version="([\d.]+)"', open(os.path.join(APPDIR, 'config.xml'), encoding='utf-8').read()).group(1)
            except Exception: av = ''
            return self.send(200, json.dumps({'app': av, 'api': 1, 'rel': app_rel()}).encode(), 'application/json')
        if p == [''] or p == ['app']: self.send_response(302); self.send_header('Location', '/app/index.html'); self.end_headers(); return
        if p and p[0] == 'app':
            rel = '/'.join(p[1:]) or 'index.html'
            fp = os.path.normpath(os.path.join(APPDIR, rel))
            if (not fp.startswith(os.path.normpath(APPDIR) + os.sep) or not os.path.isfile(fp) or os.path.splitext(fp)[1].lower() not in APP_EXT
                    or any(x.startswith('.') or x in ('tests', 'android', 'node_modules') or '.bak' in x for x in rel.replace('\\', '/').split('/'))): return self.send(404)
            ext = os.path.splitext(fp)[1].lower()
            ct = {'.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff': 'font/woff', '.svg': 'image/svg+xml'}.get(ext, 'application/octet-stream')
            return self.send(200, open(fp, 'rb').read(), ct)
        if p and p[0] == 'search': return SRCHM.handle(self, p[1:]) if SRCHM else self.send(404)
        if p and p[0] == 'jf': return JFM.handle(self, p[1:]) if JFM else self.send(404)
        if p and p[0] == 'fdl': return FDLM.handle(self, p[1:]) if FDLM else self.send(404)
        if p and p[0] == 'dl': return DLM.handle(self, p[1:]) if DLM else self.send(404)
        if p and p[0] == 'guide2': return G2M.handle(self, p[1:]) if G2M else self.send(404)
        if p and p[0] == 'foyer': return FOY.handle(self, p[1:]) if FOY else self.send(404)
        if p and p[0] == 'yt' and ytv: return ytv.handle(self, p[1:])
        if p and p[0] == 'replay': return RPLM.handle(self, p[1:]) if RPLM else self.send(404)
        if p and p[0] == 'films':
            qs = urllib.parse.parse_qs(self.path.split('?', 1)[1] if '?' in self.path else '')
            try:
                if p[1:] == ['series.json']: return self.send(200, json.dumps(pluto_series(), ensure_ascii=False).encode(), 'application/json')
                if p[1:] == ['pluto.json']: return self.send(200, json.dumps(pluto_catalog(), ensure_ascii=False).encode(), 'application/json')
                if p[1:] == ['arte.json']: u, t = arte_live(); return self.send(200, json.dumps({'title': t}, ensure_ascii=False).encode(), 'application/json')
                if p[1:] == ['where.json']: return self.send(200, json.dumps(where(qs.get('q', [''])[0][:80]), ensure_ascii=False).encode(), 'application/json')
                if p[1:] == ['avoir.json']:
                    L = watch_get()
                    if 'add' in qs:
                        it = json.loads(qs['add'][0]); L = [x for x in L if x.get('k') != it.get('k')]; L.insert(0, it)
                    if 'del' in qs: L = [x for x in L if x.get('k') != qs['del'][0]]
                    if 'add' in qs or 'del' in qs: json.dump(L[:200], open(WATCHF, 'w', encoding='utf-8'), ensure_ascii=False)
                    return self.send(200, json.dumps(L, ensure_ascii=False).encode(), 'application/json')
                if p[1:] == ['jellyfin.json']: return self.send(410, b'remplace par /jf')  # ancien chemin : ne renvoie plus le jeton Jellyfin
            except Exception as e:
                log('films err', p, e); return self.send(502, json.dumps({'err': str(e)[:200]}).encode(), 'application/json')
            return self.send(404)
        if p == ['music.json']: return self.send(200, json.dumps(music_json(), ensure_ascii=False).encode(), 'application/json')
        if p == ['home.json']: return self.send(200, json.dumps(HOMEC.get('d') or home_json(), ensure_ascii=False).encode(), 'application/json')
        if p == ['epg.json']:
            now = time.time(); out = {}
            for k, L in EPGM.load().get('epg', {}).items():
                L = [x for x in L if x[1] > now][:2]
                if L: out[k] = L
            return self.send(200, json.dumps(out, ensure_ascii=False).encode(), 'application/json')
        if p == ['chaines.json']:
            d = chaines.load(); L = [{'num': c['num'], 'n': c['n'], 'l': c.get('l', ''), 's': c['src'], 'h': c.get('h', 0), 'col': COLC.get(c.get('l', ''), '#2a2a33')} for c in d.get('list', [])]
            return self.send(200, json.dumps({'t': d.get('t'), 'list': L}, ensure_ascii=False).encode(), 'application/json')
        if len(p) == 2 and p[0] == 'ch' and re.fullmatch(r'\d{1,4}\.m3u8', p[1]):
            c = ch_find(int(p[1][:-5]))
            if not c: return self.send(404)
            try:
                var, hgt, master = chaines.best_variant(c)
                if master: return self.send(200, master.encode(), 'application/vnd.apple.mpegurl')
                self.send_response(302); self.send_header('Location', var); self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers(); return
            except Exception as e: log('ch err', c['n'], e); return self.send(502, str(e)[:100].encode())
        if p == ['top.json']: return self.send(200, json.dumps(TOP['data']).encode(), 'application/json')
        if p == ['hero.json']: return self.send(200, json.dumps(HERO['items'], ensure_ascii=False).encode(), 'application/json')
        if len(p) == 2 and p[0] == 'imgc' and re.fullmatch(r'heros?\d{1,2}\.jpg', p[1]):
            fp = os.path.join(IMGC, p[1]); return self.send(200, open(fp, 'rb').read(), 'image/jpeg') if os.path.exists(fp) else self.send(404)
        if p == ['img']:
            qs = urllib.parse.parse_qs(self.path.split('?', 1)[1] if '?' in self.path else '')
            try:
                u_ = qs.get('u', [''])[0]
                if not img_allowed(u_): return self.send(403, b'domaine non autorise')
                w_, h_, m_ = int(qs.get('w', ['200'])[0]), int(qs.get('h', ['120'])[0]), qs.get('m', ['contain'])[0]
                kk_ = hashlib.sha1(('%s|%d|%d|%s' % (u_, max(16, min(1920, w_)), max(16, min(1080, h_)), m_ if m_ in ('contain', 'cover') else 'cover')).encode()).hexdigest()[:20]
                cached = any(os.path.exists(os.path.join(IMGC, kk_ + e)) for e in ('.png', '.jpg'))
                if not cached and not rate_ok(self.client_address[0]): return self.send(429, b'trop de requetes')
                fp = img_resized(u_, w_, h_, m_)
                return self.send(200, open(fp, 'rb').read(), 'image/png' if fp.endswith('.png') else 'image/jpeg')
            except Exception as e: log('img err', e); return self.send(404)
        if p and p[0] == 'fps':
            if len(p) > 1: FPS.append(time.strftime('%H:%M:%S ') + urllib.parse.unquote(p[1])); del FPS[:-50]; log('fps', urllib.parse.unquote(p[1]))
            return self.send(200, json.dumps(FPS).encode(), 'application/json')
        if p and p[0] == 'log': log('tv:', urllib.parse.unquote('/'.join(p[1:]))[:500]); return self.send(200, b'ok')
        if len(p) == 2 and p[0] in ('key', 'launch', 'sleep'):
            try:
                if p[0] == 'key' and re.fullmatch(r'KEY_[A-Z0-9_]{1,20}', p[1]): tv_key(p[1])
                elif p[0] == 'launch' and re.fullmatch(r'[A-Za-z0-9._-]{3,60}', p[1]): tv_launch(p[1], '.' in p[1])
                elif p[0] == 'sleep' and p[1].isdigit(): SLEEP['at'] = time.time() + 60 * int(p[1]) if int(p[1]) else 0
                else: return self.send(400)
                left = max(0, int((SLEEP['at'] - time.time()) / 60)) if SLEEP['at'] else 0
                return self.send(200, json.dumps({'ok': True, 'sleep': left}).encode(), 'application/json')
            except Exception as e:
                return self.send(502, json.dumps({'ok': False, 'err': str(e)}).encode(), 'application/json')
        if p and p[0] == 'st':
            try:
                if p[1:] == ['state']: return self.send(200, json.dumps(st_state(), ensure_ascii=False).encode(), 'application/json')
                cap, com = p[1], p[2]; arg = urllib.parse.unquote(p[3]) if len(p) > 3 else None
                if (cap, com) not in ST_OK: return self.send(400)
                if arg is not None and com == 'setVolume': arg = int(arg)
                st_req('/commands', {'commands': [{'component': 'main', 'capability': cap, 'command': com, 'arguments': [] if arg is None else [arg]}]})
                return self.send(200, json.dumps(st_state(), ensure_ascii=False).encode(), 'application/json')
            except Exception as e:
                log('st err', e); return self.send(502, json.dumps({'err': str(e)}).encode(), 'application/json')
        if p == ['state']:
            left = max(0, int((SLEEP['at'] - time.time()) / 60)) if SLEEP['at'] else 0
            return self.send(200, json.dumps({'sleep': left, 'token': os.path.exists(TOKF)}).encode(), 'application/json')
        if len(p) == 3 and p[0] == 'tw' and re.fullmatch(r'[a-z0-9_]{2,30}', p[1]) and p[1] != 'arte' and not p[1].startswith(('p_', 'y_', 'q_')):
            # Twitch : twfast (pas de streamlink/ffmpeg continu). start coupe un éventuel film en cours ; warm ne compte pas comme lecture.
            if p[2] not in ('warm', 'stat'):
                with lock:
                    cur['last'] = time.time()
                    if p[2] == 'start' and cur['proc']: stop(); cur['login'] = None
            if p[2] == 'index.m3u8' and p[1] not in twfast.SESS: return self.send(404)  # public : pas de nouvelle session sans /start (protégé)
            return twfast.handle(self, p[1], p[2])
        if len(p) != 3 or p[0] != 'tw' or not re.fullmatch(r'[a-z0-9_]{2,30}', p[1]): return self.send(404)
        login, f = p[1], p[2]
        if f == 'start' and login.startswith(('y_', 'q_')):  # endurance : yt-dlp résolu HORS du verrou (les autres /tw/ ne sont plus bloquées)
            try: yt_urls(login)
            except Exception as e_: log('yt pre', login, e_)
        with lock:
            cur['last'] = time.time()
            # /start = changement de chaîne explicite ; index.m3u8 ne relance que la même chaîne (sinon l'ancien lecteur qui relit sa playlist ferait du ping-pong)
            dead = not cur['proc'] or cur['proc'].poll() is not None
            if f == 'start' or (f == 'index.m3u8' and dead and cur['login'] == login and not APP_TOKEN):  # index.m3u8 (public) ne lance jamais un nouveau flux
                qs = urllib.parse.parse_qs(self.path.split('?', 1)[1] if '?' in self.path else '')
                try: start(login, int(float(qs.get('t', ['0'])[0])) if f == 'start' else cur.get('t', 0))
                except Exception as e: log('err', login, e); return self.send(503, str(e).encode())
            if cur['login'] != login: return self.send(404)
            if f == 'start': return self.send(200, b'ok')
            d = cur['dir']
        fp = os.path.join(d, f)
        if f == 'index.m3u8':
            for _ in range(100):  # 25 s max pour avoir 3 segments
                try:
                    t = open(fp, encoding='utf-8').read()
                    if t.count('.ts') >= 3: return self.send(200, t.encode(), 'application/vnd.apple.mpegurl')
                except OSError: pass
                time.sleep(0.25)
            return self.send(504, b'timeout')
        if re.fullmatch(r's\d{5}\.ts', f) and os.path.exists(fp):
            return self.send(200, open(fp, 'rb').read(), 'video/mp2t')
        return self.send(404)

TVIPC = {'t': 0, 'ip': ''}
def is_tv(ip):  # garde-fou de tv_deploy : seule la Samsung compte comme « télé utilisée » (pas la TCL ni le PC)
    if time.time() - TVIPC['t'] > 60:
        try: TVIPC['ip'] = open(LASTF).read().strip()
        except OSError: TVIPC['ip'] = ''
        TVIPC['t'] = time.time()
    return ip == TVIPC['ip']
class Srv(ThreadingHTTPServer):  # pas de socket.getfqdn() (DNS lent : jusqu'à 56 s sans écouter)
    daemon_threads = True
    request_queue_size = 64  # la télé charge ~25 fichiers d'un coup au démarrage (5 par défaut -> refus en rafale)
    allow_reuse_address = os.name != 'nt'  # Windows : SO_REUSEADDR = 2 relais sur le même port ; Linux : nécessaire après restart (TIME_WAIT)
    def server_bind(self):
        import socketserver; socketserver.TCPServer.server_bind(self); self.server_name = 'savtv'; self.server_port = self.server_address[1]
def up():
    try: socket.create_connection(('127.0.0.1', PORT), 1).close(); return True
    except OSError: return False

if __name__ == '__main__':
    if sys.argv[1:] == ['ensure']:
        if not up():
            pyw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
            subprocess.Popen([pyw if os.path.exists(pyw) else sys.executable, os.path.abspath(__file__), 'serve'], cwd=ROOT, creationflags=NOWIN | (0x00000008 if os.name == 'nt' else 0), close_fds=True)
        sys.exit(0)
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT, exist_ok=True)
    threading.Thread(target=watchdog, daemon=True).start()
    if os.environ.get('SAVTV_CLOUD') != '1' and TV_MAC:  # sur Oracle : pas de télé sur le réseau local
        threading.Thread(target=tv_watch, daemon=True).start()
        threading.Thread(target=app_watch, daemon=True).start()
    threading.Thread(target=data_loop, daemon=True).start()
    threading.Thread(target=ch_loop, daemon=True).start()
    threading.Thread(target=epg_loop, daemon=True).start()
    log('serveur', PORT); Srv(('0.0.0.0', PORT), H).serve_forever()
