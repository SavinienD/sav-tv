"""Sessions de lecture par télé (tele_samsung, 08/12) : relay.py ne coupe plus le film d'une télé quand une autre lance une vidéo.
Clé = IP du client (même télé qui change de vidéo = arrêt de la précédente). Plafond MAXS=3 sessions vivantes ; la 4e reçoit
HTTP 429 {"err": "..."} (message affiché par films.js, mus.js, ytv.js). Nettoyage HLS et chien de garde par session ; /idle agrégé.
index.m3u8 / segments : session retrouvée par la vidéo (login), car ytv.py relit la playlist depuis 127.0.0.1.
Twitch (twfast) et replay.py inchangés (cur reste un dict vide de compatibilité : replay ne coupe plus les films).
Usage : python sessions_hooks.py [--relais <dossier tv-relais>] [--app <dossier tv-iptv>] [--check]"""
import os, re, sys
MARK = '# sessions par télé (sessions_hooks)'

R_RELAY = [
("cur = {'login': None, 'proc': None, 'last': 0, 'gen': 0}\n",
 "cur = {'login': None, 'proc': None, 'last': 0, 'gen': 0}  " + MARK + " : compat replay.py, plus aucun flux ici\n"
 "SESS = {}; GEN = [0]; MAXS = int(os.environ.get('SAVTV_MAX_SESSIONS', '3'))\n"
 "MSG_FULL = '%d télés regardent déjà une vidéo ou un film : arrêtes-en une pour lancer celle-ci.'\n"
 "def _new_sess(): return {'login': None, 'proc': None, 'sl': None, 'last': time.time(), 'gen': 0, 'dir': None, 't': 0}\n"
 "def live_count(): return sum(1 for c_ in SESS.values() if c_.get('proc') and c_['proc'].poll() is None)\n"
 "def sess_by_login(login, ip):\n"
 "    c_ = SESS.get(ip)\n"
 "    if c_ and c_.get('login') == login: return c_\n"
 "    for c_ in SESS.values():\n"
 "        if c_.get('login') == login: return c_\n"
 "    return None\n"),
("def stop():\n    s = cur.get('sl'); cur['sl'] = None\n    if s and s.poll() is None: s.kill()\n    p = cur['proc']; cur['proc'] = None\n",
 "def stop(c=None):\n    c = cur if c is None else c\n    s = c.get('sl'); c['sl'] = None\n    if s and s.poll() is None: s.kill()\n    p = c.get('proc'); c['proc'] = None\n"),
("def watchdog():\n    while True:\n        time.sleep(5)\n        with lock:\n            if cur['proc'] and time.time() - cur['last'] > (1200 if (cur['login'] or '').startswith(('p_', 'y_', 'q_')) else 40): log('idle stop', cur['login']); stop(); cur['login'] = None\n",
 "def watchdog():\n    while True:\n        time.sleep(5)\n        with lock:\n            for ip_, c in list(SESS.items()):\n"
 "                lim = 1200 if (c.get('login') or '').startswith(('p_', 'y_', 'q_')) else 40\n"
 "                if c.get('proc') and time.time() - c['last'] > lim:\n"
 "                    log('idle stop', c['login'], ip_); stop(c); c['login'] = None\n"
 "                    if c.get('dir'): shutil.rmtree(c['dir'], ignore_errors=True)\n"
 "                if not c.get('proc') and time.time() - c['last'] > 3600: SESS.pop(ip_, None)\n"),
("'stream_s': int(time.time() - cur['last']) if cur['last'] else 99999,",
 "'stream_s': int(time.time() - max([c_['last'] for c_ in SESS.values()] or [0])) if SESS else 99999, 'sessions': live_count(),"),
("'stream_on': bool(cur['proc'] and cur['proc'].poll() is None) or twfast.playing()",
 "'stream_on': live_count() > 0 or twfast.playing()"),
("                with lock:\n                    cur['last'] = time.time()\n                    if p[2] == 'start' and cur['proc']: stop(); cur['login'] = None\n",
 "                with lock:\n                    c = SESS.setdefault(self.client_address[0], _new_sess()); c['last'] = time.time()\n"
 "                    if p[2] == 'start' and c.get('proc'): stop(c); c['login'] = None\n"),
("""        with lock:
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
""",
"""        ip_ = self.client_address[0]
        with lock:
            if f == 'start':  # une session par télé (IP) : relancer sur la même télé arrête sa vidéo précédente
                c = SESS.get(ip_)
                if (c is None or not c.get('proc') or c['proc'].poll() is not None) and live_count() >= MAXS:
                    log('sessions pleines', ip_, login); return self.send(429, json.dumps({'err': MSG_FULL % MAXS}, ensure_ascii=False).encode(), 'application/json')
                c = SESS.setdefault(ip_, _new_sess()); c['last'] = time.time()
                qs = urllib.parse.parse_qs(self.path.split('?', 1)[1] if '?' in self.path else '')
                try: start(login, int(float(qs.get('t', ['0'])[0])), c)
                except Exception as e: log('err', login, e); return self.send(503, str(e).encode())
                return self.send(200, b'ok')
            c = sess_by_login(login, ip_)  # ytv.py relit la playlist depuis 127.0.0.1 : on cherche par vidéo
            if c is None: return self.send(404)
            c['last'] = time.time()
            dead = not c['proc'] or c['proc'].poll() is not None
            if f == 'index.m3u8' and dead and not APP_TOKEN:  # même vidéo seulement (index.m3u8 public ne lance jamais un nouveau flux)
                try: start(login, c.get('t', 0), c)
                except Exception as e: log('err', login, e); return self.send(503, str(e).encode())
            d = c['dir']
"""),
]
APP = [
('films.js', "get('tw/'+key+'/start?t='+t,function(ok){if(tok!=S.tok)return;if(!ok){UI.toast('Lecture impossible (relais du PC ?)',4000);back();return}",
             "get('tw/'+key+'/start?t='+t,function(ok,r_){if(tok!=S.tok)return;if(!ok){UI.toast((r_&&r_.err)||'Lecture impossible (relais du PC ?)',(r_&&r_.err)?6000:4000);back();return}"),
('mus.js', "if(x.status!=200){UI.toast('Titre indisponible, suivant…',2000);",
           "if(x.status==429){var e_='';try{e_=JSON.parse(x.responseText).err}catch(z){}UI.toast(e_||'Trop de télés en lecture',6000);return}if(x.status!=200){UI.toast('Titre indisponible, suivant…',2000);"),
('ytv.js', "if(st!=200){fail('Lecture impossible (relais)');return}",
           "if(st!=200){fail((d&&d.err)||'Lecture impossible (relais)');return}"),
]
START_SIG = 'def start(login, t=0):\n'

def patch_relay(t):
    for o, n in R_RELAY:
        if t.count(o) != 1: raise SystemExit('MOTIF INTROUVABLE relay.py : ' + o.strip()[:70])
        t = t.replace(o, n, 1)
    i = t.find(START_SIG); j = t.find('\n# ---------- ', i)
    if i < 0 or j < 0: raise SystemExit('MOTIF INTROUVABLE relay.py : def start')
    seg = t[i:j]
    seg = seg.replace(START_SIG, "def start(login, t=0, c=None):\n    c = SESS.setdefault('local', _new_sess()) if c is None else c\n", 1)
    if seg.count("stop(); cur['gen'] += 1") != 1: raise SystemExit('MOTIF INTROUVABLE relay.py : stop(); cur[gen]')
    seg = seg.replace("stop(); cur['gen'] += 1", "stop(c); GEN[0] += 1; c['gen'] = GEN[0]")
    old_cl = "    for old in os.listdir(OUT):\n        if old != str(cur['gen']): shutil.rmtree(os.path.join(OUT, old), ignore_errors=True)"
    if seg.count(old_cl) != 1: raise SystemExit('MOTIF INTROUVABLE relay.py : nettoyage OUT')
    seg = seg.replace(old_cl, "    keep = {str(x.get('gen')) for x in list(SESS.values()) if x.get('proc')} | {str(c['gen'])}\n"
                              "    for old in os.listdir(OUT):\n        if old not in keep: shutil.rmtree(os.path.join(OUT, old), ignore_errors=True)")
    seg = seg.replace("cur[", "c[")
    return t[:i] + seg + t[j:]

def main():
    a = sys.argv[1:]
    rel = a[a.index('--relais') + 1] if '--relais' in a else os.path.dirname(os.path.abspath(__file__))
    app = a[a.index('--app') + 1] if '--app' in a else os.path.join(os.path.dirname(rel), 'tv-iptv')
    rp = os.path.join(rel, 'relay.py'); t = open(rp, encoding='utf-8', newline='').read()
    todo = []
    if MARK not in t: todo.append(('relay.py', None))
    for f, o, n in APP:
        s = open(os.path.join(app, f), encoding='utf-8', newline='').read()
        if n in s: continue
        if s.count(o) != 1: print('MOTIF INTROUVABLE', f, o[:60]); return 1
        todo.append((f, (o, n)))
    if not todo: print('sessions par télé : déjà appliqué'); return 0
    if '--check' in a:
        if MARK not in t: patch_relay(t)  # vérifie les motifs sans écrire
        print('à appliquer :', ', '.join(x[0] for x in todo)); return 1
    for f, on in todo:
        if f == 'relay.py':
            open(rp, 'w', encoding='utf-8', newline='').write(patch_relay(t))
            import py_compile; py_compile.compile(rp, doraise=True)
        else:
            p = os.path.join(app, f); s = open(p, encoding='utf-8', newline='').read()
            open(p, 'w', encoding='utf-8', newline='').write(s.replace(on[0], on[1], 1))
        print('appliqué :', f)
    return 0
sys.exit(main())
