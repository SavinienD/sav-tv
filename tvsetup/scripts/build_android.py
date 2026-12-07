r"""Prépare l'APK Android de Sav TV pour l'installeur : build/SavTV_<version>.apk + SHA-256 + infos JSON.

Usage :
    python scripts/build_android.py            # copie l'APK le plus récent de tv-iptv/android
    python scripts/build_android.py --rebuild  # relance d'abord tv-iptv/android/build.ps1 (Gradle)
    python scripts/build_android.py --apk C:\chemin\app.apk
    python scripts/build_android.py --images   # redessine aussi les schémas guides/img/android_*.png
L'APK choisi est celui qui a le plus grand versionCode (lu dans le manifeste, pas dans le nom).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from savtv_tvsetup.common import ANDROID_PACKAGE, BUILD_DIR, WEBAPP_SRC  # noqa: E402
from savtv_tvsetup.android.apk import apk_info  # noqa: E402


def newest_source_apk() -> Path:
    best = None
    for p in (WEBAPP_SRC / "android").glob("SavTV-androidtv-public-*.apk"):   # jamais le flavor « perso »
        info = apk_info(p)
        if info.get("package") != ANDROID_PACKAGE:
            continue
        key = (info.get("versionCode") or 0, p.stat().st_mtime)
        if best is None or key > best[0]:
            best = (key, p)
    if not best:
        raise SystemExit(f"aucun APK {ANDROID_PACKAGE} dans {WEBAPP_SRC / 'android'}")
    return best[1]


def rebuild() -> None:
    ps1 = WEBAPP_SRC / "android" / "build.ps1"
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)],
                       stdin=subprocess.DEVNULL, timeout=1800)
    if r.returncode:
        raise SystemExit(f"build.ps1 a échoué ({r.returncode})")


# --------------------------------------------------------------------------- schémas du guide (PIL)

def guide_images(out_dir: Path) -> list:
    """Dessine les schémas de guides/img (android_*.png, firetv_*.png) : maquettes simples d'écrans de télé."""
    from PIL import Image, ImageDraw, ImageFont

    W, H = 1280, 720
    BG, PANEL, FG, MUTED, ACC, HIL = (18, 20, 28), (38, 42, 56), (240, 240, 245), (160, 164, 180), (255, 196, 0), (66, 133, 244)

    def font(size, bold=False):
        for name in (("segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default()

    def frame(title):
        im = Image.new("RGB", (W, H), (60, 60, 66))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((30, 20, W - 30, H - 60), 18, fill=(10, 10, 12))          # cadre de la télé
        d.rectangle((50, 40, W - 50, H - 80), fill=BG)                               # écran
        d.rectangle((W // 2 - 80, H - 60, W // 2 + 80, H - 40), fill=(40, 40, 44))  # pied
        d.text((70, 52), title, font=font(30, True), fill=ACC)
        return im, d

    def menu(d, x, y, items, sel=None, w=360, title=None, n=None):
        if n:
            badge(d, x, y - 52, n)
        if title:
            d.text((x + (50 if n else 0), y - 46), title, font=font(24, True), fill=MUTED)
        for i, it in enumerate(items):
            box = (x, y + i * 56, x + w, y + i * 56 + 48)
            d.rounded_rectangle(box, 10, fill=(HIL if i == sel else PANEL))
            d.text((x + 16, y + i * 56 + 9), it, font=font(22, i == sel), fill=FG)

    def arrow(d, x1, y1, x2, y2):
        d.line((x1, y1, x2, y2), fill=ACC, width=6)
        d.polygon([(x2, y2), (x2 - 16, y2 - 11), (x2 - 16, y2 + 11)], fill=ACC)

    def badge(d, x, y, n):
        d.ellipse((x, y, x + 40, y + 40), fill=ACC)
        d.text((x + 20, y + 20), str(n), font=font(24, True), fill=(0, 0, 0), anchor="mm")

    out_dir.mkdir(parents=True, exist_ok=True)
    made = []

    # 1. Options pour les développeurs (Android TV / Google TV)
    im, d = frame("Android TV / Google TV : devenir développeur")
    menu(d, 80, 170, ["Réseau et Internet", "Comptes", "Système", "Affichage et son"], sel=2, w=300, title="Paramètres", n=1)
    arrow(d, 390, 310, 450, 310)
    menu(d, 470, 170, ["Date et heure", "Langue", "À propos", "Options pour les développeurs"], sel=2, w=360, title="Système", n=2)
    arrow(d, 840, 310, 900, 310)
    menu(d, 920, 170, ["Modèle", "Version d'Android", "Build"], sel=2, w=300, title="À propos", n=3)
    d.text((920, 350), "OK  x 7", font=font(40, True), fill=ACC)
    d.text((920, 400), "« Vous êtes maintenant\n  un développeur »", font=font(20), fill=FG)
    badge(d, 70, 470, 4)
    d.text((120, 470), "Puis : Système > Options pour les développeurs", font=font(24, True), fill=FG)
    d.rounded_rectangle((120, 520, 700, 572), 10, fill=HIL)
    d.text((136, 530), "Débogage USB", font=font(24, True), fill=FG)
    d.rounded_rectangle((610, 532, 680, 560), 14, fill=(52, 199, 89))
    d.ellipse((648, 534, 674, 558), fill=FG)
    d.text((720, 530), "ACTIVÉ", font=font(24, True), fill=(52, 199, 89))
    d.text((120, 590), "Si « Débogage sans fil » existe aussi : activez-le (le PC vous guidera).", font=font(20), fill=MUTED)
    p = out_dir / "android_options_dev.png"; im.save(p); made.append(p)

    # 2. Fenêtre « Autoriser le débogage USB ? »
    im, d = frame("La fenêtre à accepter sur la télé")
    d.rounded_rectangle((290, 150, 990, 560), 16, fill=PANEL)
    d.text((330, 180), "Autoriser le débogage USB ?", font=font(32, True), fill=FG)
    d.text((330, 240), "Empreinte de la clé RSA de l'ordinateur :\nA1:B2:C3:...  (une suite de lettres et de chiffres)", font=font(20), fill=MUTED)
    d.rounded_rectangle((330, 330, 366, 366), 6, outline=ACC, width=4)
    d.line((338, 348, 348, 358, 360, 336), fill=ACC, width=5)
    d.text((385, 332), "Toujours autoriser depuis cet ordinateur", font=font(24, True), fill=FG)
    d.rounded_rectangle((700, 450, 950, 510), 10, fill=HIL)
    d.text((825, 480), "OK", font=font(28, True), fill=FG, anchor="mm")
    d.text((420, 480), "Annuler", font=font(24), fill=MUTED, anchor="mm")
    badge(d, 270, 330, 1)
    badge(d, 955, 440, 2)
    d.text((290, 590), "1. Cochez la case   2. Choisissez OK", font=font(26, True), fill=ACC)
    p = out_dir / "android_autoriser.png"; im.save(p); made.append(p)

    # 3. Débogage sans fil : code d'association
    im, d = frame("Débogage sans fil : le code à recopier sur le PC")
    menu(d, 80, 170, ["Débogage sans fil   ACTIVÉ", "Adresse IP et port : 192.168.1.50:41235",
                      "Associer l'appareil avec un code d'association"], sel=2, w=560, title="Débogage sans fil")
    d.rounded_rectangle((680, 150, 1210, 520), 16, fill=PANEL)
    d.text((710, 175), "Associer à l'appareil", font=font(28, True), fill=FG)
    d.text((710, 230), "Code d'association Wi-Fi", font=font(20), fill=MUTED)
    d.text((710, 262), "482913", font=font(64, True), fill=ACC)
    d.text((710, 360), "Adresse IP et port", font=font(20), fill=MUTED)
    d.text((710, 392), "192.168.1.50:37123", font=font(30, True), fill=FG)
    d.text((80, 400), "Le PC trouve souvent l'adresse tout seul.\nSinon, recopiez le code ET l'adresse\nde la fenêtre (ex. 482913 192.168.1.50:37123).",
           font=font(22), fill=FG)
    d.text((80, 560), "Exemple : les chiffres changent à chaque fois.", font=font(20), fill=MUTED)
    p = out_dir / "android_sans_fil.png"; im.save(p); made.append(p)

    # 4. Fire TV
    im, d = frame("Fire TV : devenir développeur")
    menu(d, 80, 170, ["Réseau", "Applications", "Ma Fire TV", "Accessibilité"], sel=2, w=300, title="Paramètres", n=1)
    arrow(d, 390, 310, 450, 310)
    menu(d, 470, 170, ["À propos", "Options pour les développeurs", "Redémarrer"], sel=0, w=360, title="Ma Fire TV", n=2)
    arrow(d, 840, 194, 900, 194)
    menu(d, 920, 170, ["Fire TV Stick 4K", "Stockage", "Réseau"], sel=0, w=280, title="À propos", n=3)
    d.text((920, 350), "OK  x 7 sur le nom", font=font(30, True), fill=ACC)
    badge(d, 70, 450, 4)
    d.text((120, 450), "Retour > Options pour les développeurs :", font=font(24, True), fill=FG)
    for i, lab in enumerate(["Débogage ADB", "Applications de sources inconnues"]):
        y = 500 + i * 60
        d.rounded_rectangle((120, y, 700, y + 50), 10, fill=HIL)
        d.text((136, y + 10), lab, font=font(24, True), fill=FG)
        d.text((720, y + 10), "ACTIVÉ", font=font(24, True), fill=(52, 199, 89))
    p = out_dir / "firetv_options_dev.png"; im.save(p); made.append(p)

    # 5. Play Protect
    im, d = frame("Si la télé affiche « Play Protect »")
    d.rounded_rectangle((290, 150, 990, 560), 16, fill=PANEL)
    d.text((330, 180), "Bloquée par Play Protect", font=font(32, True), fill=FG)
    d.text((330, 240), "Le développeur de cette appli n'est pas reconnu…", font=font(22), fill=MUTED)
    d.text((330, 330), "Plus de détails  ▼", font=font(24), fill=FG)
    d.rounded_rectangle((330, 400, 700, 456), 10, fill=HIL)
    d.text((515, 428), "Installer quand même", font=font(24, True), fill=FG, anchor="mm")
    d.text((850, 428), "OK", font=font(24), fill=MUTED, anchor="mm")
    badge(d, 280, 400, 1)
    d.text((290, 590), "Choisissez « Installer quand même » (pas « OK »).", font=font(26, True), fill=ACC)
    p = out_dir / "android_play_protect.png"; im.save(p); made.append(p)
    return made


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apk", help="APK précis à copier")
    ap.add_argument("--rebuild", action="store_true", help="relancer tv-iptv/android/build.ps1 avant")
    ap.add_argument("--images", action="store_true", help="redessiner aussi les schémas du guide (guides/img)")
    a = ap.parse_args(argv)
    if a.images:
        for p in guide_images(ROOT / "savtv_tvsetup" / "guides" / "img"):
            print("schéma :", p)
    if a.rebuild:
        rebuild()
    src = Path(a.apk) if a.apk else newest_source_apk()
    info = apk_info(src)
    if info.get("package") != ANDROID_PACKAGE:
        raise SystemExit(f"{src} n'est pas {ANDROID_PACKAGE} ({info.get('package')})")
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    dst = BUILD_DIR / f"SavTV_{info['versionName']}.apk"
    shutil.copy2(src, dst)
    if apk_info(dst)["sha256"] != info["sha256"]:
        raise SystemExit("copie corrompue")
    (BUILD_DIR / (dst.name + ".sha256")).write_text(f"{info['sha256']}  {dst.name}\n", "ascii")
    meta = {k: info.get(k) for k in ("package", "versionCode", "versionName", "minSdk", "targetSdk", "sha256", "size")}
    meta.update(file=dst.name, source=src.name)
    (BUILD_DIR / "SavTV_android.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), "utf-8")
    print(f"{dst}  v{info['versionName']} (code {info['versionCode']})  sha256 {info['sha256']}")
    return meta


if __name__ == "__main__":
    main()
