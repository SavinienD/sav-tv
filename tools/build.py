"""Construit les paquets de Sav TV dans dist/ à partir de VERSION.

python tools/build.py [--web] [--wgt] [--ipk] [--update] [--sums]   (sans option : tout sauf l'APK et l'installeur)
Le .wgt sort non signé : l'appli PC le signe sur place avant de l'installer (certificat local).
"""
import argparse, gzip, hashlib, io, json, os, re, shutil, sys, tarfile, time, zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(REPO, 'dist')
APP = os.path.join(REPO, 'app')
APP_ID = 'fr.savinien.savtv'


def version():
    return open(os.path.join(REPO, 'VERSION'), encoding='utf-8').read().strip()


def app_files():
    out = []
    for dp, dns, fns in os.walk(APP):
        dns[:] = [d for d in dns if not d.startswith(('.', '__'))]
        for f in fns:
            rel = os.path.relpath(os.path.join(dp, f), APP).replace('\\', '/')
            if not f.startswith('.'): out.append(rel)
    return sorted(out)


def build_web(v):
    p = os.path.join(DIST, 'SavTV-web-%s.zip' % v)
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in app_files():
            if rel == 'config.xml': continue
            z.write(os.path.join(APP, rel), rel)
    return p


def build_wgt(v):
    p = os.path.join(DIST, 'SavTV-tizen-%s.wgt' % v)
    cfg = open(os.path.join(APP, 'config.xml'), encoding='utf-8').read()
    cfg = re.sub(r'(<widget\b[^>]*\bversion=")[^"]*"', r'\g<1>%s"' % v, cfg, count=1)
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in app_files():
            if rel == 'config.xml': z.writestr('config.xml', cfg)
            else: z.write(os.path.join(APP, rel), rel)
    return p


def _tar_gz(entries, mtime):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w', format=tarfile.GNU_FORMAT) as t:
        for name, data, mode in entries:
            ti = tarfile.TarInfo(name); ti.mtime = mtime; ti.uname = ti.gname = 'root'
            if data is None: ti.type = tarfile.DIRTYPE; ti.mode = 0o755; t.addfile(ti)
            else: ti.size = len(data); ti.mode = mode; t.addfile(ti, io.BytesIO(data))
    return gzip.compress(raw.getvalue(), mtime=mtime)


def _ar(members, mtime):
    out = bytearray(b'!<arch>\n')
    for name, data in members:
        h = '%-16s%-12d%-6d%-6d%-8s%-10d`\n' % (name, mtime, 0, 0, '100644', len(data))
        out += h.encode('ascii') + data
        if len(data) % 2: out += b'\n'
    return bytes(out)


def build_ipk(v):
    mtime = int(time.time())
    info = json.load(open(os.path.join(REPO, 'webos', 'appinfo.json'), encoding='utf-8'))
    info['version'] = v
    base = 'usr/palm/applications/%s/' % APP_ID
    dirs, entries, size = set(), [], 0

    def add_dir(path):
        parts = path.strip('/').split('/')
        for i in range(1, len(parts) + 1):
            d = '/'.join(parts[:i]) + '/'
            if d not in dirs: dirs.add(d); entries.append((d.rstrip('/'), None, 0o755))

    def add(path, data):
        nonlocal size
        add_dir(os.path.dirname(path)); entries.append((path, data, 0o644)); size += len(data)

    for rel in app_files():
        if rel == 'config.xml': continue
        add(base + rel, open(os.path.join(APP, rel), 'rb').read())
    for n in ('icon.png', 'largeIcon.png'):
        add(base + 'webos_' + n, open(os.path.join(REPO, 'webos', n), 'rb').read())
    add(base + 'appinfo.json', json.dumps(info, indent=2, ensure_ascii=False).encode('utf-8'))
    pkg = {'id': APP_ID, 'version': v, 'app': APP_ID}
    add('usr/palm/packages/%s/packageinfo.json' % APP_ID, json.dumps(pkg, indent=2).encode('utf-8'))
    control = ('Package: %s\nVersion: %s\nSection: misc\nPriority: optional\nArchitecture: all\nInstalled-Size: %d\n'
               'Maintainer: Sav TV\nDescription: Sav TV\nwebOS-Package-Format-Version: 2\nwebOS-Packager-Version: 2.0.0\n') % (APP_ID, v, size)
    ctl = _tar_gz([('control', control.encode('ascii'), 0o644)], mtime)
    data = _tar_gz(entries, mtime)
    p = os.path.join(DIST, '%s_%s_all.ipk' % (APP_ID, v))
    open(p, 'wb').write(_ar([('debian-binary', b'2.0\n'), ('control.tar.gz', ctl), ('data.tar.gz', data)], mtime))
    final = os.path.join(DIST, 'SavTV-webos-%s.ipk' % v)
    os.replace(p, final)
    return final


def _walk(src, skip_dirs=('__pycache__', 'tests', 'build', 'dist', 'cache'), skip=lambda f: False):
    for dp, dns, fns in os.walk(src):
        dns[:] = sorted(d for d in dns if d not in skip_dirs and not d.startswith('.'))
        for f in sorted(fns):
            if f.endswith('.pyc') or f.startswith('test_') or skip(f): continue
            full = os.path.join(dp, f)
            yield os.path.relpath(full, src).replace('\\', '/'), full


def runtime_id():
    p = os.path.join(REPO, 'installer', 'RUNTIME')
    return open(p, encoding='utf-8').read().strip() if os.path.exists(p) else 'R1'


PC_PKGS = ('savtv_update', 'savtv_tvsetup', 'plugins', 'admin')


def pc_files():
    r"""pc\ installé : celui de l'installeur, plus les paquets du dépôt (mise à jour, télés, extensions)."""
    out = {}
    if os.path.isdir(os.path.join(REPO, 'installer', 'pc')):
        for rel, full in _walk(os.path.join(REPO, 'installer', 'pc'), skip=lambda f: f in ('version.txt', 'runtime.txt')): out[rel] = full
    for pkg in PC_PKGS:
        if os.path.isdir(os.path.join(REPO, 'pc', pkg)):
            for rel, full in _walk(os.path.join(REPO, 'pc', pkg)): out[pkg + '/' + rel] = full
    tv = os.path.join(REPO, 'tvsetup')
    for sub in ('savtv_tvsetup', 'tools'):   # même place que l'installeur : pc\tvdeploy ; tools/adb téléchargé au build
        if os.path.isdir(os.path.join(tv, sub)):
            for rel, full in _walk(os.path.join(tv, sub), skip_dirs=('__pycache__', 'tests', 'build', 'dist')): out['tvdeploy/' + sub + '/' + rel] = full
    return out


def stage_pc(v):
    """Complète installer/pc avant la construction de l'installeur."""
    dst = os.path.join(REPO, 'installer', 'pc')
    for rel, full in pc_files().items():
        if rel.startswith('tvdeploy/'): continue   # l'installeur le prend dans SAVTV_SRC_TVSETUP
        d = os.path.join(dst, rel)
        if os.path.abspath(d) != os.path.abspath(full):
            os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(full, d)
    open(os.path.join(dst, 'runtime.txt'), 'w', encoding='utf-8').write(runtime_id() + '\n')
    open(os.path.join(dst, 'version.txt'), 'w', encoding='utf-8').write(v + '\n')
    return dst


def build_update(v):
    r"""Paquet lu par l'appli PC pour se mettre à jour, à la forme de C:\ProgramData\SavTV : pc, tv-iptv, tv-relais."""
    p = os.path.join(DIST, 'SavTV-update-%s.zip' % v)
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel, full in sorted(pc_files().items()): z.write(full, 'pc/' + rel)
        z.writestr('pc/version.txt', v + '\n')
        z.writestr('pc/runtime.txt', runtime_id() + '\n')
        for rel in app_files():
            if rel == 'config.xml':
                cfg = open(os.path.join(APP, rel), encoding='utf-8').read()
                z.writestr('tv-iptv/config.xml', re.sub(r'(<widget\b[^>]*\bversion=")[^"]*"', r'\g<1>%s"' % v, cfg, count=1))
            else: z.write(os.path.join(APP, rel), 'tv-iptv/' + rel)
        for rel, full in _walk(os.path.join(REPO, 'server'), skip_dirs=('__pycache__', 'seed', 'tests')): z.write(full, 'tv-relais/' + rel)
    return p


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def write_sums(v):
    names = sorted(f for f in os.listdir(DIST) if v in f and not f.endswith(('.txt', '.json')))
    sums = {n: sha256(os.path.join(DIST, n)) for n in names}
    with open(os.path.join(DIST, 'SHA256SUMS.txt'), 'w', encoding='utf-8', newline='\n') as f:
        for n in names: f.write('%s  %s\n' % (sums[n], n))
    man = {'version': v, 'files': {n: {'sha256': sums[n], 'size': os.path.getsize(os.path.join(DIST, n))} for n in names}}
    json.dump(man, open(os.path.join(DIST, 'manifest.json'), 'w', encoding='utf-8'), indent=2)
    return sums


def main():
    ap = argparse.ArgumentParser()
    for o in ('web', 'wgt', 'ipk', 'update', 'sums', 'stage_pc'): ap.add_argument('--' + o.replace('_', '-'), action='store_true')
    a = ap.parse_args()
    every = not (a.web or a.wgt or a.ipk or a.update or a.sums or a.stage_pc)
    v = version(); os.makedirs(DIST, exist_ok=True)
    if a.web or every: print(build_web(v))
    if a.wgt or every: print(build_wgt(v))
    if a.ipk or every: print(build_ipk(v))
    if a.update or every: print(build_update(v))
    if a.stage_pc: print(stage_pc(v))
    if a.sums or every:
        for n, h in write_sums(v).items(): print(h, n)


if __name__ == '__main__':
    main()
