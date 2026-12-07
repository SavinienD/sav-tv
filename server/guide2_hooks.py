"""Crochets « Guide TV » de Sav TV (savtv_guide) : applique, sans doublon, les petites modifications nécessaires
dans relay.py et dans l'appli télé. Tout le reste est dans tv-relais/guide2.py et tv-iptv/guide2.js (nouveaux fichiers).
  python guide2_hooks.py                      -> applique (idempotent) et vérifie
  python guide2_hooks.py --check              -> dit seulement ce qui manque (code 1 s'il manque quelque chose)
  python guide2_hooks.py --relais D --app D   -> sur des copies (banc de test)
Compatible avec search_hooks.py / foyer_hooks.py / crochets télécommande (motifs distincts ; chaque crochet a un marqueur :
marqueur présent = déjà posé, même si un autre script a inséré du code autour, ex. telec.js entre guide2.js et keys.js).
Après application : relancer le relais (guide2.py se recharge ensuite tout seul à chaud ; il construit guide2.json en fond toutes les 3 h),
redéployer l'appli (guide2.js est un nouveau fichier)."""
import os, sys

RELAY = [
 # 1. module guide2 (rechargé à chaud) ; bind = référence du relais (log, dom_color) + construction de guide2.json en fond
 ("try: import foyer as FOY  # profil du foyer : routes /foyer/..., chaînes YouTube, streamers Twitch, pays du top musique\nexcept Exception as e_: FOY = None; log('foyer absent', e_)\n",
  "try: import foyer as FOY  # profil du foyer : routes /foyer/..., chaînes YouTube, streamers Twitch, pays du top musique\nexcept Exception as e_: FOY = None; log('foyer absent', e_)\n"
  "try:\n    import guide2 as G2M  # Guide TV : /guide2/grid.json, prog.json, cesoir.json, rappels (profil du foyer)\n"
  "    G2M.bind(sys.modules[__name__])\nexcept Exception as e_: G2M = None; log('guide2 absent', e_)\n", 'import guide2 as G2M'),
 # 2. routes GET /guide2/... (après token_ok : jeton exigé dès que SAVTV_TOKEN est défini)
 ("        if p and p[0] == 'foyer': return FOY.handle(self, p[1:]) if FOY else self.send(404)\n",
  "        if p and p[0] == 'guide2': return G2M.handle(self, p[1:]) if G2M else self.send(404)\n"
  "        if p and p[0] == 'foyer': return FOY.handle(self, p[1:]) if FOY else self.send(404)\n", "p[0] == 'guide2'"),
]
INDEX = [
 # 3. script du guide (avant keys.js : son écouteur du bandeau de rappel passe avant celui des touches)
 ('<script src="keys.js"></script>\n', '<script src="guide2.js"></script>\n<script src="keys.js"></script>\n', 'src="guide2.js"'),
 # 4. touches : le guide passe en premier quand il est affiché
 ("document.addEventListener('keydown',function(e){if(window.FOYER&&FOYER.on){FOYER.key(e);return}",
  "document.addEventListener('keydown',function(e){if(window.GUIDE2&&GUIDE2.on){GUIDE2.key(e);return}if(window.FOYER&&FOYER.on){FOYER.key(e);return}", 'if(window.GUIDE2&&GUIDE2.on){GUIDE2.key(e);return}'),
]
ATVJS = [
 # 5. onglet « Guide TV » de l'accueil
 ("var TABS=[{t:'Accueil',k:'home'},", "var TABS=[{t:'Accueil',k:'home'},{t:'Guide TV',k:'guide'},", "{t:'Guide TV',k:'guide'}"),
 ("if(k=='chn')CHN.open();else if(k=='flm')FLM.open();", "if(k=='guide'&&window.GUIDE2)GUIDE2.open();else if(k=='chn')CHN.open();else if(k=='flm')FLM.open();", "if(k=='guide'&&window.GUIDE2)GUIDE2.open()"),
 # 6. rangée « Ce soir à la télé » (prime time TNT 1-27) juste après « En direct »
 ("if(!d.mus)R=R.concat(persoRows(d));", "if(window.GUIDE2&&d.live&&!d.tw&&!d.mus&&!d.flmtab)R=GUIDE2.atvRow(R);if(!d.mus)R=R.concat(persoRows(d));", 'GUIDE2.atvRow(R)'),
]
KEYSJS = [
 # 7. touches couleur (closeAll) : fermer le guide
 ("function closeAll(){", "function closeAll(){try{if(window.GUIDE2&&GUIDE2.on)GUIDE2.close()}catch(e){}", 'if(window.GUIDE2&&GUIDE2.on)GUIDE2.close()'),
 # 8. touche Guide de la télécommande -> grille (Info / Liste restent sur la liste des chaînes)
 ("if(n=='Info'||n=='Guide'||n=='ChannelList'){", "if(n=='Guide'&&window.GUIDE2){closeAll();GUIDE2.open();return true}\n if(n=='Info'||n=='Guide'||n=='ChannelList'){", "if(n=='Guide'&&window.GUIDE2)"),
 # 9. CH+/CH- dans le guide = page précédente / suivante (au lieu d'ouvrir la liste des chaînes)
 ("if((n=='ChannelUp'||n=='ChannelDown')&&!CHN.on){", "if((n=='ChannelUp'||n=='ChannelDown')&&!CHN.on&&!(window.GUIDE2&&GUIDE2.on)){", '&&!(window.GUIDE2&&GUIDE2.on)'),
]


def run(relais, app, check=False):
    plan = [(os.path.join(relais, 'relay.py'), RELAY), (os.path.join(app, 'index.html'), INDEX), (os.path.join(app, 'atv.js'), ATVJS), (os.path.join(app, 'keys.js'), KEYSJS)]
    ok = True
    for f, edits in plan:
        raw = open(f, 'rb').read(); crlf = b'\r\n' in raw
        t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0
        for a, b, mk in edits:
            if mk in t or t.count(b) == 1: continue                        # déjà posé (marqueur : robuste aux crochets des autres)
            if t.count(a) != 1: print('MOTIF INTROUVABLE', os.path.basename(f), repr(a[:70])); ok = False; continue
            if check: print('à appliquer', os.path.basename(f), repr(a[:60])); ok = False; continue
            t = t.replace(a, b); n += 1
        if n and not check:
            open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print(os.path.basename(f), ':', n, 'crochet(s) appliqué(s)')
    for need in (os.path.join(relais, 'guide2.py'), os.path.join(app, 'guide2.js')):
        if not os.path.isfile(need): print('FICHIER ABSENT', need); ok = False
    if ok: print('crochets guide : complets')
    return ok


if __name__ == '__main__':
    R = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(os.path.dirname(R), 'tv-iptv'); a = sys.argv[1:]
    if '--relais' in a: R = a[a.index('--relais') + 1]
    if '--app' in a: A = a[a.index('--app') + 1]
    sys.exit(0 if run(R, A, '--check' in a) else 1)
