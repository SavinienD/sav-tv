r"""Construit l'installeur Windows Sav TV : python build.py [--version 1.0.0] [--no-compile] [--skip-runtime] [--test] [--no-dl]
Étapes : runtime (Python embarqué + paquets, lanceurs, deno) -> chaîne de téléchargement (Radarr, Sonarr, Prowlarr, qBittorrent : versions
épinglées DL_PKGS, SHA-256 vérifié, cache/) -> copie filtrée de tv-relais / tv-iptv / savtv_tvsetup (sans secrets ni caches perso)
-> logo neutre -> correctifs locaux (build.local.json, facultatif) -> contrôle anti-secrets -> ISCC (Inno Setup 6) -> dist/SavTV-Setup-<version>.exe.
--test : variante sans droits admin (dossiers dans %LOCALAPPDATA%\SavTVTest, sans services ni pare-feu, compression rapide) pour tester install/désinstallation.
Fichier local NON versionné build.local.json (facultatif) : {"patches": [[fichier, ancien, nouveau, marqueur]...], "allowed": [[chemin, motif]...],
"personal_regex": "..."} : correctifs et motifs propres à une machine (le dépôt public n'en a pas besoin)."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache'); STAGE = os.path.join(HERE, 'build', 'stage'); RT = os.path.join(STAGE, 'runtime'); DATA = os.path.join(STAGE, 'data')
SEED = os.path.join(STAGE, 'seed'); DIST = os.path.join(HERE, 'dist'); BRAND = os.path.join(STAGE, 'brand'); DLSTAGE = os.path.join(STAGE, 'dl')
SRC_RELAIS = os.environ.get('SAVTV_SRC_RELAIS', os.path.join(os.path.dirname(HERE), 'tv-relais'))
SRC_APP = os.environ.get('SAVTV_SRC_APP', os.path.join(os.path.dirname(HERE), 'tv-iptv'))
SRC_TVSETUP = os.environ.get('SAVTV_SRC_TVSETUP', os.path.join(os.path.dirname(HERE), 'savtv-tvsetup'))          # dossier qui contient savtv_tvsetup/, tools/adb/, build/*.apk
SRC_BRANDING = os.environ.get('SAVTV_BRANDING', os.path.join(os.path.dirname(HERE), 'savtv-repo', 'branding'))    # logo_neutre.png, picto_neutre.png
GUIDE_PDF = os.environ.get('SAVTV_GUIDE', os.path.join(os.path.expanduser('~'), 'Documents', 'tele_samsung', 'savtv_pc', 'guide_parents_public.pdf'))  # version PUBLIQUE (logo neutre)
GUIDE_PERSO = os.path.join(os.path.dirname(GUIDE_PDF), 'guide_parents.pdf')            # version avec le portrait : ne doit jamais partir
JELLYFIN_DIR = os.environ.get('SAVTV_JELLYFIN_DIR', os.path.join(CACHE, 'jellyfin'))       # dossier « jellyfin » du zip officiel Windows
DENO_EXE = os.environ.get('SAVTV_DENO_EXE', os.path.join(CACHE, 'deno.exe'))
ISCC = os.environ.get('SAVTV_ISCC', os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'InnoSetup6', 'ISCC.exe'))
PY_EMBED = 'python-3.12.10-embed-amd64.zip'
# à changer (fichier RUNTIME, copié en installer/RUNTIME dans le dépôt) quand le runtime change (Python, paquets, Jellyfin, chaîne de téléchargement) :
# savtv_update relance alors l'installeur complet. R3 = Radarr, Sonarr, Prowlarr, qBittorrent.
RUNTIME_ID = (open(os.path.join(HERE, 'RUNTIME')).read().strip() if os.path.isfile(os.path.join(HERE, 'RUNTIME')) else '') or 'R3'
PACKAGES = ['yt-dlp[default]', 'yt-dlp-ejs', 'streamlink', 'pillow', 'websocket-client', 'requests',
            'cryptography', 'paramiko==3.5.1', 'pynacl', 'bcrypt',          # paramiko 3.5 : les vieilles LG n'acceptent que ssh-rsa
            'pywebview']                                                     # fenêtre native WebView2 (proxy_tools : roue construite dans cache/wheels)
# ---- chaîne de téléchargement (case « Téléchargements » de l'installeur) : versions épinglées, SHA-256 vérifié, cache local
DL_PKGS = [   # (dossier sous {app}\dl, fichier du cache, URL officielle, SHA-256)
    ('radarr', 'Radarr.master.7.0.3.10918.windows-core-x64.zip',
     'https://github.com/Radarr/Radarr/releases/download/v7.0.3.10918/Radarr.master.7.0.3.10918.windows-core-x64.zip',
     'a43f1775e80da6c27fea11cd94d74fcb87a655c60f30878718900b912486b6af'),
    ('sonarr', 'Sonarr.main.4.0.20.3014.win-x64.zip',
     'https://github.com/Sonarr/Sonarr/releases/download/v4.0.20.3014/Sonarr.main.4.0.20.3014.win-x64.zip',
     '40ffa15710d791e71ab787e152610602e4e0d9ce4c2316e3b618c3c3d265d2af'),
    ('prowlarr', 'Prowlarr.master.3.1.0.5799.windows-core-x64.zip',
     'https://github.com/Prowlarr/Prowlarr/releases/download/v3.1.0.5799/Prowlarr.master.3.1.0.5799.windows-core-x64.zip',
     '576ae07fbd8858e3b7504dc0dc083f192dbe1b8f4fb69a1d98ff90d9db712904'),
    ('qbittorrent', 'qbittorrent_5.3.1_x64_setup.exe',      # installeur NSIS officiel (qbittorrent.org -> SourceForge), déballé par 7-Zip
     'https://downloads.sourceforge.net/project/qbittorrent/qbittorrent-win32/qbittorrent-5.3.1/qbittorrent_5.3.1_x64_setup.exe',
     '836d0f415fdf195cb861a3bc88ac603d2bf4480f78a334d512ad0e458e7c8db5'),
]
DL_EXE = {'radarr': 'Radarr.Console.exe', 'sonarr': 'Sonarr.Console.exe', 'prowlarr': 'Prowlarr.Console.exe', 'qbittorrent': 'qbittorrent.exe'}
DL_STAGE_REV = '-2'      # à changer quand stage_dl() change de tri (force le redéballage)
DL_SERVICES = ('SavTVRadarr', 'SavTVSonarr', 'SavTVProwlarr', 'SavTVqBittorrent')

# ---- relais : ce qui part chez les gens
RELAIS_SKIP_DIRS = {'out', 'imgcache', '__pycache__', '_srch_tmp', 'logs', '.cache', 'tests'}
RELAIS_SKIP_FILES = {'install_tv.py', 'tv_deploy.py', 'vol_watch.py', 'jf_ensure.py', 'perf_rotation.py', 'perf_ab_report.py'}          # outils propres au PC de Savinien
RELAIS_SKIP_RE = re.compile(r'(_wait\d*\.py|_hooks\.py|\.log|\.ts|\.bak.*|\.tmp|\.txt|\.csv|\.env|\.pem|\.key)$', re.I)
RELAIS_PRIVATE = {'jellyfin_key.json', 'a_voir.json', 'ytv_cache.json', 'yt_favs.json', 'vol_watch.json', 'tv_token.txt', 'tv_ip.txt', 'auto_return.txt',
                  'installed_at.txt', 'home_cache.json', 'profil.json', 'jetons.json', 'dl_keys.json'}
RELAIS_CODE_DATA = {'chaines_base.json', 'ytv_jsc.js'}                      # données livrées avec le code (écrasées à chaque mise à jour)
RELAIS_SEED = {'chaines.json', 'epg.json', 'colors.json'}                  # caches publics : seulement à la 1re installation
APP_SKIP_DIRS = {'android', 'tests', '__pycache__', 'node_modules', '.git', '.buildResult', '.sign'}
APP_SKIP_RE = re.compile(r'(\.bak.*|\.avant_\w+|\.tmp|\.wgt|\.py|\.md|signature\d*\.xml|author-signature\.xml|\.manifest\.tmp|\.log)$', re.I)
APP_SKIP_NAMES = {'logo_source.png'}                                       # source du logo perso
TVSETUP_SKIP_DIRS = {'__pycache__', 'tests', 'build'}
SECRET_OK = ('data\\pc\\tvdeploy\\savtv_tvsetup\\tizen\\sdk\\',)            # certificats PUBLICS du SDK Tizen (clé de la CA « developer » publiée par Samsung)


def log(*a): print('[build]', *a, flush=True)


def local_cfg():
    p = os.path.join(HERE, 'build.local.json')
    try: return json.load(open(p, encoding='utf-8'))
    except FileNotFoundError: return {}


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def copy_if_changed(src, dst):
    if os.path.isfile(dst) and os.path.getsize(dst) == os.path.getsize(src) and sha256(dst) == sha256(src): return
    shutil.copy2(src, dst)


def copytree_filtered(src, dst, skip_dirs, keep):
    n = 0
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if d not in skip_dirs and not d.startswith('.')]
        for f in fn:
            rel = os.path.relpath(os.path.join(dp, f), src)
            if not keep(rel, f): continue
            out = os.path.join(dst, rel); os.makedirs(os.path.dirname(out), exist_ok=True); shutil.copy2(os.path.join(dp, f), out); n += 1
    return n


def stage_runtime():
    py = os.path.join(RT, 'python')
    if not os.path.isfile(os.path.join(py, 'python.exe')):
        os.makedirs(py, exist_ok=True); zipfile.ZipFile(os.path.join(CACHE, PY_EMBED)).extractall(py)
        open(os.path.join(py, 'python312._pth'), 'w').write('python312.zip\n.\nLib\\site-packages\nimport site\n')
        subprocess.run([os.path.join(py, 'python.exe'), os.path.join(CACHE, 'get-pip.py'), '--no-warn-script-location'], check=True, stdin=subprocess.DEVNULL)
    # Python embarqué (._pth) : l'isolation de construction de pip ne voit pas ses propres outils ; proxy_tools (pywebview) n'existe qu'en sources
    subprocess.run([os.path.join(py, 'python.exe'), '-m', 'pip', 'install', '-q', '--disable-pip-version-check', '--no-warn-script-location', 'setuptools', 'wheel'],
                   check=True, stdin=subprocess.DEVNULL)
    subprocess.run([os.path.join(py, 'python.exe'), '-m', 'pip', 'install', '-q', '--disable-pip-version-check', '--no-warn-script-location', '--no-build-isolation',
                    '--find-links', os.path.join(CACHE, 'wheels')] + PACKAGES,
                   check=True, stdin=subprocess.DEVNULL)
    shutil.rmtree(os.path.join(py, 'Scripts'), ignore_errors=True)   # lanceurs pip liés au chemin de construction : on passe par python -m / bin\
    for root, dirs, files in os.walk(py):                 # pas de caches compilés de la machine de construction
        for d in [d for d in dirs if d == '__pycache__']: shutil.rmtree(os.path.join(root, d), ignore_errors=True)
    b = os.path.join(RT, 'bin'); os.makedirs(b, exist_ok=True)
    for n in ('yt-dlp.exe', 'streamlink.exe'): copy_if_changed(os.path.join(HERE, 'launcher', 'launcher.exe'), os.path.join(b, n))
    copy_if_changed(DENO_EXE, os.path.join(b, 'deno.exe'))
    sv = os.path.join(RT, 'service'); os.makedirs(sv, exist_ok=True)
    for n in ('SavTV', 'SavTVJellyfin'):
        copy_if_changed(os.path.join(CACHE, 'WinSW.NET461.exe'), os.path.join(sv, n + '.exe'))
        shutil.copy2(os.path.join(HERE, 'service', n + '.xml'), os.path.join(sv, n + '.xml'))


def fetch_pinned(name, url, sha):
    """Fichier du cache vérifié par SHA-256 ; téléchargé (4 essais) s'il manque ou ne correspond pas."""
    import urllib.request
    p = os.path.join(CACHE, name)
    if os.path.isfile(p) and sha256(p) == sha: return p
    os.makedirs(CACHE, exist_ok=True); part = p + '.part'
    for i in range(4):
        try:
            rq = urllib.request.Request(url, headers={'User-Agent': 'savtv-build'})
            with urllib.request.urlopen(rq, timeout=300) as r, open(part, 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
            break
        except Exception as e:
            if i == 3: raise
            log('nouvel essai', name, repr(e)[:120]); time.sleep(5 * (i + 1))
    got = sha256(part)
    if got != sha: os.remove(part); sys.exit('somme SHA-256 incorrecte pour %s : %s' % (name, got))
    os.replace(part, p); log('téléchargé', name, '%.0f Mo' % (os.path.getsize(p) / 1e6))
    return p


def seven_zip():
    for c in (os.environ.get('SAVTV_7Z'), shutil.which('7z'), shutil.which('7z.exe'),
              os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), '7-Zip', '7z.exe')):
        if c and os.path.isfile(c): return c
    sys.exit('7-Zip introuvable (SAVTV_7Z) : il déballe l\'installeur officiel de qBittorrent')


def stage_dl():
    r"""build\stage\dl -> {app}\dl : radarr\, sonarr\, prowlarr\, qbittorrent\ (fichiers officiels) + service\ (WinSW, un par service).
    qBittorrent : on déballe son installeur officiel au lieu de le lancer chez les gens (aucun raccourci, association .torrent
    ni entrée « Programmes » en double ; désinstallation = dossier supprimé)."""
    for svc, name, url, sha in DL_PKGS:
        src = fetch_pinned(name, url, sha)
        dst = os.path.join(DLSTAGE, svc); mark = os.path.join(dst, '.savtv-src')
        if os.path.isfile(mark) and open(mark).read().strip() == sha + DL_STAGE_REV and os.path.isfile(os.path.join(dst, DL_EXE[svc])): continue
        shutil.rmtree(dst, ignore_errors=True); tmp = dst + '.tmp'; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        if name.endswith('.zip'): zipfile.ZipFile(src).extractall(tmp)
        else:
            subprocess.run([seven_zip(), 'x', '-y', '-bso0', '-bsp0', '-o' + tmp, src], check=True, stdin=subprocess.DEVNULL)
            for junk in ('$PLUGINSDIR', '$TEMP', 'uninst.exe'):
                j = os.path.join(tmp, junk)
                if os.path.isdir(j): shutil.rmtree(j)
                elif os.path.isfile(j): os.remove(j)
        for dp, dn, fn in os.walk(tmp):                    # symboles de débogage (qbittorrent.pdb : 270 Mo)
            for f in fn:
                if f.lower().endswith('.pdb'): os.remove(os.path.join(dp, f))
        for upd in ('Radarr.Update', 'Sonarr.Update', 'Prowlarr.Update'):   # mises à jour intégrées coupées (UpdateMechanism=External) : les versions suivent Sav TV
            for dp, dn, fn in os.walk(tmp):
                if upd in dn: shutil.rmtree(os.path.join(dp, upd)); dn.remove(upd)
        top = os.listdir(tmp)
        root = os.path.join(tmp, top[0]) if len(top) == 1 and os.path.isdir(os.path.join(tmp, top[0])) else tmp
        if not os.path.isfile(os.path.join(root, DL_EXE[svc])): sys.exit('%s : %s absent de %s' % (svc, DL_EXE[svc], name))
        shutil.move(root, dst); shutil.rmtree(tmp, ignore_errors=True)
        open(mark, 'w').write(sha + DL_STAGE_REV + '\n'); log('dl', svc, name)
    sv = os.path.join(DLSTAGE, 'service'); os.makedirs(sv, exist_ok=True)
    for n in DL_SERVICES:
        copy_if_changed(os.path.join(CACHE, 'WinSW.NET461.exe'), os.path.join(sv, n + '.exe'))
        shutil.copy2(os.path.join(HERE, 'service', 'dl', n + '.xml'), os.path.join(sv, n + '.xml'))


def stage_brand():
    r"""Logo NEUTRE partout (aucun visage dans ce qui est publié). Le logo perso n'arrive que par %ProgramData%\SavTV\branding_local\."""
    from PIL import Image
    shutil.rmtree(BRAND, ignore_errors=True); os.makedirs(BRAND)
    couple = os.path.isfile(os.path.join(SRC_BRANDING, 'logo_couple.png'))
    icon = Image.open(os.path.join(SRC_BRANDING, 'logo_couple.png' if couple else 'logo_neutre.png')).convert('RGB')
    picto = icon if couple else Image.open(os.path.join(SRC_BRANDING, 'picto_neutre.png')).convert('RGB')
    sq = lambda n, src=icon: src.resize((n, n), Image.LANCZOS)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    sq(256, picto).save(os.path.join(BRAND, 'savtv.ico'), sizes=sizes)
    side = Image.new('RGB', (164, 314), (14, 14, 20)); side.paste(sq(140), (12, 87)); side.save(os.path.join(BRAND, 'wizard_side.bmp'))
    sq(58).save(os.path.join(BRAND, 'wizard_small.bmp'))
    shutil.copy2(os.path.join(BRAND, 'savtv.ico'), os.path.join(RT, 'savtv.ico'))
    adm = os.path.join(DATA, 'pc', 'admin')
    sq(512).save(os.path.join(adm, 'logo.png'), optimize=True); sq(256).save(os.path.join(adm, 'logo256.png'), optimize=True)
    shutil.copy2(os.path.join(BRAND, 'savtv.ico'), os.path.join(adm, 'favicon.ico'))
    app = os.path.join(DATA, 'tv-iptv')
    sq(512).save(os.path.join(app, 'icon.png'), optimize=True)
    if os.path.isdir(os.path.join(app, 'assets')):
        sp = Image.new('RGB', (640, 529), (14, 14, 20)); sp.paste(sq(529), ((640 - 529) // 2, 0)); sp.save(os.path.join(app, 'assets', 'splash_logo.jpg'), quality=92)


def stage_data(version):
    for d in (DATA, SEED): shutil.rmtree(d, ignore_errors=True)
    # pc (service, page admin, extensions, mise à jour)
    copytree_filtered(os.path.join(HERE, 'pc'), os.path.join(DATA, 'pc'), {'__pycache__', 'pkg'}, lambda rel, f: not f.endswith(('.pyc', '.tmp')) and not f.startswith('test_'))
    open(os.path.join(DATA, 'pc', 'version.txt'), 'w').write(version + '\n')
    open(os.path.join(DATA, 'pc', 'runtime.txt'), 'w').write(RUNTIME_ID + '\n')
    if os.path.isfile(GUIDE_PDF): shutil.copy2(GUIDE_PDF, os.path.join(DATA, 'pc', 'admin', 'guide.pdf')); log('guide', os.path.basename(GUIDE_PDF), sha256(GUIDE_PDF)[:12])
    else: log('ATTENTION : guide parents absent (%s)' % GUIDE_PDF)
    # module « installer Sav TV sur la télé » (savtv_tvdeploy) + adb + APK public
    n = copytree_filtered(os.path.join(SRC_TVSETUP, 'savtv_tvsetup'), os.path.join(DATA, 'pc', 'tvdeploy', 'savtv_tvsetup'), TVSETUP_SKIP_DIRS,
                          lambda rel, f: not f.endswith(('.pyc', '.tmp', '.log')) and f != 'protected.json')
    log('tvdeploy', n, 'fichiers')
    adb = os.path.join(SRC_TVSETUP, 'tools', 'adb')
    copytree_filtered(adb, os.path.join(DATA, 'pc', 'tools', 'adb'), set(), lambda rel, f: f.lower().endswith(('.exe', '.dll', '.txt', '.properties')))
    apks = sorted((f for f in os.listdir(os.path.join(SRC_TVSETUP, 'build')) if re.fullmatch(r'SavTV_[\d.]+\.apk', f)),
                  key=lambda f: [int(x) for x in re.findall(r'\d+', f)])
    if apks:
        os.makedirs(os.path.join(DATA, 'apk'), exist_ok=True); shutil.copy2(os.path.join(SRC_TVSETUP, 'build', apks[-1]), os.path.join(DATA, 'apk', apks[-1])); log('apk', apks[-1])
    else: log('ATTENTION : aucun APK Android public trouvé')
    # relais
    def keep_relais(rel, f):
        if os.sep in rel:                                  # sous-dossiers : seulement les pages du PC (tv-relais/pc : foyer.html…)
            return rel.split(os.sep)[0] == 'pc' and f.lower().endswith(('.html', '.js', '.css', '.png', '.svg'))
        if f in RELAIS_PRIVATE or f in RELAIS_SKIP_FILES or f in RELAIS_SEED: return False
        if f in RELAIS_CODE_DATA: return True
        if RELAIS_SKIP_RE.search(f): return False
        return f.endswith('.py')
    n = copytree_filtered(SRC_RELAIS, os.path.join(DATA, 'tv-relais'), RELAIS_SKIP_DIRS, keep_relais)
    os.makedirs(os.path.join(SEED, 'tv-relais'), exist_ok=True)
    for f in RELAIS_SEED:
        if os.path.isfile(os.path.join(SRC_RELAIS, f)): shutil.copy2(os.path.join(SRC_RELAIS, f), os.path.join(SEED, 'tv-relais', f))
    log('relais', n, 'fichiers')
    # appli web
    n = copytree_filtered(SRC_APP, os.path.join(DATA, 'tv-iptv'), APP_SKIP_DIRS, lambda rel, f: not APP_SKIP_RE.search(f) and f not in APP_SKIP_NAMES)
    log('appli web', n, 'fichiers')
    # correctifs propres à la machine (build.local.json) : sans effet s'ils sont déjà dans le code ou si le motif a disparu
    for fn, old, new, marker in local_cfg().get('patches', []):
        p = os.path.join(DATA, 'tv-relais', fn); s = open(p, encoding='utf-8').read()
        if marker in s: log('correctif déjà présent :', marker); continue
        if s.count(old) != 1: log('AVERTISSEMENT correctif sans objet (motif absent) :', fn, marker); continue
        open(p, 'w', encoding='utf-8', newline='').write(s.replace(old, new)); log('correctif appliqué :', marker)
    # tout module local importé par le relais doit être dans le paquet
    import ast
    dst = os.path.join(DATA, 'tv-relais'); miss = set()
    for f in os.listdir(dst):
        if not f.endswith('.py'): continue
        for node in ast.walk(ast.parse(open(os.path.join(dst, f), encoding='utf-8').read())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
            for nm in names:
                top = nm.split('.')[0]
                if os.path.isfile(os.path.join(SRC_RELAIS, top + '.py')) and not os.path.isfile(os.path.join(dst, top + '.py')): miss.add('%s (importé par %s)' % (top, f))
    if miss: sys.exit('relais : modules importés absents du paquet : ' + ', '.join(sorted(miss)))
    r = subprocess.run([os.path.join(RT, 'python', 'python.exe'), '-c', 'import ast,sys,glob\nfor f in glob.glob(sys.argv[1]+"/*.py"): ast.parse(open(f,encoding="utf-8").read(), f)',
                        os.path.join(DATA, 'tv-relais')], capture_output=True, text=True)
    if r.returncode: sys.exit('relais : erreur de syntaxe après correctifs\n' + r.stderr)


def secret_values():
    """Valeurs sensibles connues sur la machine de construction (lues en mémoire, jamais affichées)."""
    vals = set()
    home = os.path.expanduser('~'); pd = os.path.join(os.environ.get('ProgramData', r'C:\ProgramData'), 'SavTV')
    for p in [os.path.join(SRC_RELAIS, 'jellyfin_key.json'), os.path.join(SRC_RELAIS, 'tv_token.txt'), os.path.join(pd, 'jellyfin_key.json'),
              os.path.join(pd, 'accounts', 'jetons.json'), os.path.join(SRC_RELAIS, 'dl_keys.json'), os.path.join(pd, 'tv-relais', 'dl_keys.json'),
              os.path.join(pd, 'dl', 'state.json')]:
        try:
            s = open(p, encoding='utf-8').read()
            vals |= set(re.findall(r'[A-Za-z0-9_\-]{20,}', s))
            if p.endswith('tv_token.txt') and s.strip(): vals.add(s.strip())
        except OSError: pass
    for d in ('.config', '.oci', '.ssh'):
        for dp, dn, fn in os.walk(os.path.join(home, d)):
            for f in fn:
                if f.endswith(('.env', '.json', '.properties')) and os.path.getsize(os.path.join(dp, f)) < 100_000:
                    try:
                        for line in open(os.path.join(dp, f), encoding='utf-8', errors='ignore'):
                            m = re.match(r'\s*[A-Za-z0-9_]*(TOKEN|KEY|SECRET|PASS|PASSWORD|PWD)[A-Za-z0-9_]*\s*[=:]\s*"?([^"\s]{12,})', line, re.I)
                            if m: vals.add(m.group(2))
                    except OSError: pass
    return {v for v in vals if len(v) >= 12}


def perso_images():
    """Empreintes des images perso (logo du couple) : aucune ne doit être dans le paquet."""
    out = set()
    if os.path.isfile(os.path.join(SRC_BRANDING, 'logo_couple.png')): return out   # logo du couple = logo officiel
    for p in (() if os.environ.get('SAVTV_SOURCES_NEUTRES') else (os.path.join(SRC_APP, 'icon.png'), os.path.join(SRC_APP, 'assets', 'logo_source.png'), os.path.join(SRC_APP, 'assets', 'splash_logo.jpg'))):   # CI : sources déjà neutres
        if os.path.isfile(p): out.add(sha256(p))
    if os.path.isfile(GUIDE_PERSO): out.add(sha256(GUIDE_PERSO))
    bl = os.path.join(HERE, 'branding_local')
    for dp, dn, fn in os.walk(bl):
        for f in fn: out.add(sha256(os.path.join(dp, f)))
    return out


def secret_scan():
    vals = secret_values(); hits = []; imgs = perso_images()
    perso = local_cfg().get('personal_regex')
    pat = re.compile(r'(-----BEGIN [A-Z ]*PRIVATE KEY' + ('|' + perso if perso else '') + ')', re.I)
    for root in (DATA, SEED, BRAND):
        for dp, dn, fn in os.walk(root):
            for f in fn:
                p = os.path.join(dp, f); rel = os.path.relpath(p, STAGE)
                if f.lower().endswith(('.png', '.jpg', '.jpeg', '.ico', '.bmp', '.pdf')) and sha256(p) in imgs: hits.append((rel, 'IMAGE PERSO')); continue
                if os.path.getsize(p) > 5_000_000: continue
                s = open(p, 'rb').read().decode('utf-8', 'ignore')
                for v in vals:
                    if v in s: hits.append((rel, 'SECRET (valeur connue)'))
                for m in pat.finditer(s):
                    if not rel.startswith(SECRET_OK): hits.append((rel, m.group(0)))
    return hits, len(vals)


def compile_iss(version, test=False, dl=True):
    os.makedirs(DIST, exist_ok=True)
    cmd = [ISCC, '/Q', '/DAppVer=' + version, '/DStage=' + STAGE, '/DJellyfin=' + JELLYFIN_DIR, '/DBrand=' + BRAND] + (['/DTestMode=1'] if test else []) + \
          ([] if dl else ['/DNoDl=1']) + \
          ['/O' + DIST, os.path.join(HERE, 'installer', 'SavTV.iss')]
    log(' '.join(cmd)); t = time.time()
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)
    out = os.path.join(DIST, 'SavTV-Setup-%s%s.exe' % (version, '-test' if test else ''))
    log('installeur', out, '%.0f Mo' % (os.path.getsize(out) / 1e6), '%.0fs' % (time.time() - t), 'sha256', sha256(out))
    return out


def main():
    a = argparse.ArgumentParser(); a.add_argument('--version', default=open(os.path.join(HERE, 'pc', 'version.txt')).read().strip())
    a.add_argument('--no-compile', action='store_true'); a.add_argument('--skip-runtime', action='store_true'); a.add_argument('--skip-stage', action='store_true')
    a.add_argument('--test', action='store_true'); a.add_argument('--no-dl', action='store_true', help='sans la chaîne de téléchargement')
    o = a.parse_args()
    if not o.skip_runtime: stage_runtime()
    dl = not o.no_dl and not o.test          # variante --test : sans droits admin, donc sans services
    if dl and not o.skip_runtime: stage_dl()
    if not o.skip_stage:
        stage_data(o.version); stage_brand()
        hits, nv = secret_scan()
        allowed = {tuple(x) for x in local_cfg().get('allowed', [])}
        bad = [h for h in hits if '\\tizen\\sdk\\' not in h[0] and h not in allowed]
        log('contrôle anti-secrets :', nv, 'valeurs connues vérifiées,', len(hits), 'motifs (dont tolérés : %d),' % (len(hits) - len(bad)), len(bad), 'problème(s)')
        if bad:
            for h in sorted(set(bad)): log('  !!', h[0], '->', h[1] if h[1].isupper() else h[1][:40])
            sys.exit('arrêt : secret ou donnée perso dans le paquet')
    if not o.no_compile: compile_iss(o.version, o.test, dl)


if __name__ == '__main__':
    main()
