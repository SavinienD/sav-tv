"""Lance toute la batterie de tests du module (sans télé) : python tests/run_all.py"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
SUITES = [
    ("scan", [PY, "tests/test_scan.py"]),
    ("redeploy", [PY, "tests/test_redeploy.py"]),
    ("tizen", [PY, "-m", "unittest", "tests.test_tizen"]),
    ("webos", [PY, "-m", "unittest", "tests.test_webos"]),
    ("android", [PY, "-m", "unittest", "tests.test_android"]),
    ("lanceur (Chrome headless)", [PY, "tests/test_boot.py"]),
    ("ES5", ["node", "tests/es5_check.js"]),
    ("carte admin (savtv-pc)", [PY, "tests/test_admin_tv.py"]),
]


def main():
    res = []
    for name, cmd in SUITES:
        t0 = time.time()
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL, timeout=1200)
        tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
        res.append((name, r.returncode, round(time.time() - t0), tail))
        print(f"{'OK ' if r.returncode == 0 else 'KO '} {name} ({res[-1][2]} s) :: {' | '.join(tail)}", flush=True)
    return 0 if all(rc == 0 for _, rc, _, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
