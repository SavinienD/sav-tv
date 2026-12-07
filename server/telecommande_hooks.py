r"""Crochets « télécommande sur téléphone » de Sav TV (savtv_telecommande) : applique, sans doublon, les petites
modifications nécessaires ; tout le reste est dans des fichiers nouveaux :
  tv-relais/remote.py (routes /remote...), tv-relais/pc/telecommande.html (page du téléphone), tv-iptv/telec.js (télé).
  relay.py     : import remote (rechargé à chaud ensuite) + route GET /remote/... ; l'écoute /remote/tv/... ne compte pas
                 comme « télé utilisée » (SEEN['tv'], garde-fou de tv_deploy.py)
  index.html   : <script src="telec.js"> juste après keys.js (une 1re version placée avant est déplacée)
  keys.js      : SAVKEYS.act / SAVKEYS.closeAll exposés (le téléphone rejoue couleurs et lecture par le même chemin que la
                 vraie télécommande ; telec.js ferme lui-même son écran)
  sys.js       : rangée « Télécommande sur téléphone » dans Réglages, juste après Aide et Mon foyer (QR code + code à 4 chiffres)
  pc/foyer.html: encart QR code de la télécommande (script /remote/pc.js)
Compatible avec foyer_hooks.py, aide_hooks.py et search_hooks.py (ancres différentes ou conservées, ordre indifférent).
  python telecommande_hooks.py                      -> applique (idempotent) et vérifie
  python telecommande_hooks.py --check              -> dit seulement ce qui manque (code 1 s'il manque quelque chose)
  python telecommande_hooks.py --relais D --app D   -> sur des copies (banc de test)
Après application : redémarrer le relais (tv_deploy.py --restart, télé libre), redéployer l'appli (telec.js est nouveau)."""
import os, sys

R = os.path.dirname(os.path.abspath(__file__))


def edits(relais, app):
    return {
     os.path.join(relais, 'relay.py'): [
        # insérés AVANT la ligne jf et APRÈS /ping : les blocs « jf + … » de search_hooks/foyer_hooks restent contigus
        ("try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)\n",
         "try:\n    import remote as RMT  # télécommande sur téléphone : /remote (page du téléphone), /remote/api/..., /remote/tv/... (réseau local seulement)\n"
         "    RMT.bind(sys.modules[__name__])\nexcept Exception as e_: RMT = None; log('remote absent', e_)\n"
         "try: import jf as JFM  # Jellyfin (routes /jf/..., images jf: dans /img)\n",
         'import remote as RMT'),
        ("        if p == ['ping']: return self.send(200, b'ok')\n",
         "        if p == ['ping']: return self.send(200, b'ok')\n"
         "        if p and p[0] == 'remote': return RMT.handle(self, p[1:]) if RMT else self.send(404)\n",
         "p[0] == 'remote'"),
        ("if is_tv(self.client_address[0]) and p != ['fps']: SEEN['tv'] = time.time()",
         "if is_tv(self.client_address[0]) and p != ['fps'] and p[:2] != ['remote', 'tv']: SEEN['tv'] = time.time()",
         "p[:2] != ['remote', 'tv']")],
     os.path.join(app, 'index.html'): [   # APRÈS keys.js : les blocs « xxx.js + keys.js » des autres crochets (guide2…) restent contigus ;
        # telec.js écoute les touches sur window (phase de capture) : il passe quand même avant keys.js
        ('<script src="keys.js"></script>\n', '<script src="keys.js"></script>\n<script src="telec.js"></script>\n', 'src="telec.js"')],
     os.path.join(app, 'keys.js'): [
        ('window.SAVKEYS={ok:ok,', 'window.SAVKEYS={act:act,closeAll:closeAll,ok:ok,', 'act:act,closeAll:closeAll')],
     os.path.join(app, 'sys.js'): [
        (' return R}\nfunction loadApps(', ' if(window.TELEC)R.splice((window.AIDE?1:0)+(window.FOYER?1:0),0,TELEC.row(I));\n return R}\nfunction loadApps(', 'TELEC.row(I)')],
     os.path.join(relais, 'pc', 'foyer.html'): [
        ('</body>', '<script src="/remote/pc.js"></script>\n</body>', 'remote/pc.js')],
    }


def run(relais, app, check=False):
    ok = True
    for need in (os.path.join(relais, 'remote.py'), os.path.join(relais, 'pc', 'telecommande.html'), os.path.join(app, 'telec.js')):
        if not os.path.isfile(need): print('FICHIER ABSENT', need); ok = False
    for f, eds in edits(relais, app).items():
        if not os.path.isfile(f): print('ABSENT', f); ok = False; continue
        raw = open(f, 'rb').read(); crlf = b'\r\n' in raw; t = raw.decode('utf-8').replace('\r\n', '\n'); n = 0
        old_ = '<script src="telec.js"></script>\n<script src="keys.js"></script>\n'   # 1re version (avant keys.js) : déplacée après
        if f.endswith('index.html') and old_ in t:
            if check: print('à déplacer index.html : telec.js après keys.js'); ok = False
            else: t = t.replace(old_, '<script src="keys.js"></script>\n<script src="telec.js"></script>\n'); n += 1
        for a, b, mark in eds:
            if mark in t: continue                                    # déjà appliqué
            if t.count(a) != 1: print('MOTIF INTROUVABLE', os.path.basename(f), repr(a[:70]), '(%d fois)' % t.count(a)); ok = False; continue
            if check: print('à appliquer', os.path.basename(f), repr(a[:60])); ok = False; continue
            t = t.replace(a, b); n += 1
        if n:
            open(f, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(t); print(os.path.basename(f), ':', n, 'crochet(s) appliqué(s)')
        if not check:
            for a, b, mark in eds:                                     # vérification : chaque marqueur présent une seule fois
                if t.count(mark) != 1: print('VÉRIF KO', os.path.basename(f), mark, t.count(mark)); ok = False
    print('crochets télécommande :', 'complets' if ok else 'INCOMPLETS')
    return ok


if __name__ == '__main__':
    a = sys.argv[1:]
    rel = a[a.index('--relais') + 1] if '--relais' in a else R
    app = a[a.index('--app') + 1] if '--app' in a else os.path.join(os.path.dirname(rel), 'tv-iptv')
    sys.exit(0 if run(os.path.abspath(rel), os.path.abspath(app), '--check' in a) else 1)
