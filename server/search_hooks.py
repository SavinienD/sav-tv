"""Crochets « recherche unifiée » de Sav TV (savtv_recherche) : applique, sans doublon, les petites modifications nécessaires
dans relay.py et dans l'appli télé. Tout le reste est dans tv-relais/search.py et tv-iptv/search2.js (nouveaux fichiers).
  python search_hooks.py                      -> applique (idempotent) et vérifie
  python search_hooks.py --check              -> dit seulement ce qui manque (code 1 s'il manque quelque chose)
  python search_hooks.py --relais D --app D   -> sur des copies (banc de test)
Chaque crochet porte un marqueur : s'il est présent, le crochet est considéré comme posé (le code voisin peut changer).
Après application : relancer le relais (search.py se recharge ensuite tout seul à chaud), redéployer l'appli (search2.js est un nouveau fichier)."""
import os, sys

RELAY = [
 # 1. module search (rechargé à chaud comme jf.py) ; bind = référence du relais (MUS, where, COLC, log)
 ("try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)\nexcept Exception as e_: JFM = None; log('jf absent', e_)\n",
  "try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)\nexcept Exception as e_: JFM = None; log('jf absent', e_)\n"
  "try:\n    import search as SRCHM  # recherche unifiée : /search?q=&s=local|tw|yt|mus|jw|all, /search/suggest (jeton : token_ok comme partout)\n"
  "    SRCHM.bind(sys.modules[__name__])\nexcept Exception as e_: SRCHM = None; log('search absent', e_)\n", 'import search as SRCHM'),
 # 2. route GET /search (après token_ok : jeton exigé dès que SAVTV_TOKEN est défini)
 ("        if p and p[0] == 'jf': return JFM.handle(self, p[1:]) if JFM else self.send(404)\n",
  "        if p and p[0] == 'search': return SRCHM.handle(self, p[1:]) if SRCHM else self.send(404)\n"
  "        if p and p[0] == 'jf': return JFM.handle(self, p[1:]) if JFM else self.send(404)\n", "p[0] == 'search': return SRCHM.handle"),
]
INDEX = [
 # 3. script de la recherche (après atv.js : il enveloppe ATV.open pour revenir à la recherche)
 ('<script src="atv.js"></script>\n', '<script src="atv.js"></script>\n<script src="search2.js"></script>\n', 'src="search2.js"'),
 # 4. touches : la recherche passe en premier quand elle est affichée
 ("if(window.JF&&JF.on){JF.key(e);return}", "if(window.SRCH&&SRCH.on){SRCH.key(e);return}if(window.JF&&JF.on){JF.key(e);return}", 'SRCH.on){SRCH.key(e)'),
]
ATVJS = [
 # 5. onglet Recherche de l'accueil -> recherche unifiée (l'ancienne « Où regarder ? » reste en repli)
 ("else if(k=='search'){FLM.open();FLM.fromAtv();FLM.search()}", "else if(k=='search'){if(window.SRCH)SRCH.open();else{FLM.open();FLM.fromAtv();FLM.search()}}", 'if(window.SRCH)SRCH.open()'),
]
KEYSJS = [
 # 6. touches couleur (closeAll) : fermer la recherche et oublier le « retour à la recherche »
 #    (ancre sans l'accolade finale : d'autres modules s'ajoutent en fin de closeAll, ex. YTV)
 ("try{if(ATV.on)ATV.close()}catch(e){}", "try{if(ATV.on)ATV.close()}catch(e){}try{if(window.SRCH)SRCH.close()}catch(e){}", 'if(window.SRCH)SRCH.close()'),
 # 7. touche Recherche de la télécommande (si la télé la fournit)
 ("if(n=='ColorF0Red'){closeAll();ATV.open();return true}", "if(n=='Search'&&window.SRCH){closeAll();SRCH.open();return true}\n if(n=='ColorF0Red'){closeAll();ATV.open();return true}", "n=='Search'&&window.SRCH"),
]


def run(relais, app, check=False):
    plan = [(os.path.join(relais, 'relay.py'), RELAY), (os.path.join(app, 'index.html'), INDEX), (os.path.join(app, 'atv.js'), ATVJS), (os.path.join(app, 'keys.js'), KEYSJS)]
    ok = True
    for f, edits in plan:
        raw = open(f, 'rb').read(); crlf = b'\r\n' in raw
        t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0
        for a, b, mk in edits:
            if mk in t or t.count(b) == 1: continue                         # déjà appliqué (marqueur présent, même si le code autour a bougé)
            if t.count(a) != 1: print('MOTIF INTROUVABLE', os.path.basename(f), repr(a[:70])); ok = False; continue
            if check: print('à appliquer', os.path.basename(f), repr(a[:60])); ok = False; continue
            t = t.replace(a, b); n += 1
        if n and not check:
            open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print(os.path.basename(f), ':', n, 'crochet(s) appliqué(s)')
    for need in (os.path.join(relais, 'search.py'), os.path.join(app, 'search2.js')):
        if not os.path.isfile(need): print('FICHIER ABSENT', need); ok = False
    if ok: print('crochets recherche : complets')
    return ok


if __name__ == '__main__':
    R = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(os.path.dirname(R), 'tv-iptv'); a = sys.argv[1:]
    if '--relais' in a: R = a[a.index('--relais') + 1]
    if '--app' in a: A = a[a.index('--app') + 1]
    sys.exit(0 if run(R, A, '--check' in a) else 1)
