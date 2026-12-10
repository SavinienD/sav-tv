r"""Sav TV — la fenêtre de l'appli PC (page de réglages + « Regarder sur ce PC »).
Ordre : 1) fenêtre native WebView2 (moteur d'Edge, présent sur Windows 10/11 même quand le navigateur Edge a été désinstallé),
2) Edge --app, 3) Chrome / Brave --app, 4) navigateur par défaut. SAVTV_WINDOW=webview|edge|chrome|navigateur force un mode (tests).
ouvrir() BLOQUE jusqu'à la fermeture de toutes les fenêtres (sauf navigateur par défaut) et rend le mode utilisé.
Test automatique : test={'port': <port CDP>, 'cache': True} -> fenêtre invisible (hors écran, sans bouton de barre des tâches)."""
import os, subprocess, sys, threading, time, urllib.request

MODES = ('webview', 'edge', 'chrome', 'navigateur')
NOWIN = 0x08000000
TV_JS = r"""(function(){if(window.__savtvF11)return;window.__savtvF11=1;document.addEventListener('keydown',function(e){
if(e.key==='F11'||e.keyCode===122){e.preventDefault();e.stopPropagation();try{window.pywebview.api.plein_ecran()}catch(x){}}},true)})();"""
STATE = {'icone': None, 'test': None, 'origine': None}


def _log(*a):
    f = STATE.get('log')
    if f:
        try: f(*a)
        except Exception: pass


def exe(kind):
    rels = {'edge': [('Microsoft', 'Edge', 'Application', 'msedge.exe')],
            'chrome': [('Google', 'Chrome', 'Application', 'chrome.exe'), ('BraveSoftware', 'Brave-Browser', 'Application', 'brave.exe'),
                       ('Chromium', 'Application', 'chrome.exe')]}[kind]
    for k in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA'):
        base = os.environ.get(k)
        if base:
            for rel in rels:
                p = os.path.join(base, *rel)
                if os.path.isfile(p): return p
    return None


def webview2_ok():
    """Runtime WebView2 « Evergreen » installé (clé EdgeUpdate) et module pywebview présent."""
    try: import webview  # noqa: F401
    except Exception: return False
    try:
        import winreg
        guid = r'{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
        for root, key in ((winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients' + '\\' + guid),
                          (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\EdgeUpdate\Clients' + '\\' + guid),
                          (winreg.HKEY_CURRENT_USER, r'Software\Microsoft\EdgeUpdate\Clients' + '\\' + guid)):
            try:
                v = winreg.QueryValueEx(winreg.OpenKey(root, key), 'pv')[0]
                if v and v != '0.0.0.0': return True
            except OSError: pass
    except Exception: pass
    return False


def choix():
    force = os.environ.get('SAVTV_WINDOW', '').strip().lower()
    if force in MODES: return force
    if webview2_ok(): return 'webview'
    if exe('edge'): return 'edge'
    if exe('chrome'): return 'chrome'
    return 'navigateur'


# ------------------------------------------------------------------ WebView2 (pywebview)
_W = {}


class TvApi:
    def plein_ecran(self):
        w = _W.get('tv')
        if w: w.toggle_fullscreen()


class AdminApi:
    def regarder(self):
        """« ▶ Regarder sur ce PC » : l'appli de la télé dans une 2e fenêtre 16:9 (F11 = plein écran)."""
        import webview
        w = _W.get('tv')
        if w:
            try: w.restore(); w.show(); return True
            except Exception: pass
        test = STATE['test'] or {}
        kw = dict(x=-30000, y=-30000) if test.get('cache') else {}
        w = webview.create_window('Sav TV', url=STATE['origine'] + '/app/index.html', width=1280, height=760, background_color='#000000',
                                  js_api=TvApi(), **kw)
        _W['tv'] = w
        w.events.loaded += lambda: (_safe(w.evaluate_js, TV_JS), _cacher(w))
        w.events.shown += lambda: _decor(w)
        w.events.closed += lambda: _W.pop('tv', None)
        return True


def _safe(f, *a):
    try: return f(*a)
    except Exception as e: _log('fenêtre', repr(e)[:200])


def _decor(w):
    """Icône Sav TV (changer l'icône ne recrée pas la fenêtre ; ShowInTaskbar, si : WebView2 échouerait en E_ABORT)."""
    try:
        from System.Drawing import Icon
        if STATE['icone'] and os.path.isfile(STATE['icone']): w.native.Icon = Icon(STATE['icone'])
    except Exception as e: _log('icône', repr(e)[:200])


def _cacher(w):
    """Test automatique : une fois WebView2 prêt, retire la fenêtre (hors écran) de la barre des tâches (style « fenêtre outil »)."""
    if not (STATE['test'] or {}).get('cache') or getattr(w, '_savtv_cache', 0): return
    try:
        import ctypes
        u = ctypes.windll.user32; hwnd = w.native.Handle.ToInt64(); w._savtv_cache = 1
        u.ShowWindow(hwnd, 0)
        u.SetWindowLongW(hwnd, -20, (u.GetWindowLongW(hwnd, -20) | 0x80) & ~0x40000)
        u.ShowWindow(hwnd, 4)
    except Exception as e: _log('cacher', repr(e)[:200])


def _webview(url, profil, titre, attendre_url):
    import webview
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('SavTV.Fenetre')   # groupe « Sav TV » dans la barre des tâches
    except Exception: pass
    test = STATE['test'] or {}
    args = ['--autoplay-policy=no-user-gesture-required']
    if test.get('port'): args.append('--remote-debugging-port=%d' % test['port'])
    if test.get('cache'): args += ['--disable-features=CalculateNativeWinOcclusion', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding']
    os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = ' '.join(args)
    os.makedirs(profil, exist_ok=True)
    kw = dict(x=-30000, y=-30000) if test.get('cache') else {}
    if attendre_url:
        main = webview.create_window(titre, html=DEMARRAGE, js_api=AdminApi(), width=1180, height=920, background_color='#0d0d12', **kw)
    else:
        main = webview.create_window(titre, url=url, js_api=AdminApi(), width=1180, height=920, background_color='#0d0d12', **kw)
    _W['main'] = main
    main.events.shown += lambda: _decor(main)
    main.events.loaded += lambda: _cacher(main)

    def go():
        if attendre_url:
            for _ in range(120):
                if attendre_url(): break
                time.sleep(1)
            main.load_url(url)
    webview.start(go, private_mode=False, storage_path=profil)


DEMARRAGE = """<!doctype html><meta charset="utf-8"><body style="background:#0d0d12;color:#f4f4f7;font:18px 'Segoe UI',sans-serif;
display:flex;align-items:center;justify-content:center;height:100vh;margin:0"><div style="text-align:center">
<div style="font-size:42px;font-weight:700;margin-bottom:10px">Sav TV</div><div style="color:#9a9aab">Démarrage…</div></div>"""


# ------------------------------------------------------------------ Edge / Chrome en mode application
def _lock_used(profil):
    lf = os.path.join(profil, 'lockfile')
    if not os.path.exists(lf): return False
    try: os.remove(lf); return False
    except PermissionError: return True
    except OSError: return False


def _navigateur(kind, url, profil, attendre_url):
    if attendre_url:
        for _ in range(60):
            if attendre_url(): break
            time.sleep(1)
    test = STATE['test'] or {}
    args = [exe(kind), '--app=' + url, '--user-data-dir=' + profil, '--window-size=1180,920', '--no-first-run', '--no-default-browser-check',
            '--disable-features=Translate,msEdgeSidebar,msEdgeWelcomePage', '--autoplay-policy=no-user-gesture-required', '--lang=fr']
    if test: args += ['--headless=new', '--remote-debugging-port=%d' % test.get('port', 0)]
    p = subprocess.Popen(args, close_fds=True)
    # fin = le navigateur relâche le « lockfile » de son profil (le processus lancé peut passer la main à une instance déjà ouverte)
    seen = False; t0 = time.time()
    while True:
        time.sleep(2)
        used = _lock_used(profil); seen = seen or used
        if seen and not used: break
        if not seen and p.poll() is not None and time.time() - t0 > 6: break
    # restes éventuels de CE profil (gestionnaire de plantages) : il n'appartient qu'à Sav TV
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe' or Name='msedge.exe' or Name='brave.exe'\" | "
          "Where-Object { $_.CommandLine -like '*--user-data-dir=%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" % profil)
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, creationflags=NOWIN, stdin=subprocess.DEVNULL, timeout=60)


def ouvrir(url, profil, titre='Sav TV', icone=None, attendre_url=None, test=None, log=None):
    """url = http://localhost:<port>/admin/ ; profil = dossier propre à Sav TV ; attendre_url() -> True quand le serveur répond."""
    STATE.update(icone=icone, test=test, log=log, origine=url.split('/admin')[0])
    mode = choix()
    _log('fenêtre :', mode)
    if mode == 'webview':
        try: _webview(url, os.path.join(profil, 'webview2'), titre, attendre_url); return mode
        except Exception as e:
            _log('WebView2 indisponible', repr(e)[:300]); mode = 'edge' if exe('edge') else 'chrome' if exe('chrome') else 'navigateur'
    if mode in ('edge', 'chrome') and exe(mode):
        _navigateur(mode, url, os.path.join(profil, mode), attendre_url); return mode
    import webbrowser
    if attendre_url:
        for _ in range(60):
            if attendre_url(): break
            time.sleep(1)
    webbrowser.open(url); return 'navigateur'
