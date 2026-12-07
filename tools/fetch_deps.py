"""Télécharge ce que l'installeur embarque (pas versionné) dans installer/cache.

python tools/fetch_deps.py [--dest installer/cache]
"""
import argparse, hashlib, io, os, re, shutil, sys, time, urllib.request, zipfile

PINNED = [
    ('python-3.12.10-embed-amd64.zip', 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip',
     '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3'),
    ('WinSW.NET461.exe', 'https://github.com/winsw/winsw/releases/download/v2.12.0/WinSW.NET461.exe',
     'b5066b7bbdfba1293e5d15cda3caaea88fbeab35bd5b38c41c913d492aadfc4f'),
    ('get-pip.py', 'https://bootstrap.pypa.io/get-pip.py', None),
]
ADB = 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip'
DENO = 'https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip'
JELLYFIN = 'https://repo.jellyfin.org/files/server/windows/latest-stable/amd64/'


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'savtv-build'}), timeout=300) as r: return r.read()
        except Exception as e:
            if i == tries - 1: raise
            print('nouvel essai', url, e); time.sleep(5 * (i + 1))


def fetch_adb(dest):
    """adb.exe + DLL de platform-tools (Google) pour installer l'APK sur les télés Android."""
    os.makedirs(dest, exist_ok=True)
    if not os.path.exists(os.path.join(dest, 'adb.exe')):
        with zipfile.ZipFile(io.BytesIO(get(ADB))) as z:
            for n in ('adb.exe', 'AdbWinApi.dll', 'AdbWinUsbApi.dll', 'NOTICE.txt', 'source.properties'):
                try: open(os.path.join(dest, n), 'wb').write(z.read('platform-tools/' + n))
                except KeyError: pass
    print('adb', os.path.getsize(os.path.join(dest, 'adb.exe')))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dest', default=os.path.join('installer', 'cache')); ap.add_argument('--adb')
    a = ap.parse_args()
    if a.adb: fetch_adb(a.adb); return
    os.makedirs(a.dest, exist_ok=True)
    for name, url, sha in PINNED:
        p = os.path.join(a.dest, name)
        if not os.path.exists(p):
            open(p, 'wb').write(get(url))
        h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
        if sha and h != sha: sys.exit('somme incorrecte : %s' % name)
        print(name, h[:16])
    deno = os.path.join(a.dest, 'deno.exe')
    if not os.path.exists(deno):
        with zipfile.ZipFile(io.BytesIO(get(DENO))) as z: open(deno, 'wb').write(z.read('deno.exe'))
    print('deno.exe', os.path.getsize(deno))
    jf = os.path.join(a.dest, 'jellyfin')
    if not os.path.isdir(jf):
        idx = get(JELLYFIN).decode('utf-8', 'replace')
        name = sorted(set(re.findall(r'jellyfin_[\d.]+-amd64\.zip', idx)))[-1]
        print('jellyfin', name)
        tmp = jf + '.tmp'; shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(io.BytesIO(get(JELLYFIN + name))) as z: z.extractall(tmp)
        top = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        src = os.path.join(tmp, top[0]) if len(top) == 1 and not os.path.exists(os.path.join(tmp, 'jellyfin.exe')) else tmp
        shutil.move(src, jf); shutil.rmtree(tmp, ignore_errors=True)
    if not os.path.exists(os.path.join(jf, 'jellyfin.exe')): sys.exit('jellyfin.exe introuvable')
    print('jellyfin ok')


if __name__ == '__main__':
    main()
