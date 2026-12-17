r"""Sav TV — installer Sav TV sur une télé sans fenêtre (repli de la carte « Installer Sav TV sur une télé »).
Lancé par « Installer Sav TV sur une télé.cmd » (dossier de Sav TV) : python -X utf8 -m installer_tele
Cherche les télés, liste numérotée, installe, pose les questions de la télé dans la console.
Passe par le service Sav TV (/api/pc/tv/, même état que la carte) ; service arrêté : module savtv_tvsetup
de <données>\pc\tvdeploy en direct (droits administrateur demandés si <données>\tvsetup est en lecture seule).
Options : --ip IP (sans recherche)  --direct (sans le service)  --port N  --simulation (fausses télés, rien n'est envoyé)
          --no-pause (pas d'attente à la fin)"""
import ctypes, json, os, sys, time, urllib.error, urllib.request, webbrowser

PCDIR = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(PCDIR)
PLAT = {'samsung': 'Samsung', 'lg': 'LG', 'android': 'Android TV / Google TV', 'firetv': 'Fire TV', 'roku': 'Roku', 'hisense': 'Hisense',
        'philips': 'Philips', 'panasonic': 'Panasonic', 'cast': 'Chromecast', 'apple': 'Apple TV', 'samsung_legacy': 'Samsung (ancienne)'}
WEB = ('web', 'cast', 'none')


def cfg_port():
    try: return int(json.load(open(os.path.join(DATA, 'config.json'), encoding='utf-8')).get('port', 8899))
    except Exception: return 8899


def titre(t): return ' '.join(x for x in (t.get('brand'), t.get('model')) if x) or t.get('name') or t.get('ip')


def ligne(i, t):
    s = '%2d. %s' % (i, titre(t))
    if t.get('name') and t.get('name') != t.get('model'): s += ' « %s »' % t['name']
    s += ' — %s · %s' % (PLAT.get(t.get('platform'), t.get('platform') or '?'), t.get('ip'))
    if t.get('protected'): s += '  [protégée : rien ne sera installé]'
    elif t.get('install') in WEB: s += '  [navigateur de la télé]'
    elif t.get('dev_mode'): s += '  [mode développeur actif]'
    return s


# ------------------------------------------------------------------ service Sav TV (même état que la carte de la page admin)
class Service:
    nom = 'par le service Sav TV'

    def __init__(self, port): self.base = 'http://127.0.0.1:%d/api/pc/tv/' % port

    def call(self, path, body=None, timeout=30):
        rq = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                                    headers={'Content-Type': 'application/json', 'X-SavTV-Admin': '1'})
        try:
            with urllib.request.urlopen(rq, timeout=timeout) as r: return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            try: msg = json.loads(e.read().decode('utf-8')).get('err')
            except Exception: msg = None
            raise RuntimeError(msg or 'erreur %d du service' % e.code)

    def ok(self):
        try: return 'installed' in self.call('state', timeout=3)
        except Exception: return False

    def scan(self, deep):
        r = self.call('scan', {'deep': deep}, timeout=120)
        if r.get('err'): raise RuntimeError(r['err'])
        return r.get('tvs') or []

    def install(self, tv, answers, web, ev):
        body = {'ip': tv['ip'], 'answers': answers, 'web': web}
        if tv.get('platform'): body['tv'] = tv          # sinon le service identifie la télé lui-même
        jid, n = self.call('install', body)['job'], 0
        while True:
            j = self.call('job/%s?since=%d' % (jid, n)); n = j.get('n', n)
            for e in j.get('events') or []: ev(e)
            if j.get('status') != 'run': return j.get('result') or {'status': 'error', 'msg': "L'installation s'est arrêtée."}
            time.sleep(1)


# ------------------------------------------------------------------ module savtv_tvsetup en direct (service arrêté)
class Direct:
    nom = 'service arrêté : installation directe depuis ce PC'

    def __init__(self, port):
        cands = [os.environ.get('SAVTV_TVSETUP_SRC'), os.path.join(PCDIR, 'tvdeploy'), os.path.join(os.path.expanduser('~'), 'savtv-tvsetup')]
        src = next((c for c in cands if c and os.path.isfile(os.path.join(c, 'savtv_tvsetup', '__init__.py'))), None)
        if not src: raise RuntimeError("module d'installation des télés absent (%s)" % os.path.join(PCDIR, 'tvdeploy'))
        os.environ.setdefault('SAVTV_TVSETUP_DATA', os.path.join(DATA, 'tvsetup'))
        adb = os.path.join(PCDIR, 'tools', 'adb', 'adb.exe')
        if os.path.isfile(adb): os.environ.setdefault('SAVTV_ADB', adb)
        if os.path.isfile(os.path.join(DATA, 'tv-iptv', 'index.html')): os.environ.setdefault('SAVTV_WEBAPP_SRC', os.path.join(DATA, 'tv-iptv'))
        if src not in sys.path: sys.path.insert(0, src)
        from savtv_tvsetup import common, installer
        self.common, self.installer, self.port = common, installer, port

    def ecriture(self):
        """Le dossier des certificats et de l'état des télés est-il modifiable ? (sinon : droits administrateur)"""
        d = os.environ['SAVTV_TVSETUP_DATA']; f = os.path.join(d, '.ecriture_%d' % os.getpid())
        try:
            os.makedirs(d, exist_ok=True); open(f, 'w').close(); os.remove(f); return True
        except OSError: return False

    def scan(self, deep):
        tvs = self.installer.scan(deep=deep)
        for t in tvs: t['protected'] = bool(self.common.is_protected(t))
        return tvs

    def install(self, tv, answers, web, ev):
        srv = 'http://%s:%d' % (self.common.local_ip_for(tv['ip']), self.port)
        return self.installer.install(dict(tv) if tv.get('platform') else tv['ip'], server=srv, report=ev, web_only=web, **answers)


# ------------------------------------------------------------------ simulation : fausses télés, aucun envoi réseau
class Simulation:
    nom = 'simulation : fausses télés, rien n\'est envoyé'
    TVS = [{'ip': '10.255.255.10', 'platform': 'samsung', 'brand': 'Samsung', 'model': 'UE50TU7105', 'name': '[TV] Salon', 'install': 'wgt'},
           {'ip': '10.255.255.11', 'platform': 'lg', 'brand': 'LG', 'model': '43UP7500', 'name': 'Chambre', 'install': 'ipk', 'dev_mode': True},
           {'ip': '10.255.255.12', 'platform': 'android', 'brand': 'Sony', 'model': 'BRAVIA KD-55X80J', 'install': 'apk'},
           {'ip': '10.255.255.13', 'platform': 'hisense', 'brand': 'Hisense', 'model': '55A6G', 'install': 'web'},
           {'ip': '10.255.255.14', 'platform': 'samsung', 'brand': 'Samsung', 'model': 'QE55Q70', 'protected': True, 'install': 'wgt'}]
    ASK = {'samsung': ('action', None, 'Activez le mode développeur de la télé (une seule fois).',
                       ['Sur la télé : Applications, puis tapez 1 2 3 4 5 avec la télécommande.', 'Mode développeur : ON, adresse IP de ce PC, OK.', 'Éteignez puis rallumez la télé.']),
           'lg': ('text', 'passphrase', 'Recopiez la phrase de passe affichée sur la télé (6 caractères).', ["Appli Developer Mode de la télé : « Key Server » sur ON."]),
           'android': ('adb_pair', 'pairing_code', 'Tapez le code à 6 chiffres affiché sur la télé.',
                       ['Paramètres › Système › Options pour les développeurs › Débogage sans fil › Associer avec un code.'])}

    def __init__(self): self.fait = set()

    def scan(self, deep): time.sleep(0.3); return [dict(t) for t in self.TVS]

    def install(self, tv, answers, web, ev):
        for i, m in enumerate(('Connexion à la télé…', 'Préparation du paquet…')): ev({'step': 's%d' % i, 'status': 'run', 'msg': m, 'pct': 20 + 30 * i})
        if tv.get('protected'): return {'status': 'error', 'msg': 'Télé protégée sur ce PC (protected.json) : aucune installation.'}
        if web or tv.get('install') in WEB:
            return {'status': 'ok', 'fallback': True, 'title': 'Sav TV dans le navigateur de la télé', 'url': 'http://192.168.1.20:8899/app/',
                    'steps': ['Ouvrez le navigateur de la télé.', 'Tapez 192.168.1.20:8899 puis OK.', 'Ajoutez la page aux favoris.']}
        a = self.ASK.get(tv.get('platform'))
        if a and not (answers.get(a[1]) if a[1] else tv['ip'] in self.fait):
            self.fait.add(tv['ip'])
            return {'status': 'need_user', 'kind': a[0], 'field': a[1], 'msg': a[2], 'steps': a[3]}
        ev({'step': 'install', 'status': 'ok', 'msg': 'Sav TV installée.', 'pct': 100})
        return {'status': 'ok', 'version': '1.0.0', 'notes': ['(simulation : rien n\'a été envoyé)']}


# ------------------------------------------------------------------ console
def demander(q):
    try: return input(q).strip()
    except EOFError: raise KeyboardInterrupt


def etapes(a):
    for i, s in enumerate(a or [], 1): print('   %d. %s' % (i, s))


def installer(b, tv):
    """Installe sur la télé ``tv`` ; répond aux questions de la télé (need_user) jusqu'au résultat."""
    answers, web, vu = {}, tv.get('install') in WEB, set()

    def ev(e):
        m = e.get('msg') or e.get('step')
        if not m or m in vu: return
        vu.add(m); print('   %s %s' % ({'ok': '✓', 'fail': '✗', 'warn': '!'}.get(e.get('status'), '…'), m), flush=True)
    while True:
        print('\nInstallation sur %s (%s)…' % (titre(tv), tv['ip']), flush=True)
        r = b.install(tv, dict(answers), web, ev)
        st = r.get('status')
        if st == 'ok' and r.get('fallback'):
            print('\n%s' % (r.get('title') or 'Sav TV dans le navigateur de la télé')); etapes(r.get('steps'))
            if r.get('url'): print('   Adresse complète : %s' % r['url'])
            for t in r.get('tips') or []: print('   ' + t)
            return True
        if st == 'ok':
            print('\n✓ Sav TV est installée sur %s.' % titre(tv))
            print('  Sur la télé : ouvrez la liste des applis et lancez « Sav TV ». Elle trouve le PC toute seule.')
            for n in r.get('notes') or []: print('  ' + n)
            return True
        if st == 'need_user':
            f, k = r.get('field'), r.get('kind') or 'text'
            print('\n→ ' + (r.get('msg') or 'À faire sur la télé')); etapes(r.get('steps'))
            if k == 'confirm':
                if demander('Continuer ? (o/n) : ').lower()[:1] not in ('o', 'y'): return False
                answers[f] = True
            elif f:
                lab = {'passphrase': 'Phrase de passe (6 caractères)', 'connect_port': 'Numéro de port'}.get(f) or \
                    {'adb_pair': 'Code à 6 chiffres (et IP:port affichés)', 'port': 'Numéro de port'}.get(k, 'Réponse')
                v = ''
                while not v:
                    v = demander('%s (q = annuler) : ' % lab)
                    if v.lower() == 'q': return False
                answers[f] = v
            else:
                if r.get('url'):
                    print('   Page à ouvrir : ' + r['url'])
                    try: webbrowser.open(r['url'])
                    except Exception: pass
                v = demander("Entrée quand c'est fait (n = plutôt le navigateur de la télé, q = annuler) : ").lower()
                if v == 'q': return False
                if v == 'n': web = True
            continue
        print('\n✗ ' + (r.get('msg') or "L'installation n'a pas abouti."))
        if r.get('hint'): print('  ' + r['hint'])
        fb = r.get('fallback') or {}
        if fb.get('steps'): print('\nEn attendant : ' + (fb.get('title') or '')); etapes(fb['steps'])
        if demander('\nRéessayer ? (o/n) : ').lower()[:1] not in ('o', 'y'): return False


def choisir(b, ip=None):
    if ip: return installer(b, {'ip': ip})
    deep = False
    while True:
        print('\nRecherche des télés sur le réseau (environ %d secondes)…' % (15 if deep else 5), flush=True)
        try: tvs = b.scan(deep)
        except Exception as e: print('Erreur pendant la recherche : %s' % e); tvs = []
        if tvs:
            print('\nTélés trouvées :')
            for i, t in enumerate(tvs, 1): print(ligne(i, t))
        else:
            print("\nAucune télé trouvée. Allumez la télé (pas en veille), vérifiez qu'elle est sur la même box que le PC.")
        print('\n  r = chercher à nouveau · a = recherche approfondie · q = quitter')
        c = demander('Votre choix : ').lower()
        if c in ('q', 'quitter'): return False
        if c in ('r', 'a', ''): deep = c == 'a'; continue
        if not c.isdigit() or not 1 <= int(c) <= len(tvs): print('Choix inconnu.'); continue
        tv = tvs[int(c) - 1]
        if tv.get('protected'): print('Cette télé est protégée sur ce PC : rien ne sera installé.'); continue
        installer(b, tv)
        if demander('\nInstaller sur une autre télé ? (o/n) : ').lower()[:1] not in ('o', 'y'): return True


def admin():
    try: return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception: return False


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    port = int(a[a.index('--port') + 1]) if '--port' in a else cfg_port()
    ip = a[a.index('--ip') + 1] if '--ip' in a else None
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    print('Sav TV — installer Sav TV sur une télé\n' + '=' * 38)
    print('La télé doit être allumée, sur la même box que ce PC (Samsung / LG / Android TV : mode développeur activé).')
    rc = 1
    try:
        if '--simulation' in a: b = Simulation()
        else:
            b = None if '--direct' in a else Service(port)
            if b is None or not b.ok():
                b = Direct(port)
                if not b.ecriture() and not admin():
                    print('\nWindows va demander l\'autorisation (droits administrateur) pour installer Sav TV sur la télé…')
                    args = ' '.join('"%s"' % x for x in ['-X', 'utf8', os.path.abspath(__file__), '--direct'] + [x for x in a if x != '--direct'])
                    if ctypes.windll.shell32.ShellExecuteW(None, 'runas', sys.executable, args, PCDIR, 1) > 32: return 0
                    print('Autorisation refusée : la recherche marche, mais l\'installation risque d\'échouer.')
        print('(%s)' % b.nom)
        rc = 0 if choisir(b, ip) else 1
    except KeyboardInterrupt:
        print('\nArrêté.')
    except Exception as e:
        print('\nErreur : %s' % e)
    if '--no-pause' not in a:
        try: input('\nEntrée pour fermer.')
        except (EOFError, KeyboardInterrupt): pass
    return rc


if __name__ == '__main__':
    sys.exit(main())
