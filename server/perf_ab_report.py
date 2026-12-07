"""Bilan des essais A/B de l'accueil Sav TV (savtv_perf), par variante. Lecture seule.
  python perf_ab_report.py [--depuis "MM-JJ[ HH:MM]"] [--pc] [--par-jour] [fichiers .log …]
Sources par défaut : perf_ab_hist.log (archivé par perf_rotation.py) + relay.log, lignes en double ignorées.
Lit « fps TV accueil fps=.. pire=..ms n=.. v=X » (ui.js) et « tv: perf accueil TV v=X … lent50= lent100= causes= » (perf.js).
Colonnes : fen = fenêtres de navigation mesurées ; fps et pire image (médiane, max) ; >100/fen = images de plus de 100 ms par fenêtre ;
causes = ce qui avait changé dans l'accueil juste avant les images de plus de 50 ms (bd fond, lz vignette, focus carte, txt texte, render rangées…).
Lecture : une variante bat A si pire_med et >100/fen baissent nettement face à A (jours A du début ET de la fin) sur au moins 8 fenêtres."""
import os, re, sys, statistics as st
a = sys.argv[1:]; H = os.path.dirname(os.path.abspath(__file__))
src = [x for x in a if x.endswith('.log')] or [os.path.join(H, 'perf_ab_hist.log'), os.path.join(H, 'relay.log')]
dep = a[a.index('--depuis') + 1] if '--depuis' in a else ''; qui = 'PC' if '--pc' in a else 'TV'; pj = '--par-jour' in a
L, vus = [], set()
for f in src:
    if not os.path.exists(f): continue
    for l in open(f, encoding='utf-8', errors='replace').read().splitlines():
        if l not in vus: vus.add(l); L.append(l)
L.sort(key=lambda l: l[:14])
F, P, ROT = {}, {}, []
for l in L:
    if dep and l[:len(dep)] < dep: continue
    g = l[:5] if pj else ''
    m = re.search(r'fps %s accueil fps=(\d+) pire=(\d+)ms n=(\d+) v=(\S+)' % qui, l)
    if m: F.setdefault((m.group(4), g), []).append((int(m.group(1)), int(m.group(2)), l[:5])); continue
    m = re.search(r'tv: perf accueil %sv=(\S+) f=\S+ img=(\d+) lent50=(\d+) lent100=(\d+) pire=\d+ms causes=(\S+)' % ('(?:TV )?' if qui == 'TV' else 'PC '), l)  # perf.js 00:06 : sans TV/PC
    if m:
        d = P.setdefault((m.group(1), g), {'l50': 0, 'l100': 0, 'n': 0, 'c': {}}); d['n'] += 1; d['l50'] += int(m.group(3)); d['l100'] += int(m.group(4))
        for c in m.group(5).split(','):
            if ':' in c: k, v = c.split(':'); d['c'][k] = d['c'].get(k, 0) + int(v)
        continue
    if 'perf_rotation v=' in l: ROT.append(l[:14] + ' ' + l[l.index('perf_rotation'):][:110])
print('%-4s %-6s %5s %4s %8s %9s %8s %9s  %s' % ('var', 'jour' if pj else '', 'jours', 'fen', 'fps_med', 'pire_med', 'pire_max', '>100/fen', 'causes des images > 50 ms'))
for key in sorted(set(F) | set(P)):
    x = F.get(key, []); d = P.get(key, {'l50': 0, 'l100': 0, 'n': 0, 'c': {}})
    c = ' '.join('%s:%d' % kv for kv in sorted(d['c'].items(), key=lambda kv: -kv[1]))
    print('%-4s %-6s %5d %4d %8s %9s %8s %9s  %s' % (key[0], key[1], len({j for _, _, j in x}), len(x), st.median([f for f, _, _ in x]) if x else '-',
          st.median([p for _, p, _ in x]) if x else '-', max([p for _, p, _ in x]) if x else '-', '%.2f' % (d['l100'] / d['n']) if d['n'] else '-', c or '-'))
if ROT: print('changements de variante :'); [print('  ' + r) for r in ROT[-12:]]
