"""Crochet idempotent (tele_samsung, 08/12) : tv_deploy.py refuse --install/--restart si relay.log montre une LECTURE
(Jellyfin, YouTube, musique, Twitch, films) depuis moins de 3 h, même avec --force ; seul --vas-y (feu vert de Savinien) passe outre.
Règle « Sav TV : jamais couper Savinien ». Usage : python deploy_garde_hooks.py [--dossier <tv-relais>] [--check]"""
import os, sys
MARK = '# garde 3 h (deploy_garde_hooks)'
ANCRE = "log('GO %s' % ' '.join(A))\n"
BLOC = MARK + r"""
def derniere_lecture():
    import re, time
    pat = re.compile(r'^(\d\d-\d\d \d\d:\d\d:\d\d) (jf play |tv: jf start|tv: jf reprise|tv: play_start|tv: yt_play|tv: twt |twf (?!hot )\S+ |start \S+ t=)')
    try:
        with open(os.path.join(H, 'relay.log'), 'rb') as f:
            f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 3000000)); L = f.read().decode('utf-8', 'replace').splitlines()
    except OSError: return None
    an = time.localtime().tm_year
    for l in reversed(L):
        m = pat.match(l)
        if not m: continue
        try: t = time.mktime(time.strptime('%d-%s' % (an, m.group(1)), '%Y-%m-%d %H:%M:%S'))
        except ValueError: continue
        if t > time.time() + 86400: t = time.mktime(time.strptime('%d-%s' % (an - 1, m.group(1)), '%Y-%m-%d %H:%M:%S'))
        return time.time() - t, l[:120]
    return None
if ('--install' in A or '--restart' in A) and '--vas-y' not in A:
    dl_ = derniere_lecture()
    if dl_ and dl_[0] < 3 * 3600:
        log('REFUS (lecture il y a %d min : %s)' % (dl_[0] // 60, dl_[1][15:60]))
        print('REFUS : lecture il y a %d min (< 3 h) : %s\n  Feu vert de Savinien : relancer avec --vas-y' % (dl_[0] // 60, dl_[1])); sys.exit(2)
"""
def main():
    a = sys.argv[1:]; d = a[a.index('--dossier') + 1] if '--dossier' in a else os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(d, 'tv_deploy.py'); t = open(p, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in t else '\n'; anc = ANCRE.replace('\n', nl)
    if MARK in t: print('déjà appliqué :', p); return 0
    if t.count(anc) != 1: print('MOTIF INTROUVABLE (%d) :' % t.count(anc), p); return 1
    if '--check' in a: print('à appliquer :', p); return 1
    t = t.replace(anc, BLOC.replace('\n', nl) + anc, 1); open(p, 'w', encoding='utf-8', newline='').write(t)
    import py_compile; py_compile.compile(p, doraise=True); print('appliqué :', p); return 0
sys.exit(main())
