"""Schémas des guides (PIL) : python -m savtv_tvsetup.guides.make_img"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "img"
BG, CARD, ACC, TXT, SUB, OK, WARN = (14, 14, 20), (34, 34, 46), (255, 79, 110), (245, 245, 250), (170, 170, 188), (52, 199, 89), (255, 179, 64)


def font(size, bold=False):
    for name in (("seguisb.ttf", "segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def box(d, xy, text, fill=CARD, outline=None, size=26, bold=False, color=TXT, r=22, align="center"):
    d.rounded_rectangle(xy, r, fill=fill, outline=outline, width=4 if outline else 0)
    f = font(size, bold)
    x0, y0, x1, y1 = xy
    lines = text.split("\n")
    lh = size + 8
    y = (y0 + y1) / 2 - lh * len(lines) / 2 + 2
    for ln in lines:
        w = d.textlength(ln, font=f)
        x = (x0 + x1 - w) / 2 if align == "center" else x0 + 24
        d.text((x, y), ln, font=f, fill=color)
        y += lh


def arrow(d, p0, p1, color=SUB, w=5):
    d.line([p0, p1], fill=color, width=w)
    import math
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    s = 16
    pts = [p1, (p1[0] - s * math.cos(a - 0.45), p1[1] - s * math.sin(a - 0.45)),
           (p1[0] - s * math.cos(a + 0.45), p1[1] - s * math.sin(a + 0.45))]
    d.polygon(pts, fill=color)


def arbre_choix():
    W, H = 1600, 1000
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 36), "Sav TV : quelle solution pour quelle télé ?", font=font(44, True), fill=TXT)
    d.text((60, 98), "L'appli PC détecte la télé toute seule et choisit pour vous.", font=font(26), fill=SUB)
    box(d, (90, 170, 650, 250), "Votre télé", fill=ACC, size=32, bold=True)
    box(d, (860, 170, 1480, 250), "Ce que l'appli PC fait", fill=(60, 60, 80), size=30, bold=True)
    rows = [
        ("Samsung\n2017 et plus", "Appli Sav TV\n(mode développeur, 1 fois)", OK),
        ("LG webOS", "Appli Sav TV\n(mode développeur, PC allumé)", OK),
        ("Android / Google TV\nSony, TCL, Philips Android…", "Appli Sav TV\n(débogage ADB, 1 fois)", OK),
        ("Fire TV Stick", "Appli Sav TV\n(débogage ADB, 1 fois)", OK),
        ("Philips, Hisense VIDAA,\nPanasonic, vieille Samsung", "Navigateur de la télé\n(adresse du PC)", WARN),
        ("Roku, Chromecast simple", "Écran du PC sur la télé\n(Windows + K / Caster)", WARN),
    ]
    x_l, x_r = 90, 860
    y = 300
    for left, right, col in rows:
        box(d, (x_l, y, x_l + 560, y + 84), left, size=24, bold=True)
        box(d, (x_r, y, x_r + 620, y + 84), right, size=24, outline=col)
        arrow(d, (x_l + 566, y + 42), (x_r - 8, y + 42))
        y += 98
    d.text((90, H - 60), "Dans tous les cas : le PC reste allumé avec Sav TV lancé (icône près de l'horloge).",
           font=font(24), fill=SUB)
    im.save(OUT / "arbre_choix.png")


def tv_frame(d, x, y, w, h):
    d.rounded_rectangle((x, y, x + w, y + h), 18, fill=(8, 8, 10), outline=(70, 70, 80), width=10)
    d.rectangle((x + w / 2 - 80, y + h + 6, x + w / 2 + 80, y + h + 24), fill=(60, 60, 70))


def navigateur():
    W, H = 1600, 900
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 36), "Navigateur de la télé : taper l'adresse du PC", font=font(44, True), fill=TXT)
    tv_frame(d, 120, 130, 1360, 640)
    d.rectangle((140, 150, 1460, 750), fill=(245, 245, 247))
    d.rounded_rectangle((180, 175, 1420, 245), 30, fill=(255, 255, 255), outline=(200, 200, 210), width=3)
    d.text((215, 188), "192.168.1.20:8899", font=font(36, True), fill=(20, 20, 30))
    d.rounded_rectangle((1290, 183, 1405, 237), 24, fill=ACC)
    d.text((1322, 191), "OK", font=font(30, True), fill=TXT)
    arrow(d, (760, 330), (600, 255), color=ACC, w=7)
    d.text((620, 330), "l'adresse affichée par l'appli PC\n(les chiffres changent d'une maison à l'autre)",
           font=font(30), fill=(60, 60, 80))
    box(d, (300, 480, 1300, 700), "Sav TV s'ouvre : ajoutez-la aux favoris\n(étoile ou menu « Ajouter aux favoris »)",
        fill=(30, 30, 40), size=32, bold=True)
    im.save(OUT / "navigateur.png")


def principe():
    W, H = 1600, 700
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 36), "Sav TV : le PC prépare, la télé affiche", font=font(44, True), fill=TXT)
    # PC
    d.rounded_rectangle((90, 190, 520, 470), 18, fill=CARD, outline=(80, 80, 96), width=6)
    d.rectangle((260, 470, 350, 520), fill=(80, 80, 96)); d.rounded_rectangle((200, 515, 410, 540), 10, fill=(80, 80, 96))
    box(d, (120, 230, 490, 430), "PC Sav TV\nchaînes, YouTube, Twitch,\nvos vidéos (Jellyfin)", fill=(24, 24, 32), size=28)
    # box internet
    box(d, (640, 280, 960, 380), "Box internet", fill=(60, 60, 80), size=30, bold=True)
    arrow(d, (530, 330), (630, 330), color=TXT); arrow(d, (630, 330), (530, 330), color=TXT)
    # TV
    tv_frame(d, 1080, 170, 440, 280)
    box(d, (1100, 190, 1500, 430), "Appli Sav TV\n(télécommande)", fill=(24, 24, 32), size=30, bold=True)
    arrow(d, (970, 330), (1070, 330), color=TXT); arrow(d, (1070, 330), (970, 330), color=TXT)
    d.text((90, 600), "Le PC doit rester allumé (il peut éteindre son écran). Même box pour le PC et la télé.",
           font=font(28), fill=SUB)
    im.save(OUT / "principe.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    principe()
    arbre_choix()
    navigateur()
    print("ok", OUT)
