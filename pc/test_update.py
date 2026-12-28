import hashlib, http.server, io, json, os, shutil, socket, socketserver, sys, tempfile, threading, time, unittest, zipfile
from functools import partial

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import savtv_update as su


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


class Server(http.server.ThreadingHTTPServer):
    def server_bind(self):   # pas de getfqdn : la résolution DNS peut être lente
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def serve_dir(d):
    s = Server(('127.0.0.1', 0), partial(Quiet, directory=d))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def payload(v, runtime='R1', broken=False, evil=False):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr('pc/version.txt', v + '\n'); z.writestr('pc/runtime.txt', runtime + '\n')
        z.writestr('pc/savtv_service.py', '# service %s\n' % v)
        z.writestr('tv-iptv/index.html', '<title>Sav TV %s</title>' % v)
        z.writestr('tv-relais/relay.py', '# relais %s\n' % v); z.writestr('tv-relais/nouveau.py', '# %s\n' % v)
        z.writestr('tv-relais/pc/foyer.html', 'foyer %s' % v)
        if broken: z.writestr('tv-relais/BROKEN', '1')
        if evil: z.writestr('../evil.txt', 'x')
    return b.getvalue()


class Releases:
    def __init__(self):
        self.dir = tempfile.mkdtemp(); self.srv = serve_dir(self.dir)
        self.url = 'http://127.0.0.1:%d/releases' % self.srv.server_port

    def publish(self, v, files, bad_sum=False, latest=True):
        d = os.path.join(self.dir, 'releases', 'download', 'v' + v); os.makedirs(d, exist_ok=True)
        m = {'version': v, 'files': {}}
        for name, data in files.items():
            with open(os.path.join(d, name), 'wb') as f: f.write(data)
            m['files'][name] = {'sha256': '0' * 64 if bad_sum else hashlib.sha256(data).hexdigest(), 'size': len(data)}
        with open(os.path.join(d, 'manifest.json'), 'w') as f: json.dump(m, f)
        if latest:
            lat = os.path.join(self.dir, 'releases', 'latest', 'download'); os.makedirs(lat, exist_ok=True)
            with open(os.path.join(lat, 'manifest.json'), 'w') as f: json.dump(m, f)

    def close(self): self.srv.shutdown(); self.srv.server_close(); shutil.rmtree(self.dir, ignore_errors=True)


class FakeService:
    """Service simulé : répond à /ping sauf si DATA/tv-relais/BROKEN existe."""
    def __init__(self, data):
        self.data = data; self.srv = None; self.d = tempfile.mkdtemp()
        with open(os.path.join(self.d, 'ping'), 'w') as f: f.write('ok')

    def start(self):
        if self.srv or os.path.exists(os.path.join(self.data, 'tv-relais', 'BROKEN')): return
        self.srv = serve_dir(self.d)

    def stop(self):
        if self.srv: self.srv.shutdown(); self.srv.server_close(); self.srv = None

    def alive(self, timeout=3):
        if not self.srv: return False
        try:
            with su._get('http://127.0.0.1:%d/ping' % self.srv.server_port, timeout) as r: return r.status == 200
        except Exception: return False

    def healthy(self, wait=None):
        t = time.time()
        while time.time() - t < 1.5:
            if self.alive(): return True
            time.sleep(0.1)
        return False


class Fake(http.server.BaseHTTPRequestHandler):
    """Relais local (/idle) et Jellyfin (/Sessions) simulés : réponses tirées de srv.answers."""
    def log_message(self, *a): pass

    def do_GET(self):
        a = self.server.answers; path = self.path.split('?')[0]
        self.server.seen.append((path, self.headers.get('X-Emby-Token')))
        if path == '/idle' and isinstance(a.get('idle'), list): body = a['idle'].pop(0) if len(a['idle']) > 1 else a['idle'][0]   # suite de réponses
        elif path == '/idle' and a.get('idle'): body = a['idle']
        elif path == '/Sessions' and self.headers.get('X-Emby-Token') == 'cle-test': body = a.get('sessions', [])
        else: self.send_response(404); self.end_headers(); return
        b = json.dumps(body).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)


def fake_server():
    s = Server(('127.0.0.1', 0), Fake); s.answers = {}; s.seen = []
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def closer():
    """Port qui accepte puis coupe aussitôt (connexion perdue, plus rapide qu'un port fermé sous Windows)."""
    s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(16)
    def loop():
        while True:
            try: c, _ = s.accept(); c.close()
            except OSError: return
    threading.Thread(target=loop, daemon=True).start()
    return s, 'http://127.0.0.1:%d' % s.getsockname()[1]


def idle(on=False, s=99999): return {'tv_s': 5, 'stream_s': s, 'up_s': 100, 'stream_on': on}


def rd(*p):
    with open(os.path.join(*p), encoding='utf-8') as f: return f.read().strip()


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        self.rel = Releases(); su.RELEASES = self.rel.url
        self.data = tempfile.mkdtemp()
        zipfile.ZipFile(io.BytesIO(payload('1.0.0'))).extractall(self.data)
        for name, txt in (('ancien.py', '# vieux code'), ('chaines.json', '{"perso": 1}')):
            with open(os.path.join(self.data, 'tv-relais', name), 'w') as f: f.write(txt)
        self.svc = FakeService(self.data); self.svc.start()
        self.tv = []
        self.u = su.Updater(self.data, '', self.svc, tv_hook=lambda data: self.tv.append(rd(data, 'pc', 'version.txt')) or {'Samsung': 'ok'})
        self.fk = fake_server(); self.fk.answers['idle'] = idle()   # jamais le vrai relais 8899
        self.u.idle_url = 'http://127.0.0.1:%d/idle' % self.fk.server_port
        self.dead, self.dead_url = closer()

    def tearDown(self):
        self.svc.stop(); self.rel.close(); self.fk.shutdown(); self.fk.server_close(); self.dead.close()
        shutil.rmtree(self.data, ignore_errors=True); shutil.rmtree(self.svc.d, ignore_errors=True)

    def pub(self, v, **kw): self.rel.publish(v, {'SavTV-update-%s.zip' % v: payload(v, **{k: x for k, x in kw.items() if k != 'bad_sum'})}, bad_sum=kw.get('bad_sum', False))

    def test_a_jour(self):
        self.pub('1.0.0')
        self.assertEqual(self.u.run()['etat'], 'a_jour'); self.assertEqual(self.tv, [])

    def test_mise_a_jour(self):
        self.pub('1.1.0')
        r = self.u.run()
        self.assertEqual(r['etat'], 'mis_a_jour', r)
        self.assertEqual(self.u.current(), '1.1.0')
        self.assertEqual(rd(self.data, 'tv-relais', 'relay.py'), '# relais 1.1.0')
        self.assertTrue(os.path.exists(os.path.join(self.data, 'tv-relais', 'nouveau.py')))
        self.assertFalse(os.path.exists(os.path.join(self.data, 'tv-relais', 'ancien.py')))
        self.assertEqual(rd(self.data, 'tv-relais', 'chaines.json'), '{"perso": 1}')
        self.assertTrue(self.svc.alive()); self.assertEqual(self.tv, ['1.1.0'])
        self.assertFalse(self.u.state().get('trial')); self.assertEqual(su.status(self.u)['version'], '1.1.0')

    def test_dossier_ouvert(self):
        # 17/12 : l'appli Films lancée depuis DATA\pc (dossier courant) -> rmtree laisse pc\ vide, copytree échouait
        import subprocess
        p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], cwd=os.path.join(self.data, 'pc'), stdin=subprocess.DEVNULL)
        try:
            self.pub('1.1.0')
            r = self.u.run()
            self.assertEqual(r['etat'], 'mis_a_jour', r)
            self.assertEqual(self.u.current(), '1.1.0')
            self.assertEqual(rd(self.data, 'pc', 'savtv_service.py'), '# service 1.1.0')
        finally: p.kill(); p.wait()

    def test_apk_android(self):
        self.rel.publish('1.1.0', {'SavTV-update-1.1.0.zip': payload('1.1.0'), 'SavTV-androidtv-1.1.0.apk': b'apk'})
        os.makedirs(os.path.join(self.data, 'apk')); open(os.path.join(self.data, 'apk', 'SavTV-androidtv-1.0.0.apk'), 'wb').close()
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour')
        self.assertEqual(os.listdir(os.path.join(self.data, 'apk')), ['SavTV-androidtv-1.1.0.apk'])

    def test_logo_local(self):
        bl = os.path.join(self.data, 'branding_local', 'tv-iptv'); os.makedirs(bl)
        with open(os.path.join(bl, 'icon.png'), 'w') as f: f.write('logo perso')
        self.pub('1.1.0')
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour')
        self.assertEqual(rd(self.data, 'tv-iptv', 'icon.png'), 'logo perso')
        self.assertEqual(rd(self.data, 'tv-iptv', 'index.html'), '<title>Sav TV 1.1.0</title>')

    def test_teles_module(self):
        pk = os.path.join(self.data, 'pc', 'tvdeploy', 'savtv_tvsetup'); os.makedirs(pk)
        with open(os.path.join(pk, '__init__.py'), 'w', encoding='utf-8') as f: f.write('')
        with open(os.path.join(pk, '__main__.py'), 'w', encoding='utf-8') as f:
            f.write("import json, os, sys\n"
                    "a = sys.argv[1:]\n"
                    "assert a[0] == 'redeploy' and '--json' in a and a[a.index('--data') + 1]\n"
                    "assert os.environ['SAVTV_TVSETUP_DATA'].endswith('tvsetup')\n"
                    "print(json.dumps({'step': 'scan', 'status': 'run'}))\n"
                    "print(json.dumps({'result': {'Salon': 'ok', 'Chambre': 'en_attente', 'Télé LG': 'ok'}}))\n")
        self.assertEqual(su.tv_hook_default(self.data), {'Salon': 'ok', 'Chambre': 'en_attente', 'Télé LG': 'ok'})

    def test_fichiers_du_foyer_gardes(self):
        perso = {('tv-relais', 'jellyfin_key.json'): '{"k": 1}', ('tv-relais', 'a_voir.json'): '[]', ('tv-relais', 'tv_token.txt'): 'x',
                 ('profil.json',): '{"p": 1}', ('accounts', 'jetons.json'): '{"t": 1}', ('jellyfin_key.json',): '{"k": 2}'}
        for p, v in perso.items():
            os.makedirs(os.path.join(self.data, *p[:-1]), exist_ok=True)
            with open(os.path.join(self.data, *p), 'w') as f: f.write(v)
        self.pub('1.1.0'); self.assertEqual(self.u.run()['etat'], 'mis_a_jour')
        self.pub('1.2.0', broken=True); self.assertEqual(self.u.run()['etat'], 'retour_arriere')
        for p, v in perso.items(): self.assertEqual(rd(self.data, *p), v)

    def test_tache_une_fois(self):
        calls = []
        class R:
            def __init__(self, code, out): self.returncode, self.stdout, self.stderr = code, b'', out
        def fake_run(cmd, **kw):
            calls.append(cmd[:2])
            if cmd[1] == '/Query': return R(1, 'Erreur\xa0: le système ne trouve pas'.encode('cp850'))
            return R(1, 'Erreur\xa0: accès refusé'.encode('cp850'))
        real = su.subprocess.run; su.subprocess.run = fake_run; su._CTX.clear()
        old_name = su.os.name
        try:
            su.os.name = 'nt'
            for _ in range(3):
                su._CTX.clear(); su.setup(self.data, '', 8899)
                for th in threading.enumerate():
                    if th.name == 'savtv-tache': th.join(5)
        finally:
            su.os.name = old_name; su.subprocess.run = real; su._CTX.clear()
        self.assertEqual(calls, [['schtasks', '/Create']])   # un seul essai par jour, sans plantage de décodage
        self.assertIn('tâche automatique', rd(self.data, 'updates', 'update.log'))

    def test_somme_fausse(self):
        self.pub('1.1.0', bad_sum=True)
        r = self.u.run()
        self.assertEqual(r['etat'], 'erreur'); self.assertIn('SHA-256', r['message'])
        self.assertEqual(self.u.current(), '1.0.0')

    def test_retour_arriere(self):
        self.pub('1.1.0', broken=True)
        r = self.u.run()
        self.assertEqual(r['etat'], 'retour_arriere', r)
        self.assertEqual(self.u.current(), '1.0.0')
        self.assertEqual(rd(self.data, 'tv-relais', 'relay.py'), '# relais 1.0.0')
        self.assertTrue(os.path.exists(os.path.join(self.data, 'tv-relais', 'ancien.py')))
        self.assertEqual(rd(self.data, 'tv-relais', 'nouveau.py'), '# 1.0.0')
        self.assertFalse(os.path.exists(os.path.join(self.data, 'tv-relais', 'BROKEN')))
        self.assertEqual(rd(self.data, 'tv-relais', 'chaines.json'), '{"perso": 1}')
        self.assertTrue(self.svc.alive()); self.assertIn('1.1.0', self.u.state()['bad']); self.assertEqual(self.tv, [])
        self.assertEqual(self.u.run()['etat'], 'a_jour')
        self.assertEqual(self.u.run(force=True)['etat'], 'retour_arriere')   # le bouton retente

    def test_coupure_pendant_bascule(self):
        self.pub('1.1.0', broken=True)
        m = self.u.latest(); new = self.u.unpack(self.u.download(m, 'SavTV-update-1.1.0.zip'), '1.1.0')
        self.u.backup(); self.u.save(trial='1.1.0', previous='1.0.0', mode='leger')
        self.svc.stop(); self.u._put(new); self.svc.start()   # PC coupé ici, redémarrage
        self.assertEqual(self.u.boot_check(), 'rollback')
        self.assertEqual(self.u.current(), '1.0.0'); self.assertTrue(self.svc.alive())

    def test_chemin_refuse(self):
        self.pub('1.1.0', evil=True)
        r = self.u.run()
        self.assertEqual(r['etat'], 'erreur'); self.assertIn('refusé', r['message']); self.assertEqual(self.u.current(), '1.0.0')

    def test_teles_reessayees(self):
        self.u.tv_hook = lambda data: {'Samsung': 'en_attente'}
        self.pub('1.1.0')
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour'); self.assertEqual(self.u.state()['tv_pending'], '1.1.0')
        self.u.tv_hook = lambda data: self.tv.append('encore') or {'Samsung': 'ok'}
        self.assertEqual(self.u.run()['etat'], 'a_jour')
        self.assertEqual(self.tv, ['encore']); self.assertIsNone(self.u.state()['tv_pending'])

    def test_runtime_change_installeur(self):
        self.rel.publish('1.0.0', {'SavTV-Setup-1.0.0.exe': b'old setup'}, latest=False)
        self.rel.publish('2.0.0', {'SavTV-update-2.0.0.zip': payload('2.0.0', runtime='R2'), 'SavTV-Setup-2.0.0.exe': b'new setup'})
        calls = []
        def fake_setup(exe, v):
            calls.append(os.path.basename(exe))
            with open(os.path.join(self.data, 'pc', 'version.txt'), 'w') as f: f.write(v)
            return 0 if v == '2.0.0' else 0
        self.u._setup = fake_setup
        r = self.u.run()
        self.assertEqual(r['etat'], 'mis_a_jour', r); self.assertEqual(calls, ['SavTV-Setup-2.0.0.exe'])
        self.assertEqual(self.u.runtime(), 'R2')

    def test_runtime_change_echec(self):
        self.rel.publish('1.0.0', {'SavTV-Setup-1.0.0.exe': b'old setup'}, latest=False)
        self.rel.publish('2.0.0', {'SavTV-update-2.0.0.zip': payload('2.0.0', runtime='R2'), 'SavTV-Setup-2.0.0.exe': b'new setup'})
        calls = []
        def fake_setup(exe, v):
            calls.append(os.path.basename(exe))
            if v == '1.0.0':
                with open(os.path.join(self.data, 'pc', 'version.txt'), 'w') as f: f.write(v)
            return 1 if v == '2.0.0' else 0
        self.u._setup = fake_setup
        r = self.u.run()
        self.assertEqual(r['etat'], 'retour_arriere', r)
        self.assertEqual(calls, ['SavTV-Setup-2.0.0.exe', 'SavTV-Setup-1.0.0.exe'])
        self.assertIn('2.0.0', self.u.state()['bad']); self.assertEqual(self.u.current(), '1.0.0')

    # --- jamais pendant une lecture ---
    def jf_key(self, url=None):
        with open(os.path.join(self.data, 'jellyfin_key.json'), 'w') as f:
            json.dump({'url': url or 'http://127.0.0.1:%d' % self.fk.server_port, 'api_key': 'cle-test'}, f)

    def test_report_flux_en_cours(self):
        self.fk.answers['idle'] = idle(on=True); self.pub('1.1.0')
        r = self.u.run()
        self.assertEqual(r['etat'], 'reporte', r); self.assertEqual(self.u.current(), '1.0.0'); self.assertTrue(self.svc.alive())
        self.assertFalse(self.u.state().get('trial')); self.assertEqual(self.tv, [])
        self.assertFalse(any(f.startswith('SavTV-update') for f in os.listdir(self.u.dl)))   # rien téléchargé
        self.assertIn('en attente : lecture en cours', su.status(self.u)['attente'])
        self.assertIn('report : lecture en cours', rd(self.data, 'updates', 'update.log'))
        self.fk.answers['idle'] = idle(s=3600)
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour'); self.assertIsNone(su.status(self.u)['attente'])

    def test_report_flux_recent(self):
        self.pub('1.1.0'); self.fk.answers['idle'] = idle(s=120)
        self.assertEqual(self.u.run()['etat'], 'reporte')
        self.fk.answers['idle'] = idle(s=su.GRACE + 5)
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour')

    def test_relais_muet(self):
        self.u.idle_url = self.dead_url + '/idle'; self.pub('1.1.0')
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour')

    def test_jellyfin_en_lecture(self):
        self.jf_key(); self.pub('1.1.0')
        self.fk.answers['sessions'] = [{'Client': 'Sav TV', 'NowPlayingItem': {'Name': 'L\'Odyssée'}, 'PlayState': {'IsPaused': False}}, {'Client': 'web'}]
        self.assertEqual(self.u.run()['etat'], 'reporte')
        self.assertIn(('/Sessions', 'cle-test'), self.fk.seen)
        self.assertIn('Odyssée', rd(self.data, 'updates', 'update.log'))
        self.fk.answers['sessions'] = [{'Client': 'web'}]
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour')

    def test_jellyfin_sans_cle_ou_muet(self):
        self.pub('1.1.0'); self.assertEqual(self.u.jf_sessions(), [])
        self.jf_key(self.dead_url)
        self.assertEqual(self.u.jf_sessions(), []); self.assertEqual(self.u.run()['etat'], 'mis_a_jour')

    def test_report_24h(self):
        T = [1e9]; self.u.now = lambda: T[0]; self.jf_key(); self.pub('1.1.0')
        self.fk.answers['sessions'] = [{'NowPlayingItem': {'Name': 'Film en pause'}, 'PlayState': {'IsPaused': True}}]
        self.fk.answers['idle'] = idle(s=300)
        for h in (0, 1, 12, 23.9):
            T[0] = 1e9 + h * 3600; self.assertEqual(self.u.run()['etat'], 'reporte', h)
        self.assertEqual(self.u.state()['attente_depuis'], 1e9)
        T[0] = 1e9 + 24 * 3600; self.fk.answers['idle'] = idle(on=True)
        self.assertEqual(self.u.run()['etat'], 'reporte')   # 24 h passées : une lecture active retient encore
        T[0] += 3600; self.fk.answers['idle'] = idle(s=300)
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour')   # pause et flux récent ne retiennent plus
        self.assertIsNone(self.u.state().get('attente_depuis'))

    def test_film_lance_pendant_telechargement(self):
        self.pub('1.1.0'); self.fk.answers['idle'] = [idle(), idle(on=True)]
        r = self.u.run()
        self.assertEqual(r['etat'], 'reporte', r); self.assertEqual(self.u.current(), '1.0.0')
        self.assertTrue(self.svc.alive()); self.assertFalse(self.u.state().get('trial'))

    def test_bouton_ignore_lecture(self):
        self.fk.answers['idle'] = idle(on=True); self.pub('1.1.0')
        self.assertEqual(self.u.run(force=True)['etat'], 'mis_a_jour')

    # --- réseau ---
    def test_reseau_reessai(self):
        good = su.RELEASES; su.RELEASES = self.dead_url + '/releases'; self.pub('1.1.0'); waits = []
        r = self.u.run_auto(sleep=waits.append)
        self.assertEqual((r['etat'], r['reseau']), ('erreur', True)); self.assertEqual(waits, [900, 900])   # borné : 3 essais
        waits.clear()
        def back(s): waits.append(s); su.RELEASES = good   # le réseau revient pendant l'attente
        su.RELEASES = 'http://127.0.0.1:1/releases'   # port fermé : connexion refusée
        self.assertEqual(self.u.run_auto(sleep=back)['etat'], 'mis_a_jour'); self.assertEqual(waits, [900])
        self.assertIn('nouvel essai dans 15 min', rd(self.data, 'updates', 'update.log'))

    def test_reseau_delai(self):
        self.assertTrue(su.net_error(TimeoutError())); self.assertTrue(su.net_error(su.urllib.error.URLError(OSError(11001, 'getaddrinfo failed'))))
        self.assertFalse(su.net_error(su.urllib.error.HTTPError('u', 404, 'Not Found', {}, None))); self.assertFalse(su.net_error(RuntimeError('SHA-256')))

    def test_pas_de_release_pas_de_reessai(self):
        waits = []; r = self.u.run_auto(sleep=waits.append)   # aucune Release : 404, pas une panne réseau
        self.assertEqual(r['etat'], 'erreur'); self.assertFalse(r['reseau']); self.assertEqual(waits, [])

    # --- tâche planifiée ---
    def test_tache_horaire_reecrite(self):
        calls, xml = [], []
        class R:
            def __init__(self): self.returncode, self.stdout, self.stderr = 0, b'', b''
        def fake_run(cmd, **kw):
            calls.append(cmd[:2])
            if '/XML' in cmd:
                with open(cmd[cmd.index('/XML') + 1], encoding='utf-16') as f: xml.append(f.read())
            return R()
        self.u.save(tache=2)   # PC installé avec l'ancienne tâche (1 fois/jour à 12 h)
        real = su.subprocess.run; su.subprocess.run = fake_run; old_name = su.os.name
        try:
            su.os.name = 'nt'
            for _ in range(2):
                su._CTX.clear(); su.setup(self.data, '', 8899)
                for th in threading.enumerate():
                    if th.name == 'savtv-tache': th.join(5)
        finally:
            su.os.name = old_name; su.subprocess.run = real; su._CTX.clear()
        self.assertEqual(calls, [['schtasks', '/Create']]); self.assertEqual(self.u.state()['tache'], su.TASK_VER)
        self.assertIn('<Interval>PT1H</Interval>', xml[0]); self.assertIn('<Delay>PT3M</Delay>', xml[0]); self.assertNotIn('CalendarTrigger', xml[0])

    @unittest.skipUnless(os.name == 'nt' and shutil.which('powershell'), 'Windows seulement')
    def test_tache_xml_valide(self):
        """Le XML est accepté par le planificateur (TaskDefinition.XmlText valide sans rien enregistrer)."""
        x = os.path.join(self.data, 't.xml')
        with open(x, 'w', encoding='utf-16') as f: f.write(su.TASK_XML.format(py='C:\\py.exe', args='-X utf8 run.py', wd='C:\\'))
        ps = ("$s=New-Object -ComObject Schedule.Service;$s.Connect();$t=$s.NewTask(0);$t.XmlText=[IO.File]::ReadAllText('%s');"
              "($t.Triggers|%%{$_.Type.ToString()+':'+$_.Repetition.Interval+':'+$_.Delay}) -join ','" % x)
        r = su.subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, timeout=60, stdin=su.subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stderr.decode('oem', 'replace'))
        self.assertEqual(r.stdout.decode('oem', 'replace').strip(), '8::PT3M,1:PT1H:')   # 8 = au démarrage, 1 = horaire

    # --- dernière lecture du journal du relais (YouTube, Twitch en direct) ---
    def relay_log(self, *lines, filler=0):
        with open(os.path.join(self.data, 'tv-relais', 'relay.log'), 'w', encoding='utf-8') as f:
            f.write('01-01 00:00:00 tv: yt_play tres_vieux\n' + 'x' * filler + '\n' + ''.join(l + '\n' for l in lines))

    def stamp(self, t): return time.strftime('%m-%d %H:%M:%S', time.localtime(t))

    def test_journal_lecture_recente(self):
        T = [time.mktime((2026, 12, 17, 21, 0, 0, 0, 0, -1))]; self.u.now = lambda: T[0]; self.pub('1.1.0')
        self.assertIsNone(self.u.last_play())   # journal introuvable : ignoré
        self.relay_log(self.stamp(T[0] - 300) + ' tv: yt_play dQw4w9WgXcQ', self.stamp(T[0] - 60) + ' twf hot xqc', self.stamp(T[0] - 30) + ' ping')
        self.assertEqual(int(self.u.last_play()[0]), 300)
        r = self.u.run(); self.assertEqual(r['etat'], 'reporte', r); self.assertEqual(self.u.current(), '1.0.0')
        self.assertIn('lecture il y a 5 min', rd(self.data, 'updates', 'update.log'))
        T[0] += 11 * 60; self.assertEqual(self.u.run()['etat'], 'mis_a_jour')   # 16 min : plus rien ne retient

    def test_journal_twitch_gros_fichier(self):
        T = [time.mktime((2026, 12, 17, 21, 0, 0, 0, 0, -1))]; self.u.now = lambda: T[0]; self.pub('1.1.0')
        self.relay_log(self.stamp(T[0] - 120) + ' tv: twt squeezie', filler=4000000)   # seulement les 3 derniers Mo
        self.assertEqual(self.u.run()['etat'], 'reporte')

    def test_journal_passage_annee(self):
        self.u.now = lambda: time.mktime((2027, 1, 1, 0, 5, 0, 0, 0, -1))
        self.relay_log('12-31 23:58:00 tv: jf start 0123')
        self.assertEqual(int(self.u.last_play()[0]), 7 * 60)

    def test_journal_24h(self):
        T = [time.mktime((2026, 12, 17, 21, 0, 0, 0, 0, -1))]; t0 = T[0]; self.u.now = lambda: T[0]; self.pub('1.1.0')
        for h in (0, 6, 23.5):
            T[0] = t0 + h * 3600; self.relay_log(self.stamp(T[0] - 60) + ' tv: play_start x')
            self.assertEqual(self.u.run()['etat'], 'reporte', h)
        T[0] = t0 + 24 * 3600 + 60; self.relay_log(self.stamp(T[0] - 60) + ' tv: play_start x')
        self.assertEqual(self.u.run()['etat'], 'mis_a_jour')   # au-delà de 24 h : seul un flux actif retient

class RepliCertificats(unittest.TestCase):
    """Magasin Windows sans la racine de GitHub : repli sur certifi, mais seulement pour cette erreur-là."""
    def _faux(self, appels, erreur):
        def f(rq, timeout=30, context=None):
            appels.append(context)
            if context is None: raise erreur
            return 'ok'
        return f

    def test_repli_certifi(self):
        import ssl, types, urllib.error, urllib.request
        from unittest import mock
        appels = []
        err = urllib.error.URLError(ssl.SSLCertVerificationError(1, 'unable to get local issuer certificate'))
        faux_certifi = types.SimpleNamespace(where=lambda: '/bundle.pem')
        with mock.patch.object(urllib.request, 'urlopen', self._faux(appels, err)), mock.patch.dict(sys.modules, {'certifi': faux_certifi}), \
             mock.patch.object(ssl, 'create_default_context', lambda cafile=None: ('ctx', cafile)):
            self.assertEqual(su._get('https://exemple.test/x'), 'ok')
        self.assertEqual(appels, [None, ('ctx', '/bundle.pem')])

    def test_autre_panne_reseau_pas_de_repli(self):
        import urllib.error, urllib.request
        from unittest import mock
        appels = []
        with mock.patch.object(urllib.request, 'urlopen', self._faux(appels, urllib.error.URLError(ConnectionRefusedError()))):
            with self.assertRaises(urllib.error.URLError): su._get('https://exemple.test/x')
        self.assertEqual(appels, [None])

    def test_sans_certifi_erreur_d_origine(self):
        import ssl, urllib.error, urllib.request
        from unittest import mock
        appels = []
        err = urllib.error.URLError(ssl.SSLCertVerificationError(1, 'unable to get local issuer certificate'))
        with mock.patch.object(urllib.request, 'urlopen', self._faux(appels, err)), mock.patch.dict(sys.modules, {'certifi': None}):
            with self.assertRaises(urllib.error.URLError) as c: su._get('https://exemple.test/x')
        self.assertIs(c.exception, err); self.assertEqual(appels, [None])

if __name__ == '__main__':
    unittest.main()
