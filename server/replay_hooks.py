"""Crochets « Replay » de Sav TV (savtv_replay) : applique, sans doublon, les petites modifications nécessaires dans relay.py et
dans l'appli télé. Tout le reste est dans tv-relais/replay.py et tv-iptv/replay.js (nouveaux fichiers).
  python replay_hooks.py                      -> applique (idempotent) et vérifie
  python replay_hooks.py --check              -> dit seulement ce qui manque (code 1 s'il manque quelque chose)
  python replay_hooks.py --relais D --app D   -> sur des copies (banc de test)
Chaque crochet a un témoin : s'il est déjà dans le fichier, le crochet est considéré comme appliqué. Les points d'insertion ne coupent
aucun bloc des autres crochets (search, jf, foyer, aide, guide2) : ordre d'application libre. Après application : relancer le relais (replay.py se recharge ensuite tout seul à chaud),
redéployer l'appli (replay.js est un nouveau fichier)."""
import os, sys

RELAY = [
 # 1. module replay (rechargé à chaud) ; bind = référence du relais (log, lock, cur, stop, FFMPEG, IMG_HOSTS)
 ('import replay as RPLM',
  "except Exception as e_: ytv = None; log('ytv absent', e_)\n",
  "except Exception as e_: ytv = None; log('ytv absent', e_)\n"
  "try:\n    import replay as RPLM  # replay Arte / france.tv : /replay/home.json, item.json, start, hls/... (voir replay.py)\n"
  "    RPLM.bind(sys.modules[__name__])\nexcept Exception as e_: RPLM = None; log('replay absent', e_)\n"),
 # 2. route GET /replay/... (après token_ok : jeton exigé dès que SAVTV_TOKEN est défini)
 ("p[0] == 'replay'",
  "        if p and p[0] == 'yt' and ytv: return ytv.handle(self, p[1:])\n",
  "        if p and p[0] == 'yt' and ytv: return ytv.handle(self, p[1:])\n"
  "        if p and p[0] == 'replay': return RPLM.handle(self, p[1:]) if RPLM else self.send(404)\n"),
]
INDEX = [
 # 3. script du replay (après ytv.js : il utilise UI, ATV, SYS)
 ('src="replay.js"', '<script src="ytv.js"></script>\n', '<script src="ytv.js"></script>\n<script src="replay.js"></script>\n'),
 # 4. touches : fiche / lecteur replay prioritaires quand ils sont affichés (juste après le foyer)
 ('RPL.key(e)', "if(window.FOYER&&FOYER.on){FOYER.key(e);return}", "if(window.FOYER&&FOYER.on){FOYER.key(e);return}if(window.RPL&&RPL.on){RPL.key(e);return}"),
]
ATVJS = [
 # 5. rangées « Replay France TV » et « Arte » (accueil, avant YouTube) + rangées détaillées (onglet Films et séries) ; ligne AVANT JF.merge
 ('RPL.merge', "\n if(window.JF&&!d.tw&&!d.mus)R=JF.merge(",
  "\n if(window.RPL&&!d.tw&&!d.mus)R=RPL.merge(R,d.flmtab?'flm':'home');\n if(window.JF&&!d.tw&&!d.mus)R=JF.merge("),
 # 6. chargement des rangées replay (cache 30 min côté relais) puis nouveau rendu ; ligne APRÈS JF.load
 ('RPL.load', "\n if(src=='tw'){TWA.load(",
  "\n if(window.RPL&&(src=='home'||src=='flm'))RPL.load(function(ch){if(ch&&S.on&&(S.src||'home')==src&&S.data)render()});\n if(src=='tw'){TWA.load("),
]
KEYSJS = [
 # 7. touches couleur (closeAll) : fermer la fiche / le lecteur replay
 ('RPL.close()', "try{if(CHN.on)CHN.close()}catch(e){}", "try{if(window.RPL&&RPL.on)RPL.close()}catch(e){}try{if(CHN.on)CHN.close()}catch(e){}"),
]


def run(relais, app, check=False):
    plan = [(os.path.join(relais, 'relay.py'), RELAY), (os.path.join(app, 'index.html'), INDEX), (os.path.join(app, 'atv.js'), ATVJS), (os.path.join(app, 'keys.js'), KEYSJS)]
    ok = True
    for f, edits in plan:
        raw = open(f, 'rb').read(); crlf = b'\r\n' in raw
        t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0
        for mark, a, b in edits:
            if mark in t: continue                                          # déjà appliqué
            if t.count(a) != 1: print('MOTIF INTROUVABLE', os.path.basename(f), repr(a[:70])); ok = False; continue
            if check: print('à appliquer', os.path.basename(f), repr(a[:60])); ok = False; continue
            t = t.replace(a, b); n += 1
        if n and not check:
            open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print(os.path.basename(f), ':', n, 'crochet(s) appliqué(s)')
    for need in (os.path.join(relais, 'replay.py'), os.path.join(app, 'replay.js')):
        if not os.path.isfile(need): print('FICHIER ABSENT', need); ok = False
    if ok: print('crochets replay : complets')
    return ok


if __name__ == '__main__':
    R = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(os.path.dirname(R), 'tv-iptv'); a = sys.argv[1:]
    if '--relais' in a: R = a[a.index('--relais') + 1]
    if '--app' in a: A = a[a.index('--app') + 1]
    sys.exit(0 if run(R, A, '--check' in a) else 1)
