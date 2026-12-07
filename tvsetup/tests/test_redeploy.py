"""Tests de installer.redeploy (sans télé : état factice, adresses injoignables)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class T(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="savtv_redeploy_")
        os.environ["SAVTV_TVSETUP_DATA"] = self.td
        from savtv_tvsetup import appbuild, common, installer
        self.C, self.I, self.B = common, installer, appbuild
        st = {
            "aa:aa:aa:aa:aa:01": {"ip": "10.255.255.1", "mac": "aa:aa:aa:aa:aa:01", "platform": "samsung", "name": "Salon",
                                  "installed": True, "boot": appbuild.BOOT_VERSION},
            "aa:aa:aa:aa:aa:02": {"ip": "10.255.255.2", "mac": "aa:aa:aa:aa:aa:02", "platform": "lg", "name": "Chambre",
                                  "installed": True, "boot": "0.9.0"},
            "aa:aa:aa:aa:aa:03": {"ip": "10.255.255.3", "mac": "aa:aa:aa:aa:aa:03", "platform": "samsung", "name": "Protégée",
                                  "installed": True, "boot": "0.1"},
            "aa:aa:aa:aa:aa:04": {"ip": "10.255.255.4", "mac": "aa:aa:aa:aa:aa:04", "platform": "android", "name": "Cuisine",
                                  "installed": True, "version_code": 999},
        }
        Path(self.td, "tvs.json").write_text(json.dumps(st), "utf-8")
        Path(self.td, "protected.json").write_text(json.dumps({"macs": ["aa:aa:aa:aa:aa:03"]}), "utf-8")

    def tearDown(self):
        os.environ.pop("SAVTV_TVSETUP_DATA", None)

    def test_redeploy(self):
        calls = []
        with mock.patch.object(self.I._scan, "scan", return_value=[]), \
             mock.patch.object(self.I, "install", side_effect=lambda *a, **k: calls.append(a) or {"status": "ok"}):
            res = self.I.redeploy()
        self.assertEqual(res.get("Salon"), "ok")            # lanceur à jour : rien à faire
        self.assertEqual(res.get("Chambre"), "en_attente")  # lanceur ancien mais télé injoignable
        self.assertNotIn("Protégée", res)                   # télé protégée : jamais touchée
        self.assertEqual(res.get("Cuisine"), "ok")          # APK déjà au moins aussi récent
        self.assertEqual(calls, [])

    def test_redeploy_ip_changed_and_need_user(self):
        with mock.patch.object(self.I._scan, "scan", return_value=[{"mac": "aa:aa:aa:aa:aa:02", "ip": "127.0.0.1"}]), \
             mock.patch.object(self.I, "_reachable", side_effect=lambda tv: tv["ip"] == "127.0.0.1"), \
             mock.patch.object(self.I, "install", return_value={"status": "need_user", "msg": "mode dev"}) as ins:
            res = self.I.redeploy()
        self.assertEqual(res.get("Chambre"), "en_attente")
        self.assertEqual(ins.call_args[0][0]["ip"], "127.0.0.1")
        self.assertFalse(ins.call_args[1]["launch"])         # jamais ouvrir Sav TV pendant qu'on regarde autre chose

    def test_cli_json(self):
        import subprocess
        r = subprocess.run([sys.executable, "-m", "savtv_tvsetup", "redeploy", "--json"], cwd=Path(__file__).resolve().parents[1],
                           capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=120,
                           env=dict(os.environ, SAVTV_TVSETUP_DATA=self.td, PYTHONIOENCODING="utf-8"))
        last = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        self.assertIn("result", last)
        self.assertEqual(last["result"].get("Salon"), "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
