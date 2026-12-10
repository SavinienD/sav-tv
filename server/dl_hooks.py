"""Crochets SavTV Téléchargements (Radarr/Sonarr via dl.py) : branche le module dans relay.py.
  python dl_hooks.py          -> applique (idempotent)
  python dl_hooks.py --check  -> dit seulement ce qui manque"""
import os, sys
R = os.path.dirname(os.path.abspath(__file__))

A1_OLD = "try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)\nexcept Exception as e_: JFM = None; log('jf absent', e_)\n"
A1_NEW = A1_OLD + "try: import dl as DLM  # Telechargements Radarr/Sonarr (routes /dl/...)\nexcept Exception as e_: DLM = None; log('dl absent', e_)\n"

A2_OLD = "        if p and p[0] == 'jf': return JFM.handle(self, p[1:]) if JFM else self.send(404)\n"
A2_NEW = A2_OLD + "        if p and p[0] == 'dl': return DLM.handle(self, p[1:]) if DLM else self.send(404)\n"

A3_OLD = "        if p and p[0] == 'foyer' and FOY: return FOY.handle_post(self, p[1:])\n        return self.send(404)\n"
A3_NEW = "        if p and p[0] == 'foyer' and FOY: return FOY.handle_post(self, p[1:])\n        if p and p[0] == 'dl' and DLM: return DLM.handle_post(self, p[1:])\n        return self.send(404)\n"

EDITS = [
    (A1_OLD, A1_NEW, 'import dl as DLM'),
    (A2_OLD, A2_NEW, "p[0] == 'dl': return DLM.handle"),
    (A3_OLD, A3_NEW, "p[0] == 'dl' and DLM: return DLM.handle_post"),
]

def run(check=False):
    f = os.path.join(R, 'relay.py')
    t = open(f, encoding='utf-8').read()
    n = 0; ok = True
    for old, new, mark in EDITS:
        if mark in t:
            continue   # deja applique
        if t.count(old) != 1:
            print('MOTIF INTROUVABLE relay.py :', repr(old[:70]))
            ok = False; continue
        if check:
            print('a appliquer relay.py :', repr(old[:60]))
        else:
            t = t.replace(old, new); n += 1
    if n and not check:
        crlf = b'\r\n' in open(f, 'rb').read()
        open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '').write(t)
        print('relay.py :', n, 'crochet(s) applique(s)')
    elif not n and ok and not check:
        print('relay.py : deja complet, rien a faire')
    return ok

if __name__ == '__main__':
    sys.exit(0 if run('--check' in sys.argv) else 1)
