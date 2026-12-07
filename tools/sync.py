"""Copie l'appli télé et le serveur depuis les dossiers de travail vers le dépôt, en retirant ce qui est propre à un poste.

python tools/sync.py --app <dossier appli> --server <dossier relais> [--check]
Les chemins peuvent aussi venir de tools/sync.local.json (non versionné) : {"app": "...", "server": "..."}.
Échoue si un motif interdit (chemin perso, IP locale, identifiant d'appareil) reste dans les fichiers copiés.
"""
import argparse, fnmatch, json, os, re, shutil, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand  # noqa: E402

APP_FILES = ['index.html', 'config.xml', 'icon.png', '*.js', '*.css', 'assets/*']
APP_SKIP = ['*.bak*', '*.tmp', 'author-signature.xml', 'signature*.xml', 'deploy_oracle.py', 'assets/logo_source.png']
SERVER_FILES = ['*.py', 'chaines_base.json', 'ytv_jsc.js', 'pc/*.html', 'pc/*.js', 'pc/*.css', 'pc/*.png', 'pc/*.svg']
SERVER_SKIP = ['install_tv.py', 'tv_deploy.py', 'vol_watch.py', 'jf_ensure.py', 'jf_hooks.py', '*_wait.py', '*_wait[0-9].py']
SERVER_SEED = ['chaines.json', 'epg.json', 'colors.json']   # caches publics posés à la 1re installation
INSTALLER_FILES = ['build.py', 'RUNTIME', 'installer/*', 'launcher/launcher.c', 'launcher/launcher.exe', 'service/*', 'pc/**', 'tools/**']
INSTALLER_SKIP = ['pc/version.txt', 'pc/runtime.txt', '*.log', '*.obj', 'launcher/*.obj']
ANDROID_FILES = ['build.gradle', 'settings.gradle', 'gradle.properties', 'gradlew', 'gradlew.bat', 'build.ps1',
                 'gradle/wrapper/*', 'app/build.gradle', 'app/lint.xml', 'app/src/**']

# (motif de fichier, regex, remplacement) ; chaque règle doit servir au moins une fois sinon avertissement
RULES = [
    ('app/*', r"'http://192\.168\.\d+\.\d+:8899/'", "'http://__SAVTV_SERVER__/'"),
    ('server/*.py', r"r'[A-Za-z]:\\Users\\[^']*?\\([\w-]+)\.(?:exe|EXE)'", r"'\1'"),
    ('server/*.py', r"r'[A-Za-z]:\\Users\\[^']*?\\prime-auto'", "os.environ.get('SAVTV_WIDGET', '')"),
    ('server/relay.py', r"os\.environ\.get\('SAVTV_HOST', '192\.168\.\d+\.\d+'\)", "os.environ.get('SAVTV_HOST', '127.0.0.1')"),
    ('server/relay.py', r"'192\.168\.\d+\.\d+'", "''"),
    ('server/*.py', r"'[0-9a-fA-F]{2}(?:[-:][0-9a-fA-F]{2}){5}'", "''"),
    ('server/relay.py', r"ST_DEV = '[0-9a-f-]+'", "ST_DEV = os.environ.get('SAVTV_ST_DEVICE', '')"),
    ('server/relay.py', r"'import sys,json;sys\.path\.insert\(0,r\"[^\"]+\"\);", "'import os,sys,json;sys.path.insert(0,os.environ.get(\"SAVTV_WIDGET\",\"\"));"),
    ('server/relay.py', r"\(relais TV perso; contact \w+\)", "(relais Sav TV)"),
    ('android/app/build.gradle', r'"DEFAULT_SERVER", "\\"192\.168\.\d+\.\d+:\d+\\""', '"DEFAULT_SERVER", "\\"\\""'),
    ('android/app/build.gradle', r'versionCode (\d+)', r"versionCode((project.findProperty('savtvVersionCode') ?: '\1') as int)"),
    ('android/app/build.gradle', r'versionName ("[^"]+")', r"versionName(project.findProperty('savtvVersion') ?: \1)"),
    ('android/**', r'192\.168\.\d+\.\d+', '192.168.1.20'),
    ('android/build.ps1', r'[A-Za-z]:\\Users\\[^\\]+\\[\w.-]+\\android\\build\.ps1', r'android\\build.ps1'),
    ('pc/savtv_tvsetup/common.py', r'os\.environ\.get\("SAVTV_WEBAPP_SRC", r"[^"]*"\)', 'os.environ.get("SAVTV_WEBAPP_SRC", "")'),
    ('installer/build.py', r'(?s)\nPATCHES = \[\n.*?\n\]\n', '\nPATCHES = []   # sources déjà nettoyées par tools/sync.py\n'),
    ('installer/build.py', r'(?s)    allowed = \{.*?\}\n(?=    bad)', '    allowed = set()\n'),
    ('installer/build.py', r"pat = re\.compile\(r'\(C:.*?, re\.I\)\n", "pat = re.compile(os.environ.get('SAVTV_PERSO_RE') or r'-----BEGIN [A-Z ]*PRIVATE KEY', re.I)\n"),
]

FORBIDDEN = [
    (r'[A-Za-z]:\\\\?Users\\\\?(?!Public)\w+', 'chemin perso'),
    (r'/Users/[a-z][\w.-]*/|/home/[a-z][\w.-]*/', 'chemin perso'),
    (r'192\.168\.(?!1\.20\b)\d+\.\d+', 'IP locale'),
    (r'\b10\.0\.0\.\d+\b', 'IP locale'),
    (r'2a93d699|SHCEPN4F3M4BM|7c-64-56-57|3C:C5:DD', 'identifiant d\'appareil'),
    (r'ocid1\.\w+', 'identifiant Oracle'),
    (r'TP-Link_\w+|75962395', 'Wi-Fi'),
    (r'(?i)gmail\.com|outlook\.(?:fr|com)', 'adresse mail'),
    (r'(?i)\b(?:ghp|gho|github_pat|glpat|xox[bap])_[A-Za-z0-9_]{10,}', 'jeton'),
    (r'(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----', 'clé privée'),
]
TEXT_EXT = ('.py', '.js', '.html', '.css', '.json', '.xml', '.md', '.txt', '.gradle', '.properties', '.ps1', '.bat', '.java', '.yml', '.yaml', '.iss', '.nsi', '.cfg', '.toml', '')


def match(rel, pats):
    rel = rel.replace('\\', '/')
    for p in pats:
        if p.endswith('/**'):
            if rel.startswith(p[:-3] + '/'): return True
        elif fnmatch.fnmatchcase(rel, p) and ('/' in p or '/' not in rel): return True
    return False


def collect(src, keep, skip=()):
    out = []
    for dp, dns, fns in os.walk(src):
        dns[:] = [d for d in dns if d not in ('__pycache__', 'tests', 'out', 'imgcache', 'build', '.gradle', '.git')]
        for f in fns:
            rel = os.path.relpath(os.path.join(dp, f), src).replace('\\', '/')
            if match(rel, keep) and not match(rel, skip): out.append(rel)
    return sorted(out)


def copy_tree(src, dst_name, keep, skip=()):
    dst = os.path.join(REPO, dst_name)
    if os.path.isdir(dst): shutil.rmtree(dst)
    files = collect(src, keep, skip)
    for rel in files:
        d = os.path.join(dst, rel); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(os.path.join(src, rel), d)
    return [dst_name + '/' + r for r in files]


def apply_rules(files):
    used = [0] * len(RULES)
    for rel in files:
        if not rel.endswith(TEXT_EXT) or os.path.splitext(rel)[1] == '' and not rel.endswith('gradlew'): continue
        p = os.path.join(REPO, rel)
        try: txt = open(p, encoding='utf-8').read()
        except UnicodeDecodeError: continue
        new = txt
        for i, (glob, rx, rep) in enumerate(RULES):
            if match(rel, [glob]):
                new, n = re.subn(rx, rep, new); used[i] += n
        if new != txt:
            with open(p, 'w', encoding='utf-8', newline='') as f: f.write(new)
    for i, n in enumerate(used):
        if not n: print('règle inutilisée :', RULES[i][0], RULES[i][1])


def scan(paths=None):
    bad = []
    for dp, dns, fns in os.walk(REPO):
        dns[:] = [d for d in dns if d not in ('.git', 'dist', 'node_modules', '__pycache__', '.gradle', 'build')]
        for f in fns:
            p = os.path.join(dp, f); rel = os.path.relpath(p, REPO).replace('\\', '/')
            if rel == 'tools/sync.py' or rel.endswith('.local.json'): continue
            if not f.endswith(TEXT_EXT) or os.path.getsize(p) > 2_000_000: continue
            try: txt = open(p, encoding='utf-8').read()
            except UnicodeDecodeError: continue
            for rx, why in FORBIDDEN:
                for m in re.finditer(rx, txt):
                    ln = txt.count('\n', 0, m.start()) + 1
                    bad.append('%s:%d %s (%s)' % (rel, ln, why, m.group(0)[:12] + '…'))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--app'); ap.add_argument('--server'); ap.add_argument('--installer'); ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not a.check:
        loc = os.path.join(REPO, 'tools', 'sync.local.json')
        cfg = json.load(open(loc, encoding='utf-8')) if os.path.exists(loc) else {}
        app, server, inst = a.app or cfg.get('app'), a.server or cfg.get('server'), a.installer or cfg.get('installer')
        if not (app and server): sys.exit('indiquer --app et --server (ou tools/sync.local.json)')
        files = copy_tree(app, 'app', APP_FILES, APP_SKIP)
        files += copy_tree(server, 'server', SERVER_FILES, SERVER_SKIP)
        os.makedirs(os.path.join(REPO, 'server', 'seed'), exist_ok=True)
        for f in SERVER_SEED:
            if os.path.exists(os.path.join(server, f)):
                shutil.copy2(os.path.join(server, f), os.path.join(REPO, 'server', 'seed', f)); files.append('server/seed/' + f)
        if os.path.isdir(os.path.join(app, 'android')):
            files += copy_tree(os.path.join(app, 'android'), 'android', ANDROID_FILES)
        if inst and os.path.isdir(inst):
            files += copy_tree(inst, 'installer', INSTALLER_FILES, INSTALLER_SKIP)
        tvs = cfg.get('tvsetup')
        if tvs and os.path.isdir(os.path.join(tvs, 'savtv_tvsetup')):
            files += copy_tree(os.path.join(tvs, 'savtv_tvsetup'), 'pc/savtv_tvsetup', ['**'.replace('**', '*'), '*/*', '*/*/*'], ['*.pyc'])
        apply_rules(files)
        brand.main([])
        print(len(files), 'fichiers copiés, icônes neutres régénérées')
    bad = scan() + ['image non vérifiée : ' + r for r in brand.check()]
    for b in bad: print('INTERDIT', b)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
