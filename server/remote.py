r"""Sav TV — télécommande sur téléphone (savtv_telecommande).
Le téléphone ouvre http://<PC>:8899/remote (QR code dans Réglages de la télé et dans la page PC /foyer/pc),
s'appaire avec le code à 4 chiffres affiché par la télé, puis envoie touches, texte, recherches, chaînes et films.
La télé (tv-iptv/telec.js) attend les ordres par long-poll (XHR simple, Tizen 3 : pas de WebSocket) et les rejoue
dans son gestionnaire de touches (keys.js / répartiteur de index.html).

Routes (relay.py -> handle(h, p), p = segments après 'remote') :
  GET  remote                               page du téléphone (pc/telecommande.html)
  GET  remote/qr.svg                        QR code de l'adresse de la page (réseau local du PC)
  GET  remote/info.json                     {url, tel: nombre de téléphones appairés, tvs: télés à l'écoute}
  GET  remote/pc.js                         encart « Télécommande sur téléphone » ajouté à la page PC (pc/foyer.html)
  -- téléphone (jeton : en-tête X-Remote-Token ; ?rt= accepté) --
  GET  remote/api/demande                   les télés allumées affichent leur code (2 min)
  GET  remote/api/appairer?code=1234&nom=   -> {ok, jeton} ; 5 essais faux / 10 min / adresse, code renouvelé après 10 essais faux
  GET  remote/api/etat                      -> {ok, tv: télé à l'écoute ?, nom}
  GET  remote/api/cmd?c={json}              ordre : {t:'k',k:'up|down|left|right|ok|back|red|green|yellow|blue|play|del|0-9'}
                                            {t:'txt',v:'texte',m:'set|add'} {t:'search',q:'...'} {t:'ch',n:12} {t:'jf',x:{id,t,ty,...}}
  GET  remote/api/oublier                   ce téléphone oublie son jeton
  -- télé (tv-iptv/telec.js) --
  GET  remote/tv/poll?id=&s=&w=1            {s, c:[ordres], lp} ; w=1 : long-poll 20 s (ordres de plus de 8 s ignorés)
                                            lp=1 tant qu'un téléphone a servi depuis 10 min : sinon la télé interroge toutes les 5 s
                                            (pas de connexion gardée : Chrome 47 n'en ouvre que 6 par hôte)
  GET  remote/tv/etat?id=                   code courant (10 min), adresse, téléphones de cette télé (Réglages)
  GET  remote/tv/oublier?id=                oublie tous les téléphones de cette télé
Sécurité : réseau local uniquement (adresses privées, Host = IP/localhost/.local, pas d'en-tête de proxy, coupé si SAVTV_CLOUD=1),
jeton aléatoire par téléphone (seule son empreinte SHA-256 est gardée, dans <données>/telecommande.json), limites de débit.
Rechargé à chaud quand ce fichier change (état gardé en mémoire)."""
import hashlib, hmac, ipaddress, json, os, re, secrets, socket, threading, time, urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get('SAVTV_DATA') or (os.path.join(os.environ.get('ProgramData') or r'C:\ProgramData', 'SavTV') if os.name == 'nt'
                                        else os.path.join(os.path.expanduser('~'), '.local', 'share', 'savtv'))
STF = os.environ.get('SAVTV_TELEC') or (os.path.join(os.path.dirname(os.environ['SAVTV_PROFIL']), 'telecommande.json')
                                        if os.environ.get('SAVTV_PROFIL') else os.path.join(DATA, 'telecommande.json'))
PAGE = os.path.join(ROOT, 'pc', 'telecommande.html')
WAIT = 20          # long-poll (s)
STALE = 8          # une touche plus vieille n'est plus jouée (télé qui se reconnecte) ; 30 s pour texte, recherche, chaîne, film
CODE_TTL = 600     # code d'appairage (s)
MAX_TEL = 12       # téléphones gardés (les plus anciens sortent)
KEYS = ('up', 'down', 'left', 'right', 'ok', 'back', 'red', 'green', 'yellow', 'blue', 'play', 'del') + tuple('0123456789')
JF_KEYS = ('id', 't', 'ty', 'y', 'g', 'min', 'nep', 'img', 'th', 'bd', 'pct', 'pos')
TVID = re.compile(r'[A-Za-z0-9]{6,32}')
G = globals().get('G') or {'R': None, 'cv': threading.Condition(), 'seq': 1, 'q': [], 'tv': {}, 'codes': {}, 'fails': {}, 'rate': {}, 'qr': {}, 'actif': 0}
ACTIF = 600       # après le dernier usage d'un téléphone, la télé repasse en interrogation lente
LK = threading.RLock()


def bind(relay):
    """Appelé par relay.py au chargement (référence du module relais : log, PORT, HOSTIP, ROOT)."""
    G['R'] = relay


def log(*a):
    try: G['R'].log('remote', *a)
    except Exception: pass


# ---------------------------------------------------------------- réseau local uniquement
def _ip_local(ip):
    try:
        a = ipaddress.ip_address((ip or '').split('%')[0])
        if getattr(a, 'ipv4_mapped', None): a = a.ipv4_mapped
        return a.is_private or a.is_loopback or a.is_link_local
    except ValueError: return False


def _host_ok(h):
    host = (h.headers.get('Host') or '').strip().lower()
    if host.startswith('['): host = host[1:].split(']')[0]
    else: host = host.rsplit(':', 1)[0] if host.count(':') == 1 else host
    if not host: return True
    if host == 'localhost' or host.endswith('.local') or host == socket.gethostname().lower(): return True
    try: ipaddress.ip_address(host); return True
    except ValueError: return False   # nom de domaine : refus (anti « DNS rebinding »)


def local_ok(h):
    if os.environ.get('SAVTV_CLOUD') == '1': return False
    if any(h.headers.get(k) for k in ('X-Forwarded-For', 'X-Real-IP', 'Forwarded')): return False   # derrière un proxy = pas le réseau local
    return _ip_local(h.client_address[0]) and _host_ok(h)


def rate(key, n, per):
    now = time.time()
    with LK:
        L = [t for t in G['rate'].get(key, ()) if now - t < per]
        ok = len(L) < n
        if ok: L.append(now)
        G['rate'][key] = L
        if len(G['rate']) > 3000: G['rate'].clear()
    return ok


# ---------------------------------------------------------------- jetons des téléphones
def _sha(t): return hashlib.sha256(('savtv-remote:' + t).encode()).hexdigest()


def _load():
    try:
        with open(STF, encoding='utf-8') as f: d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get('tel'), list): return d
    except (OSError, ValueError): pass
    return {'tel': []}


def _save(d):
    os.makedirs(os.path.dirname(STF), exist_ok=True)
    tmp = STF + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STF)


def phone(h, qs):
    t = h.headers.get('X-Remote-Token') or (qs.get('rt') or [''])[0]
    if not t or len(t) > 100: return None
    s = _sha(t)
    with LK:
        d = _load()
        for x in d['tel']:
            if hmac.compare_digest(x.get('h', ''), s):
                if time.time() - x.get('vu', 0) > 300: x['vu'] = int(time.time()); _save(d)
                return x
    return None


# ---------------------------------------------------------------- file d'ordres + long-poll
def tvs_actives(sec=60):
    now = time.time()
    return [k for k, v in G['tv'].items() if now - v['vu'] < sec]


_TVN = {}
def _tv_nom(ip):
    """Nom de la télé (Samsung : API 8001), mis en cache 1 h ; vide si inconnu."""
    if not ip or ip.startswith('127.'): return 'Ce PC' if ip else ''
    c = _TVN.get(ip)
    if c and time.time() - c[1] < 3600: return c[0]
    n = ''
    try:
        import urllib.request
        d = json.loads(urllib.request.urlopen('http://%s:8001/api/v2/' % ip, timeout=1.2).read()).get('device') or {}
        n = re.sub(r'^\[TV\]\s*', '', d.get('name') or d.get('modelName') or '')[:40]
    except Exception: pass
    _TVN[ip] = (n, time.time()); return n


def _plat(ua):
    for k, v in (('Tizen', 'Samsung'), ('Web0S', 'LG'), ('WebOS', 'LG'), ('Android', 'Android TV'), ('Windows', 'PC Windows'), ('Macintosh', 'Mac')):
        if k in (ua or ''): return v
    return 'Navigateur'


def pc_tvs():
    now = time.time(); noms = _load().get('noms') or {}
    with LK: L = [(k, dict(v)) for k, v in G['tv'].items() if now - v.get('vu', 0) < 120]
    out = [{'id': k, 'ip': v.get('ip', ''), 'plat': _plat(v.get('ua')), 'tv': _tv_nom(v.get('ip', '')), 'nom': noms.get(k, ''),
            'ecoute': now - v.get('vu', 0) < 45, 'code': _code_pour(k)['c']} for k, v in L]
    out.sort(key=lambda x: (x['ip'], x['id']))
    return out


def push(cmd, tv='*'):
    with G['cv']:
        G['seq'] += 1
        G['q'].append({'s': G['seq'], 'tv': tv, 'c': cmd, 't': time.time()})
        del G['q'][:-80]
        G['cv'].notify_all()
        return G['seq']


def poll(tvid, since, ip, wait=True):
    with LK: G['tv'].setdefault(tvid, {}).update(vu=time.time(), ip=ip)
    end = time.time() + (WAIT if wait else 0)
    lp = 1 if time.time() - G.get('actif', 0) < ACTIF else 0
    with G['cv']:
        if since <= 0 or since > G['seq']: return {'s': G['seq'], 'c': [], 'lp': lp}   # première écoute : on part de maintenant
        while True:
            now = time.time()
            C = [x['c'] for x in G['q'] if x['s'] > since and x['tv'] in ('*', tvid) and now - x['t'] < (STALE if x['c'].get('t') == 'k' else 30)]
            if C or now >= end: break
            G['cv'].wait(min(end - now, 5))
            with LK: G['tv'][tvid]['vu'] = time.time()
        return {'s': G['seq'], 'c': C[:40], 'lp': 1 if time.time() - G.get('actif', 0) < ACTIF else 0}


# ---------------------------------------------------------------- appairage
def _code_pour(tvid, fresh_min=0):
    """Code à 4 chiffres de cette télé (créé si besoin, unique parmi les télés)."""
    now = time.time()
    with LK:
        c = G['codes'].get(tvid)
        if c and c['exp'] - now > fresh_min and c['ko'] < 10: return c
        used = {v['c'] for k, v in G['codes'].items() if k != tvid}
        while True:
            v = '%04d' % secrets.randbelow(10000)
            if v not in used: break
        c = G['codes'][tvid] = {'c': v, 'exp': now + CODE_TTL, 'ko': 0}
        return c


def demande(ip):
    T = tvs_actives(60)
    if not T: return {'ok': 0, 'err': "Aucune télé Sav TV n'écoute : allume la télé et ouvre Sav TV."}
    for tv in T:
        c = _code_pour(tv, fresh_min=150)
        push({'t': 'code', 'v': c['c'], 'ttl': 180}, tv)
    log('demande de code', ip, len(T), 'télé(s)')
    return {'ok': 1, 'tvs': len(T)}


def appairer(ip, code, nom):
    now = time.time()
    with LK:
        F = [t for t in G['fails'].get(ip, ()) if now - t < 600]; G['fails'][ip] = F
        if len(F) >= 5: return 429, {'ok': 0, 'err': 'Trop d\'essais : réessaie dans %d min.' % (1 + int((600 - (now - F[0])) // 60))}
        hit = None
        if re.fullmatch(r'\d{4}', code or ''):
            for tv, c in G['codes'].items():
                if c['exp'] > now and c['ko'] < 10 and hmac.compare_digest(c['c'], code): hit = tv
        if not hit:
            F.append(now)
            for c in G['codes'].values(): c['ko'] += 1      # 10 essais faux au total : le code ne vaut plus rien
            return 403, {'ok': 0, 'err': 'Code incorrect ou expiré.', 'reste': 5 - len(F)}
        del G['codes'][hit]
        tok = secrets.token_urlsafe(24)
        nom = re.sub(r'[\x00-\x1f<>]', '', (nom or 'Téléphone'))[:40] or 'Téléphone'
        d = _load()
        d['tel'].append({'h': _sha(tok), 'nom': nom, 'tv': hit, 't': int(now), 'vu': int(now)})
        d['tel'] = sorted(d['tel'], key=lambda x: x.get('vu', 0))[-MAX_TEL:]
        _save(d)
    push({'t': 'paired', 'nom': nom}, hit)
    log('téléphone appairé', ip, nom)
    return 200, {'ok': 1, 'jeton': tok, 'nom': nom}


def _clean_cmd(c):
    if not isinstance(c, dict): raise ValueError('ordre invalide')
    t = c.get('t')
    if t == 'k' and c.get('k') in KEYS: return {'t': 'k', 'k': c['k']}
    if t == 'txt' and isinstance(c.get('v'), str): return {'t': 'txt', 'v': c['v'][:120], 'm': 'add' if c.get('m') == 'add' else 'set'}
    if t == 'search' and isinstance(c.get('q'), str) and c['q'].strip(): return {'t': 'search', 'q': c['q'].strip()[:80]}
    if t == 'ch' and str(c.get('n', '')).isdigit() and 0 < int(c['n']) < 10000: return {'t': 'ch', 'n': int(c['n'])}
    if t == 'jf' and isinstance(c.get('x'), dict) and re.fullmatch(r'[A-Za-z0-9-]{1,64}', str(c['x'].get('id', ''))):
        x = {k: c['x'][k] for k in JF_KEYS if isinstance(c['x'].get(k), (str, int, float)) and len(str(c['x'][k])) <= 300}
        return {'t': 'jf', 'x': x, 'p': 1 if c.get('p') else 0}
    raise ValueError('ordre invalide')


# ---------------------------------------------------------------- adresse de la page + QR code
def lan_ip(h=None):
    host = ((h.headers.get('Host') or '') if h else '').rsplit(':', 1)[0]
    try:
        a = ipaddress.ip_address(host)
        if a.version == 4 and a.is_private and not a.is_loopback: return host
    except ValueError: pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('10.255.255.255', 1)); ip = s.getsockname()[0]; s.close()
        if not ip.startswith('127.'): return ip
    except OSError: pass
    try: return G['R'].HOSTIP['ip']
    except Exception: return '127.0.0.1'


def url(h=None):
    try: port = G['R'].PORT
    except Exception: port = int(os.environ.get('SAVTV_PORT', '8899'))
    return 'http://%s:%d/remote' % (lan_ip(h), port)


# QR code (mode octets, correction M, versions 1 à 10) : pas de dépendance (segno/qrcode absents du poste).
_ECM = {1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]), 6: (16, [(4, 27)]),
        7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]), 10: (26, [(4, 43), (1, 44)])}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50]}


def _gmul(x, y):
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs(data, n):
    div = [0] * (n - 1) + [1]; root = 1
    for _ in range(n):
        for j in range(n):
            div[j] = _gmul(div[j], root)
            if j + 1 < n: div[j] ^= div[j + 1]
        root = _gmul(root, 2)
    res = [0] * n
    for b in data:
        f = b ^ res.pop(0); res.append(0)
        for i, c in enumerate(div): res[i] ^= _gmul(c, f)
    return res


def qr_matrix(text, mask=None, version=None):
    data = text.encode('utf-8')
    for v in ([version] if version else range(1, 11)):
        ec, blocks = _ECM[v]; cap = sum(n * d for n, d in blocks)
        if 4 + (8 if v < 10 else 16) + 8 * len(data) <= cap * 8: break
    else: raise ValueError('texte trop long pour le QR code')
    bits = [0, 1, 0, 0] + [(len(data) >> i) & 1 for i in reversed(range(8 if v < 10 else 16))]
    for b in data: bits += [(b >> i) & 1 for i in reversed(range(8))]
    bits += [0] * min(4, cap * 8 - len(bits)); bits += [0] * (-len(bits) % 8)
    cw = [int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(cw) < cap: cw.append(pad); pad ^= 0xEC ^ 0x11
    B = []; k = 0
    for n, d in blocks:
        for _ in range(n): B.append((cw[k:k + d], _rs(cw[k:k + d], ec))); k += d
    out = [b[0][i] for i in range(max(len(x[0]) for x in B)) for b in B if i < len(b[0])] + [b[1][i] for i in range(ec) for b in B]
    S = 17 + 4 * v
    M = [[0] * S for _ in range(S)]; Fn = [[False] * S for _ in range(S)]

    def setf(x, y, d): M[y][x] = 1 if d else 0; Fn[y][x] = True
    for i in range(S): setf(6, i, i % 2 == 0); setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (S - 4, 3), (3, S - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < S and 0 <= y < S: setf(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    A = _ALIGN[v]; na = len(A)
    for i in range(na):
        for j in range(na):
            if (i, j) in ((0, 0), (0, na - 1), (na - 1, 0)): continue
            for dy in range(-2, 3):
                for dx in range(-2, 3): setf(A[i] + dx, A[j] + dy, max(abs(dx), abs(dy)) != 1)

    def fmt(m):
        d = (0 << 3) | m; r = d   # correction M = 00
        for _ in range(10): r = (r << 1) ^ ((r >> 9) * 0x537)
        b = ((d << 10) | r) ^ 0x5412
        g = lambda i: (b >> i) & 1
        for i in range(6): setf(8, i, g(i))
        setf(8, 7, g(6)); setf(8, 8, g(7)); setf(7, 8, g(8))
        for i in range(9, 15): setf(14 - i, 8, g(i))
        for i in range(8): setf(S - 1 - i, 8, g(i))
        for i in range(8, 15): setf(8, S - 15 + i, g(i))
        setf(8, S - 8, 1)
    fmt(0)
    if v >= 7:
        r = v
        for _ in range(12): r = (r << 1) ^ ((r >> 11) * 0x1F25)
        vb = (v << 12) | r
        for i in range(18):
            a, b = S - 11 + i % 3, i // 3; setf(a, b, (vb >> i) & 1); setf(b, a, (vb >> i) & 1)
    i = 0; nb = len(out) * 8
    for right in range(S - 1, 0, -2):
        if right <= 6: right -= 1
        for vert in range(S):
            for j in range(2):
                x = right - j; up = ((right + 1) & 2) == 0; y = S - 1 - vert if up else vert
                if not Fn[y][x] and i < nb: M[y][x] = (out[i >> 3] >> (7 - (i & 7))) & 1; i += 1
    MASKS = [lambda y, x: (x + y) % 2 == 0, lambda y, x: y % 2 == 0, lambda y, x: x % 3 == 0, lambda y, x: (x + y) % 3 == 0,
             lambda y, x: (x // 3 + y // 2) % 2 == 0, lambda y, x: x * y % 2 + x * y % 3 == 0,
             lambda y, x: (x * y % 2 + x * y % 3) % 2 == 0, lambda y, x: ((x + y) % 2 + x * y % 3) % 2 == 0]

    def masked(m):
        fmt(m)
        return [[M[y][x] ^ (1 if (not Fn[y][x] and MASKS[m](y, x)) else 0) for x in range(S)] for y in range(S)]

    def penalty(Q):
        p = 0
        for L in Q + [list(c) for c in zip(*Q)]:
            run = 1
            for k in range(1, S + 1):
                if k < S and L[k] == L[k - 1]: run += 1
                else:
                    if run >= 5: p += run - 2
                    run = 1
            s = ''.join(map(str, L))
            p += 40 * (s.count('10111010000') + s.count('00001011101'))
        p += 3 * sum(1 for y in range(S - 1) for x in range(S - 1) if Q[y][x] == Q[y][x + 1] == Q[y + 1][x] == Q[y + 1][x + 1])
        dark = sum(map(sum, Q)); p += 10 * (abs(dark * 20 - S * S * 10) // (S * S))
        return p
    if mask is None: mask = min(range(8), key=lambda m: penalty(masked(m)))
    return masked(mask)


def qr_svg(text):
    if text in G['qr']: return G['qr'][text]
    Q = qr_matrix(text); S = len(Q); b = 4
    d = ''.join('M%d %dh1v1h-1z' % (x + b, y + b) for y in range(S) for x in range(S) if Q[y][x])
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" shape-rendering="crispEdges">'
           '<rect width="100%%" height="100%%" fill="#fff"/><path fill="#000" d="%s"/></svg>') % (S + 2 * b, S + 2 * b, (S + 2 * b) * 8, (S + 2 * b) * 8, d)
    G['qr'] = {text: svg.encode()}
    return G['qr'][text]


# ---------------------------------------------------------------- encart de la page PC (pc/foyer.html)
PC_JS = r"""(function(){var d=document.createElement('section');d.id='telec';
d.style.cssText='max-width:880px;margin:24px auto;padding:22px 26px;border-radius:18px;background:#1b1b24;color:#fff;font:16px Inter,Segoe UI,Arial,sans-serif;display:flex;gap:26px;align-items:center';
d.innerHTML='<img alt="QR code de la télécommande" width="180" height="180" style="border-radius:12px;background:#fff;flex:none" src="/remote/qr.svg"><div><h2 style="margin:0 0 8px;font-size:22px">Télécommande sur téléphone</h2>'+
'<p style="margin:0 0 10px;opacity:.8;line-height:1.45">Scanne ce QR code avec le téléphone (même Wi-Fi que la télé), puis tape le code à 4 chiffres affiché par la télé. Pratique si la télécommande est perdue ou pour taper une recherche.</p>'+
'<a id="telecu" style="color:#FF8FA3;word-break:break-all" href="/remote"></a><div id="telecn" style="margin-top:6px;opacity:.6;font-size:14px"></div></div>';
d.style.gridColumn='1/-1';var r=document.querySelector('main')||document.body;r.appendChild(d);
var x=new XMLHttpRequest();x.open('GET','/remote/info.json');x.onload=function(){try{var j=JSON.parse(x.responseText);document.getElementById('telecu').textContent=j.url;document.getElementById('telecu').href=j.url;
document.getElementById('telecn').textContent=(j.tel?j.tel+' téléphone(s) appairé(s)':'Aucun téléphone appairé')+(j.tvs?' · télé à l\'écoute':'')}catch(e){}};x.send()})();"""


# ---------------------------------------------------------------- HTTP entrant
_MT = os.path.getmtime(os.path.abspath(__file__))


def _fresh():
    try:
        if os.path.getmtime(os.path.abspath(__file__)) != _MT:
            import importlib, sys
            m = importlib.reload(sys.modules[__name__]); log('rechargé'); return m
    except Exception as e: log('rechargement impossible', repr(e)[:120])
    return None


def _json(h, d, code=200): return h.send(code, json.dumps(d, ensure_ascii=False).encode(), 'application/json')


def handle(h, p):
    m = _fresh()
    if m is not None: return m.handle(h, p)
    ip = h.client_address[0]
    if not local_ok(h): return h.send(404)
    qs = urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '')
    a = lambda k, dflt='': (qs.get(k) or [dflt])[0]
    p = [x for x in p if x]
    try:
        if p == [] or p == ['telecommande.html']:
            return h.send(200, open(PAGE, 'rb').read(), 'text/html; charset=utf-8') if os.path.exists(PAGE) else h.send(404)
        if not rate('ip:' + ip, 600, 60): return _json(h, {'ok': 0, 'err': 'trop de requêtes'}, 429)
        if p == ['qr.svg']: return h.send(200, qr_svg(url(h)), 'image/svg+xml')
        if p == ['info.json']: return _json(h, {'url': url(h), 'tel': len(_load()['tel']), 'tvs': len(tvs_actives())})
        if p == ['pc.js']: return h.send(200, PC_JS.encode(), 'application/javascript; charset=utf-8')
        if p[:1] == ['pc']:   # appli Windows « Films & séries » sur CE PC : choisit la Sav TV (télé + appli) qui reçoit les ordres
            if not (ip.startswith('127.') and h.headers.get('X-SavTV-PC') == '1'): return h.send(404)
            if p == ['pc', 'tvs']: return _json(h, {'ok': 1, 'tvs': pc_tvs()})
            tvid = a('tv')
            if not TVID.fullmatch(tvid): return _json(h, {'ok': 0, 'err': 'id'}, 400)
            ecoute = G['tv'].get(tvid, {}).get('vu', 0) > time.time() - 45
            if p == ['pc', 'cmd']:
                G['actif'] = time.time(); s = push(_clean_cmd(json.loads(a('c', '{}') or '{}')), tvid)
                return _json(h, {'ok': 1, 's': s, 'tv': ecoute})
            if p == ['pc', 'montrer']:   # la télé affiche son code : on voit laquelle c'est
                G['actif'] = time.time(); c = _code_pour(tvid); push({'t': 'code', 'v': c['c'], 'ttl': 20}, tvid)
                return _json(h, {'ok': 1, 'code': c['c'], 'tv': ecoute})
            if p == ['pc', 'nommer']:
                with LK: d = _load(); d.setdefault('noms', {})[tvid] = re.sub(r'[\x00-\x1f<>]', '', a('nom'))[:40]; _save(d)
                return _json(h, {'ok': 1})
            return h.send(404)
        if p[:1] == ['tv']:
            tvid = a('id')
            if not TVID.fullmatch(tvid): return _json(h, {'ok': 0, 'err': 'id'}, 400)
            if p == ['tv', 'poll']:
                with LK: G['tv'].setdefault(tvid, {'vu': time.time(), 'ip': ip})['ua'] = (h.headers.get('User-Agent') or '')[:200]
                try: s = int(a('s', '0'))
                except ValueError: s = 0
                return _json(h, poll(tvid, s, ip, a('w') == '1'))
            if p == ['tv', 'etat']:
                with LK: G['tv'].setdefault(tvid, {'vu': time.time(), 'ip': ip})['vu'] = time.time()
                c = _code_pour(tvid, fresh_min=60)
                T = [{'nom': x['nom'], 'vu': x.get('vu', 0)} for x in _load()['tel'] if x.get('tv') == tvid]
                return _json(h, {'ok': 1, 'code': c['c'], 'exp': int(c['exp'] - time.time()), 'url': url(h), 'qr': '/remote/qr.svg', 'tel': T})
            if p == ['tv', 'oublier']:
                with LK:
                    d = _load(); n = len(d['tel']); d['tel'] = [x for x in d['tel'] if x.get('tv') != tvid]; _save(d)
                log('téléphones oubliés', n - len(d['tel']))
                return _json(h, {'ok': 1, 'n': n - len(d['tel'])})
            return h.send(404)
        if p[:1] == ['api']:
            c = p[1:]; G['actif'] = time.time()   # un téléphone sert : la télé passe en long-poll
            if c == ['demande']:
                if not rate('dem:' + ip, 6, 60): return _json(h, {'ok': 0, 'err': 'Patiente une minute avant de redemander un code.'}, 429)
                return _json(h, demande(ip))
            if c == ['appairer']:
                code, d = appairer(ip, a('code'), a('nom'))
                return _json(h, d, code)
            P = phone(h, qs)
            if not P: return _json(h, {'ok': 0, 'err': 'appairage requis'}, 401)
            if c == ['etat']: return _json(h, {'ok': 1, 'nom': P['nom'], 'tv': bool(G['tv'].get(P.get('tv'), {}).get('vu', 0) > time.time() - 45)})
            if c == ['oublier']:
                with LK:
                    d = _load(); d['tel'] = [x for x in d['tel'] if x.get('h') != P['h']]; _save(d)
                return _json(h, {'ok': 1})
            if c == ['cmd']:
                k = 'tel:' + P['h'][:16]
                if not rate(k + ':s', 15, 2) or not rate(k + ':m', 300, 60): return _json(h, {'ok': 0, 'err': 'trop vite'}, 429)
                cmd = _clean_cmd(json.loads(a('c', '{}') or '{}'))
                s = push(cmd, P.get('tv') or '*')
                return _json(h, {'ok': 1, 's': s, 'tv': bool(G['tv'].get(P.get('tv'), {}).get('vu', 0) > time.time() - 45)})
        return h.send(404)
    except ValueError as e: return _json(h, {'ok': 0, 'err': str(e)[:120]}, 400)
    except Exception as e:
        log('erreur', p, repr(e)[:200]); return _json(h, {'ok': 0, 'err': 'erreur du relais'}, 502)
