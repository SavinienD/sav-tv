r"""Mises à jour de Sav TV depuis les Releases GitHub.

Disposition posée par l'installeur :
  HOME = C:\Program Files\Sav TV     python\, bin\, jellyfin\, service\SavTV.exe (WinSW)
  DATA = C:\ProgramData\SavTV        pc\ (version.txt, runtime.txt), tv-iptv\, tv-relais\, config.json
  DATA\updates\                       téléchargements, sauvegarde, state.json, update.log

Une tâche planifiée SYSTEM vérifie au démarrage du PC puis toutes les heures (install_task) ; le bouton de la page du PC
lance la même chose tout de suite (launch). Sans le bouton, rien n'est coupé pendant une lecture (hold) : report, puis
au-delà de 24 h, mise à jour à la première vérification sans flux actif. Panne réseau : nouvel essai 15 min plus tard. Le travail se fait hors du service, pour survivre à son arrêt :
  manifest.json de la Release -> SavTV-update-<v>.zip -> SHA-256 -> sauvegarde du code en place -> arrêt
  -> remplacement -> démarrage -> /ping -> télés. Sans réponse : la sauvegarde revient et la version est écartée.
Si runtime.txt change (Python, Jellyfin...), c'est SavTV-Setup-<v>.exe /VERYSILENT qui fait le travail.
"""
import hashlib, json, os, re, shutil, socket, ssl, subprocess, sys, threading, time, urllib.error, urllib.request, zipfile

REPO = os.environ.get('SAVTV_REPO', 'SavinienD/sav-tv')
RELEASES = os.environ.get('SAVTV_RELEASES_URL', 'https://github.com/%s/releases' % REPO)
DAY = 24 * 3600
NOWIN = 0x08000000 if os.name == 'nt' else 0
TASK = 'SavTV-maj'
CODE_DIRS = ('pc', 'tv-iptv')          # remplacés entièrement
RELAIS = 'tv-relais'                   # seulement le code : *.py, pc\, et les fichiers livrés par le paquet
TASK_VER = 3                           # version du XML de la tâche (state.json « tache ») : 3 = toutes les heures
GRACE = 600                            # flux arrêté depuis moins de 10 min : on attend encore
PLAY_GRACE = 900                       # lecture vue dans relay.log il y a moins de 15 min (YouTube, Twitch en direct...)
PLAY_RE = re.compile(r'^(\d\d-\d\d \d\d:\d\d:\d\d) (jf play |tv: jf start|tv: jf reprise|tv: play_start|tv: yt_play|tv: twt |twf (?!hot )\S+ |start \S+ t=)')
NET_WAIT, NET_TRIES = 900, 2           # panne réseau : 2 nouveaux essais, 15 min d'écart


def net_error(e):
    """Panne réseau (DNS, délai, connexion coupée) ; une réponse HTTP (404...) n'en est pas une."""
    if isinstance(e, urllib.error.HTTPError): return False
    return isinstance(e, (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError))


def vtuple(v):
    try: return tuple(int(x) for x in str(v).strip().lstrip('v').split('.'))
    except ValueError: return (0,)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def _get(url, timeout=30):
    rq = urllib.request.Request(url, headers={'User-Agent': 'SavTV-updater'})
    try: return urllib.request.urlopen(rq, timeout=timeout)
    except urllib.error.URLError as e:
        # magasin de certificats Windows sans la racine de GitHub (Windows ne la récupère qu'à la demande, Python ne la déclenche pas) : repli sur les certificats de certifi
        if not isinstance(getattr(e, 'reason', None), ssl.SSLCertVerificationError): raise
        try: import certifi
        except ImportError: raise e
        return urllib.request.urlopen(rq, timeout=timeout, context=ssl.create_default_context(cafile=certifi.where()))


def _read(p, default=''):
    try:
        with open(p, encoding='utf-8') as f: return f.read().strip()
    except OSError: return default


def _write(p, s):
    with open(p + '.tmp', 'w', encoding='utf-8') as f: f.write(s)
    os.replace(p + '.tmp', p)


class Service:
    """Service Windows « SavTV » (WinSW) : arrêt, démarrage, santé par /ping."""

    def __init__(self, home, port=8899, ping_wait=360):
        self.exe = os.path.join(home, 'service', 'SavTV.exe')
        self.port = port; self.ping_wait = ping_wait

    def _ctl(self, verb):
        cmd = [self.exe, verb] if os.path.exists(self.exe) else ['sc', verb, 'SavTV']
        try: subprocess.run(cmd, capture_output=True, timeout=90, creationflags=NOWIN, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError): pass

    def alive(self, timeout=5):
        try:
            with _get('http://127.0.0.1:%d/ping' % self.port, timeout) as r: return r.status == 200
        except Exception: return False

    def stop(self):
        self._ctl('stop')
        t = time.time()
        while time.time() - t < 30 and self.alive(2): time.sleep(1)

    def start(self): self._ctl('start')

    def healthy(self, wait=None):
        t = time.time(); wait = self.ping_wait if wait is None else wait
        while time.time() - t < wait:
            if self.alive(): return True
            time.sleep(3)
        return False


class Updater:
    def __init__(self, data, home=None, service=None, tv_hook=None, log=None, port=8899):
        self.data = data; self.home = home or ''
        self.dl = os.path.join(data, 'updates'); os.makedirs(self.dl, exist_ok=True)
        self.service = service or Service(self.home, port)
        self.tv_hook = tv_hook if tv_hook is not None else tv_hook_default
        self.extra_log = log
        self.lock = threading.Lock()
        self.idle_url = 'http://127.0.0.1:%d/idle' % port
        self.now = time.time

    # --- état ---
    def log(self, *a):
        line = time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(map(str, a))
        try:
            with open(os.path.join(self.dl, 'update.log'), 'a', encoding='utf-8') as f: f.write(line + '\n')
        except OSError: pass
        if self.extra_log:
            try: self.extra_log('maj:', *a)
            except Exception: pass

    def state(self):
        try:
            with open(os.path.join(self.dl, 'state.json'), encoding='utf-8') as f: return json.load(f)
        except (OSError, ValueError): return {}

    def save(self, **kw):
        s = self.state(); s.update(kw)
        _write(os.path.join(self.dl, 'state.json'), json.dumps(s, indent=1, ensure_ascii=False))
        return s

    def step(self, txt): self.save(etape=txt, etape_t=time.time())

    def current(self): return _read(os.path.join(self.data, 'pc', 'version.txt'), '0.0.0')

    def runtime(self): return self.state().get('runtime') or _read(os.path.join(self.data, 'pc', 'runtime.txt'))

    # --- lecture en cours ---
    def jf_sessions(self):
        """Sessions Jellyfin avec un titre en cours (clé de jfsetup) ; [] sans clé ni réponse."""
        for p in (os.path.join(self.data, 'jellyfin_key.json'), os.path.join(self.data, RELAIS, 'jellyfin_key.json')):
            try:
                with open(p, encoding='utf-8') as f: k = json.load(f)
                if k.get('url') and k.get('api_key'): break
            except (OSError, ValueError, AttributeError): continue
        else: return []
        try:
            rq = urllib.request.Request(k['url'].rstrip('/') + '/Sessions?ActiveWithinSeconds=960',
                                        headers={'User-Agent': 'SavTV-updater', 'X-Emby-Token': k['api_key']})
            with urllib.request.urlopen(rq, timeout=5) as r: ss = json.load(r)
            return [s for s in ss if isinstance(s, dict) and s.get('NowPlayingItem')]
        except Exception: return []

    def last_play(self):
        """(âge en s, ligne) de la dernière lecture de relay.log (3 derniers Mo, motif de deploy_garde_hooks) ; None sans journal."""
        try:
            with open(os.path.join(self.data, RELAIS, 'relay.log'), 'rb') as f:
                f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 3000000)); L = f.read().decode('utf-8', 'replace').splitlines()
        except OSError: return None
        now = self.now(); an = time.localtime(now).tm_year
        for l in reversed(L):
            m = PLAY_RE.match(l)
            if not m: continue
            try:
                t = time.mktime(time.strptime('%d-%s' % (an, m.group(1)), '%Y-%m-%d %H:%M:%S'))
                if t > now + 86400: t = time.mktime(time.strptime('%d-%s' % (an - 1, m.group(1)), '%Y-%m-%d %H:%M:%S'))   # passage d'année
            except ValueError: continue
            return now - t, l[15:80]
        return None

    def playing(self):
        """(actif, récent) : lectures en cours / flux arrêtés depuis moins de 10 min ou films en pause."""
        act, recent = [], []
        try:
            with _get(self.idle_url, 5) as r: i = json.load(r)
            if i.get('stream_on'): act.append('flux en cours')
            elif int(i.get('stream_s', 99999)) < GRACE: recent.append('flux il y a %d s' % int(i['stream_s']))
        except Exception: pass   # relais muet ou ancien : rien à couper
        lp = self.last_play()
        if lp and lp[0] < PLAY_GRACE: recent.append('lecture il y a %d min (%s)' % (max(0, lp[0]) // 60, lp[1].strip()))
        for s in self.jf_sessions():
            t = 'Jellyfin « %s »' % (s['NowPlayingItem'].get('Name') or '?')
            (recent if (s.get('PlayState') or {}).get('IsPaused') else act).append(t)
        return act, recent

    def hold(self):
        """Motif du report, ou None si le serveur peut être coupé. Après 24 h de report, seule une lecture active retient."""
        act, recent = self.playing()
        s = self.state(); t0 = s.get('attente_depuis') or self.now()
        why = act + ([] if self.now() - t0 >= DAY else recent)
        if not why: return None
        self.save(attente='lecture en cours', attente_t=self.now(), attente_depuis=t0)
        return ', '.join(why)

    # --- Release ---
    def latest(self):
        with _get(RELEASES + '/latest/download/manifest.json') as r: m = json.load(r)
        m['version'] = str(m['version']).lstrip('v')
        self.save(last_check=time.time(), latest=m['version'])
        return m

    def wanted(self, m, force=False):
        bad = self.state().get('bad', [])
        if force and m['version'] in bad: bad.remove(m['version']); self.save(bad=bad)
        return vtuple(m['version']) > vtuple(self.current()) and m['version'] not in bad

    def download(self, m, name):
        v = m['version']; info = m['files'].get(name)
        if not info: raise RuntimeError('%s absent de la Release %s' % (name, v))
        dst = os.path.join(self.dl, name)
        if os.path.exists(dst) and sha256(dst) == info['sha256']: return dst
        self.log('téléchargement', name)
        part = dst + '.part'
        with _get('%s/download/v%s/%s' % (RELEASES, v, name), 120) as r, open(part, 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
        got = sha256(part)
        if got != info['sha256'] or os.path.getsize(part) != info.get('size', os.path.getsize(part)):
            os.remove(part); raise RuntimeError('somme SHA-256 incorrecte pour %s' % name)
        os.replace(part, dst)
        self.log('SHA-256 ok', name, got[:16])
        return dst

    def unpack(self, zpath, v):
        dst = os.path.join(self.dl, 'new'); shutil.rmtree(dst, ignore_errors=True)
        with zipfile.ZipFile(zpath) as z:
            for n in z.namelist():
                if n.startswith(('/', '\\')) or ':' in n or '..' in n.replace('\\', '/').split('/'): raise RuntimeError('chemin refusé dans le paquet : ' + n)
            z.extractall(dst)
        ok = (_read(os.path.join(dst, 'pc', 'version.txt')) == v and os.path.exists(os.path.join(dst, RELAIS, 'relay.py'))
              and os.path.exists(os.path.join(dst, 'tv-iptv', 'index.html')))
        if not ok: shutil.rmtree(dst, ignore_errors=True); raise RuntimeError('paquet incomplet')
        return dst

    # --- fichiers ---
    def _relais_code(self, d):
        out = []
        if os.path.isdir(d):
            for f in os.listdir(d):
                if f.endswith('.py') or f == 'pc': out.append(f)
        return out

    def backup(self):
        b = os.path.join(self.dl, 'backup'); shutil.rmtree(b, ignore_errors=True); os.makedirs(b)
        for d in CODE_DIRS:
            if os.path.isdir(os.path.join(self.data, d)): shutil.copytree(os.path.join(self.data, d), os.path.join(b, d))
        rd = os.path.join(self.data, RELAIS); os.makedirs(os.path.join(b, RELAIS))
        names = set(self._relais_code(rd)) | set(os.listdir(os.path.join(self.dl, 'new', RELAIS)) if os.path.isdir(os.path.join(self.dl, 'new', RELAIS)) else [])
        for f in sorted(names):
            s = os.path.join(rd, f)
            if os.path.isdir(s): shutil.copytree(s, os.path.join(b, RELAIS, f))
            elif os.path.isfile(s): shutil.copy2(s, os.path.join(b, RELAIS, f))
        _write(os.path.join(b, 'files.json'), json.dumps(sorted(names)))
        return b

    def _put(self, src):
        """Copie src (pc, tv-iptv, tv-relais) dans DATA ; le code du relais absent de src disparaît."""
        for d in CODE_DIRS:
            if os.path.isdir(os.path.join(src, d)):
                shutil.rmtree(os.path.join(self.data, d), ignore_errors=True)   # un dossier ouvert (appli Films lancée) reste, vide
                shutil.copytree(os.path.join(src, d), os.path.join(self.data, d), dirs_exist_ok=True)
        rd = os.path.join(self.data, RELAIS); os.makedirs(rd, exist_ok=True)
        managed = set(json.loads(_read(os.path.join(src, 'files.json'), '[]')))   # sauvegarde : tout ce que le paquet avait posé
        for f in set(self._relais_code(rd)) | managed:
            p = os.path.join(rd, f)
            if os.path.isdir(p): shutil.rmtree(p, ignore_errors=True)
            elif os.path.isfile(p): os.remove(p)
        shutil.rmtree(os.path.join(rd, '__pycache__'), ignore_errors=True)
        sr = os.path.join(src, RELAIS)
        for f in os.listdir(sr) if os.path.isdir(sr) else []:
            s = os.path.join(sr, f)
            if f == 'files.json': continue
            if os.path.isdir(s): shutil.copytree(s, os.path.join(rd, f), dirs_exist_ok=True)
            else: shutil.copy2(s, os.path.join(rd, f))
        self.overlay()

    def overlay(self):
        """DATA\\branding_local\\ (logo perso, jamais publié) recopié par-dessus pc\\ et tv-iptv\\."""
        bl = os.path.join(self.data, 'branding_local'); n = 0
        for d in CODE_DIRS:
            s = os.path.join(bl, d)
            if os.path.isdir(s): shutil.copytree(s, os.path.join(self.data, d), dirs_exist_ok=True); n += 1
        return n

    # --- application ---
    def held(self, force):
        why = None if force else self.hold()
        if why: self.log('report : lecture en cours (%s)' % why)
        return why

    def apply_light(self, m, force=False):
        """True : à jour ; False : retour arrière ; None : reporté (lecture en cours)."""
        v = m['version']; old = self.current()
        self.step('téléchargement'); z = self.download(m, 'SavTV-update-%s.zip' % v)
        self.step('vérification'); new = self.unpack(z, v)
        newrt = _read(os.path.join(new, 'pc', 'runtime.txt'))
        if newrt and self.runtime() and newrt != self.runtime(): return self.apply_full(m, newrt, force)
        if self.held(force): return None   # juste avant l'arrêt : un film a pu commencer pendant le téléchargement
        self.step('sauvegarde'); self.backup()
        self.save(trial=v, previous=old, trial_at=time.time(), mode='leger')
        self.step('redémarrage'); self.log('bascule', old, '->', v)
        self.service.stop()
        try: self._put(new)
        except Exception as e:
            self.log('copie impossible', repr(e)); self._put(os.path.join(self.dl, 'backup')); self.service.start()
            self.save(trial=None); raise
        self.service.start()
        if self.service.healthy():
            self.save(trial=None, ok=v, ok_at=time.time(), runtime=self.runtime() or newrt)
            self.log('serveur', v, 'ok'); shutil.rmtree(new, ignore_errors=True)
            return True
        self.rollback_light(v, old)
        return False

    def rollback_light(self, bad, old):
        self.log('le serveur', bad, 'ne répond pas : retour à', old)
        self.mark_bad(bad)
        self.service.stop()
        self._put(os.path.join(self.dl, 'backup'))
        self.service.start()
        ok = self.service.healthy()
        self.save(trial=None, rollback_at=time.time())
        self.log('retour arrière', 'ok' if ok else 'serveur toujours muet')
        return ok

    def mark_bad(self, v):
        b = self.state().get('bad', [])
        if v and v not in b: b.append(v)
        self.save(bad=b)

    def _setup(self, exe, v):
        logf = os.path.join(self.dl, 'setup-%s.log' % v)
        r = subprocess.run([exe, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', '/LOG=' + logf],
                           capture_output=True, timeout=1800, creationflags=NOWIN, stdin=subprocess.DEVNULL)
        return r.returncode

    def apply_full(self, m, newrt, force=False):
        """Le runtime change : l'installeur complet en silencieux ; s'il échoue, celui de la version d'avant."""
        v = m['version']; old = self.current()
        self.step('téléchargement de l\'installeur'); exe = self.download(m, 'SavTV-Setup-%s.exe' % v)
        if self.held(force): return None
        self.save(trial=v, previous=old, trial_at=time.time(), mode='complet')
        self.step('installation'); self.log('installeur complet', v, '(runtime %s)' % newrt)
        code = self._setup(exe, v)
        self.service.start()
        if code == 0 and self.current() == v and self.service.healthy():
            self.save(trial=None, ok=v, ok_at=time.time(), runtime=newrt); self.log('serveur', v, 'ok'); return True
        self.log('installeur', v, 'code', code, ': retour à', old)
        self.mark_bad(v)
        try:
            om = {'version': old, 'files': {}}
            with _get('%s/download/v%s/manifest.json' % (RELEASES, old)) as r: om = json.load(r)
            om['version'] = old
            back = self.download(om, 'SavTV-Setup-%s.exe' % old)
            self._setup(back, old); self.service.start()
            self.log('retour arrière', 'ok' if self.service.healthy() else 'serveur toujours muet')
        except Exception as e: self.log('retour arrière impossible', repr(e))
        self.save(trial=None, rollback_at=time.time())
        return False

    def fetch_apk(self, m):
        """APK Android TV de la Release dans DATA\\apk (savtv_tvsetup l'installe sur les télés Android)."""
        name = 'SavTV-androidtv-%s.apk' % m['version']
        if name not in m.get('files', {}): return None
        try:
            p = self.download(m, name); d = os.path.join(self.data, 'apk'); os.makedirs(d, exist_ok=True)
            for f in os.listdir(d):
                if f.startswith('SavTV') and f.endswith('.apk') and f != name: os.remove(os.path.join(d, f))
            shutil.copy2(p, os.path.join(d, name)); os.remove(p)
            return name
        except Exception as e:
            self.log('APK : erreur', repr(e)); return None

    def push_tvs(self, v):
        try:
            res = self.tv_hook(self.data) if self.tv_hook else None
            if res is None: self.save(tv_pending=None); return None
            wait = isinstance(res, dict) and any(str(x).startswith(('en_attente', 'erreur')) for x in res.values())
            self.log('télés :', ', '.join('%s %s' % kv for kv in res.items()) if isinstance(res, dict) else res)
            self.save(tv_pending=v if wait else None, tv_result=res)
            return res
        except Exception as e:
            self.log('télés : erreur', repr(e)); self.save(tv_pending=v)
            return {'erreur': str(e)}

    def cleanup(self):
        for f in os.listdir(self.dl):
            p = os.path.join(self.dl, f)
            if f.startswith(('SavTV-update-', 'SavTV-Setup-')) and self.current() not in f: os.remove(p)

    def _flock(self):
        p = os.path.join(self.dl, 'verrou')
        try:
            if time.time() - os.path.getmtime(p) > 7200: os.remove(p)   # verrou d'un processus mort
        except OSError: pass
        try: os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return p
        except FileExistsError: return None

    def run(self, force=False):
        """Vérifie et applique (dans le processus de la tâche planifiée). Rend {'etat': ...}."""
        if not self.lock.acquire(blocking=False): return {'etat': 'occupe'}
        fl = self._flock()
        if not fl: self.lock.release(); return {'etat': 'occupe'}
        try:
            self.step('vérification')
            m = self.latest()
            if not self.wanted(m, force):
                self.save(attente=None, attente_depuis=None)
                pend = self.state().get('tv_pending')
                if pend and pend == self.current(): self.step('télés'); self.push_tvs(pend)
                return {'etat': 'a_jour', 'version': self.current(), 'derniere': m['version']}
            if not force and self.held(False):   # avant de télécharger : rien à faire tant qu'on regarde
                return {'etat': 'reporte', 'message': 'en attente : lecture en cours', 'version': self.current(), 'derniere': m['version']}
            ok = self.apply_light(m, force)
            if ok is None: return {'etat': 'reporte', 'message': 'en attente : lecture en cours', 'version': self.current(), 'derniere': m['version']}
            self.save(attente=None, attente_depuis=None)
            if not ok: return {'etat': 'retour_arriere', 'version': self.current(), 'fautive': m['version']}
            self.fetch_apk(m)
            self.step('télés'); tv = self.push_tvs(m['version'])
            self.cleanup()
            return {'etat': 'mis_a_jour', 'version': m['version'], 'teles': tv}
        except Exception as e:
            self.log('erreur', repr(e))
            return {'etat': 'erreur', 'message': str(e), 'version': self.current(), 'reseau': net_error(e)}
        finally:
            self.save(etape='')
            try: os.remove(fl)
            except OSError: pass
            self.lock.release()

    def run_auto(self, force=False, sleep=time.sleep):
        """Tâche planifiée : panne réseau (DNS, délai) -> nouvel essai 15 min plus tard, deux fois au plus."""
        for n in range(NET_TRIES + 1):
            r = self.run(force)
            if r['etat'] != 'erreur' or not r.get('reseau') or n == NET_TRIES: return r
            self.log('réseau indisponible : nouvel essai dans %d min' % (NET_WAIT // 60))
            sleep(NET_WAIT)

    def boot_check(self):
        """Une bascule interrompue (PC coupé en pleine mise à jour) : on vérifie, sinon retour arrière."""
        s = self.state()
        if s.get('trial') and s.get('mode') == 'leger' and os.path.isdir(os.path.join(self.dl, 'backup')):
            if self.service.healthy(): self.save(trial=None, ok=s['trial'], ok_at=time.time()); return 'ok'
            self.rollback_light(s['trial'], s.get('previous')); return 'rollback'
        return 'rien'


# ---------- dans le service ----------
_CTX = {}
BOOT = r"""import os, shutil, sys
data = sys.argv[sys.argv.index('--data') + 1]
src = os.path.join(data, 'pc', 'savtv_update'); dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pkg')
shutil.rmtree(dst, ignore_errors=True)
shutil.copytree(src, os.path.join(dst, 'savtv_update'), ignore=shutil.ignore_patterns('__pycache__'))
sys.path.insert(0, dst)
from savtv_update.__main__ import main
sys.exit(main(sys.argv[1:]))
"""
TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Sav TV : vérifie les mises à jour au démarrage puis toutes les heures</Description></RegistrationInfo>
  <Triggers>
    <BootTrigger><Enabled>true</Enabled><Delay>PT3M</Delay></BootTrigger>
    <TimeTrigger><Repetition><Interval>PT1H</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition><StartBoundary>2026-01-01T00:07:00</StartBoundary><Enabled>true</Enabled></TimeTrigger>
  </Triggers>
  <Principals><Principal id="Author"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <ExecutionTimeLimit>PT2H</ExecutionTimeLimit><Hidden>true</Hidden><Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author"><Exec><Command>{py}</Command><Arguments>{args}</Arguments><WorkingDirectory>{wd}</WorkingDirectory></Exec></Actions>
</Task>
"""


def _xml(s): return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def _runner(data, home):
    """Script de lancement hors de DATA\\pc (remplacé pendant la mise à jour) : il recopie le paquet à chaque fois."""
    rd = os.path.join(data, 'updates', 'runner'); os.makedirs(rd, exist_ok=True)
    run = os.path.join(rd, 'run.py'); _write(run, BOOT)
    py = os.path.join(home, 'python', 'python.exe')
    if not os.path.exists(py): py = sys.executable
    return py, run, rd


def _schtasks(*a):
    """schtasks répond dans la page de code OEM de la console (« Erreur\xff: ») : lecture en octets puis décodage tolérant."""
    r = subprocess.run(['schtasks'] + list(a), capture_output=True, timeout=60, creationflags=NOWIN, stdin=subprocess.DEVNULL)
    enc = 'oem' if os.name == 'nt' else 'utf-8'
    out = (r.stderr or r.stdout or b'').decode(enc, 'replace').strip()
    if r.returncode: raise RuntimeError('tâche planifiée : ' + out[-200:])
    return out


def task_exists(name=TASK + '-auto'):
    try: _schtasks('/Query', '/TN', name); return True
    except Exception: return False


def install_task(data, home):
    """Tâche SYSTEM « SavTV-maj-auto » : au démarrage (après 3 min) puis toutes les heures."""
    py, run, rd = _runner(data, home)
    args = '-X utf8 "%s" appliquer --data "%s" --home "%s"' % (run, data, home)
    x = os.path.join(rd, 'tache.xml')
    with open(x, 'w', encoding='utf-16') as f: f.write(TASK_XML.format(py=_xml(py), args=_xml(args), wd=_xml(rd)))
    _schtasks('/Create', '/F', '/TN', TASK + '-auto', '/XML', x)
    return True


def launch(data, home, force=False):
    """Bouton : une tâche SYSTEM ponctuelle (elle survit à l'arrêt du service)."""
    py, run, rd = _runner(data, home)
    tr = '"%s" -X utf8 "%s" appliquer --data "%s" --home "%s"%s' % (py, run, data, home, ' --force' if force else '')
    _schtasks('/Create', '/F', '/TN', TASK, '/RU', 'SYSTEM', '/RL', 'HIGHEST', '/SC', 'ONCE', '/ST', '00:00', '/TR', tr)
    _schtasks('/Run', '/TN', TASK)
    return True


def setup(data, home, port=8899, log=None):
    """Appelé par l'extension de la page du PC : contexte, et tâche automatique créée UNE fois (normalement par l'installeur)."""
    if _CTX.get('u'): return _CTX['u']
    u = Updater(data, home, Service(home, port), log=log, port=port)
    _CTX.update(u=u, data=data, home=home)
    if task_due(u): threading.Thread(target=_ensure_task, args=(u, data, home), daemon=True, name='savtv-tache').start()
    return u


def task_due(u):
    """Tâche absente ou d'une ancienne version (« tache » != TASK_VER) : à réécrire, un essai par jour au plus."""
    s = u.state()
    if os.name != 'nt' or s.get('tache') == TASK_VER or time.time() - s.get('tache_essai', 0) < DAY: return False
    u.save(tache_essai=time.time())   # noté avant l'essai : jamais plus d'un essai par jour, même en cas d'échec
    return True


def _ensure_task(u, data, home):
    try:
        install_task(data, home); u.log('tâche automatique installée (toutes les heures)')
        u.save(tache=TASK_VER)
    except Exception as e:
        u.log('tâche automatique', str(e)[:200])


def request():
    """Bouton « Mettre à jour » de la page du PC."""
    u = _CTX.get('u')
    if not u: return {'ok': False, 'message': 'service de mise à jour absent'}
    if u.state().get('etape') and time.time() - u.state().get('etape_t', 0) < 1800: return {'ok': True, 'message': 'déjà en cours'}
    try:
        m = u.latest()
        if not u.wanted(m, force=True) and u.state().get('tv_pending') != u.current():
            return {'ok': True, 'message': 'Sav TV est à jour (%s).' % u.current()}
        u.step('lancement'); u.save(etape_t=time.time()); launch(_CTX['data'], _CTX['home'], force=True)
        return {'ok': True, 'message': 'Mise à jour vers %s lancée.' % m['version']}
    except Exception as e:
        u.log('bouton', repr(e)); return {'ok': False, 'message': 'Impossible de vérifier pour le moment (Internet ?).'}


def status(u=None):
    u = u or _CTX.get('u')
    if not u: return {}
    s = u.state()
    try:
        with open(os.path.join(u.dl, 'update.log'), encoding='utf-8') as f: lines = f.read().splitlines()[-12:]
    except OSError: lines = []
    tv = s.get('tv_result')
    busy = s.get('etape') if s.get('etape') and time.time() - s.get('etape_t', 0) < 1800 else ''
    wait = ('en attente : lecture en cours (depuis %s)' % time.strftime('%d/%m %H:%M', time.localtime(s['attente_depuis']))
            if s.get('attente') and s.get('attente_depuis') and time.time() - s.get('attente_t', 0) < 2 * 3600 else None)
    return {'version': u.current(), 'derniere': s.get('latest'), 'occupe': busy, 'attente': wait,
            'verifie': time.strftime('%d/%m/%Y %H:%M', time.localtime(s['last_check'])) if s.get('last_check') else None,
            'teles': ('en attente (nouvel essai à la prochaine vérification)' if s.get('tv_pending') else
                      (', '.join('%s : %s' % kv for kv in tv.items()) if isinstance(tv, dict) else None)),
            'ecartees': s.get('bad', []), 'journal': lines}


def tv_hook_default(data):
    r"""Remet à niveau les télés déjà installées : python -m savtv_tvsetup redeploy --app --data --json (module de DATA\pc)."""
    pc = next((d for d in (os.path.join(data, 'pc', 'tvdeploy'), os.path.join(data, 'pc')) if os.path.isdir(os.path.join(d, 'savtv_tvsetup'))), None)
    if not pc: return None
    env = dict(os.environ, PYTHONPATH=pc, PYTHONIOENCODING='utf-8', SAVTV_TVSETUP_DATA=os.path.join(data, 'tvsetup'))
    # Python embarqué (python._pth) : PYTHONPATH et le dossier courant sont ignorés -> chemin ajouté à la main
    boot = 'import sys; sys.path.insert(0, sys.argv.pop(1)); from savtv_tvsetup.__main__ import main; sys.exit(main(sys.argv[1:]))'
    r = subprocess.run([sys.executable, '-X', 'utf8', '-c', boot, pc, 'redeploy', '--app', os.path.join(data, 'tv-iptv'), '--data', data, '--json'],
                       cwd=pc, capture_output=True, timeout=1800, creationflags=NOWIN, stdin=subprocess.DEVNULL, env=env)
    res = None
    for line in reversed(r.stdout.decode('utf-8', 'replace').strip().splitlines()):
        try: d = json.loads(line)
        except ValueError: continue
        if isinstance(d, dict) and 'result' in d: res = d['result']; break
    if not isinstance(res, dict): raise RuntimeError('télés %d : %s' % (r.returncode, (r.stderr or r.stdout).decode('utf-8', 'replace')[-300:]))
    return res or None
