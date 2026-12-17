"""Lance toute la batterie de tests du module (sans télé) : python tests/run_all.py

Code 0 si rien n'échoue. Un script sauté (outil absent : Chrome, Node, appli PC) sort en 77 et
s'affiche « SAUTÉ » sans faire échouer la batterie ; --strict le compte comme un échec.
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
SKIP = 77
SUITES = [
    ("scan", [PY, "tests/test_scan.py"]),
    ("redeploy", [PY, "tests/test_redeploy.py"]),
    ("tizen", [PY, "-m", "unittest", "tests.test_tizen"]),
    ("webos", [PY, "-m", "unittest", "tests.test_webos"]),
    ("android", [PY, "-m", "unittest", "tests.test_android"]),
    ("lanceur (Chrome headless)", [PY, "tests/test_boot.py"]),
    ("ES5", ["node", "tests/es5_check.js"]),
    ("carte admin (savtv-pc)", [PY, "tests/test_admin_tv.py"]),
    ("console + raccourci télé (savtv-pc)", [PY, "tests/test_installer_tele.py"]),
]


def main():
    strict = "--strict" in sys.argv
    res = []
    for name, cmd in SUITES:
        t0 = time.time()
        if cmd[0] == "node" and not shutil.which("node"):
            rc, tail = SKIP, ["Node.js introuvable"]
        else:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL, timeout=1200)
            rc, tail = r.returncode, (r.stdout + r.stderr).strip().splitlines()[-3:]
        res.append((name, rc))
        lab = "OK " if rc == 0 else ("SAUTÉ" if rc == SKIP else "KO ")
        print(f"{lab} {name} ({round(time.time() - t0)} s) :: {' | '.join(tail)}", flush=True)
    bad = [n for n, rc in res if rc != 0 and (strict or rc != SKIP)]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
