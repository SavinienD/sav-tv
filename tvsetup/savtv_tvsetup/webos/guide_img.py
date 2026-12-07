"""Schémas du guide LG (PIL) : python -m savtv_tvsetup.webos.guide_img -> guides/img/lg_*.png

Écrans SIMPLIFIÉS de l'appli « Developer Mode » (pas des captures) : on montre où regarder.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from ..guides.make_img import ACC, BG, CARD, OK, SUB, TXT, WARN, arrow, box, font

OUT = Path(__file__).resolve().parent.parent / "guides" / "img"
TV_W, TV_H = 1280, 720


def _tv(im, x, y, w=TV_W, h=TV_H):
    """Cadre de télé ; rend la zone d'écran (x0, y0, x1, y1)."""
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x - 18, y - 18, x + w + 18, y + h + 18), 18, fill=(8, 8, 10), outline=(70, 70, 84), width=3)
    d.rectangle((x + w // 2 - 90, y + h + 18, x + w // 2 + 90, y + h + 40), fill=(40, 40, 48))
    d.rectangle((x, y, x + w, y + h), fill=(22, 24, 34))
    return (x, y, x + w, y + h)


def _ring(d, xy, color=ACC, w=7):
    x0, y0, x1, y1 = xy
    d.rounded_rectangle((x0 - 12, y0 - 12, x1 + 12, y1 + 12), 20, outline=color, width=w)


def devmode_screen(im, x, y, focus=None, session="999:58:12"):
    """Écran simplifié de l'appli Developer Mode ; focus : 'status' | 'key' | 'pass' | 'session'."""
    sx0, sy0, sx1, sy1 = _tv(im, x, y)
    d = ImageDraw.Draw(im)
    d.text((sx0 + 50, sy0 + 36), "Developer Mode", font=font(46, True), fill=TXT)
    d.text((sx0 + 52, sy0 + 96), "Compte LG Developer : connecté", font=font(22), fill=SUB)
    rows = [("status", "Dev Mode Status", "ON", OK), ("key", "Key Server", "ON", OK)]
    yy = sy0 + 160
    zones = {}
    for k, label, val, col in rows:
        d.text((sx0 + 60, yy + 18), label, font=font(30, True), fill=TXT)
        bx = (sx0 + 420, yy, sx0 + 560, yy + 70)
        box(d, bx, val, fill=col, size=30, bold=True, color=(10, 10, 14), r=35)
        zones[k] = (sx0 + 50, yy - 6, sx0 + 570, yy + 76)
        yy += 110
    d.text((sx0 + 60, yy + 18), "Remain Session", font=font(30, True), fill=TXT)
    d.text((sx0 + 330, yy + 18), session, font=font(30), fill=TXT)
    box(d, (sx0 + 520, yy, sx0 + 700, yy + 70), "EXTEND", fill=(70, 70, 92), size=26, bold=True, r=35)
    zones["session"] = (sx0 + 50, yy - 6, sx0 + 710, yy + 76)
    # bas à gauche : adresse IP et phrase de passe
    d.text((sx0 + 60, sy1 - 180), "IP address   192.168.1.42", font=font(26), fill=SUB)
    d.text((sx0 + 60, sy1 - 100), "Passphrase   ", font=font(30, True), fill=TXT)
    w = d.textlength("Passphrase   ", font=font(30, True))
    d.text((sx0 + 60 + w, sy1 - 104), "A1B2C3", font=font(38, True), fill=WARN)
    zones["pass"] = (sx0 + 50, sy1 - 112, sx0 + 60 + w + 170, sy1 - 52)
    # partie droite : texte d'aide (gris)
    for i in range(7):
        d.rounded_rectangle((sx0 + 780, sy0 + 170 + i * 52, sx1 - 60 - (i % 3) * 90, sy0 + 190 + i * 52), 8, fill=(44, 46, 60))
    if focus:
        _ring(d, zones[focus])
    return zones


def lg_keyserver():
    im = Image.new("RGB", (1600, 1080), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 30), "LG : mettre « Key Server » sur ON", font=font(44, True), fill=TXT)
    d.text((60, 92), "Dans l'appli Developer Mode de la télé (écran simplifié).", font=font(26), fill=SUB)
    z = devmode_screen(im, 160, 170, focus="key")
    box(d, (160, 975, 1440, 1055), "Laissez cet écran affiché, puis cliquez sur « Continuer » dans l'appli Sav TV du PC",
        fill=CARD, outline=ACC, size=26)
    arrow(d, (zone_c(z["key"])[0] + 300, zone_c(z["key"])[1]), (1100, 400), color=ACC)
    box(d, (1100, 340, 1560, 460), "Key Server : ON\n(bouton en couleur)", fill=CARD, outline=ACC, size=26, bold=True)
    im.save(OUT / "lg_keyserver.png", optimize=True)


def zone_c(z):
    return ((z[0] + z[2]) // 2, (z[1] + z[3]) // 2)


def lg_passphrase():
    im = Image.new("RGB", (1600, 1080), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 30), "LG : recopier la phrase de passe (6 caractères)", font=font(44, True), fill=TXT)
    d.text((60, 92), "En bas à gauche de l'appli Developer Mode. Respectez les MAJUSCULES.", font=font(26), fill=SUB)
    devmode_screen(im, 160, 170, focus="pass")
    box(d, (700, 975, 1440, 1055), "Tapez « A1B2C3 » (exemple) dans l'appli Sav TV du PC", fill=CARD, outline=WARN, size=26, bold=True)
    arrow(d, (520, 830), (700, 1010), color=WARN)
    im.save(OUT / "lg_passphrase.png", optimize=True)


def lg_devmode():
    W, H = 1600, 1000
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 30), "LG : activer le mode développeur (une seule fois)", font=font(44, True), fill=TXT)
    d.text((60, 92), "Il faut un compte « LG Developer » gratuit (adresse e-mail + mot de passe).", font=font(26), fill=SUB)
    steps = [
        ("1", "LG Content Store", "Chercher\n« Developer Mode »\npuis Installer"),
        ("2", "Se connecter", "Ouvrir Developer Mode,\ne-mail + mot de passe\ndu compte LG Developer"),
        ("3", "Dev Mode Status\n→ ON", "La télé redémarre\ntoute seule\n(environ 1 minute)"),
        ("4", "Key Server\n→ ON", "Rouvrir Developer Mode,\nmettre Key Server sur ON,\nlaisser l'écran affiché"),
    ]
    x = 60
    for i, (n, title, body) in enumerate(steps):
        d.ellipse((x + 135, 170, x + 215, 250), fill=ACC)
        f = font(44, True)
        d.text((x + 175 - d.textlength(n, font=f) / 2, 182), n, font=f, fill=TXT)
        box(d, (x, 280, x + 350, 440), title, fill=(60, 60, 80), size=30, bold=True)
        box(d, (x, 460, x + 350, 640), body, fill=CARD, size=24)
        if i < 3:
            arrow(d, (x + 356, 360), (x + 384, 360), color=ACC)
        x += 385
    box(d, (60, 700, 1540, 800), "Ensuite, cliquez sur « Continuer » dans l'appli Sav TV du PC :\n"
                                 "le PC récupère la clé, vous demande la phrase de passe, puis installe Sav TV.",
        fill=CARD, outline=OK, size=26)
    d.text((60, 840), "Le compte LG Developer se crée sur le PC : webostv.developer.lge.com → « Sign In » → « Create Account ».",
           font=font(24), fill=SUB)
    d.text((60, 880), "Sur les télés de 2016-2017, le magasin s'appelle parfois « LG Store » ou « Applis ».", font=font(24), fill=SUB)
    im.save(OUT / "lg_devmode.png", optimize=True)


def lg_session():
    W, H = 1600, 1000
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 30), "LG : pourquoi le PC doit rester allumé (au moins de temps en temps)", font=font(40, True), fill=TXT)
    d.text((60, 88), "Le mode développeur LG marche avec un compteur. Le PC le remet à zéro chaque jour, tout seul.",
           font=font(26), fill=SUB)
    box(d, (80, 180, 480, 330), "PC Sav TV\n(chaque jour)", fill=(60, 60, 80), size=32, bold=True)
    box(d, (620, 180, 1000, 330), "Internet", fill=CARD, size=32, bold=True)
    box(d, (1140, 180, 1540, 330), "Serveur LG\ncompteur → ~1000 h", fill=CARD, outline=OK, size=28, bold=True)
    arrow(d, (486, 255), (612, 255), color=OK)
    arrow(d, (1006, 255), (1132, 255), color=OK)
    d.text((80, 345), "Marche même télé éteinte (il suffit d'internet).", font=font(24), fill=SUB)
    # frise du compteur
    d.text((80, 420), "Compteur du mode développeur de la télé", font=font(30, True), fill=TXT)
    d.rounded_rectangle((80, 480, 1540, 540), 30, fill=(44, 46, 60))
    d.rounded_rectangle((80, 480, 1290, 540), 30, fill=OK)
    d.text((100, 490), "plein : environ 1000 heures (≈ 6 semaines)", font=font(26, True), fill=(10, 10, 14))
    d.text((80, 552), "≈ 1000 h", font=font(26, True), fill=OK)
    d.text((1470, 552), "0 h", font=font(26, True), fill=ACC)
    box(d, (80, 600, 760, 800), "PC allumé régulièrement\n→ compteur toujours plein\n→ Sav TV reste sur la télé",
        fill=CARD, outline=OK, size=28)
    box(d, (840, 600, 1540, 800), "PC éteint ~6 semaines\n→ compteur à 0 + redémarrage télé\n→ Sav TV disparaît",
        fill=CARD, outline=ACC, size=28)
    d.text((80, 840), "Si ça arrive : rouvrir Developer Mode sur la télé, se reconnecter, Dev Mode Status ON,",
           font=font(26), fill=SUB)
    d.text((80, 880), "puis « Installer Sav TV » sur le PC (2 minutes). Rien d'autre n'est perdu.", font=font(26), fill=SUB)
    im.save(OUT / "lg_session.png", optimize=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (lg_devmode, lg_keyserver, lg_passphrase, lg_session):
        f()
    return sorted(p.name for p in OUT.glob("lg_*.png"))


if __name__ == "__main__":
    print(main())
