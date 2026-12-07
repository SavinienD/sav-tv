"""Tests LG webOS sans télé : paquet .ipk, clé, installation par SSH (fausse télé paramiko),
prolongation de session (faux serveur LG), adaptateur webOS dans Chrome headless.

    python -m unittest tests.test_webos -v        (depuis la racine savtv-tvsetup)

Ports : tout est sur 127.0.0.1 en ports éphémères (jamais 8899 ni 8898).
"""
from __future__ import annotations

import hashlib
import http.server
import io
import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
os.environ["SAVTV_TVSETUP_DATA"] = tempfile.mkdtemp(prefix="savtv_webos_data_")

import logging  # noqa: E402
import warnings  # noqa: E402

logging.getLogger("paramiko").setLevel(logging.CRITICAL)     # sondes TCP sur le faux SSH = bruit
warnings.simplefilter("ignore", ResourceWarning)

from savtv_tvsetup import common  # noqa: E402
from savtv_tvsetup import webos  # noqa: E402
from savtv_tvsetup.webos import devmode as dm  # noqa: E402
from savtv_tvsetup.webos import ipk as ipkmod  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _env import find_chrome  # noqa: E402
CHROME = find_chrome() or ""
REF_IPK_URL = ("https://github.com/webosbrew/youtube-webos/releases/download/v0.5.3/"
               "youtube.leanback.v4_0.5.3_all.ipk")      # construit par « ares-package -n » (@webos-tools/cli)
SCHEMA_URL = "https://raw.githubusercontent.com/webos-tools/cli/develop/files/schema/ApplicationDescription.schema"
# Ce que produit ares-package (relevé sur le paquet de référence ci-dessus, et lib/package.js) :
ARES_CONTROL_KEYS = ["Package", "Version", "Section", "Priority", "Architecture", "Installed-Size", "Maintainer",
                     "Description", "webOS-Package-Format-Version", "webOS-Packager-Version"]
ARES_CONTROL_FIXED = {"Section": "misc", "Priority": "optional", "Architecture": "all",
                      "Maintainer": "N/A <nobody@example.com>", "Description": "This is a webOS application.",
                      "webOS-Package-Format-Version": "2", "webOS-Packager-Version": "x.y.x"}


class QuietServer(http.server.ThreadingHTTPServer):
    """Sans getfqdn() : la résolution DNS inverse peut bloquer longtemps sur ce PC."""
    allow_reuse_address = False

    def server_bind(self):
        import socketserver
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def fake_app(d: Path) -> Path:
    if d.exists():
        shutil.rmtree(d)
    (d / "js").mkdir(parents=True)
    (d / "index.html").write_text("<!DOCTYPE html><html><body>Sav TV</body></html>", "utf-8")
    (d / "icon.png").write_bytes(b"\x89PNG fake logo")
    (d / "js" / "boot.js").write_text("var a=1;\n", "utf-8")
    (d / "old.ipk").write_bytes(b"ne pas embarquer")
    return d


def legacy_pem(key, passphrase: bytes) -> bytes:
    """Clé RSA en PEM traditionnel chiffré AES-128-CBC (format de webos_rsa)."""
    from cryptography.hazmat.primitives import padding, serialization
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    import base64

    der = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.TraditionalOpenSSL,
                            serialization.NoEncryption())
    iv = os.urandom(16)
    k = hashlib.md5(passphrase + iv[:8]).digest()            # EVP_BytesToKey(MD5), 16 octets = AES-128
    p = padding.PKCS7(128).padder()
    enc = Cipher(algorithms.AES(k), modes.CBC(iv)).encryptor()
    ct = enc.update(p.update(der) + p.finalize()) + enc.finalize()
    b64 = base64.b64encode(ct).decode()
    body = "\n".join(b64[i:i + 64] for i in range(0, len(b64), 64))
    return (f"-----BEGIN RSA PRIVATE KEY-----\nProc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,{iv.hex().upper()}\n\n"
            f"{body}\n-----END RSA PRIVATE KEY-----\n").encode()


# ============================================================ fausse télé LG

class FakeLgTv:
    """Serveur de clé (HTTP) + SSH « prisoner » (paramiko) qui imite le mode développeur webOS."""

    def __init__(self, passphrase="AB12CD", token="TokTest123", old_ssh=False, fail_install=False):
        import paramiko
        from cryptography.hazmat.primitives.asymmetric import rsa

        self.passphrase, self.token, self.old_ssh, self.fail_install = passphrase, token, old_ssh, fail_install
        self.user_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.pem = legacy_pem(self.user_key, passphrase.encode())
        self.pub = paramiko.RSAKey(key=self.user_key)
        self.host_key = paramiko.RSAKey.generate(2048)
        self.files, self.cmds, self.installed, self.launched = {}, [], {}, []
        self.key_server_on = True
        self.ssh_port, self.key_port = free_port(), free_port()
        self._stop = False
        self._ssh_sock = socket.socket()
        self._ssh_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._ssh_sock.bind(("127.0.0.1", self.ssh_port))
        self._ssh_sock.listen(5)
        self._ssh_sock.settimeout(0.3)
        threading.Thread(target=self._accept, daemon=True).start()
        tv = self

        class KeyH(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/webos_rsa" and tv.key_server_on:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.end_headers()
                    self.wfile.write(tv.pem)
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, *a):
                pass

        self._http = QuietServer(("127.0.0.1", self.key_port), KeyH)
        threading.Thread(target=self._http.serve_forever, daemon=True).start()

    @property
    def tv(self):
        return {"ip": "127.0.0.1", "platform": "lg", "ssh_port": self.ssh_port, "key_port": self.key_port,
                "mac": f"aa:bb:cc:00:{self.ssh_port % 256:02x}:01"}

    def close(self):
        self._stop = True
        self._http.shutdown()
        self._ssh_sock.close()

    def rekey(self, passphrase):
        """Mode développeur réactivé : nouvelle clé, nouvelle phrase."""
        import paramiko
        from cryptography.hazmat.primitives.asymmetric import rsa
        self.passphrase = passphrase
        self.user_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.pem = legacy_pem(self.user_key, passphrase.encode())
        self.pub = paramiko.RSAKey(key=self.user_key)

    # ---- SSH
    def _accept(self):
        while not self._stop:
            try:
                c, _ = self._ssh_sock.accept()
            except OSError:
                continue
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def _serve(self, sock):
        import paramiko
        tv = self

        class Srv(paramiko.ServerInterface):
            def __init__(self):
                self.cmds = {}

            def get_allowed_auths(self, username):
                return "publickey"

            def check_auth_publickey(self, username, key):
                ok = username == "prisoner" and key.asbytes() == tv.pub.asbytes()
                return paramiko.AUTH_SUCCESSFUL if ok else paramiko.AUTH_FAILED

            def check_channel_request(self, kind, chanid):
                return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

            def check_channel_exec_request(self, channel, command):
                # comme un vrai sshd : la réponse « exec ok » part avant toute sortie de la commande
                threading.Timer(0.05, tv._exec, args=(channel, command.decode())).start()
                return True

        disabled = {"pubkeys": ["rsa-sha2-512", "rsa-sha2-256"], "keys": ["rsa-sha2-512", "rsa-sha2-256"]} if self.old_ssh else {}
        t = paramiko.Transport(sock, disabled_algorithms=disabled)
        t.add_server_key(self.host_key)
        try:
            t.start_server(server=Srv())
        except Exception:
            return
        while t.is_active() and not self._stop:
            ch = t.accept(0.5)
            if ch is None:
                continue

    def _exec(self, ch, cmd):
        self.cmds.append(cmd)
        try:
            argv = shlex.split(cmd)
            if argv[:2] == ["/usr/bin/test", "-d"]:
                ch.send_exit_status(0)
            elif argv[0] == "/bin/cat" and len(argv) == 3 and argv[1] == ">":
                data = bytearray()
                while True:
                    b = ch.recv(65536)
                    if not b:
                        break
                    data += b
                self.files[argv[2]] = bytes(data)
                ch.send_exit_status(0)
            elif argv[0] == "/bin/cat" and argv[1] == dm.TOKEN_FILE:
                ch.sendall(self.token.encode())
                ch.send_exit_status(0)
            elif argv[0] == "/usr/bin/md5sum":
                d = self.files.get(argv[1])
                if d is None:
                    ch.sendall_stderr(b"md5sum: no such file\n")
                    ch.send_exit_status(1)
                else:
                    ch.sendall(f"{hashlib.md5(d).hexdigest()}  {argv[1]}\n".encode())
                    ch.send_exit_status(0)
            elif argv[0] == "/bin/rm":
                self.files.pop(argv[-1], None)
                ch.send_exit_status(0)
            elif argv[0] == dm.LUNA_SEND:
                uri, params = argv[-2], json.loads(argv[-1])
                if uri.endswith("/dev/install"):
                    assert argv[1] == "-i" and params["id"] == "com.ares.defaultName" and params["subscribe"] is True
                    blob = self.files.get(params["ipkUrl"])
                    ch.sendall(b'{"ticket":"1","subscribed":true,"returnValue":true}\n')
                    time.sleep(0.05)
                    if blob is None or self.fail_install:
                        ch.sendall(b'{"details":{"state":"install failed","reason":"FAILED_IPKG_INSTALL"},"returnValue":true,"subscribed":true}\n')
                    else:
                        res = ipkmod.inspect_ipk_bytes(blob)
                        pid = res["control"]["Package"]
                        for st in ("installing", "installed"):
                            ch.sendall(json.dumps({"details": {"packageId": pid, "state": st}, "returnValue": True,
                                                   "subscribed": True}).encode() + b"\n")
                            time.sleep(0.05)
                        self.installed[pid] = res
                    while not ch.closed and not self._stop:   # « -i » : reste ouvert jusqu'à ce qu'on coupe
                        time.sleep(0.05)
                    return
                if uri == "luna://com.webos.applicationManager/launch":
                    ok = params["id"] in self.installed
                    self.launched.append(params["id"])
                    ch.sendall(json.dumps({"returnValue": ok, "processId": "1001"} if ok else
                                          {"returnValue": False, "errorText": "not found"}).encode() + b"\n")
                    ch.send_exit_status(0)
                else:
                    ch.sendall(b'{"returnValue":false,"errorText":"Unknown method"}\n')
                    ch.send_exit_status(0)
            else:
                ch.sendall_stderr(f"sh: {argv[0]}: not found\n".encode())
                ch.send_exit_status(127)
        finally:
            try:
                ch.close()
            except Exception:
                pass


class FakeLgApi:
    """Faux developer.lge.com/secure : CheckDevModeSession / ResetDevModeSession."""

    def __init__(self, token="TokTest123", remaining_s=100 * 3600):
        self.token, self.remaining_s, self.calls = token, remaining_s, []
        api = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                q = urllib.parse.parse_qs(u.query)
                tok = (q.get("sessionToken") or [""])[0]
                name = u.path.rsplit("/", 1)[-1]
                api.calls.append((name, tok))
                if tok != api.token or api.remaining_s <= 0:
                    body = {"result": "fail", "errorCode": "401", "errorMsg": "invalid session"}
                elif name == "ResetDevModeSession.dev":
                    api.remaining_s = 1000 * 3600
                    body = {"result": "success"}
                else:
                    s = api.remaining_s
                    body = {"result": "success", "errorCode": "200", "errorMsg": f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"}
                b = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b)

            def log_message(self, *a):
                pass

        self.port = free_port()
        self._http = QuietServer(("127.0.0.1", self.port), H)
        threading.Thread(target=self._http.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.port}/secure/"

    def close(self):
        self._http.shutdown()


# ============================================================ tests

class TestIpk(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="savtv_ipk_t_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, version="1.0.0"):
        app = fake_app(self.tmp / "app")
        ipkmod.prepare_app_dir(app, version)
        return ipkmod.build_ipk(app, self.tmp / "out", mtime=1700000000)

    def test_versions(self):
        self.assertEqual(ipkmod.normalize_version("2026.12.07"), "2026.12.7")
        self.assertEqual(ipkmod.normalize_version("1.0"), "1.0.0")
        self.assertEqual(ipkmod.normalize_version(None), "1.0.0")

    def test_appinfo_schema(self):
        info = ipkmod.make_appinfo("1.2.3")
        for k in ("id", "main", "icon", "type", "title"):     # champs requis du schéma LG
            self.assertIn(k, info)
        self.assertEqual(info["id"], common.WEBOS_APP_ID)
        self.assertTrue(info["disableBackHistoryAPI"])
        self.assertEqual(info["resolution"], "1920x1080")
        try:
            import jsonschema
            schema = json.loads(urllib.request.urlopen(SCHEMA_URL, timeout=10).read())
        except Exception as e:
            self.skipTest(f"schéma LG indisponible : {e}")
        errs = [e.message for e in jsonschema.Draft4Validator(schema).iter_errors(info)]
        self.assertEqual(errs, [])

    def test_structure_like_ares(self):
        p = self.build("1.2.3")
        self.assertEqual(p.name, "fr.savinien.savtv_1.2.3_all.ipk")
        blob = p.read_bytes()
        self.assertTrue(blob.startswith(b"!<arch>\n"))
        # en-têtes ar : nom sur 16, mtime, uid/gid 0, mode 100644, taille, « `\n » (arFileHeader d'ares)
        hdr = blob[8:68]
        self.assertEqual(hdr[:16], b"debian-binary   ")
        self.assertEqual(hdr[28:48], b"0     0     100644  ")
        self.assertEqual(hdr[58:60], b"`\n")
        res = ipkmod.inspect_ipk(p)
        self.assertEqual(res["members"], ["debian-binary", "control.tar.gz", "data.tar.gz"])
        self.assertEqual(res["debian_binary"], "2.0\n")
        self.assertEqual(res["control_files"], ["control"])
        self.assertEqual(list(res["control"].keys()), ARES_CONTROL_KEYS)
        for k, v in ARES_CONTROL_FIXED.items():
            self.assertEqual(res["control"][k], v)
        self.assertEqual(res["control"]["Package"], common.WEBOS_APP_ID)
        self.assertEqual(res["control"]["Version"], "1.2.3")
        self.assertTrue(res["control_raw"].endswith("x.y.x\n"))
        app = f"usr/palm/applications/{common.WEBOS_APP_ID}"
        for f in ("appinfo.json", "index.html", "icon.png", "icon_80.png", "icon_130.png", "splash.jpg", "bgImage.jpg", "js/boot.js"):
            self.assertEqual(res["data"][f"{app}/{f}"][0], "f", f)
        self.assertNotIn(f"{app}/old.ipk", res["data"])
        self.assertEqual(res["packageinfo.json"], {"id": common.WEBOS_APP_ID, "version": "1.2.3", "app": common.WEBOS_APP_ID})
        self.assertEqual(res["appinfo.json"]["version"], "1.2.3")
        sizes = sum(v[2] for v in res["data"].values() if v[0] == "f")
        self.assertEqual(int(res["control"]["Installed-Size"]), sizes)
        # tar ustar, chemins relatifs « usr/... » sans « ./ » (comme node-tar dans ares)
        members = dict(ipkmod.read_ar(blob))
        import gzip
        raw = gzip.decompress(members["data.tar.gz"])
        self.assertEqual(raw[257:263], b"ustar\x00")
        self.assertTrue(raw.startswith(b"usr/"))

    def test_reproducible(self):
        a = self.build().read_bytes()
        b = self.build().read_bytes()
        self.assertEqual(hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest())

    def test_images(self):
        from PIL import Image
        app = fake_app(self.tmp / "app")
        ipkmod.prepare_app_dir(app)
        for name, size in (("icon_80.png", (80, 80)), ("icon_130.png", (130, 130)), ("splash.jpg", (1920, 1080)),
                           ("bgImage.jpg", (1920, 1080))):
            with Image.open(app / name) as im:
                self.assertEqual(im.size, size, name)
        self.assertEqual((app / "icon.png").read_bytes(), b"\x89PNG fake logo")   # logo du lanceur intact

    def test_same_layout_as_real_ares_package(self):
        """Compare avec un vrai .ipk produit par ares-package (youtube-webos, GitHub)."""
        try:
            blob = urllib.request.urlopen(REF_IPK_URL, timeout=30).read()
        except Exception as e:
            self.skipTest(f"paquet de référence indisponible : {e}")
        ref = ipkmod.inspect_ipk_bytes(blob)
        mine = ipkmod.inspect_ipk(self.build())
        for k in ("members", "control_files", "debian_binary"):
            self.assertEqual(mine[k], ref[k], k)
        self.assertEqual(list(mine["control"].keys()), list(ref["control"].keys()))
        for k in ARES_CONTROL_FIXED:
            self.assertEqual(mine["control"][k], ref["control"][k], k)
        self.assertEqual(list(mine["packageinfo.json"].keys()), list(ref["packageinfo.json"].keys()))
        rid, mid = ref["control"]["Package"], mine["control"]["Package"]
        dirs = lambda r, i: sorted(n.replace(i, "ID") for n, v in r["data"].items() if v[0] == "d" and n.count("/") <= 3)
        self.assertEqual(dirs(mine, mid), dirs(ref, rid))
        self.assertIn(f"usr/palm/packages/{rid}/packageinfo.json", ref["data"])
        self.assertIn(f"usr/palm/packages/{mid}/packageinfo.json", mine["data"])


class TestKey(unittest.TestCase):
    def test_legacy_pem_and_passphrase(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = legacy_pem(k, b"A1B2C3")
        self.assertIn(b"DEK-Info: AES-128-CBC", pem)
        pk = dm.load_key(pem, " a1b2c3 ")               # espaces et minuscules tolérés
        self.assertEqual(pk.get_bits(), 2048)
        with self.assertRaises(dm.BadPassphrase):
            dm.load_key(pem, "ZZZZZZ")
        with self.assertRaises(dm.BadPassphrase):
            dm.load_key(pem, None)

    def test_secrets_protected(self):
        b = dm.protect(b"A1B2C3")
        self.assertNotIn(b"A1B2C3", b)
        self.assertEqual(dm.unprotect(b), b"A1B2C3")
        st = dm.TvStore({"ip": "10.0.0.9"})
        st.set_secret("passphrase", "A1B2C3")
        self.assertNotIn(b"A1B2C3", (st.dir / "secrets.bin").read_bytes())
        self.assertEqual(st.secret("passphrase"), "A1B2C3")

    def test_parse_remaining(self):
        self.assertEqual(dm.parse_remaining("999:59:30"), 999 * 3600 + 59 * 60 + 30)
        self.assertEqual(dm.parse_remaining("00:00:01"), 1)
        self.assertIsNone(dm.parse_remaining(""))
        self.assertIsNone(dm.parse_remaining("--:--"))


class TestInstallFlow(unittest.TestCase):
    """Parcours complet contre une fausse télé (clé 9991 + SSH prisoner + luna) et un faux serveur LG."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="savtv_flow_"))
        app = fake_app(cls.tmp / "app")
        ipkmod.prepare_app_dir(app, "1.0.0")
        cls.ipk = ipkmod.build_ipk(app, cls.tmp / "out")
        cls.api = FakeLgApi()
        cls._lg = dm.LG_API
        dm.LG_API = cls.api.base

    @classmethod
    def tearDownClass(cls):
        dm.LG_API = cls._lg
        cls.api.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.api.remaining_s = 100 * 3600
        self.events = []

    def report(self, ev):
        self.events.append(ev)

    def run_install(self, tv, **params):
        return webos.install(tv, "http://192.0.2.10:8899", self.report, ipk=str(self.ipk), **params)

    def _full(self, old_ssh):
        t = FakeLgTv(old_ssh=old_ssh)
        try:
            with self.assertRaises(common.NeedUser) as cm:
                self.run_install(t.tv)
            self.assertEqual(cm.exception.field, "passphrase")
            self.assertEqual(cm.exception.image, "lg_passphrase.png")
            with self.assertRaises(common.NeedUser) as cm:
                self.run_install(t.tv, passphrase="WRONG1")
            self.assertEqual(cm.exception.field, "passphrase")
            self.assertIn("ne correspond pas", cm.exception.message)
            r = self.run_install(t.tv, passphrase="ab12cd")
            self.assertTrue(r["ok"])
            self.assertEqual(r["app_id"], common.WEBOS_APP_ID)
            self.assertEqual(r["version"], "1.0.0")
            self.assertIn(common.WEBOS_APP_ID, t.installed)
            self.assertEqual(t.launched, [common.WEBOS_APP_ID])
            self.assertEqual(t.files, {}, "le .ipk temporaire doit être effacé")
            self.assertTrue(any(c.startswith("/bin/cat > /media/developer/temp/") for c in t.cmds))
            self.assertEqual(r["session"]["remaining_h"], 1000.0)               # prolongé à l'installation
            self.assertEqual([c[0] for c in self.api.calls[-2:]], ["ResetDevModeSession.dev", "CheckDevModeSession.dev"])
            # 2e passage : tout est mémorisé (phrase + clé), aucune question ; idempotent
            t.key_server_on = False
            r2 = self.run_install(t.tv, launch=False)
            self.assertTrue(r2["ok"])
            self.assertEqual(t.launched, [common.WEBOS_APP_ID])
            # aucun secret en clair dans les données
            for f in dm.TvStore(t.tv).dir.iterdir():
                self.assertNotIn(b"AB12CD", f.read_bytes(), f.name)
                self.assertNotIn(b"TokTest123", f.read_bytes(), f.name)
        finally:
            t.close()

    def test_full_flow_modern_ssh(self):
        self._full(old_ssh=False)

    def test_full_flow_old_ssh_rsa_only(self):
        self._full(old_ssh=True)

    def test_devmode_off(self):
        tv = {"ip": "127.0.0.1", "platform": "lg", "ssh_port": free_port(), "key_port": free_port()}
        with self.assertRaises(common.NeedUser) as cm:
            self.run_install(tv)
        self.assertIsNone(cm.exception.field)
        self.assertEqual(cm.exception.image, "lg_devmode.png")
        self.assertGreaterEqual(len(cm.exception.steps), 4)

    def test_protected_tv_untouched(self):
        t = FakeLgTv()
        p = common.data_dir() / "protected.json"
        try:
            p.write_text(json.dumps({"macs": [t.tv["mac"]], "ips": []}), "utf-8")
            with self.assertRaises(common.InstallError) as cm:
                self.run_install(t.tv, passphrase="AB12CD")
            self.assertIn("protégée", cm.exception.message)
            self.assertEqual(webos.keepalive(t.tv)["status"], "skipped")
            self.assertEqual(t.cmds, [])                       # aucune commande SSH reçue
        finally:
            p.unlink(missing_ok=True)
            t.close()

    def test_key_server_off(self):
        t = FakeLgTv()
        t.key_server_on = False
        try:
            with self.assertRaises(common.NeedUser) as cm:
                self.run_install(t.tv, passphrase="AB12CD")
            self.assertEqual(cm.exception.image, "lg_keyserver.png")
            t.key_server_on = True
            self.assertTrue(self.run_install(t.tv, passphrase="AB12CD")["ok"])
        finally:
            t.close()

    def test_devmode_reactivated_new_key(self):
        t = FakeLgTv()
        try:
            self.assertTrue(self.run_install(t.tv, passphrase="AB12CD")["ok"])
            t.rekey("ZX98YW")                       # nouvelle clé côté télé
            with self.assertRaises(common.NeedUser) as cm:
                self.run_install(t.tv)
            self.assertEqual(cm.exception.field, "passphrase")
            self.assertTrue(self.run_install(t.tv, passphrase="ZX98YW")["ok"])
        finally:
            t.close()

    def test_install_refused(self):
        t = FakeLgTv(fail_install=True)
        try:
            with self.assertRaises(common.InstallError) as cm:
                self.run_install(t.tv, passphrase="AB12CD")
            self.assertIn("FAILED_IPKG_INSTALL", cm.exception.detail)
        finally:
            t.close()

    def test_keepalive_and_status(self):
        t = FakeLgTv()
        try:
            self.assertTrue(self.run_install(t.tv, passphrase="AB12CD")["ok"])
            self.api.remaining_s = 5 * 3600
            st = webos.status(t.tv)
            self.assertTrue(st["dev_mode_port"])
            self.assertTrue(st["session"]["expiring_soon"])                    # < 7 jours
            self.assertEqual(st["session"]["remaining_h"], 5.0)
            k = webos.keepalive(t.tv, self.report)
            self.assertEqual(k["status"], "ok")
            self.assertEqual(k["remaining_h"], 1000.0)
            self.assertFalse(k["expiring_soon"])
        finally:
            t.close()
        # télé éteinte : la prolongation marche quand même avec le jeton gardé
        self.api.remaining_s = 10 * 3600
        k = webos.keepalive(t.tv, self.report)
        self.assertEqual(k["status"], "ok")
        self.assertEqual(k["remaining_h"], 1000.0)
        # session épuisée : on le dit (il faudra réactiver le mode développeur)
        self.api.remaining_s = 0
        self.assertEqual(webos.keepalive(t.tv, self.report)["status"], "expired")


class TestShim(unittest.TestCase):
    """Lanceur + shim-webos.js + fausse appli dans Chrome headless ; touches envoyées par CDP
    (Input.dispatchKeyEvent = vraie frappe, comme la télécommande)."""

    @classmethod
    def setUpClass(cls):
        if not CHROME or not Path(CHROME).is_file():
            raise unittest.SkipTest("Chrome absent")
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("websocket-client absent")
        from savtv_tvsetup import appbuild
        cls.tmp = Path(tempfile.mkdtemp(prefix="savtv_shim_"))
        cls.port = free_port()
        cls.hits = []
        srv = f"http://127.0.0.1:{cls.port}"
        appbuild.stage(cls.tmp / "launcher", server=srv, platform="webos", hostnames=[])
        app_html = ("<!DOCTYPE html><html><head><title>app</title></head><body><div id='x'>appli</div>"
                    "<script>window.KEYLOG=[];document.addEventListener('keydown',function(e){KEYLOG.push(e.keyCode)});"
                    "window.ATV={on:true,S:{zone:'rows',src:'home'},key:function(){}};"
                    "window.webOS={platformBack:function(){window.EXITED=(window.EXITED||0)+1}};</script></body></html>")
        root, hits = cls.tmp, cls.hits

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                p = self.path.split("?")[0]
                if p == "/ping":
                    body, ct = b"ok", "text/plain"
                elif p == "/app/index.html":
                    body, ct = app_html.encode(), "text/html"
                elif p.startswith("/launcher/"):
                    f = root / p.lstrip("/")
                    if not f.is_file():
                        self.send_response(404); self.end_headers(); return
                    body = f.read_bytes()
                    ct = "text/html" if f.suffix == ".html" else "application/javascript" if f.suffix == ".js" else "image/png"
                else:
                    body, ct = b"{}", "application/json"
                self.send_response(200)
                self.send_header("Content-Type", ct)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        cls.http = QuietServer(("127.0.0.1", cls.port), H)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.cdp = _Cdp(f"{srv}/launcher/index.html")
        cls.cdp.wait("window.KEYLOG && !document.getElementById('svb')", 20)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.cdp.close()
        finally:
            cls.http.shutdown()
            shutil.rmtree(cls.tmp, ignore_errors=True)

    def key(self, code):
        self.cdp.key(code)
        time.sleep(0.15)

    def test_back_461_becomes_10009(self):
        self.cdp.eval("KEYLOG.length=0;ATV.S.zone='rows';0")
        self.key(461)
        self.assertEqual(self.cdp.eval("KEYLOG"), [10009])

    def test_back_at_root_exits(self):
        self.cdp.eval("KEYLOG.length=0;window.EXITED=0;ATV.S.zone='tabs';ATV.S.src='home';0")
        self.key(461)
        self.assertEqual(self.cdp.eval("window.EXITED"), 1)
        self.assertEqual(self.cdp.eval("KEYLOG"), [])
        self.cdp.eval("ATV.S.zone='rows';0")

    def test_colors_media_channels(self):
        self.cdp.eval("KEYLOG.length=0;0")
        for c in (403, 404, 405, 406, 415, 19, 413, 33, 34):
            self.key(c)
        self.assertEqual(self.cdp.eval("KEYLOG"), [403, 404, 405, 406, 415, 19, 413, 427, 428])

    def test_tizen_object(self):
        self.assertEqual(self.cdp.eval("tizen.tvinputdevice.getKey('ColorF0Red').code"), 403)
        self.assertEqual(self.cdp.eval("tizen.tvinputdevice.getKey('ChannelUp').code"), 427)
        self.assertEqual(self.cdp.eval("tizen.tvinputdevice.getSupportedKeys().length>20"), True)
        self.assertEqual(self.cdp.eval("tizen.application.getCurrentApplication().appInfo.id"), "SavTVlive1.savtv")
        self.assertEqual(self.cdp.eval("SAVTV_SHIM.platform"), "webos")
        # lancement d'appli : passe par luna (faux PalmServiceBridge)
        got = self.cdp.eval("""new Promise(function(res){var seen=[];
          window.PalmServiceBridge=function(){this.call=function(u,p){var me=this;seen.push([u,JSON.parse(p)]);
            setTimeout(function(){me.onservicecallback(JSON.stringify({returnValue:JSON.parse(p).id=='netflix'}))},10)}};
          tizen.application.launch('RN1MCdNq8t.Netflix',function(){res(seen)},function(){res('err')})})""")
        self.assertEqual(got, [["luna://com.webos.applicationManager/launch", {"id": "netflix"}]])
        ip = self.cdp.eval("""new Promise(function(res){
          window.PalmServiceBridge=function(){this.call=function(u,p){var me=this;setTimeout(function(){
            me.onservicecallback(JSON.stringify({returnValue:true,wifi:{state:'connected',ipAddress:'192.168.1.50',ssid:'Box'},wired:{state:'disconnected'}}))},10)}};
          tizen.systeminfo.getPropertyValue('WIFI_NETWORK',function(w){res([w.ipAddress,w.ssid,w.status])},function(){res('err')})})""")
        self.assertEqual(ip, ["192.168.1.50", "Box", "ON"])

    def test_samsung_commands_blocked(self):
        n0 = len([h for h in self.hits if h.startswith("/key/")])
        res = self.cdp.eval("""new Promise(function(res){var x=new XMLHttpRequest();x.onerror=function(){res('blocked')};
          x.onload=function(){res('sent')};x.open('GET',window.SAVTV_BOOT_SERVER+'key/KEY_POWER');x.send()})""")
        self.assertEqual(res, "blocked")
        ok = self.cdp.eval("""new Promise(function(res){var x=new XMLHttpRequest();x.onload=function(){res('sent')};
          x.onerror=function(){res('err')};x.open('GET',window.SAVTV_BOOT_SERVER+'ping');x.send()})""")
        self.assertEqual(ok, "sent")
        time.sleep(0.2)
        self.assertEqual(len([h for h in self.hits if h.startswith("/key/")]), n0)

    def test_no_js_errors(self):
        self.assertEqual([e for e in self.cdp.errors if "favicon" not in e], [])


class _Cdp:
    def __init__(self, url):
        import websocket
        self.port = free_port()
        self.profile = tempfile.mkdtemp(prefix="savtv_chrome_")
        self.proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={self.port}",
                                      f"--user-data-dir={self.profile}", "--window-size=1920,1080", "--no-first-run",
                                      "--no-default-browser-check", "--disable-background-networking", "--no-proxy-server",
                                      "about:blank"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tabs = None
        for _ in range(100):
            try:
                tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json", timeout=2).read())
                break
            except Exception:
                time.sleep(0.3)
        page = [t for t in tabs if t["type"] == "page"][0]
        self.ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30)
        self.n, self.errors = 0, []
        self.call("Runtime.enable")
        self.call("Page.enable")
        self.call("Page.navigate", url=url)

    def _pump(self, m):
        if m.get("method") == "Runtime.exceptionThrown":
            self.errors.append(m["params"]["exceptionDetails"].get("exception", {}).get("description", "exception"))
        elif m.get("method") == "Runtime.consoleAPICalled" and m["params"]["type"] == "error":
            self.errors.append(" ".join(str(a.get("value")) for a in m["params"]["args"]))

    def call(self, method, **params):
        self.n += 1
        i = self.n
        self.ws.send(json.dumps({"id": i, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == i:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m.get("result", {})
            self._pump(m)

    def eval(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r["result"].get("value")

    def wait(self, expr, timeout):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if self.eval(f"!!({expr})"):
                    return True
            except RuntimeError:
                pass
            time.sleep(0.2)
        raise AssertionError(f"délai dépassé : {expr}")

    def key(self, code):
        for t in ("rawKeyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", type=t, windowsVirtualKeyCode=code, nativeVirtualKeyCode=code)

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        if os.name == "nt":      # arbre de NOTRE Chrome seulement (son PID), pas les autres Chrome
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=30)
        else:
            self.proc.kill()
        try:
            self.proc.wait(20)
        except subprocess.TimeoutExpired:
            pass
        shutil.rmtree(self.profile, ignore_errors=True)


class TestBuildScript(unittest.TestCase):
    def test_build_webos_script(self):
        out = Path(tempfile.mkdtemp(prefix="savtv_bs_"))
        try:
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_webos.py"), "--out", str(out),
                                "--server", "http://192.0.2.10:8899"], capture_output=True, text=True, timeout=120,
                               stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            ipks = list(out.glob("SavTV_*_all.ipk"))
            self.assertEqual(len(ipks), 1, r.stdout)
            res = ipkmod.inspect_ipk(ipks[0])
            app = f"usr/palm/applications/{common.WEBOS_APP_ID}"
            for f in ("index.html", "boot.js", "boot-config.js", "shim.js", "appinfo.json", "icon_80.png"):
                self.assertIn(f"{app}/{f}", res["data"], f)
            self.assertEqual(res["appinfo.json"]["main"], "index.html")
        finally:
            shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
