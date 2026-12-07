"""Guide des programmes (now/next) pour la liste des chaînes. Sources gratuites :
Samsung TV Plus / Pluto (i.mjh.nz .channels.json : programs [[début, titre]]), Plex (i.mjh.nz fr.xml), TNT (xmltvfr.fr xmltv_tnt).
Sortie : epg.json {num: [[debut, fin, titre], ...]} limité aux 12 h à venir. Mis à jour par le relais toutes les 2 h."""
import gzip, json, os, re, time, calendar, urllib.request, html
ROOT = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(ROOT, 'epg.json')
import chaines
def get(u, t=90): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=t).read()
def ts(s):
    m = re.match(r'(\d{14})\s*([+-]\d{4})?', s); t = calendar.timegm(time.strptime(m.group(1), '%Y%m%d%H%M%S'))
    if m.group(2): o = int(m.group(2)); t -= (abs(o) // 100 * 3600 + abs(o) % 100 * 60) * (1 if o > 0 else -1)
    return t
def xmltv(x):
    D = {}
    for m in re.finditer(r'<programme([^>]*)>(.*?)</programme>', x, re.S):
        a = m.group(1); ch = re.search(r'channel="([^"]+)"', a).group(1)
        st = re.search(r'start="([^"]+)"', a); sp = re.search(r'stop="([^"]+)"', a); ti = re.search(r'<title[^>]*>([^<]*)', m.group(2)); ic = re.search(r'<icon src="([^"]+)"', m.group(2))
        if st and ti: D.setdefault(ch, []).append([ts(st.group(1)), ts(sp.group(1)) if sp else 0, html.unescape(ti.group(1)).strip()] + ([ic.group(1).replace('http://', 'https://', 1)] if ic else []))
    return D
def build():
    now = time.time(); lim = now + 12 * 3600; L = chaines.load().get('list', []); E = {}
    def put(num, progs):
        progs = sorted(p for p in progs if p[0] < lim)
        for i, p in enumerate(progs):
            if not p[1]: p[1] = progs[i + 1][0] if i + 1 < len(progs) else p[0] + 3600
        progs = [p for p in progs if p[1] > now][:6]
        if progs: E[str(num)] = progs
    # mjh .channels.json (Samsung, Pluto)
    for sub, pat in (('SamsungTVPlus', r'stvp-([^/?.]+)'), ('PlutoTV', r'plu-([^/?.]+)')):
        try:
            j = json.loads(gzip.decompress(get('https://i.mjh.nz/%s/.channels.json.gz' % sub)))
            P = {}
            for reg in j['regions'].values():
                for k, v in reg.get('channels', {}).items():
                    if v.get('programs'): P[k] = v['programs']
            for c in L:
                m = re.search(pat, c['u'])
                if m and m.group(1) in P: put(c['num'], [[int(a), 0, t] for a, t in P[m.group(1)]])
        except Exception as e: print(sub, e)
    try:
        D = xmltv(gzip.decompress(get('https://i.mjh.nz/Plex/fr.xml.gz')).decode('utf8', 'replace'))
        for c in L:
            m = re.search(r'plex-([^/?]+)\.m3u8', c['u'])
            if m and m.group(1) in D: put(c['num'], D[m.group(1)])
    except Exception as e: print('plex', e)
    try:
        x = gzip.decompress(get('https://xmltvfr.fr/xmltv/xmltv_tnt.xml.gz')).decode('utf8', 'replace'); D = xmltv(x)
        names = {chaines.norm(html.unescape(n)): i for i, n in re.findall(r'<channel id="([^"]+)">\s*<display-name[^>]*>([^<]*)', x)}
        alias = {'tfx': 'tfx', 'c star': 'cstar', 'lequipe': 'la chaine lequipe', 'rmc story': 'rmc story', 'franceinfo': 'franceinfo', 'tf1 series films': 'tf1 seriesfilms', 'rmc decouverte': 'rmc decouverte'}
        for c in L:
            n = chaines.norm(c['n']); cid = names.get(n) or names.get(alias.get(n, '#')) or names.get(n.replace(' ', ''))
            if cid and cid in D and str(c['num']) not in E: put(c['num'], D[cid])
    except Exception as e: print('tnt', e)
    json.dump({'t': now, 'epg': E}, open(OUT + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False); os.replace(OUT + '.tmp', OUT); return E
def load():
    try: return json.load(open(OUT, encoding='utf-8'))
    except Exception: return {'epg': {}}
if __name__ == '__main__':
    t = time.time(); E = build(); print(len(E), 'chaînes avec guide en', round(time.time() - t), 's')
