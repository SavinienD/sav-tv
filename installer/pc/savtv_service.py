r"""Sav TV — service Windows (lancé par WinSW sous le compte LocalSystem).
1. lit %ProgramData%\SavTV\config.json (créé avec des valeurs par défaut au besoin) ;
2. prépare l'environnement du relais : SAVTV_PORT, SAVTV_APP, SAVTV_HOST (IP du PC), SAVTV_TV_MAC, PATH (bin : ffmpeg, deno, yt-dlp, streamlink) ;
3. découverte réseau (mDNS « savtv.local », SSDP), Jellyfin (assistant automatique), surveillance de santé ;
4. exécute tv-relais\relay.py serve (inchangé) en lui ajoutant les routes du PC : /admin, /api/pc/*, /savtv.json, /savtv.xml.
Arrêt anormal ou relais muet 2 min -> sortie en erreur -> WinSW relance le service."""
import json, os, runpy, socket, subprocess, sys, threading, time, urllib.request

PCDIR = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.environ.get('SAVTV_DATA') or os.path.dirname(PCDIR))
HOME = os.path.normpath(os.environ.get('SAVTV_HOME') or os.path.dirname(os.path.dirname(os.path.abspath(sys.executable))))
RELAIS = os.path.join(DATA, 'tv-relais'); APPWEB = os.path.join(DATA, 'tv-iptv')
CFGF = os.path.join(DATA, 'config.json'); LOGD = os.path.join(DATA, 'logs'); LOGF = os.path.join(LOGD, 'savtv-pc.log')
DEFAULTS = {'port': 8899, 'jellyfin_port': 18096, 'mdns_name': 'savtv', 'tv_mac': '', 'auto_update_tools': True, 'pc_name': '', 'portable': False}
# Mode portable (« découverte », lancé par savtv_portable.py, sans installation) : écoute sur 127.0.0.1 seulement, ni découverte réseau,
# ni mise à jour, ni veille bloquée, ni action vers une télé ; dossier perso masqué (USERPROFILE -> DATA\home : aucun jeton de ~/.config lu).
sys.path.insert(0, PCDIR)
os.makedirs(LOGD, exist_ok=True)


def version():
    try: return open(os.path.join(PCDIR, 'version.txt'), encoding='utf-8').read().strip()
    except OSError: return '0.0.0'


def log(*a):
    try:
        if os.path.exists(LOGF) and os.path.getsize(LOGF) > 4 * 1024 * 1024: os.replace(LOGF, LOGF + '.1')
        with open(LOGF, 'a', encoding='utf-8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(map(str, a)) + '\n')
    except OSError: pass


def load_cfg():
    c = dict(DEFAULTS)
    try: c.update(json.load(open(CFGF, encoding='utf-8')))
    except FileNotFoundError: save_cfg(c)
    except Exception as e: log('config illisible, valeurs par défaut', e)
    return c


def save_cfg(c):
    tmp = CFGF + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CFGF)


def rotate(path, limit=8 * 1024 * 1024):
    try:
        if os.path.getsize(path) > limit: os.replace(path, path + '.1')
    except OSError: pass


def tools_update(cfg):
    """yt-dlp / streamlink à jour (pip, dans le Python embarqué) : au démarrage, au plus une fois par 24 h, avant d'importer le relais."""
    st = os.path.join(DATA, 'tools_update.json')
    try: last = json.load(open(st)).get('t', 0)
    except Exception: last = 0
    if not cfg.get('auto_update_tools') or cfg.get('portable') or time.time() - last < 24 * 3600: return
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, '-m', 'pip', 'install', '-U', '--disable-pip-version-check', '--no-warn-script-location', '--no-input',
                            'yt-dlp[default]', 'yt-dlp-ejs', 'streamlink'], capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL,
                           creationflags=0x08000000)
        ok = r.returncode == 0
        log('mise à jour outils', 'ok' if ok else 'échec', '%.0fs' % (time.time() - t0), (r.stdout.strip().splitlines() or [''])[-1][:200], r.stderr[-300:] if not ok else '')
    except Exception as e: ok = False; log('mise à jour outils err', e)
    json.dump({'t': time.time() if ok else time.time() - 20 * 3600, 'ok': ok}, open(st, 'w'))   # échec : nouvel essai dans ~4 h


ACT = {'lan': 0.0, 'start': time.time()}


def keep_awake(on):
    """Pendant que la télé utilise Sav TV, Windows ne se met pas en veille (ES_SYSTEM_REQUIRED, aussi valable pour un service)."""
    if os.name != 'nt': return
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if on else 0))
    except Exception as e: log('veille', e)


def health(port, portable=False):
    """Relais muet 2 min -> sortie (relance par WinSW). Redémarrage de confort la nuit pour appliquer les mises à jour d'outils.
    Empêche la mise en veille tant qu'une télé a fait une requête dans les 10 dernières minutes."""
    time.sleep(90); fails = 0; awake = None
    while True:
        time.sleep(30)
        want = time.time() - ACT['lan'] < 600 and not portable
        if want != awake: keep_awake(want); awake = want; log('veille du PC', 'bloquée (télé active)' if want else 'autorisée')
        try: urllib.request.urlopen('http://127.0.0.1:%d/ping' % port, timeout=15).read(); fails = 0
        except Exception as e:
            fails += 1; log('santé : pas de réponse', fails, e)
            if fails >= 4: log('santé : relais bloqué -> redémarrage'); os._exit(3)
        idle = time.time() - max(ACT['lan'], ACT['start'])
        if not portable and time.time() - ACT['start'] > 24 * 3600 and idle > 1800 and 2 <= time.localtime().tm_hour <= 5:
            log('redémarrage de nuit (inactif depuis %d min)' % (idle // 60)); os._exit(4)


def main():
    cfg = load_cfg(); port = int(cfg['port'])
    portable = bool(cfg.get('portable')) or os.environ.get('SAVTV_PORTABLE') == '1'; cfg['portable'] = portable
    if portable:
        home = os.path.join(DATA, 'home'); os.makedirs(home, exist_ok=True)
        os.environ.update({'USERPROFILE': home, 'HOME': home, 'SAVTV_DELEGATE_SERVE': '0', 'SAVTV_PORTABLE': '1'})
    log('démarrage Sav TV PC', version(), 'PORTABLE' if cfg.get('portable') or os.environ.get('SAVTV_PORTABLE') == '1' else 'service', 'python', sys.version.split()[0], 'data', DATA, 'home', HOME)
    import discovery
    ip = discovery.primary_ip() or '127.0.0.1'
    path = [os.path.join(HOME, 'bin'), os.path.join(HOME, 'python'), os.path.join(HOME, 'python', 'Scripts')]
    os.environ['PATH'] = os.pathsep.join(path + [os.environ.get('PATH', ''), os.path.join(HOME, 'jellyfin')])   # ffmpeg de Jellyfin en dernier recours
    os.environ.update({'SAVTV_PORT': str(port), 'SAVTV_APP': APPWEB, 'SAVTV_HOST': ip, 'SAVTV_TV_MAC': cfg.get('tv_mac') or '', 'SAVTV_DATA': DATA,
                       'SAVTV_PC': '1', 'PYTHONIOENCODING': 'utf-8'})
    os.environ.setdefault('DENO_DIR', os.path.join(DATA, 'cache', 'deno'))
    adb = os.path.join(PCDIR, 'tools', 'adb', 'adb.exe')                       # installation sur les télés Android (savtv_tvsetup)
    if os.path.isfile(adb): os.environ.setdefault('SAVTV_ADB', adb)
    os.environ.setdefault('SAVTV_TVSETUP_DATA', os.path.join(DATA, 'tvsetup'))   # certificats Samsung, clés LG : à garder (jamais supprimés)
    os.environ.setdefault('XDG_CACHE_HOME', os.path.join(DATA, 'cache'))
    for f in ('relay.log', 'ffmpeg.log'): rotate(os.path.join(RELAIS, f))
    tools_update(cfg)
    uid = cfg.setdefault('uuid', __import__('uuid').uuid4().hex)
    if not portable: discovery.start(port=port, host=cfg.get('mdns_name') or 'savtv', name='Sav TV', uid=uid, log=log, version=version())
    if 'uuid' not in json.load(open(CFGF, encoding='utf-8')): save_cfg(cfg)
    import admin
    admin.init(cfg=cfg, data=DATA, home=HOME, relais=RELAIS, appweb=APPWEB, log=log, version=version(), act=ACT, save_cfg=save_cfg, load_cfg=load_cfg)
    threading.Thread(target=admin.jellyfin_boot, daemon=True, name='jellyfin').start()
    threading.Thread(target=health, args=(port, portable), daemon=True, name='health').start()
    admin.patch_http_server('127.0.0.1' if portable else None)
    os.chdir(RELAIS)
    sys.argv = [os.path.join(RELAIS, 'relay.py'), 'serve']
    log('relais', sys.argv[0], 'port', port, 'ip', ip)
    try: runpy.run_path(sys.argv[0], run_name='__main__')
    except SystemExit: raise
    except BaseException as e:
        log('relais arrêté sur erreur', repr(e)); import traceback; log(traceback.format_exc()); os._exit(2)
    log('relais terminé'); os._exit(1)


if __name__ == '__main__':
    main()
