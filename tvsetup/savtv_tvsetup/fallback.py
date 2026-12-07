"""Solution de repli : télés sans installation possible (Philips Saphi, Hisense VIDAA, Panasonic,
Samsung d'avant 2016, Roku, Chromecast simple, Apple TV…), ou en attendant l'installation.

Pas d'action sur la télé : on rend des consignes claires que l'appli PC affiche.
"""
from __future__ import annotations

from typing import Optional

from . import common

BROWSERS = {
    "samsung": "l'appli « Internet » (Samsung Internet)",
    "samsung_legacy": "l'appli « Internet » (Smart Hub > Internet)",
    "lg": "l'appli « Navigateur Web »",
    "philips": "l'appli « Navigateur Internet » (ou « Internet ») du menu Applis",
    "hisense": "l'appli « Browser » ou « Navigateur » de VIDAA (si votre modèle l'a)",
    "panasonic": "l'appli « Navigateur Web » (Applis > Navigateur)",
    "firetv": "l'appli « Silk » (Amazon Silk, gratuite dans l'Appstore)",
    "android": "un navigateur pour télé (ex. « TV Bro », gratuit dans le Play Store)",
    "unknown": "le navigateur internet de la télé (souvent « Internet », « Navigateur » ou « Browser »)",
}


def web_url(server: str) -> str:
    """Adresse à taper dans le navigateur de la télé (la plus courte possible)."""
    s = server.rstrip("/")
    if s.startswith("http://"):
        s = s[len("http://"):]
    return s  # ex. 192.168.1.20:8899 (le serveur redirige / vers /app/index.html)


def instructions(tv: Optional[dict], server: str) -> dict:
    """Consignes de repli pour cette télé : {title, url, steps, tips, mode}."""
    plat = (tv or {}).get("platform") or "unknown"
    url = web_url(server)
    full = server.rstrip("/") + "/app/"
    if plat == "roku":
        return {
            "mode": "mirror", "url": full,
            "title": "Roku : pas de navigateur, on affiche Sav TV depuis le PC",
            "steps": [
                "Sur le PC, ouvrez Sav TV en plein écran (bouton « Ouvrir Sav TV sur le PC »).",
                "Appuyez sur les touches Windows + K du clavier : la liste « Caster » s'ouvre.",
                f"Choisissez « {(tv or {}).get('name') or 'votre Roku'} » : l'écran du PC s'affiche sur la télé.",
                "Sur la Roku, acceptez « Toujours autoriser » la recopie d'écran si on vous le demande.",
                "Naviguez avec les flèches du clavier du PC (Entrée = OK, Retour arrière = Retour).",
            ],
            "tips": ["Plus simple et plus confortable : brancher un boîtier Google TV / Fire TV Stick sur la télé, "
                     "Sav TV s'y installe automatiquement."],
        }
    if plat in ("cast",):
        return {
            "mode": "cast", "url": full,
            "title": "Chromecast : diffusez Sav TV depuis le PC",
            "steps": [
                f"Sur le PC, ouvrez Google Chrome à l'adresse {full}",
                "Menu ⋮ de Chrome > « Caster, enregistrer et partager » > « Caster… ».",
                f"Choisissez « {(tv or {}).get('name') or 'votre Chromecast'} » puis « Caster l'onglet ».",
                "Passez Chrome en plein écran (F11). Naviguez avec les flèches du clavier.",
            ],
            "tips": ["Un Chromecast avec Google TV (avec télécommande) est un boîtier Android : "
                     "Sav TV s'y installe comme sur une télé Android (guide Android)."],
        }
    if plat == "apple":
        return {
            "mode": "none", "url": full,
            "title": "Apple TV : installation impossible",
            "steps": ["L'Apple TV n'a pas de navigateur et n'accepte pas d'applis hors App Store.",
                      "Utilisez une autre entrée de la télé (télé connectée, boîtier Google TV ou Fire TV Stick)."],
            "tips": [],
        }
    return {
        "mode": "web", "url": full, "short_url": url,
        "title": "Sav TV dans le navigateur de la télé",
        "steps": [
            f"Sur la télé, ouvrez {BROWSERS.get(plat, BROWSERS['unknown'])}.",
            f"Dans la barre d'adresse, tapez : {url}  (avec les deux-points) puis OK.",
            "Sav TV s'ouvre. Mettez la page en favori (étoile ou menu « Ajouter aux favoris ») pour la retrouver en 2 clics.",
            "Si la page ne s'ouvre pas : vérifiez que le PC est allumé et que Sav TV tourne (icône près de l'horloge).",
        ],
        "tips": [
            "Le navigateur d'une télé est plus lent qu'une appli : la lecture vidéo peut être moins fluide.",
            "Les touches couleur et certaines touches de la télécommande peuvent ne pas marcher dans le navigateur.",
            "Autre solution : un boîtier Google TV ou Fire TV Stick branché en HDMI (Sav TV s'y installe tout seul).",
        ],
    }


def install(tv: dict, server: str, report=common.null_reporter, **params) -> dict:
    """Aucune installation : renvoie les consignes de repli (statut ok, mode=web/cast/mirror)."""
    info = instructions(tv, server)
    report({"step": "fallback", "status": "ok", "msg": info["title"]})
    return {"ok": True, "platform": tv.get("platform"), "fallback": True, **info}
