r"""Téléchargements gratuits de l'appli PC « Films & séries » (films_pc, 127.0.0.1:8890) vus par la télé.
  /fdl/jobs.json             en cours, ou finis depuis moins de 10 min (affiche, %, étape en clair, lisible)
  /fdl/v/<job>/i.m3u8        playlist HLS des segments déjà prêts (la télé la recharge pour avancer)
  /fdl/v/<job>/s00000.ts     segments TS (H.264 + AAC), lus pendant le téléchargement
Rien n'est stocké ici : tout est lu chez films_pc (en-tête X-SavTV), qui ne répond qu'en local."""
import http.client, json, os, re, time, urllib.parse

PORT = int(os.environ.get('SAVTV_FILMS_PORT') or 8890)
C = {'t': 0, 'd': None}


def _get(path, timeout):
    c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=timeout)
    try:
        c.request('GET', path, headers={'X-SavTV': '1', 'Host': '127.0.0.1:%d' % PORT})
        r = c.getresponse(); return r.status, r.getheader('Content-Type') or '', r.read()
    finally: c.close()


def jobs():
    if C['d'] is not None and time.time() - C['t'] < 2: return C['d']
    try:
        st, _, b = _get('/api/tv/dl.json', 2)
        d = json.loads(b) if st == 200 else {'L': []}
    except Exception: d = {'L': []}      # appli PC fermée : rien en cours
    C.update(t=time.time(), d=d); return d


def handle(h, p):
    if p == ['jobs.json']: return h.send(200, json.dumps(jobs(), ensure_ascii=False).encode(), 'application/json')
    if len(p) == 3 and p[0] == 'v' and re.fullmatch(r'[0-9a-f]{12}', p[1]) and re.fullmatch(r'i\.m3u8|s\d{5}\.ts', p[2]):
        try: st, ct, b = _get('/api/tv/flux/%s/%s' % (p[1], p[2]), 20)
        except Exception: return h.send(502)
        if st != 200: return h.send(404 if st == 404 else 502)
        if p[2] == 'i.m3u8':      # la balise vidéo n'envoie pas X-SavTV-Token : jeton recopié sur chaque segment
            tok = (urllib.parse.parse_qs(h.path.split('?', 1)[1] if '?' in h.path else '').get('tok') or [''])[0]
            if tok: b = re.sub(rb'(?m)^(s\d{5}\.ts)\s*$', lambda m: m.group(1) + b'?tok=' + urllib.parse.quote(tok).encode(), b)
        return h.send(200, b, ct)
    return h.send(404)
