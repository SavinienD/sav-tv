r"""Crochets « Aide » de Sav TV (savtv_aide) : branche tv-iptv/aide.js (écran Aide + Bienvenue au premier lancement).
Applique, sans doublon, 4 petites modifications ; tout le reste est dans tv-iptv/aide.js (nouveau fichier).
  - index.html : <script src="aide.js"> avant keys.js + l'Aide reçoit les touches quand elle est ouverte (répartiteur principal, avant ATV)
  - keys.js    : closeAll() ferme aussi l'Aide (boutons de couleur, CH+/CH-, Source…)
  - sys.js     : rangée « Aide » en tête des Réglages (aussi sur Android TV) ; compatible avec foyer_hooks.py (même ancre, ordre indifférent)
  python aide_hooks.py                 -> applique (idempotent) et vérifie, dans ../tv-iptv (à côté de tv-relais)
  python aide_hooks.py --check         -> dit seulement ce qui manque (code 1 si un motif est introuvable)
  python aide_hooks.py --dir <dossier> -> même chose sur une copie de l'appli (banc)
Aucun changement côté relais (relay.py sert déjà tout fichier .js de l'appli)."""
import os, sys
R = os.path.dirname(os.path.abspath(__file__))
def edits(A):
    return {
     os.path.join(A, 'index.html'): [
        ('<script src="keys.js"></script>', '<script src="aide.js"></script>\n<script src="keys.js"></script>', 'src="aide.js"'),
        ("if(ATV.on){ATV.key(e);return}", "if(window.AIDE&&AIDE.on){AIDE.key(e);return}if(ATV.on){ATV.key(e);return}", 'AIDE.on){AIDE.key(e)')],
     os.path.join(A, 'keys.js'): [
        ('function closeAll(){', 'function closeAll(){try{if(window.AIDE&&AIDE.on)AIDE.close()}catch(e){}', 'AIDE.close()')],
     os.path.join(A, 'sys.js'): [
        (' return R}\nfunction loadApps(', ' if(window.AIDE)R.unshift(AIDE.row(I));\n return R}\nfunction loadApps(', 'AIDE.row(I)')],
    }
def run(A, check=False):
    ok = True
    if not os.path.isfile(os.path.join(A, 'aide.js')): print('aide.js absent de', A); ok = False
    for f, eds in edits(A).items():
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
    if ok and not check: print('crochets Aide : OK')
    return ok
if __name__ == '__main__':
    a = sys.argv[1:]; d = a[a.index('--dir') + 1] if '--dir' in a else os.path.join(os.path.dirname(R), 'tv-iptv')
    sys.exit(0 if run(os.path.abspath(d), '--check' in a) else 1)
