r"""Crochets « revue du 07/12 » pour relay.py (revue de code savtv_review) — idempotents, vérifiés.
  1. log() du relais protégé : relay.log non inscriptible (fichier verrouillé, disque plein) ne tue plus data_loop,
     watchdog, ch_loop ni les threads qui journalisent depuis un bloc except.
  2. dnsguard (nouveau fichier dnsguard.py, à côté de relay.py) installé AVANT twfast : résolution DNS bornée
     (SAVTV_DNS_TIMEOUT, 6 s), cache 5 min, dernière réponse gardée si le DNS échoue ou traîne.
  python revue_hooks.py                 -> applique et vérifie relay.py (dossier de ce script)
  python revue_hooks.py --check         -> dit seulement ce qui manque (code 1 si un motif est introuvable)
  python revue_hooks.py --dir <dossier> -> même chose sur une copie du relais (banc)
Ne redémarre rien : le relais de prod ne prend les crochets qu'à son prochain redémarrage (règle des 3 h)."""
import os, sys
R = os.path.dirname(os.path.abspath(__file__))
OLD_LOG = "def log(*a):\n    with open(LOG, 'a', encoding='utf-8') as f: f.write(time.strftime('%m-%d %H:%M:%S ') + ' '.join(map(str, a)) + '\\n')\n"
NEW_LOG = ("def log(*a):\n    try:\n        with open(LOG, 'a', encoding='utf-8') as f: f.write(time.strftime('%m-%d %H:%M:%S ') + ' '.join(map(str, a)) + '\\n')\n"
           "    except Exception: pass   # journal indisponible : ne tue aucun thread (data_loop, watchdog, ch_loop, twfast)\n")
EDITS = [
    (OLD_LOG, NEW_LOG, 'journal indisponible : ne tue aucun thread'),
    ('import twfast  # lives Twitch rapides', 'import dnsguard; dnsguard.install()  # DNS borné (revue 07/12) : avant twfast, qui chaîne son propre cache\nimport twfast  # lives Twitch rapides', 'dnsguard.install()'),
]


def run(D, check=False):
    ok = True; f = os.path.join(D, 'relay.py')
    if not os.path.isfile(os.path.join(D, 'dnsguard.py')): print('dnsguard.py absent de', D); ok = False
    raw = open(f, 'rb').read(); crlf = b'\r\n' in raw; t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0
    for a, b, mark in EDITS:
        if mark in t: continue
        if t.count(a) != 1: print('MOTIF INTROUVABLE relay.py', repr(a[:70]), '(%d fois)' % t.count(a)); ok = False; continue
        if check: print('à appliquer', repr(a[:60])); continue
        t = t.replace(a, b); n += 1
    if n and ok:
        compile(t, f, 'exec')
        open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print('relay.py :', n, 'crochet(s) appliqué(s)')
    for a, b, mark in EDITS:
        if not check and t.count(mark) != 1: print('VÉRIF KO', mark, t.count(mark)); ok = False
    if not check and t.find('dnsguard.install()') > t.find('import twfast'): print('VÉRIF KO : dnsguard après twfast'); ok = False
    if ok and not check: print('crochets revue : OK')
    return ok


if __name__ == '__main__':
    a = sys.argv[1:]; d = a[a.index('--dir') + 1] if '--dir' in a else R
    sys.exit(0 if run(os.path.abspath(d), '--check' in a) else 1)
