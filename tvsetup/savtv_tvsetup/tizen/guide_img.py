"""Schémas du guide Samsung (PIL) : python -m savtv_tvsetup.tizen.guide_img -> guides/img/samsung_*.png"""
from __future__ import annotations

from PIL import Image, ImageDraw

from ..guides.make_img import ACC, BG, CARD, OK, OUT, SUB, TXT, WARN, arrow, box, font, tv_frame

W, H = 1600, 900
BLUE = (20, 40, 90)


def _new(title, subtitle=""):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 32), title, font=font(42, True), fill=TXT)
    if subtitle:
        d.text((60, 90), subtitle, font=font(26), fill=SUB)
    return im, d


def _num(d, x, y, n):
    d.ellipse((x, y, x + 54, y + 54), fill=ACC)
    f = font(30, True)
    w = d.textlength(str(n), font=f)
    d.text((x + 27 - w / 2, y + 8), str(n), font=f, fill=TXT)


def _screen(d, x, y, w, h, fill=(28, 32, 48)):
    tv_frame(d, x, y, w, h)
    d.rectangle((x + 12, y + 12, x + w - 12, y + h - 12), fill=fill)


def devmode():
    im, d = _new("Samsung : activer le mode développeur (une seule fois)",
                 "Avec la télécommande. L'adresse à taper est celle affichée par l'appli Sav TV du PC.")
    # 1. Accueil -> Applications
    x, y, w, h = 60, 170, 470, 300
    _screen(d, x, y, w, h)
    _num(d, x - 10, y - 30, 1)
    for i, name in enumerate(["Source", "TV", "Applications", "Netflix"]):
        bx = x + 30 + i * 108
        sel = name == "Applications"
        d.rounded_rectangle((bx, y + h - 110, bx + 96, y + h - 40), 12, fill=ACC if sel else (60, 66, 90),
                            outline=TXT if sel else None, width=3)
        d.text((bx + 6, y + h - 88), name, font=font(15 if len(name) > 8 else 17, sel), fill=TXT)
    d.text((x + 30, y + 40), "Bouton Maison (Home)", font=font(26, True), fill=TXT)
    d.text((x + 30, y + 80), "puis « Applications »", font=font(26), fill=SUB)
    # 2. 12345
    x2 = 565
    _screen(d, x2, y, w, h)
    _num(d, x2 - 10, y - 30, 2)
    d.text((x2 + 30, y + 30), "Sur l'écran Applications,", font=font(26, True), fill=TXT)
    d.text((x2 + 30, y + 68), "tapez :", font=font(26), fill=SUB)
    for i, c in enumerate("12345"):
        bx = x2 + 40 + i * 80
        d.rounded_rectangle((bx, y + 130, bx + 66, y + 200), 14, fill=CARD, outline=ACC, width=4)
        d.text((bx + 22, y + 140), c, font=font(40, True), fill=TXT)
    d.text((x2 + 30, y + 225), "(pavé « 123 » de la télécommande", font=font(21), fill=SUB)
    d.text((x2 + 30, y + 252), " ou pavé affiché à l'écran)", font=font(21), fill=SUB)
    # 3. Fenêtre Developer mode
    x3 = 1070
    _screen(d, x3, y, w, h)
    _num(d, x3 - 10, y - 30, 3)
    d.rounded_rectangle((x3 + 40, y + 30, x3 + w - 40, y + h - 30), 16, fill=(240, 240, 244))
    d.text((x3 + 70, y + 45), "Developer mode", font=font(28, True), fill=(20, 20, 30))
    d.text((x3 + 70, y + 95), "Developer mode", font=font(22), fill=(60, 60, 70))
    d.rounded_rectangle((x3 + 290, y + 90, x3 + 360, y + 126), 18, fill=OK)
    d.text((x3 + 305, y + 94), "ON", font=font(22, True), fill=TXT)
    d.text((x3 + 70, y + 145), "Host PC IP", font=font(22), fill=(60, 60, 70))
    d.rounded_rectangle((x3 + 70, y + 175, x3 + 360, y + 215), 8, fill=(255, 255, 255), outline=ACC, width=3)
    d.text((x3 + 82, y + 181), "192.168.1.20", font=font(24, True), fill=(20, 20, 30))
    d.rounded_rectangle((x3 + 150, y + 228, x3 + 280, y + 262), 16, fill=BLUE)
    d.text((x3 + 196, y + 231), "OK", font=font(22, True), fill=TXT)
    # 4. Redémarrer
    box(d, (60, 560, 1540, 700), "4.  Éteignez complètement la télé : débranchez la prise 30 secondes, puis rallumez-la.\n"
        "     (sans ça, le mode développeur ne démarre pas)", size=28, align="left")
    box(d, (60, 730, 1540, 850), "5.  Sur le PC, cliquez sur « Continuer » : l'appli installe Sav TV toute seule.",
        fill=(30, 60, 40), size=28, align="left")
    im.save(OUT / "samsung_devmode.png", optimize=True)


def redemarrer():
    im, d = _new("Samsung : redémarrer VRAIMENT la télé",
                 "Le bouton marche seul met la télé en veille : il faut la débrancher (ou maintenir le bouton).")
    _screen(d, 90, 190, 560, 330, fill=(10, 10, 14))
    d.text((250, 330), "télé éteinte", font=font(32), fill=SUB)
    # prise
    d.rounded_rectangle((760, 330, 880, 410), 14, fill=(200, 200, 210))
    d.rectangle((880, 350, 930, 360), fill=(200, 200, 210))
    d.rectangle((880, 380, 930, 390), fill=(200, 200, 210))
    d.line((640, 370, 760, 370), fill=(200, 200, 210), width=10)
    d.rounded_rectangle((1010, 300, 1150, 440), 18, fill=(240, 240, 240))
    d.ellipse((1050, 345, 1066, 361), fill=(30, 30, 30))
    d.ellipse((1094, 345, 1110, 361), fill=(30, 30, 30))
    arrow(d, (935, 370), (995, 370), color=WARN, w=6)
    d.text((960, 460), "débranchée 30 s", font=font(30, True), fill=WARN)
    box(d, (1230, 250, 1540, 470), "puis\nrebranchez\net rallumez", fill=(30, 60, 40), size=32, bold=True)
    box(d, (90, 600, 1540, 700), "Autre façon : maintenez le bouton marche de la télécommande jusqu'à voir le logo Samsung.",
        size=28)
    box(d, (90, 730, 1540, 830), "Ensuite, sur le PC : « Continuer ».", fill=(30, 60, 40), size=30, bold=True)
    im.save(OUT / "samsung_redemarrer.png", optimize=True)


def compte():
    im, d = _new("Samsung récentes (2023 et plus) : se connecter au compte Samsung",
                 "Une seule fois. Le PC demande à Samsung un certificat pour VOTRE télé.")
    # navigateur
    d.rounded_rectangle((60, 150, 760, 760), 18, fill=(245, 245, 247))
    d.rectangle((60, 150, 760, 200), fill=(220, 220, 228))
    d.rounded_rectangle((90, 160, 730, 190), 14, fill=(255, 255, 255))
    d.text((105, 162), "account.samsung.com", font=font(20), fill=(60, 60, 70))
    d.text((140, 240), "Samsung Account", font=font(40, True), fill=(20, 20, 30))
    for i, lab in enumerate(["Adresse e-mail", "Mot de passe"]):
        yy = 340 + i * 110
        d.text((140, yy - 34), lab, font=font(22), fill=(80, 80, 90))
        d.rounded_rectangle((140, yy, 680, yy + 56), 10, fill=(255, 255, 255), outline=(180, 180, 190), width=2)
    d.rounded_rectangle((140, 590, 680, 650), 30, fill=BLUE)
    d.text((340, 602), "Se connecter", font=font(26, True), fill=TXT)
    _num(d, 40, 130, 1)
    arrow(d, (780, 455), (880, 455), color=ACC, w=7)
    # page succès
    d.rounded_rectangle((900, 150, 1540, 450), 18, fill=(245, 245, 247))
    d.text((940, 260), "Connexion Samsung réussie.", font=font(30, True), fill=(20, 120, 50))
    d.text((940, 310), "Vous pouvez fermer cette page", font=font(24), fill=(60, 60, 70))
    d.text((940, 345), "et revenir à Sav TV.", font=font(24), fill=(60, 60, 70))
    _num(d, 880, 130, 2)
    box(d, (900, 520, 1540, 640), "3.  Sur l'appli Sav TV :\n« Continuer »", fill=(30, 60, 40), size=30, bold=True)
    box(d, (60, 790, 1540, 870), "Pas de compte ? Créez-en un gratuitement sur la même page (« Créer un compte »).",
        size=26)
    im.save(OUT / "samsung_compte.png", optimize=True)


def reseau():
    im, d = _new("La télé et le PC sur la même box", "Wi-Fi ou câble, mais pas le Wi-Fi « invité ».")
    _screen(d, 90, 260, 420, 250)
    d.text((215, 365), "Télé", font=font(36, True), fill=TXT)
    d.rounded_rectangle((640, 330, 960, 450), 26, fill=CARD, outline=ACC, width=5)
    d.text((735, 365), "Box", font=font(40, True), fill=TXT)
    d.rounded_rectangle((1100, 270, 1500, 520), 16, fill=(40, 44, 60))
    d.rectangle((1080, 520, 1520, 545), fill=(70, 70, 80))
    d.text((1250, 370), "PC", font=font(40, True), fill=TXT)
    arrow(d, (520, 390), (630, 390), color=OK, w=7)
    arrow(d, (630, 390), (520, 390), color=OK, w=7)
    arrow(d, (970, 390), (1090, 390), color=OK, w=7)
    arrow(d, (1090, 390), (970, 390), color=OK, w=7)
    box(d, (90, 640, 1510, 760), "Télé : Paramètres > Général > Réseau > État du réseau doit montrer la même box que le PC.",
        size=28)
    im.save(OUT / "samsung_reseau.png", optimize=True)


def supprimer():
    im, d = _new("Supprimer une ancienne Sav TV de la télé",
                 "Seulement si l'appli PC le demande (ancienne version signée autrement, erreur 118).")
    _screen(d, 60, 150, 900, 520)
    d.text((100, 190), "Applications", font=font(34, True), fill=TXT)
    d.ellipse((860, 185, 910, 235), fill=(60, 66, 90))
    try:
        from PIL import ImageFont
        d.text((868, 188), "\u2699", font=ImageFont.truetype("seguisym.ttf", 34), fill=TXT)
    except OSError:
        d.ellipse((875, 200, 895, 220), outline=TXT, width=4)
    for i, n in enumerate(["Sav TV", "YouTube", "Netflix"]):
        bx = 110 + i * 270
        sel = i == 0
        d.rounded_rectangle((bx, 300, bx + 240, 450), 16, fill=ACC if sel else (60, 66, 90))
        d.text((bx + 60, 355), n, font=font(28, True), fill=TXT)
    d.rounded_rectangle((110, 480, 350, 540), 12, fill=(240, 240, 244))
    d.text((150, 492), "Supprimer", font=font(26, True), fill=(160, 20, 40))
    steps = ["1. Home > Applications", "2. Roue dentée (Paramètres)\n    en haut à droite",
             "3. Choisir « Sav TV »", "4. « Supprimer » puis confirmer", "5. Sur le PC : « Continuer »"]
    yy = 170
    for s in steps:
        n = s.count("\n") + 1
        box(d, (1010, yy, 1540, yy + 50 + 36 * n), s, size=26, align="left")
        yy += 70 + 36 * n
    im.save(OUT / "samsung_supprimer.png", optimize=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (devmode, redemarrer, compte, reseau, supprimer):
        f()
    print("ok :", ", ".join(f"samsung_{n}.png" for n in ("devmode", "redemarrer", "compte", "reseau", "supprimer")))


if __name__ == "__main__":
    main()
