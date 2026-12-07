"""Construit l'installeur Windows Sav TV : python build.py [--version 1.0.0] [--no-compile]
Étapes : runtime (Python embarqué + paquets, lanceurs, deno) -> copie filtrée de tv-relais / tv-iptv (sans secrets ni caches perso)
-> correctifs de portabilité (idempotents) -> contrôle anti-secrets -> ISCC (Inno Setup 6) -> dist/SavTV-Setup-<version>.exe."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache'); STAGE = os.path.join(HERE, 'build', 'stage'); RT = os.path.join(STAGE, 'runtime'); DATA = os.path.join(STAGE, 'data')
SEED = os.path.join(STAGE, 'seed'); DIST = os.path.join(HERE, 'dist')
SRC_RELAIS = os.environ.get('SAVTV_SRC_RELAIS', os.path.join(os.path.dirname(HERE), 'tv-relais'))
SRC_APP = os.environ.get('SAVTV_SRC_APP', os.path.join(os.path.dirname(HERE), 'tv-iptv'))
JELLYFIN_DIR = os.environ.get('SAVTV_JELLYFIN_DIR', os.path.join(CACHE, 'jellyfin'))       # dossier « jellyfin » du zip officiel Windows
DENO_EXE = os.environ.get('SAVTV_DENO_EXE', os.path.join(CACHE, 'deno.exe'))
ISCC = os.environ.get('SAVTV_ISCC', os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'InnoSetup6', 'ISCC.exe'))
PY_EMBED = 'python-3.12.10-embed-amd64.zip'
PACKAGES = ['yt-dlp[default]', 'yt-dlp-ejs', 'streamlink', 'pillow', 'websocket-client', 'requests']

# ---- relais : ce qui part chez les gens
RELAIS_SKIP_DIRS = {'out', 'imgcache', '__pycache__', '_srch_tmp', 'logs', '.cache', 'tests'}
RELAIS_SKIP_FILES = {'install_tv.py', 'tv_deploy.py', 'vol_watch.py', 'jf_ensure.py', 'jf_hooks.py'}          # outils propres au PC de Savinien
RELAIS_SKIP_RE = re.compile(r'(_wait\d*\.py|_hooks\.py|\.log|\.ts|\.bak.*|\.tmp|\.txt|\.csv|\.env|\.pem|\.key)$', re.I)
RELAIS_PRIVATE = {'jellyfin_key.json', 'a_voir.json', 'ytv_cache.json', 'yt_favs.json', 'vol_watch.json', 'tv_token.txt', 'tv_ip.txt', 'auto_return.txt',
                  'installed_at.txt', 'home_cache.json'}
RELAIS_CODE_DATA = {'chaines_base.json', 'ytv_jsc.js'}                      # données livrées avec le code (écrasées à chaque mise à jour)
RELAIS_SEED = {'chaines.json', 'epg.json', 'colors.json'}                  # caches publics : seulement à la 1re installation
APP_SKIP_DIRS = {'android', 'tests', '__pycache__', 'node_modules', '.git', '.buildResult', '.sign'}
APP_SKIP_RE = re.compile(r'(\.bak.*|\.tmp|\.wgt|\.py|\.md|signature\d*\.xml|author-signature\.xml|\.manifest\.tmp|\.log)$', re.I)

# ---- correctifs de portabilité appliqués à la copie (sans effet si le relais les a déjà)
PATCHES = []   # sources déjà nettoyées par tools/sync.py


def log(*a): print('[build]', *a, flush=True)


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
    subprocess.run([os.path.join(py, 'python.exe'), '-m', 'pip', 'install', '-q', '--disable-pip-version-check', '--no-warn-script-location'] + PACKAGES,
                   check=True, stdin=subprocess.DEVNULL)
    shutil.rmtree(os.path.join(py, 'Scripts'), ignore_errors=True)   # lanceurs pip liés au chemin de construction : on passe par python -m / bin\\
    for root, dirs, files in os.walk(py):                 # pas de caches compilés de la machine de construction
        for d in [d for d in dirs if d == '__pycache__']: shutil.rmtree(os.path.join(root, d), ignore_errors=True)
    b = os.path.join(RT, 'bin'); os.makedirs(b, exist_ok=True)
    for n in ('yt-dlp.exe', 'streamlink.exe'): copy_if_changed(os.path.join(HERE, 'launcher', 'launcher.exe'), os.path.join(b, n))
    copy_if_changed(DENO_EXE, os.path.join(b, 'deno.exe'))
    sv = os.path.join(RT, 'service'); os.makedirs(sv, exist_ok=True)
    for n in ('SavTV', 'SavTVJellyfin'):
        shutil.copy2(os.path.join(CACHE, 'WinSW.NET461.exe'), os.path.join(sv, n + '.exe'))
        shutil.copy2(os.path.join(HERE, 'service', n + '.xml'), os.path.join(sv, n + '.xml'))
    shutil.copy2(os.path.join(HERE, 'installer', 'savtv.ico'), os.path.join(RT, 'savtv.ico'))


def stage_data(version):
    for d in (DATA, SEED): shutil.rmtree(d, ignore_errors=True)
    # pc (service, page admin, extensions)
    copytree_filtered(os.path.join(HERE, 'pc'), os.path.join(DATA, 'pc'), {'__pycache__'}, lambda rel, f: not f.endswith(('.pyc', '.tmp')))
    open(os.path.join(DATA, 'pc', 'version.txt'), 'w').write(version + '\n')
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
    n = copytree_filtered(SRC_APP, os.path.join(DATA, 'tv-iptv'), APP_SKIP_DIRS, lambda rel, f: not APP_SKIP_RE.search(f))
    log('appli web', n, 'fichiers')
    # correctifs
    for fn, old, new, marker in PATCHES:
        p = os.path.join(DATA, 'tv-relais', fn); s = open(p, encoding='utf-8').read()
        if marker in s: log('correctif déjà présent :', marker); continue
        if s.count(old) != 1: sys.exit('correctif introuvable (le relais a changé) : %s / %r' % (fn, old[:60]))
        open(p, 'w', encoding='utf-8', newline='').write(s.replace(old, new)); log('correctif appliqué :', marker)
    r = subprocess.run([os.path.join(RT, 'python', 'python.exe'), '-c', 'import ast,sys,glob\nfor f in glob.glob(sys.argv[1]+"/*.py"): ast.parse(open(f,encoding="utf-8").read(), f)',
                        os.path.join(DATA, 'tv-relais')], capture_output=True, text=True)
    if r.returncode: sys.exit('relais : erreur de syntaxe après correctifs\n' + r.stderr)


def secret_values():
    """Valeurs sensibles connues sur la machine de construction (lues en mémoire, jamais affichées)."""
    vals = set()
    home = os.path.expanduser('~')
    for p in [os.path.join(SRC_RELAIS, 'jellyfin_key.json'), os.path.join(SRC_RELAIS, 'tv_token.txt')]:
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


def secret_scan():
    vals = secret_values(); hits = []
    pat = re.compile(os.environ.get('SAVTV_PERSO_RE') or r'-----BEGIN [A-Z ]*PRIVATE KEY', re.I)
    for root in (DATA, SEED):
        for dp, dn, fn in os.walk(root):
            for f in fn:
                p = os.path.join(dp, f)
                if os.path.getsize(p) > 5_000_000: continue
                s = open(p, 'rb').read().decode('utf-8', 'ignore')
                for v in vals:
                    if v in s: hits.append((os.path.relpath(p, STAGE), 'SECRET (valeur connue)'))
                for m in pat.finditer(s): hits.append((os.path.relpath(p, STAGE), m.group(0)))
    return hits, len(vals)


def compile_iss(version):
    os.makedirs(DIST, exist_ok=True)
    cmd = [ISCC, '/Q', '/DAppVer=' + version, '/DStage=' + STAGE, '/DJellyfin=' + JELLYFIN_DIR, '/O' + DIST, os.path.join(HERE, 'installer', 'SavTV.iss')]
    log(' '.join(cmd)); t = time.time()
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)
    out = os.path.join(DIST, 'SavTV-Setup-%s.exe' % version)
    log('installeur', out, '%.0f Mo' % (os.path.getsize(out) / 1e6), '%.0fs' % (time.time() - t), 'sha256', sha256(out))
    return out


def main():
    a = argparse.ArgumentParser(); a.add_argument('--version', default=open(os.path.join(HERE, 'pc', 'version.txt')).read().strip())
    a.add_argument('--no-compile', action='store_true'); a.add_argument('--skip-runtime', action='store_true'); o = a.parse_args()
    if not o.skip_runtime: stage_runtime()
    stage_data(o.version)
    hits, nv = secret_scan()
    allowed = set()
    bad = [h for h in hits if '\\tizen\\sdk\\' not in h[0] and h not in allowed and not (h[0].startswith('data\\tv-iptv\\') and h[1] == '')]
    log('contrôle anti-secrets :', nv, 'valeurs connues vérifiées,', len(hits), 'motifs (valeurs par défaut tolérées),', len(bad), 'problème(s)')
    if bad:
        for h in sorted(set(bad)): log('  !!', h[0], '->', h[1] if 'SECRET' in h[1] else h[1][:40])
        sys.exit('arrêt : secret ou donnée perso dans le paquet')
    if not o.no_compile: compile_iss(o.version)


if __name__ == '__main__':
    main()
