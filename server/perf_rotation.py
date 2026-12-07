r"""A/B passif de l'accueil Sav TV (savtv_perf) : change tv-relais/perf_flags.json selon un calendrier, sans toucher à la télé.
Une variante par jour Sav TV, de 01:00 à 01:00 le lendemain : la soirée (18:00-01:00) se passe donc entièrement sous une seule variante,
et le changement se fait la nuit ou en journée, au premier passage où la télé n'est PAS en lecture (sinon : rien, on réessaie au passage suivant).
Calendrier : SEQ = A, F, E, C, B, D, I, J, A ; jour 0 = jour Sav TV COMPLET qui suit la première ligne « fps TV accueil … v= » (perf.js installé),
ou date donnée par --debut. Avant le jour 0 : variante A. Après la séquence : variante A, la rotation s'arrête d'elle-même.
« En lecture » (refus du changement) : relais 8899 injoignable, flux en cours (stream_on), flux il y a < 120 s,
ou lecture lancée (jf/yt/tw/musique) il y a < 3 h alors que la télé parle encore au relais (tv_s < 600 s).
Chaque passage archive aussi les lignes de mesure de relay.log dans perf_ab_hist.log (relay.log peut repartir de zéro).
Fichiers écrits : perf_flags.json, perf_rotation_state.json, perf_ab_hist.log, et une ligne « perf_rotation … » dans relay.log au changement.
  python perf_rotation.py                  -> un passage (prévu pour prime-auto toutes les 15 min)
  python perf_rotation.py --etat           -> calendrier, variante voulue / en place, état de la télé ; n'écrit rien
  python perf_rotation.py --debut 2026-12-09  -> fixe le jour 0 à la main (sinon détection automatique)
  python perf_rotation.py --seq A,C,B,D,I,J,A  -> autre calendrier (gardé dans perf_rotation_state.json)
  options de banc : --dir <dossier relais> --idle <url /idle> --maintenant "AAAA-MM-JJ HH:MM" --sec (n'écrit rien)"""
import datetime as dt, json, os, re, sys, time, urllib.request
A = sys.argv[1:]
def opt(k, d=None): return A[A.index(k) + 1] if k in A else d
D = os.path.abspath(opt('--dir', os.path.dirname(os.path.abspath(__file__))))
IDLE = opt('--idle', 'http://127.0.0.1:8899/idle')
SEQ = ['A', 'F', 'E', 'C', 'B', 'D', 'I', 'J', 'A']   # F et E d'abord : 1res mesures télé du 08/12, images lentes surtout « ? » (sans changement du DOM) et « lz » (vignettes)
BASCULE_H = 1                                   # le jour Sav TV commence à 01:00
NOW = dt.datetime.strptime(opt('--maintenant'), '%Y-%m-%d %H:%M') if opt('--maintenant') else dt.datetime.now()
SEC = '--sec' in A or '--etat' in A
LOG, FLAGS, STATE, HIST = (os.path.join(D, f) for f in ('relay.log', 'perf_flags.json', 'perf_rotation_state.json', 'perf_ab_hist.log'))
MESURE = re.compile(r'(fps TV accueil .* v=\S+|tv: perf (accueil|variante) (TV )?v=)')  # perf.js 00:06 : sans TV/PC
LECTURE = re.compile(r' (jf play |ytv résolu|tv: play_start|foyer yt|start [a-z0-9_]{2,40}$|twf |mus )')

def jour(t): return (t - dt.timedelta(hours=BASCULE_H)).date()
def lire(p, d):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return d
def ecrire(p, o):
    if SEC: return
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(o, f, ensure_ascii=False)
    for k in range(5):                           # Windows : le relais peut lire le fichier à cet instant
        try: os.replace(tmp, p); return
        except PermissionError: time.sleep(0.3)
    os.replace(tmp, p)
def lignes_log():
    try: return open(LOG, encoding='utf-8', errors='replace').read().splitlines()
    except OSError: return []
def age_ligne(l):                                # relay.log : « MM-JJ HH:MM:SS … » sans année
    try:
        t = dt.datetime.strptime('%d-%s' % (NOW.year, l[:14]), '%Y-%m-%d %H:%M:%S')
        if t > NOW + dt.timedelta(days=1): t = t.replace(year=NOW.year - 1)
        return (NOW - t).total_seconds()
    except ValueError: return 1e9
def archiver(L):
    vus = set(open(HIST, encoding='utf-8', errors='replace').read().splitlines()) if os.path.exists(HIST) else set()
    neuf = [l for l in L if MESURE.search(l) and l not in vus]
    if neuf and not SEC: open(HIST, 'a', encoding='utf-8').write('\n'.join(neuf) + '\n')
    return neuf
def en_lecture(L):
    try: i = json.loads(urllib.request.urlopen(IDLE, timeout=8).read())
    except Exception as e: return True, 'relais injoignable (%s)' % e.__class__.__name__
    if i.get('stream_on'): return True, 'flux en cours'
    if i.get('stream_s', 1e9) < 120: return True, 'flux il y a %ss' % i.get('stream_s')
    lec = min([age_ligne(l) for l in L[-3000:] if LECTURE.search(l)] or [1e9])
    if lec < 3 * 3600 and i.get('tv_s', 1e9) < 600: return True, 'lecture lancée il y a %d min, télé active (tv_s=%ss)' % (lec // 60, i.get('tv_s'))
    return False, 'libre (tv_s=%ss, flux il y a %ss, dernière lecture il y a %s)' % (i.get('tv_s'), i.get('stream_s'), ('%d min' % (lec // 60)) if lec < 1e9 else '> journal')

L = lignes_log(); st = lire(STATE, {}); neuf = archiver(L)
if opt('--debut'): st['debut'] = opt('--debut'); st['source'] = 'manuel'
if opt('--seq'): st['seq'] = [x.strip() for x in opt('--seq').split(',') if x.strip()]   # ex. sans F si atv.js n'a pas son crochet
SEQ = st.get('seq') or SEQ
if not st.get('debut'):                          # jour 0 = première mesure de la télé avec perf.js
    tv = [l for l in (L + (open(HIST, encoding='utf-8', errors='replace').read().splitlines() if os.path.exists(HIST) else [])) if 'fps TV accueil' in l and ' v=' in l]
    if tv:
        t0 = NOW - dt.timedelta(seconds=max(age_ligne(l) for l in tv))   # la plus ancienne
        st['debut'] = (jour(t0) + dt.timedelta(days=1)).isoformat(); st['source'] = 'auto : 1re mesure ' + min(tv)[:14] + ', jour 0 = jour Sav TV suivant (complet)'
cur = lire(FLAGS, {}).get('v', 'A')
if st.get('debut'):
    n = (jour(NOW) - dt.date.fromisoformat(st['debut'])).days
    voulu = SEQ[n] if 0 <= n < len(SEQ) else 'A'; etape = 'jour %d/%d' % (n, len(SEQ) - 1) if 0 <= n < len(SEQ) else ('fini' if n >= len(SEQ) else 'pas commencé')
else:
    n, voulu, etape = None, 'A', 'en attente de perf.js sur la télé (aucune ligne « fps TV accueil … v= »)'
print('%s  %s  variante en place=%s voulue=%s  archivées=%d' % (NOW.strftime('%Y-%m-%d %H:%M'), etape, cur, voulu, len(neuf)))
if '--etat' in A and st.get('debut'):
    d0 = dt.date.fromisoformat(st['debut'])
    for k, v in enumerate(SEQ): print('  %s 01:00 -> %s 01:00 : %s' % (d0 + dt.timedelta(days=k), d0 + dt.timedelta(days=k + 1), v))
code = 0
if voulu != cur:
    occ, pourquoi = en_lecture(L)
    if occ: print('changement %s -> %s REPORTÉ : %s' % (cur, voulu, pourquoi))
    else:
        print('changement %s -> %s%s : %s' % (cur, voulu, ' (simulation, rien écrit)' if SEC else '', pourquoi))
        ecrire(FLAGS, {'v': voulu, 'depuis': NOW.strftime('%Y-%m-%d %H:%M'), 'par': 'perf_rotation', 'etape': etape})
        st.setdefault('journal', []).append('%s %s->%s' % (NOW.strftime('%Y-%m-%d %H:%M'), cur, voulu))
        if not SEC:
            l = time.strftime('%m-%d %H:%M:%S ') + 'perf_rotation v=%s (%s, %s)' % (voulu, etape, pourquoi)
            for f in (LOG, HIST): open(f, 'a', encoding='utf-8').write(l + '\n')
elif '--etat' in A: print('télé :', en_lecture(L)[1])
st['vu'] = NOW.strftime('%Y-%m-%d %H:%M'); ecrire(STATE, st)
sys.exit(code)
