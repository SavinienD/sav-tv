"""Tests de savtv_tvsetup.android sans télé : lecteur d'APK, analyse du code d'association,
et tout le flux install() contre une fausse télé (FakeAdb). Lancer :
    python -m unittest tests.test_android -v        (depuis la racine savtv-tvsetup)
Le test « émulateur » (TestEmulator) ne tourne que si SAVTV_TEST_ADB_TARGET=127.0.0.1:PORT est défini
(émulateur Android TV de test, JAMAIS une vraie télé)."""
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SAVTV_TVSETUP_DATA", tempfile.mkdtemp(prefix="savtv_test_android_"))

from savtv_tvsetup import common  # noqa: E402
from savtv_tvsetup import android as A  # noqa: E402
from savtv_tvsetup.android import adb as adbmod  # noqa: E402
from savtv_tvsetup.android.adb import Result  # noqa: E402
from savtv_tvsetup.android.apk import apk_info, parse_manifest  # noqa: E402
from savtv_tvsetup.common import InstallError, NeedUser  # noqa: E402

PKG = common.ANDROID_PACKAGE
SERVER = "http://192.168.50.10:8899"


def _real_apk():
    try:
        return A.find_apk()[0]
    except Exception:
        return None


# ----------------------------------------------------------------------------- fausse télé

class FakeTV:
    def __init__(self, ip="10.9.8.7", ports=(5555,), authorized=True, installed=None, install_results=None,
                 sdk=30, manufacturer="TCL", tv=True, auth_after=None, mdns=(), pair_code=None,
                 setup_screen=False, extra_supported=True):
        self.ip, self.ports, self.authorized = ip, set(ports), authorized
        self.installed = installed                    # (versionCode, versionName) ou None
        self.install_results = list(install_results or [])
        self.sdk, self.manufacturer, self.tv = sdk, manufacturer, tv
        self.auth_after = auth_after                  # nb d'appels devices() avant que l'utilisateur accepte
        self.mdns, self.pair_code = list(mdns), pair_code
        self.setup_screen, self.extra_supported = setup_screen, extra_supported
        self.connected, self.paired = set(), False
        self.log, self.running, self.server_set = [], False, None
        self.devices_calls = 0


class FakeAdb:
    tv: FakeTV = None

    def __init__(self, *a, **k):
        self.port = 5039

    def start_server(self):
        self.tv.log.append("start-server")

    def kill_server(self):
        pass

    def devices(self):
        t = self.tv
        t.devices_calls += 1
        if t.auth_after is not None and t.devices_calls >= t.auth_after:
            t.authorized = True
        return {s: ("device" if t.authorized else "unauthorized") for s in t.connected}

    def state(self, serial):
        return self.devices().get(serial, "absent")

    def wait_state(self, serial, want="device", timeout=20, step=1.0):
        for _ in range(int(timeout) + 1):
            st = self.state(serial)
            if st == want:
                return st
        return st

    def connect(self, host, port, timeout=15):
        t = self.tv
        t.log.append(f"connect {host}:{port}")
        if host != t.ip or port not in t.ports:
            return "refused", "cannot connect: (10061)"
        if port != 5555 and not t.paired:
            return "failed", "failed to connect"
        t.connected.add(f"{host}:{port}")
        return "connected", f"connected to {host}:{port}"

    def disconnect(self, serial):
        self.tv.log.append(f"disconnect {serial}")
        self.tv.connected.discard(serial)

    def pair(self, host, port, code, timeout=30):
        t = self.tv
        t.log.append(f"pair {host}:{port} {code}")
        if code == t.pair_code:
            t.paired = True
            return True, f"Successfully paired to {host}:{port} [guid=adb-XYZ]"
        return False, "Failed: Wrong password or connection was dropped."

    def mdns_services(self):
        return list(self.tv.mdns)

    def getprops(self, serial):
        t = self.tv
        return {"ro.product.manufacturer": t.manufacturer, "ro.product.brand": t.manufacturer,
                "ro.product.model": "Smart TV Pro", "ro.build.version.release": "11", "ro.build.version.sdk": str(t.sdk),
                "ro.build.characteristics": "tv" if t.tv else "default", "ro.product.cpu.abi": "armeabi-v7a"}

    def run(self, *args, serial=None, timeout=30):
        t = self.tv
        t.log.append(" ".join(str(a) for a in args))
        if args[0] == "install":
            res = t.install_results.pop(0) if t.install_results else "Success"
            if res == "Success":
                t.installed = (getattr(t, "apk_code", 4), getattr(t, "apk_name", "1.0.3"))
                return Result(0, "Performing Streamed Install\nSuccess\n")
            return Result(1, f"Performing Streamed Install\nadb: failed to install x.apk: Failure [{res}: blah]\n")
        if args[0] == "uninstall":
            t.installed = None
            return Result(0, "Success\n")
        return Result(0, "")

    def shell(self, serial, cmd, timeout=30):
        t = self.tv
        t.log.append("shell " + cmd)
        if cmd.startswith("pm list features"):
            return Result(0, "feature:android.software.leanback\n" if t.tv else "feature:android.hardware.touchscreen\n")
        if cmd.startswith("dumpsys package"):
            if not t.installed:
                return Result(0, "Unable to find package: " + PKG + "\n")
            return Result(0, f"Packages:\n  Package [{PKG}] (abc):\n    versionCode={t.installed[0]} minSdk=21 targetSdk=34\n"
                             f"    versionName={t.installed[1]}\n")
        if cmd.startswith("am force-stop"):
            t.running = False
            return Result(0, "")
        if cmd.startswith("am start"):
            t.running = True
            if t.extra_supported and "--es server " in cmd:
                t.server_set = cmd.split("--es server ", 1)[1].strip()
                t.setup_screen = False
            return Result(0, "Starting: Intent { cmp=" + PKG + "/.MainActivity (has extras) }\n")
        if cmd.startswith("pidof"):
            return Result(0, "4242\n" if t.running else "")
        if cmd.startswith("uiautomator dump"):
            return Result(0, "UI hierchary dumped to: /sdcard/savtv_ui.xml\n")
        if cmd.startswith("cat /sdcard/savtv_ui.xml"):
            if t.setup_screen:
                return Result(0, "<?xml version='1.0' ?><hierarchy rotation=\"0\">"
                                 f"<node index=\"0\" text=\"Sav TV — réglages\" class=\"android.widget.TextView\" package=\"{PKG}\" bounds=\"[0,0][100,50]\" />"
                                 f"<node index=\"1\" text=\"192.168.1.20:8899\" class=\"android.widget.EditText\" package=\"{PKG}\" bounds=\"[100,200][900,260]\" />"
                                 f"<node index=\"2\" text=\"Enregistrer et ouvrir\" class=\"android.widget.Button\" package=\"{PKG}\" focused=\"{'true' if getattr(t, 'save_focused', False) else 'false'}\" bounds=\"[100,400][500,460]\" />"
                                 "</hierarchy>")
            return Result(0, f"<?xml version='1.0' ?><hierarchy><node class=\"android.webkit.WebView\" package=\"{PKG}\" bounds=\"[0,0][1920,1080]\" /></hierarchy>")
        if cmd.startswith("input text"):
            t.server_set = "http://" + cmd.split("input text ", 1)[1].strip()
        if cmd.startswith("input keyevent KEYCODE_ENTER"):
            t.save_focused = True
        if cmd.startswith("input keyevent KEYCODE_BACK"):
            t.running = False                         # RETOUR sur les réglages quitte l'appli
        if cmd.startswith("input keyevent KEYCODE_DPAD_CENTER") and getattr(t, "save_focused", False):
            t.setup_screen = False
        if cmd.startswith("dumpsys activity activities"):
            return Result(0, f"  topResumedActivity=ActivityRecord{{1 u0 {PKG}/.MainActivity t1}}\n" if t.running else "")
        return Result(0, "")


class FlowBase(unittest.TestCase):
    def setUp(self):
        self._orig = (A.Adb, common.tcp_open, A.time.sleep, A.find_apk)
        A.Adb = FakeAdb
        A.time.sleep = lambda s: None
        common.tcp_open = lambda ip, port, timeout=0.6: FakeAdb.tv is not None and ip == FakeAdb.tv.ip and port in FakeAdb.tv.ports
        A.find_apk = lambda path=None: (Path("SavTV_1.0.3.apk"), {"package": PKG, "versionCode": 4,
                                                                    "versionName": "1.0.3", "minSdk": 21})
        self.events = []
        os.environ["SAVTV_TVSETUP_DATA"] = tempfile.mkdtemp(prefix="savtv_test_android_")

    def tearDown(self):
        A.Adb, common.tcp_open, A.time.sleep, A.find_apk = self._orig
        FakeAdb.tv = None

    def tv(self, **kw):
        FakeAdb.tv = FakeTV(**kw)
        return FakeAdb.tv

    def run_install(self, **params):
        return A.install({"ip": FakeAdb.tv.ip, "platform": "android"}, SERVER, self.events.append, **params)


# ----------------------------------------------------------------------------- tests

class TestApk(unittest.TestCase):
    def test_real_apk(self):
        p = _real_apk()
        if not p:
            self.skipTest("aucun APK Sav TV sur ce PC")
        info = apk_info(p)
        self.assertEqual(info["package"], PKG)
        self.assertIsInstance(info["versionCode"], int)
        self.assertRegex(info["versionName"], r"^\d+\.\d+")
        self.assertEqual(info["minSdk"], 21)
        self.assertEqual(len(info["sha256"]), 64)

    def test_not_a_manifest(self):
        with self.assertRaises(ValueError):
            parse_manifest(b"\x00\x00\x00\x00garbage")

    def test_find_apk_rejects_other_package(self):
        p = _real_apk()
        if not p:
            self.skipTest("aucun APK Sav TV sur ce PC")
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "x.apk"
            with zipfile.ZipFile(bad, "w") as z:
                z.writestr("AndroidManifest.xml", b"nope")
            with self.assertRaises(Exception):
                A.find_apk(str(bad))
            with self.assertRaises(InstallError):
                A.find_apk(str(Path(d) / "absent.apk"))


class TestParsing(unittest.TestCase):
    def test_pairing(self):
        P = A.parse_pairing
        self.assertEqual(P("482913", "1.2.3.4"), ("482913", "1.2.3.4", None))
        self.assertEqual(P("482 913"), ("482913", None, None))
        self.assertEqual(P("482913 192.168.1.50:37123"), ("482913", "192.168.1.50", 37123))
        self.assertEqual(P("192.168.1.50 : 37123   code 482913"), ("482913", "192.168.1.50", 37123))
        self.assertEqual(P("code 482913 port 37123", "h"), ("482913", "h", 37123))
        self.assertEqual(P("4829"), (None, None, None))

    def test_mdns_parse(self):
        a = adbmod.Adb.__new__(adbmod.Adb)
        a.run = lambda *x, **k: Result(0, "List of discovered mdns services\n"
                                          "adb-1234ABCD-xyZ12\t_adb-tls-connect._tcp\t192.168.1.50:41235\n"
                                          "adb-1234ABCD-xyZ12\t_adb-tls-pairing._tcp.\t192.168.1.50:37123\n"
                                          "Chromecast\t_googlecast._tcp\t192.168.1.51:8009\n")
        s = adbmod.Adb.mdns_services(a)
        self.assertEqual([(x["type"], x["port"]) for x in s], [("adb-tls-connect", 41235), ("adb-tls-pairing", 37123)])

    def test_connect_verdicts(self):
        a = adbmod.Adb.__new__(adbmod.Adb)
        cases = {"connected to 1.2.3.4:5555": "connected", "already connected to 1.2.3.4:5555": "connected",
                 "failed to authenticate to 1.2.3.4:5555": "unauthorized",
                 "cannot connect to 1.2.3.4:5555: Aucune connexion n'a pu être établie (10061)": "refused",
                 "cannot connect to 1.2.3.4:5555: (10060)": "timeout", "bizarre": "failed"}
        for out, want in cases.items():
            a.run = lambda *x, _o=out, **k: Result(0, _o)
            self.assertEqual(adbmod.Adb.connect(a, "1.2.3.4", 5555)[0], want, out)

    def test_server_check(self):
        self.assertEqual(A._check_server("http://192.168.1.2:8899/"), "http://192.168.1.2:8899")
        for bad in ("http://1.2.3.4:8899;reboot", "ftp://x", "http://a b"):
            with self.assertRaises(InstallError):
                A._check_server(bad)

    def test_adb_env_isolated(self):
        a = adbmod.Adb(exe=sys.executable)
        self.assertEqual(a.env["ANDROID_ADB_SERVER_PORT"], "5039")
        self.assertEqual(a.env["ADB_EMU"], "0")
        self.assertEqual(a.env["ADB_MDNS_AUTO_CONNECT"], "0")
        with self.assertRaises(RuntimeError):
            adbmod.Adb(exe=sys.executable, port=5037).kill_server()


class TestFlow(FlowBase):
    def test_fresh_install_ok(self):
        t = self.tv()
        r = self.run_install()
        self.assertTrue(r["ok"])
        self.assertEqual((r["version"], r["platform"], r["app_id"]), ("1.0.3", "android", PKG))
        self.assertIn("install -r SavTV_1.0.3.apk", t.log)
        self.assertEqual(t.server_set, SERVER)
        self.assertTrue(r["check"]["running"] and r["check"]["foreground"])
        self.assertFalse(r["check"]["setup_screen"])
        self.assertIn("disconnect 10.9.8.7:5555", t.log)
        st = common.load_state()["10.9.8.7"]
        self.assertEqual((st["adb_port"], st["app_version"], st["platform"]), (5555, "1.0.3", "android"))

    def test_idempotent_same_version(self):
        t = self.tv(installed=(4, "1.0.3"))
        r = self.run_install()
        self.assertTrue(r["ok"])
        self.assertFalse(any(l.startswith("install") for l in t.log))
        self.assertTrue(t.running)

    def test_update_older(self):
        t = self.tv(installed=(1, "1.0.0"))
        self.run_install()
        self.assertIn("install -r SavTV_1.0.3.apk", t.log)
        self.assertNotIn("uninstall " + PKG, t.log)

    def test_newer_installed_no_downgrade(self):
        t = self.tv(installed=(9, "2.0.0"))
        r = self.run_install()
        self.assertEqual(r["version"], "2.0.0")
        self.assertFalse(any(l.startswith("install") for l in t.log))

    def test_debug_off(self):
        self.tv(ports=())
        with self.assertRaises(NeedUser) as cm:
            self.run_install()
        self.assertIsNone(cm.exception.field)
        self.assertIn("Débogage USB", " ".join(cm.exception.steps))

    def test_fire_tv_steps(self):
        self.tv(ports=())
        with self.assertRaises(NeedUser) as cm:
            A.install({"ip": "10.9.8.7", "brand": "Amazon", "model": "Fire TV Stick 4K"}, SERVER, self.events.append)
        self.assertIn("Débogage ADB", " ".join(cm.exception.steps))
        self.assertIn("sources inconnues", " ".join(cm.exception.steps))

    def test_unauthorized_then_accepted(self):
        t = self.tv(authorized=False, auth_after=6)
        r = self.run_install()
        self.assertTrue(r["ok"])
        self.assertTrue(any(e["status"] == "warn" and "Autoriser" in e["msg"] for e in self.events))

    def test_unauthorized_needuser(self):
        self.tv(authorized=False)
        with self.assertRaises(NeedUser) as cm:
            self.run_install(auth_wait=3)
        self.assertIsNone(cm.exception.field)
        self.assertIn("Toujours autoriser", " ".join(cm.exception.steps))
        self.assertEqual(cm.exception.to_dict()["status"], "need_user")

    def test_wireless_pairing_full(self):
        ip = "10.9.8.7"
        mdns = [{"name": "adb-X", "type": "adb-tls-pairing", "host": ip, "port": 37123},
                {"name": "adb-X", "type": "adb-tls-connect", "host": ip, "port": 41235}]
        t = self.tv(ports=(41235,), mdns=mdns, pair_code="482913")
        with self.assertRaises(NeedUser) as cm:           # écran d'association ouvert, détecté en mDNS
            self.run_install()
        self.assertEqual((cm.exception.field, cm.exception.kind), ("pairing_code", "adb_pair"))
        with self.assertRaises(NeedUser) as cm:           # mauvais code
            self.run_install(pairing_code="111111")
        self.assertEqual(cm.exception.field, "pairing_code")
        self.assertIn("pas été accepté", cm.exception.message)
        r = self.run_install(pairing_code="482 913")
        self.assertTrue(r["ok"])
        self.assertIn(f"pair {ip}:37123 482913", t.log)
        self.assertEqual(r["serial"], f"{ip}:41235")
        self.assertEqual(common.load_state()[ip]["adb_port"], 41235)
        t.log.clear()
        t.connected.clear()
        r2 = self.run_install()                            # relance : port mémorisé, pas de nouvel appairage
        self.assertTrue(r2["ok"])
        self.assertFalse(any(l.startswith("pair") for l in t.log))

    def test_wireless_pairing_without_mdns(self):
        ip = "10.9.8.7"
        t = self.tv(ports=(41235,), pair_code="482913")
        with self.assertRaises(NeedUser) as cm:           # pas de port d'association : on le demande
            self.run_install(pairing_code="482913")
        self.assertEqual(cm.exception.field, "pairing_code")
        self.assertIn("adresse", cm.exception.message)
        with self.assertRaises(NeedUser) as cm:           # associé, mais port de connexion inconnu
            self.run_install(pairing_code=f"482913 {ip}:37123")
        self.assertEqual(cm.exception.field, "connect_port")
        r = self.run_install(pairing_code=f"482913 {ip}:37123", connect_port="41235")
        self.assertTrue(r["ok"])

    def test_signature_mismatch(self):
        t = self.tv(installed=(1, "1.0.0"), install_results=["INSTALL_FAILED_UPDATE_INCOMPATIBLE"])
        with self.assertRaises(NeedUser) as cm:
            self.run_install()
        self.assertEqual((cm.exception.field, cm.exception.kind), ("confirm_uninstall", "confirm"))
        self.assertEqual(t.installed, (1, "1.0.0"))        # rien d'effacé sans accord
        t.install_results = ["INSTALL_FAILED_UPDATE_INCOMPATIBLE"]
        r = self.run_install(confirm_uninstall=True)
        self.assertTrue(r["ok"])
        self.assertIn("uninstall " + PKG, t.log)

    def test_play_protect_block(self):
        self.tv(install_results=["INSTALL_FAILED_VERIFICATION_FAILURE"])
        with self.assertRaises(NeedUser) as cm:
            self.run_install()
        self.assertIn("Installer quand même", " ".join(cm.exception.steps))

    def test_storage_error(self):
        self.tv(install_results=["INSTALL_FAILED_INSUFFICIENT_STORAGE"])
        with self.assertRaises(InstallError) as cm:
            self.run_install()
        self.assertIn("place", cm.exception.message)

    def test_too_old(self):
        self.tv(sdk=19)
        with self.assertRaises(InstallError):
            self.run_install()

    def test_fallback_fill_setup_screen(self):
        t = self.tv(setup_screen=True, extra_supported=False)
        r = self.run_install()
        self.assertTrue(r["check"]["filled_setup"])
        self.assertFalse(r["check"]["setup_screen"])
        self.assertEqual(t.server_set, SERVER)
        self.assertIn("shell input text 192.168.50.10:8899", t.log)

    def test_no_launch(self):
        t = self.tv()
        r = self.run_install(launch=False)
        self.assertEqual(r["check"], {})
        self.assertFalse(t.running)


@unittest.skipUnless(os.environ.get("SAVTV_TEST_ADB_TARGET"), "émulateur de test non défini (SAVTV_TEST_ADB_TARGET)")
class TestEmulator(unittest.TestCase):
    """Vrai adb contre un émulateur Android TV À NOUS (jamais une télé réelle)."""

    def test_install_on_emulator(self):
        host, port = os.environ["SAVTV_TEST_ADB_TARGET"].rsplit(":", 1)
        assert host in ("127.0.0.1", "localhost"), "ce test ne vise que l'émulateur local"
        server = os.environ.get("SAVTV_TEST_SERVER", "http://10.0.2.2:8897")
        ev = []
        r = A.install({"ip": host, "platform": "android"}, server, ev.append, connect_port=int(port),
                      force=bool(os.environ.get("SAVTV_TEST_FORCE")))
        self.assertTrue(r["ok"])
        self.assertTrue(r["check"]["running"])
        self.assertEqual(r["app_id"], PKG)


if __name__ == "__main__":
    unittest.main(verbosity=2)
