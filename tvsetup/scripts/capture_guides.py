"""Captures PNG des guides HTML (Chrome headless) : python scripts/capture_guides.py [dossier_sortie]"""
import base64
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))
from test_boot import Tab  # noqa: E402
from savtv_tvsetup.guides import render  # noqa: E402


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "guides_png"
    out.mkdir(parents=True, exist_ok=True)
    g = render.render(ROOT / "build" / "guides")
    tab = Tab(w=1100, h=900)
    try:
        for page in sorted(g.glob("*.html")):
            tab.call("Emulation.setDeviceMetricsOverride", width=1100, height=900, deviceScaleFactor=1, mobile=False)
            tab.call("Page.navigate", url=page.as_uri())
            tab.wait("document.readyState=='complete'", 20)
            time.sleep(0.6)
            h = int(tab.eval("Math.min(document.documentElement.scrollHeight, 16000)"))
            tab.call("Emulation.setDeviceMetricsOverride", width=1100, height=h, deviceScaleFactor=1, mobile=False)
            time.sleep(0.4)
            d = tab.call("Page.captureScreenshot", format="png", captureBeyondViewport=True)["data"]
            (out / f"guide_{page.stem}.png").write_bytes(base64.b64decode(d))
            print("capture", page.stem, h)
    finally:
        tab.close()


if __name__ == "__main__":
    main()
