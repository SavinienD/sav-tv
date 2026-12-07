r"""Crochets « perf accueil » de Sav TV (savtv_perf) : variantes A/B de l'accueil activables sans réinstaller l'appli.
Tout le code est dans tv-iptv/perf.js (nouveau fichier). Ce script applique, sans doublon, 4 petites modifications :
  - index.html : <script src="perf.js"> juste après ui.js
  - ui.js      : la ligne de télémétrie « fps TV accueil … » reçoit « v=<variante> » (rien en plus si perf.js est absent)
  - atv.js     : lazy() lit PERF.on.lzpre / PERF.on.lzidle (sans drapeau : code et délais identiques à l'actuel)
  - relay.py   : GET /perf_flags.json renvoie tv-relais/perf_flags.json (relu à chaque requête ; absent -> variante A)
Variante par défaut = A = aucun changement visuel. Changer de variante = écrire tv-relais/perf_flags.json, ex. {"v":"C"}
(effet à la prochaine ouverture de l'accueil ou en 60 s sur l'accueil, sans réinstaller ; le crochet relay.py demande un redémarrage du relais).
A/B passif sans toucher à la télé : perf_rotation.py (calendrier) + perf_ab_report.py (bilan par variante).
  python perf_hooks.py                     -> applique (idempotent) et vérifie, dans ../tv-iptv et ce dossier
  python perf_hooks.py --check             -> dit seulement ce qui manque (code 1 si un motif est introuvable)
  python perf_hooks.py --retirer [--seul atv.js] -> enlève les crochets (texte d'origine restauré à l'octet près ; perf.js et perf_flags.json restent)
  python perf_hooks.py --dir <app> [--relais <dossier>] -> même chose sur une copie (banc)"""
import os, sys
R = os.path.dirname(os.path.abspath(__file__))
LAZY0 = ("function lazy(){clearTimeout(S.lzT);S.lzT=setTimeout(function step(){var ph=page.querySelector('i.lz');if(!ph)return;var im=new Image();"
         "im.className=ph.parentNode.className=='chip'?'':'full';im.src=ph.getAttribute('data-src');\n"
         " im.onerror=function(){this.style.visibility='hidden'};ph.parentNode.replaceChild(im,ph);S.lzT=setTimeout(step,40)},120)}")
LAZY1 = ("function lazy(){/*PERF_LZ*/var pf=(window.PERF&&PERF.on)||{};clearTimeout(S.lzT);S.lzT=setTimeout(function step(){var ph=page.querySelector('i.lz');if(!ph)return;var im=new Image();"
         "im.className=ph.parentNode.className=='chip'?'':'full';\n"
         " if(pf.lzpre){ph.className='lzw';im.onload=function(){if(ph.parentNode)ph.parentNode.replaceChild(im,ph)};im.onerror=function(){if(ph.parentNode)ph.parentNode.removeChild(ph)};im.src=ph.getAttribute('data-src');S.lzT=setTimeout(step,40);return}\n"
         " im.src=ph.getAttribute('data-src');\n"
         " im.onerror=function(){this.style.visibility='hidden'};ph.parentNode.replaceChild(im,ph);S.lzT=setTimeout(step,40)},pf.lzidle?700:120)}")
PING = "        if p == ['ping']: return self.send(200, b'ok')\n"
ROUTE = ("        if p == ['perf_flags.json']:  # PERF_FLAGS (perf_hooks.py) : variante A/B de l'accueil, relue à chaque requête\n"
         "            try: return self.send(200, open(os.path.join(ROOT, 'perf_flags.json'), 'rb').read(), 'application/json')\n"
         "            except Exception: return self.send(200, b'{\"v\":\"A\",\"flags\":[]}', 'application/json')\n")
def edits(A, RL):
    return {
     os.path.join(A, 'index.html'): [('<script src="ui.js"></script>\n', '<script src="ui.js"></script>\n<script src="perf.js"></script>\n', 'src="perf.js"')],
     os.path.join(A, 'ui.js'): [("+'ms n='+F.n));x.send()}return}", "+'ms n='+F.n+(window.PERF&&PERF.v?' v='+PERF.v:'')));x.send()}return}", "PERF.v?' v='")],
     os.path.join(A, 'atv.js'): [(LAZY0, LAZY1, '/*PERF_LZ*/')],
     os.path.join(RL, 'relay.py'): [(PING, PING + ROUTE, '# PERF_FLAGS (perf_hooks.py)')],
    }
def retirer(A, RL, seul=None):
    ok = True
    for f, eds in edits(A, RL).items():
        if seul and os.path.basename(f) != seul: continue
        raw = open(f, 'rb').read(); crlf = b'\r\n' in raw; t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0
        for a, b, mark in eds:
            if mark not in t: continue                                # déjà absent
            if t.count(b) != 1: print('RETRAIT IMPOSSIBLE (crochet modifié depuis ?)', os.path.basename(f), mark); ok = False; continue
            t = t.replace(b, a); n += 1
        if n: open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print(os.path.basename(f), ':', n, 'crochet(s) retiré(s)')
    print('retrait perf :', 'OK' if ok else 'INCOMPLET'); return ok
def run(A, RL, check=False):
    ok = True
    if not os.path.isfile(os.path.join(A, 'perf.js')): print('perf.js absent de', A); ok = False
    for f, eds in edits(A, RL).items():
        raw = open(f, 'rb').read(); crlf = b'\r\n' in raw; t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0
        for a, b, mark in eds:
            if mark in t: continue                                    # déjà appliqué
            if t.count(a) != 1: print('MOTIF INTROUVABLE', os.path.basename(f), repr(a[:70]), '(%d fois)' % t.count(a)); ok = False; continue
            if check: print('à appliquer', os.path.basename(f), repr(a[:60])); continue
            t = t.replace(a, b); n += 1
        if n:
            open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print(os.path.basename(f), ':', n, 'crochet(s) appliqué(s)')
        for a, b, mark in eds:                                         # vérification : chaque marqueur présent une seule fois
            c = t.count(mark)
            if not check and c != 1: print('VÉRIF KO', os.path.basename(f), mark, c); ok = False
    pf = os.path.join(RL, 'perf_flags.json')
    if not check and not os.path.exists(pf):
        open(pf, 'w', encoding='utf-8').write('{"v": "A", "flags": []}\n'); print('perf_flags.json créé (variante A = actuelle)')
    if ok and not check: print('crochets perf : OK')
    return ok
if __name__ == '__main__':
    a = sys.argv[1:]
    d = a[a.index('--dir') + 1] if '--dir' in a else os.path.join(os.path.dirname(R), 'tv-iptv')
    rl = a[a.index('--relais') + 1] if '--relais' in a else (os.path.join(os.path.dirname(os.path.abspath(d)), 'tv-relais') if '--dir' in a else R)
    if '--retirer' in a: sys.exit(0 if retirer(os.path.abspath(d), os.path.abspath(rl), a[a.index('--seul') + 1] if '--seul' in a else None) else 1)
    sys.exit(0 if run(os.path.abspath(d), os.path.abspath(rl), '--check' in a) else 1)
