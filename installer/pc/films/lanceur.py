r"""Lanceur de « Sav TV — Films & séries » : démarre le serveur local (films_pc.py serve) s'il ne répond pas,
puis ouvre la fenêtre d'appli. Ordre : 1) fenêtre native WebView2 (pywebview ; le moteur d'Edge est présent sur Windows 10/11
même quand le navigateur Edge a été retiré), 2) Edge --app, 3) Chrome --app (profil propre à l'appli), 4) navigateur par défaut.
  SAVTV_WINDOW=webview|edge|chrome|navigateur   force un mode
  SAVTV_FILMS_TEST=<port CDP>                   test automatique : fenêtre hors écran, invisible dans la barre des tâches"""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)   # Python embarqué (installeur, appli portable) : le dossier du script n'est pas dans sys.path
LIB = os.path.join(HERE, 'lib')
if os.path.isdir(LIB) and LIB not in sys.path: sys.path.insert(0, LIB)     # pywebview livré avec l'appli (appli portable)
NOWIN = 0x08000000
TITRE = 'Sav TV — Films & séries'
ICONE = os.path.join(HERE, 'savtv_films.ico')


def _fp():
    import films_pc
    return films_pc


def serveur():
    """Serveur déjà là ? sinon lancé en fond (pythonw, sans fenêtre de console), attendu 25 s au plus."""
    F = _fp()
    if F.alive(): return True
    py = sys.executable
    pw = os.path.join(os.path.dirname(py), 'pythonw.exe')
    if os.path.isfile(pw): py = pw
    subprocess.Popen([py, os.path.join(HERE, 'films_pc.py'), 'serve'], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=NOWIN | 0x00000008 | 0x00000200, close_fds=True)    # sans console, détaché, nouveau groupe
    for _ in range(100):
        time.sleep(0.25)
        if F.alive(): return True
    return False


def _exe(kind):
    rels = {'edge': [('Microsoft', 'Edge', 'Application', 'msedge.exe')],
            'chrome': [('Google', 'Chrome', 'Application', 'chrome.exe'), ('BraveSoftware', 'Brave-Browser', 'Application', 'brave.exe')]}[kind]
    for k in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA'):
        b = os.environ.get(k)
        for rel in rels:
            p = os.path.join(b, *rel) if b else ''
            if p and os.path.isfile(p): return p
    return None


def _webview2():
    try: import webview  # noqa: F401
    except Exception: return False
    try:
        import winreg
        g = r'{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
        for root, key in ((winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients' + '\\' + g),
                          (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\EdgeUpdate\Clients' + '\\' + g),
                          (winreg.HKEY_CURRENT_USER, r'Software\Microsoft\EdgeUpdate\Clients' + '\\' + g)):
            try:
                v = winreg.QueryValueEx(winreg.OpenKey(root, key), 'pv')[0]
                if v and v != '0.0.0.0': return True
            except OSError: pass
    except Exception: pass
    return False


class Api:
    """Exposé à la page (window.pywebview.api) : seulement les méthodes publiques ; la fenêtre reste privée (_w)."""
    def __init__(self): self._w = None
    def plein_ecran(self):
        if self._w: self._w.toggle_fullscreen()


F11 = r"""(function(){if(window.__f11)return;window.__f11=1;document.addEventListener('keydown',function(e){if(e.key==='F11'){e.preventDefault();
try{window.pywebview.api.plein_ecran()}catch(x){}}},true)})();"""


def _webview(url, prof, test):
    import webview
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('SavTV.Films')     # sa propre icône dans la barre des tâches
    except Exception: pass
    args = ['--autoplay-policy=no-user-gesture-required']
    if test: args += ['--remote-debugging-port=%d' % test, '--disable-features=CalculateNativeWinOcclusion', '--disable-backgrounding-occluded-windows']
    os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = ' '.join(args)
    os.makedirs(prof, exist_ok=True)
    api = Api()
    kw = dict(x=-30000, y=-30000, width=1920, height=1080) if test else dict(width=1440, height=900, maximized=True)
    w = webview.create_window(TITRE, url=url, js_api=api, min_size=(1100, 680), background_color='#09090D', text_select=False, **kw)
    api._w = w

    def decor():
        try:
            from System.Drawing import Icon
            if os.path.isfile(ICONE): w.native.Icon = Icon(ICONE)
        except Exception: pass
        if test:
            try:
                import ctypes
                u = ctypes.windll.user32; h = w.native.Handle.ToInt64()
                u.ShowWindow(h, 0); u.SetWindowLongW(h, -20, (u.GetWindowLongW(h, -20) | 0x80) & ~0x40000); u.ShowWindow(h, 4)
            except Exception: pass
    w.events.shown += decor
    w.events.loaded += lambda: w.evaluate_js(F11)
    webview.start(private_mode=False, storage_path=prof)


def _navigateur(kind, url, prof):
    args = [_exe(kind), '--app=' + url, '--user-data-dir=' + prof, '--start-maximized', '--no-first-run', '--no-default-browser-check',
            '--disable-features=Translate,msEdgeSidebar', '--lang=fr']
    subprocess.Popen(args, close_fds=True)


def main():
    F = _fp()
    url = 'http://127.0.0.1:%d/' % F.PORT
    if not serveur():
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, "Le service de l'appli n'a pas démarré.\nJournal : " + F.LOGF, TITRE, 0x10); return
    test = int(os.environ.get('SAVTV_FILMS_TEST') or 0)
    mode = os.environ.get('SAVTV_WINDOW', '').strip().lower() or ('webview' if _webview2() else 'edge' if _exe('edge') else 'chrome' if _exe('chrome') else 'navigateur')
    prof = os.path.join(F.LOCAL, 'fenetre')
    F.log('fenêtre :', mode)
    if mode == 'webview':
        try: return _webview(url, os.path.join(prof, 'webview2'), test)
        except Exception as e:
            F.log('WebView2 indisponible', repr(e)[:300]); mode = 'edge' if _exe('edge') else 'chrome' if _exe('chrome') else 'navigateur'
    if mode in ('edge', 'chrome') and _exe(mode): return _navigateur(mode, url, os.path.join(prof, mode))
    import webbrowser
    webbrowser.open(url)


if __name__ == '__main__':
    main()
