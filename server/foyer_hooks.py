"""Crochets « foyer » de Sav TV (savtv_accounts) : applique, sans doublon, les petites modifications nécessaires
dans relay.py et dans l'appli télé. Tout le reste est dans tv-relais/foyer.py, tv-relais/pc/foyer.html et tv-iptv/foyer.js.
  python foyer_hooks.py                      -> applique (idempotent) et vérifie
  python foyer_hooks.py --check              -> dit seulement ce qui manque
  python foyer_hooks.py --relais D --app D   -> sur des copies (banc de test)"""
import os, sys

RELAY = [
 # 1. module foyer (rechargé à chaud comme jf.py)
 ("try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)\nexcept Exception as e_: JFM = None; log('jf absent', e_)\n",
  "try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)\nexcept Exception as e_: JFM = None; log('jf absent', e_)\n"
  "try: import foyer as FOY  # profil du foyer : routes /foyer/..., chaînes YouTube, streamers Twitch, pays du top musique\nexcept Exception as e_: FOY = None; log('foyer absent', e_)\n"),
 # 2. routes GET /foyer/...
 ("        if p and p[0] == 'jf': return JFM.handle(self, p[1:]) if JFM else self.send(404)\n",
  "        if p and p[0] == 'jf': return JFM.handle(self, p[1:]) if JFM else self.send(404)\n"
  "        if p and p[0] == 'foyer': return FOY.handle(self, p[1:]) if FOY else self.send(404)\n"),
 # 3. POST (import du fichier Takeout depuis le PC) + pré-vol CORS
 ("    def do_GET(self):\n        p = self.path.split('?')[0].strip('/').split('/')\n",
  "    def do_OPTIONS(self):\n"
  "        self.send_response(204); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')\n"
  "        self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-SavTV-Token'); self.send_header('Content-Length', '0'); self.end_headers()\n"
  "    def do_POST(self):\n"
  "        p = self.path.split('?')[0].strip('/').split('/')\n"
  "        if not token_ok(self, '/'.join(p)): return self.send(401, b'jeton requis')\n"
  "        if p and p[0] == 'foyer' and FOY: return FOY.handle_post(self, p[1:])\n"
  "        return self.send(404)\n"
  "    def do_GET(self):\n        p = self.path.split('?')[0].strip('/').split('/')\n"),
 # 4. rangée YouTube = chaînes du foyer (plus de liste fixe)
 ("def yt_rows():\n",
  "def yt_chaines(): return FOY.yt_ids(40) if FOY else []  # chaînes YouTube du foyer (profil.json), 40 au plus pour les flux RSS\n"
  "def yt_rows():\n"),
 ("    if YTC['d'] and time.time() - YTC['t'] < 1800: return YTC['d']\n",
  "    CH_ = yt_chaines()\n    if YTC['d'] and time.time() - YTC['t'] < 1800 and YTC.get('ids') == CH_: return YTC['d']\n"),
 ("    with cf.ThreadPoolExecutor(6) as ex: L = [x for r in ex.map(one, YT_CH) for x in r]\n",
  "    with cf.ThreadPoolExecutor(6) as ex: L = [x for r in ex.map(one, CH_) for x in r]\n"),
 ("    if L: YTC['d'] = L[:20]; YTC['t'] = time.time()\n    return YTC['d']\n",
  "    if L or not CH_: YTC['d'] = L[:20]; YTC['t'] = time.time(); YTC['ids'] = CH_\n    return YTC['d']\n"),
 # 5. musique : pays du foyer + favoris
 ("def music_json():\n",
  "def mus_perso(d):  # favoris musique du foyer : clé y_… (vidéo YouTube) ou q_f… (recherche « artiste titre »)\n"
  "    d = dict(d); F = []\n"
  "    for x in (FOY.mus_fav() if FOY else []):\n"
  "        if x.get('y'): k = ykey(x['y'])\n"
  "        else: k = 'q_f' + hashlib.md5(x.get('q', '').encode()).hexdigest()[:10]; MUS['q'][k] = x.get('q', '')\n"
  "        F.append({'k': k, 'id': x.get('id', ''), 't': x.get('t', ''), 'a': x.get('a', ''), 'img': x.get('img', '')})\n"
  "    d['fav'] = F; return d\n"
  "def music_json():\n"),
 ("    if MUS['d'] and time.time() - MUS['t'] < 3 * 3600: return MUS['d']\n    d = {'ytm': [], 'spotify': [], 'deezer': []}; Q = {}\n",
  "    SRC_ = FOY.mus_sources() if FOY else {'pays': 'FR', 'nom': 'France', 'ytm': None, 'deezer': 1109890291, 'spotify': '37i9dQZEVXbIPWwFssbupI'}\n"
  "    if MUS['d'] and time.time() - MUS['t'] < 3 * 3600 and MUS.get('c') == SRC_['pays']: return mus_perso(MUS['d'])\n"
  "    d = {'ytm': [], 'spotify': [], 'deezer': [], 'pays': SRC_['nom']}; Q = {}\n"),
 ("'https://www.youtube.com/playlist?list=PL4fGSI1pDJn4jkpIghTDva5AhM3tkkwc9'",
  "'https://www.youtube.com/playlist?list=' + (SRC_['ytm'] or 'PL4fGSI1pDJn4jkpIghTDva5AhM3tkkwc9')"),
 ("json.loads(_get('https://api.deezer.com/chart/0/tracks?limit=20'))['data']",
  "json.loads(_get(('https://api.deezer.com/playlist/%s/tracks?limit=20' % SRC_['deezer']) if SRC_['deezer'] else 'https://api.deezer.com/chart/0/tracks?limit=20'))['data'][:20]"),
 ("_get('https://open.spotify.com/embed/playlist/37i9dQZEVXbIPWwFssbupI')",
  "_get('https://open.spotify.com/embed/playlist/' + (SRC_['spotify'] or '37i9dQZEVXbMDoHDwVN2tF'))"),
 ("    if d['ytm'] or d['deezer'] or d['spotify']: MUS['d'] = d; MUS['t'] = time.time()\n    return d\n",
  "    if d['ytm'] or d['deezer'] or d['spotify']: MUS['d'] = d; MUS['t'] = time.time(); MUS['c'] = SRC_['pays']\n    return mus_perso(d)\n"),
 # 6. lives Twitch de l'accueil dans la langue du foyer
 ("q = 'query{streams(first:14,options:{broadcasterLanguages:[FR]})",
  "q = 'query{streams(first:14,options:{broadcasterLanguages:[' + (FOY.langue() if FOY else 'fr').upper() + ']})"),
 # 7. accueil : streamers du foyer en direct en tête de la rangée Twitch
 ("    tw = [{'login': h['login'], 'name': h['name'], 'title': h['title'], 'viewers': h['viewers'], 'game': h['game'], 'img': h['thumb']} for h in HERO['items']]\n",
  "    tw = [{'login': h['login'], 'name': h['name'], 'title': h['title'], 'viewers': h['viewers'], 'game': h['game'], 'img': h['thumb']} for h in HERO['items']]\n    try:  # streamers du foyer en direct d'abord (profil.json), puis les tops\n        F_ = FOY.tw_live() if FOY else []\n        if F_:\n            lg_ = {x['login'] for x in F_}\n            tw = [{'login': x['login'], 'name': x['name'], 'title': x['title'], 'viewers': x['viewers'], 'game': x['game'], 'fav': 1,\n                   'img': '/img?m=cover&w=768&h=432&u=' + urllib.parse.quote(x['preview'] + '?t=%d' % int(time.time() // 120), safe='')} for x in F_] + [x for x in tw if x['login'] not in lg_]\n    except Exception as e: log('home tw foyer', e)\n"),
]
APP = {   # fichiers de l'appli télé
 'index.html': [
  ('<script src="sys.js"></script>\n',
   '<script src="sys.js"></script>\n<script src="foyer.js"></script>\n'),
  ("document.addEventListener('keydown',function(e){if(window.JF&&JF.on){JF.key(e);return}",
   "document.addEventListener('keydown',function(e){if(window.FOYER&&FOYER.on){FOYER.key(e);return}if(window.JF&&JF.on){JF.key(e);return}"),
 ],
 'keys.js': [
  ('function closeAll(){',
   'function closeAll(){try{if(window.FOYER&&FOYER.on)FOYER.close()}catch(e){}'),
 ],
 'sys.js': [
  ('\n return R}\nfunction loadApps(',
   '\n if(window.FOYER)R.unshift(FOYER.setRow(I));\n return R}\nfunction loadApps('),
 ],
 'tw.js': [
  ("var DEF=['squeezie','gotaga','kamet0','zerator','michou','anyme023','domingo','ponce','mistermv'];",
   "var DEF=[];  /* foyer neuf : aucun streamer imposé (« Tes streamers » vient du profil du foyer, voir foyer.js) */\nfunction TWL(){return (window.FOYER&&FOYER.langue())||'fr'}"),
  ('top:streams(first:30,options:{broadcasterLanguages:[FR]})',
   "top:streams(first:30,options:{broadcasterLanguages:['+TWL().toUpperCase()+']})"),
  ('streams(first:20,options:{languages:["fr"]})',
   'streams(first:20,options:{languages:["\'+TWL()+\'"]})'),
  ("rows.push({t:'Top lives FR'",
   "rows.push({t:'Top lives '+TWL().toUpperCase()"),
  ('if(f.indexOf(lg)<0){f.unshift(lg);setFav(f)}',
   'if(f.indexOf(lg)<0){f.unshift(lg);setFav(f)}if(window.FOYER)FOYER.twAdd(lg);'),
 ],
 'atv.js': [
  ("if(d.mus){var M=d.mus;[['ytmusic','YouTube Music','ytm','Top clips France'],['spotify','Spotify','spotify','Top 50 France'],['deezer','Deezer','deezer','Top Deezer France']].forEach(function(c){var A=MAPPS[c[0]];",
   "if(d.mus){var M=d.mus,PN=M.pays||'France';if(M.fav&&M.fav.length)R.push({t:'Tes favoris',items:M.fav.map(function(s,i){return {kind:'mus',kk:'Favori · n°'+(i+1),t:s.t,m:s.a,img:s.img,bd:s.img,lab:s.a+' — '+s.t,go:function(){go('mus',{list:M.fav,i:i,src:'Tes favoris'})}}})});[['ytmusic','YouTube Music','ytm','Top clips '+PN],['spotify','Spotify','spotify','Top 50 '+PN],['deezer','Deezer','deezer','Top Deezer '+PN]].forEach(function(c){var A=MAPPS[c[0]];"),
  ("c[0]=='ytmusic'?'Lire le top France':'Ouvrir l\\'application'",
   "c[0]=='ytmusic'?'Lire le top '+PN:'Ouvrir l\\'application'"),
 ],
 'mus.js': [
  ('◄ ► titre précédent / suivant  ·  OK pause  ·  RETOUR',
   '◄ ► titre précédent / suivant  ·  OK pause  ·  ▲ favori  ·  RETOUR'),
  ('if(BK){e.preventDefault&&e.preventDefault();close();ATV.open();return}\n',
   'if(BK){e.preventDefault&&e.preventDefault();close();ATV.open();return}\n if(k==38&&window.FOYER){FOYER.musFav(S.list[S.i]);return}\n'),
 ],
}


# Marqueur court par crochet (même ordre que les listes) : d'autres agents ajoutent des lignes autour des nôtres
# (SRCH, AIDE…), le texte complet « b » ne se retrouve alors plus tel quel. Marqueur présent = crochet déjà posé,
# sinon on le reposerait en double (double rangée « Mon foyer », double import…).
MARKS = {'relay.py': ['import foyer as FOY', "p[0] == 'foyer': return FOY.handle(", 'FOY.handle_post(', 'def yt_chaines()', "YTC.get('ids') == CH_", 'ex.map(one, CH_)', "YTC['ids'] = CH_", 'def mus_perso(', 'SRC_ = FOY.mus_sources()', "(SRC_['ytm'] or", "if SRC_['deezer'] else", "(SRC_['spotify'] or", "MUS['c'] = SRC_['pays']", "(FOY.langue() if FOY else 'fr').upper()", 'FOY.tw_live()'],
 'index.html': ['src="foyer.js"', 'FOYER.on){FOYER.key(e)'],
 'keys.js': ['FOYER.close()'],
 'sys.js': ['FOYER.setRow(I)'],
 'tw.js': ['function TWL()', "broadcasterLanguages:['+TWL()", 'languages:["\'+TWL()+\'"]', "'Top lives '+TWL()", 'FOYER.twAdd(lg)'],
 'atv.js': ["R.push({t:'Tes favoris'", "'Lire le top '+PN"],
 'mus.js': ['▲ favori', 'FOYER.musFav(S.list[S.i])']}


def apply(f, edits, check):
    if not os.path.exists(f): print('ABSENT', f); return False
    raw = open(f, 'rb').read(); crlf = b'\r\n' in raw
    t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0; ok = True
    mk = MARKS.get(os.path.basename(f), [])
    for i_, (a, b) in enumerate(edits):
        if b in t or (i_ < len(mk) and mk[i_] in t): continue   # déjà appliqué (ou équivalent remanié par un autre agent)
        if t.count(a) != 1: print('MOTIF INTROUVABLE', os.path.basename(f), repr(a[:70])); ok = False; continue
        if check: print('à appliquer', os.path.basename(f), repr(a[:60])); continue
        t = t.replace(a, b); n += 1
    if n and not check:
        open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print(os.path.basename(f), ':', n, 'crochet(s) appliqué(s)')
    return ok


def run(check=False, relais=None, app=None):
    R = relais or os.path.dirname(os.path.abspath(__file__)); A = app or os.path.join(os.path.dirname(R), 'tv-iptv')
    ok = apply(os.path.join(R, 'relay.py'), RELAY, check)
    for name, edits in APP.items(): ok = apply(os.path.join(A, name), edits, check) and ok
    return ok


if __name__ == '__main__':
    a = sys.argv[1:]
    arg = lambda k: a[a.index(k) + 1] if k in a else None
    sys.exit(0 if run('--check' in a, arg('--relais'), arg('--app')) else 1)
