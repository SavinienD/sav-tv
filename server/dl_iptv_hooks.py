"""Crochets SavTV dl.js : branche l interface de telechargement dans index.html, keys.js et films.js.
  python dl_iptv_hooks.py          -> applique (idempotent)
  python dl_iptv_hooks.py --check  -> dit seulement ce qui manque"""
import os, sys
R = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(os.path.dirname(R), 'tv-iptv')

# index.html : charger dl.js apres jf.js
I1_OLD = '<script src="jf.js"></script>'
I1_NEW = '<script src="jf.js"></script>\n<script src="dl.js"></script>'

# index.html : dispatcher DL.key avant JF.key
I2_OLD = 'if(window.JF&&JF.on){JF.key(e);return}'
I2_NEW = 'if(window.DL&&DL.on){DL.key(e);return}if(window.JF&&JF.on){JF.key(e);return}'

# keys.js : DL.close() dans closeAll
K1_OLD = 'try{if(window.JF&&JF.on)JF.close()}catch(e){}'
K1_NEW = 'try{if(window.DL&&DL.on)DL.close()}catch(e){}try{if(window.JF&&JF.on)JF.close()}catch(e){}'

# films.js : ajouter tuile "Telecharger" dans la rangee Films
F1_OLD = "var R=[],top=[I('Où rechercher ?"
# fallback : chercher la vraie ancre
F1_OLD2 = "var R=[],top=[I('O\u00f9 regarder ?','search',openSearch),I('Arte en direct','tv',function(){play({id:'arte',t:'Arte en direct',live:true})})"
F1_NEW2 = "var R=[],top=[I('O\u00f9 regarder ?','search',openSearch),I('Arte en direct','tv',function(){play({id:'arte',t:'Arte en direct',live:true})}),I('T\u00e9l\u00e9charger','download',function(){closeAll&&closeAll();if(window.DL)DL.open()})"

EDITS = {
    os.path.join(A, 'index.html'): [
        (I1_OLD, I1_NEW, 'src="dl.js"'),
        (I2_OLD, I2_NEW, 'window.DL&&DL.on'),
    ],
    os.path.join(A, 'keys.js'): [
        (K1_OLD, K1_NEW, 'window.DL&&DL.on)DL.close'),
    ],
    os.path.join(A, 'films.js'): [
        (F1_OLD2, F1_NEW2, "T\u00e9l\u00e9charger','download'"),
    ],
}

def run(check=False):
    ok = True
    for f, edits in EDITS.items():
        t = open(f, encoding='utf-8').read(); n = 0
        for old, new, mark in edits:
            if mark in t:
                continue
            if t.count(old) != 1:
                print('MOTIF INTROUVABLE', os.path.basename(f), repr(old[:70]))
                ok = False; continue
            if check:
                print('a appliquer', os.path.basename(f), repr(old[:60]))
            else:
                t = t.replace(old, new); n += 1
        if n and not check:
            crlf = b'\r\n' in open(f, 'rb').read()
            open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '').write(t)
            print(os.path.basename(f), ':', n, 'crochet(s) applique(s)')
        elif not n and ok and not check:
            print(os.path.basename(f), ': deja complet')
    return ok

if __name__ == '__main__':
    sys.exit(0 if run('--check' in sys.argv) else 1)
