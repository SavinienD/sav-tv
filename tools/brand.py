"""Logo de Sav TV (photo de Savinien et Oriane, branding/logo_couple.png) décliné partout dans le dépôt.
Sans logo_couple.png, le logo neutre (écran + « Sav TV ») est utilisé.

python tools/brand.py            -> régénère toutes les icônes à partir de branding/logo_neutre.png et branding/banniere_neutre.png
python tools/brand.py --check    -> échoue si une image du dépôt n'est pas dans branding/images.json (liste des images vérifiées)
python tools/brand.py --approve <fichier>...   -> ajoute des images vérifiées à l'œil (décors, logos de chaînes...)

"""
import hashlib, json, os, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BR = os.path.join(REPO, 'branding')
LIST = os.path.join(BR, 'images.json')
BG = (14, 14, 20)
IMG_EXT = ('.png', '.jpg', '.jpeg', '.ico', '.bmp', '.gif', '.webp')
SKIP_DIRS = {'.git', 'dist', 'build', 'cache', 'node_modules', '__pycache__', 'branding_local', '_src'}

ANDROID_ICONS = {'mipmap-mdpi': 48, 'mipmap-hdpi': 72, 'mipmap-xhdpi': 96, 'mipmap-xxhdpi': 144, 'mipmap-xxxhdpi': 192}
ANDROID_BANNERS = {'drawable-xhdpi': (320, 180), 'drawable-xxhdpi': (480, 270), 'drawable-xxxhdpi': (640, 360)}


def sha(p):
    with open(p, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()


def generate():
    from PIL import Image
    couple = os.path.isfile(os.path.join(BR, 'logo_couple.png'))
    icon = Image.open(os.path.join(BR, 'logo_couple.png' if couple else 'logo_neutre.png')).convert('RGB')
    picto = icon if couple else Image.open(os.path.join(BR, 'picto_neutre.png')).convert('RGB')
    banner = Image.open(os.path.join(BR, 'banniere_couple.png' if couple else 'banniere_neutre.png')).convert('RGB')
    out = []

    def save(img, rel, **kw):
        p = os.path.join(REPO, rel)
        if not os.path.isdir(os.path.dirname(p)): return
        img.save(p, **kw); out.append(rel)

    def sq(n, src=icon): return src.resize((n, n), Image.LANCZOS)

    save(sq(512), 'app/icon.png', optimize=True)
    sp = Image.new('RGB', (640, 529), BG); sp.paste(sq(529), ((640 - 529) // 2, 0)); save(sp, 'app/assets/splash_logo.jpg', quality=92)
    save(sq(80), 'webos/icon.png', optimize=True); save(sq(130), 'webos/largeIcon.png', optimize=True)
    for flavor in ('main', 'public'):
        res = 'android/app/src/%s/res/' % flavor
        for d, n in ANDROID_ICONS.items(): save(sq(n), res + d + '/ic_launcher.png', optimize=True)
        for d, wh in ANDROID_BANNERS.items(): save(banner.resize(wh, Image.LANCZOS), res + d + '/banner.png', optimize=True)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    for rel in ('installer/installer/savtv.ico', 'installer/pc/admin/favicon.ico'):
        save(sq(256, picto), rel, sizes=sizes)
    side = Image.new('RGB', (164, 314), BG); side.paste(sq(140), (12, 87)); save(side, 'installer/installer/wizard_side.bmp')
    save(sq(58), 'installer/installer/wizard_small.bmp')
    save(sq(512), 'installer/pc/admin/logo.png', optimize=True); save(sq(256), 'installer/pc/admin/logo256.png', optimize=True)
    save(sq(512), 'tvsetup/savtv_tvsetup/assets/icon.png', optimize=True)
    return out


def all_images():
    for dp, dns, fns in os.walk(REPO):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fns:
            if f.lower().endswith(IMG_EXT):
                yield os.path.relpath(os.path.join(dp, f), REPO).replace('\\', '/')


def load():
    try:
        with open(LIST, encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return {}


def store(d):
    with open(LIST, 'w', encoding='utf-8', newline='\n') as f: json.dump(dict(sorted(d.items())), f, indent=1)


def check():
    ok = set(load().values()); bad = [r for r in all_images() if sha(os.path.join(REPO, r)) not in ok]
    for r in bad: print('IMAGE NON VÉRIFIÉE', r)
    return bad


def main(a):
    if a[:1] == ['--check']: sys.exit(1 if check() else 0)
    d = load()
    if a[:1] == ['--approve']:
        for r in a[1:]: d[r.replace('\\', '/')] = sha(os.path.join(REPO, r))
        store(d); return
    for r in generate(): d[r] = sha(os.path.join(REPO, r))
    for r in ('branding/logo_neutre.png', 'branding/picto_neutre.png', 'branding/banniere_neutre.png', 'branding/logo_couple.png', 'branding/banniere_couple.png'):
        if os.path.isfile(os.path.join(REPO, r)): d[r] = sha(os.path.join(REPO, r))
    present = set(all_images()); store({k: v for k, v in d.items() if k in present})


if __name__ == '__main__':
    main(sys.argv[1:])
