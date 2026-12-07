"""Outils communs des tests : trouver Chrome, code « test sauté » pour run_all."""
import os
import shutil
import subprocess
from pathlib import Path

SKIP = 77          # code de sortie d'un script de test sauté (outil absent) : run_all ne le compte pas en échec


def find_chrome():
    """Chrome / Chromium : SAVTV_CHROME, emplacements Windows/macOS habituels, puis le PATH. None si absent."""
    c = [os.environ.get("SAVTV_CHROME")]
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            c.append(os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"))
    c.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        c.append(shutil.which(n))
    for p in c:
        if p and Path(p).is_file():
            return str(p)
    return None


def kill_tree(proc):
    """Arrête un processus et ses enfants (Windows : taskkill /T sur NOTRE PID seulement)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    else:
        proc.kill()
    try:
        proc.wait(timeout=10)
    except Exception:
        pass
