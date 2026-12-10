"""Crochet idempotent (tele_samsung, 08/12) : pré-chargement YouTube sans rafale (anti « not a bot »).
relay.py : yt_prefetch sur 1 fil au lieu de 4 ; _yt_resolve sans 2e appel yt-dlp en pré-chargement (now=False) si ytv a échoué.
Usage : python antibot_hooks.py [--dossier <tv-relais>] [--check]"""
import os, sys
MARK = '# antibot (antibot_hooks)'
R = [("    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(one, todo))\n",
      "    with cf.ThreadPoolExecutor(1) as ex: list(ex.map(one, todo))  " + MARK + " : ytv sérialise, pas de rafale\n"),
     ("        except Exception as e: log('ytv resolve', login, str(e)[:120])\n",
      "        except Exception as e:\n            log('ytv resolve', login, str(e)[:120])\n            if not now: raise  " + MARK + " : pas de 2e yt-dlp en pré-chargement\n")]
def main():
    a = sys.argv[1:]; d = a[a.index('--dossier') + 1] if '--dossier' in a else os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(d, 'relay.py'); t = open(p, encoding='utf-8', newline='').read(); nl = '\r\n' if '\r\n' in t else '\n'
    if t.count(MARK) == 2: print('déjà appliqué :', p); return 0
    if t.count(MARK): print('PARTIEL (%d/2) :' % t.count(MARK), p); return 1
    for o, n in R:
        if t.count(o.replace('\n', nl)) != 1: print('MOTIF INTROUVABLE :', o.strip()[:60]); return 1
    if '--check' in a: print('à appliquer : relay.py (2)'); return 1
    for o, n in R: t = t.replace(o.replace('\n', nl), n.replace('\n', nl), 1)
    open(p, 'w', encoding='utf-8', newline='').write(t)
    import py_compile; py_compile.compile(p, doraise=True); print('appliqué : relay.py (2)'); return 0
sys.exit(main())
