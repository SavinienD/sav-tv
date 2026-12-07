"""Tests Samsung Tizen sans télé : signature identique au CLI officiel, certificats, connexion Samsung
(boucle locale), client sdb contre une FAUSSE télé (sdbd + API 8001 simulés), install() de bout en bout.

    python -m unittest tests.test_tizen -v        (depuis la racine savtv-tvsetup)

Ports : 127.0.0.1 en ports éphémères uniquement (jamais 8899/8898/8897, jamais une vraie télé).
Témoins de signature : tests/fixtures/tizen (produits par le CLI Tizen, voir son README.md ; aucun Java requis) ;
SAVTV_TIZEN_CLI=1 relance aussi le CLI isolé (build/tizen-cli) pour un témoin tout frais (~1 min).
"""
from __future__ import annotations

import base64
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
os.environ["SAVTV_TVSETUP_DATA"] = tempfile.mkdtemp(prefix="savtv_tizen_data_")

from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import padding, rsa  # noqa: E402

from savtv_tvsetup import common  # noqa: E402
from savtv_tvsetup import tizen  # noqa: E402
from savtv_tvsetup.tizen import certs, sdb as sdbmod, signing, tvinfo  # noqa: E402

FIX = Path(os.environ.get("SAVTV_TIZEN_FIXTURES") or (HERE / "fixtures" / "tizen"))   # versionnés
TEST_PW = "testpass123"           # certificat de TEST jetable (pas un secret)
APP_ID = tizen.APP_ID
tizen.VERIFY_TIMEOUT = 2.0         # la fausse télé répond tout de suite


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# ===================================================================== signature

class SignatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.author = signing.Signer.from_p12(FIX / "test-author.p12", TEST_PW)
        cls.dist = certs.tizen_distributor("legacy")

    def test_urlencode(self):
        self.assertEqual(signing.java_urlencode("img dir/a b&c.txt"), "img%20dir%2Fa%20b%26c.txt")
        self.assertEqual(signing.java_urlencode("données.txt"), "donn%C3%A9es.txt")
        self.assertEqual(signing.java_urlencode("x~y+z(1).txt"), "x%7Ey%2Bz(1).txt")
        self.assertEqual(signing.java_urlencode("e=f,g;h.txt"), "e%3Df,g%3Bh.txt")

    def test_identical_to_official_cli(self):
        """Même dossier + même certificat => mêmes octets que « tizen package » (3 jeux de noms)."""
        cases = sorted(p.name for p in (FIX / "app").iterdir())
        self.assertEqual(cases, ["base", "noms", "ponctuation"])
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td:
                work = Path(td) / "app"
                shutil.copytree(FIX / "app" / case, work)
                a, d = signing.sign_dir(work, self.author, self.dist)
                self.assertEqual(a, (FIX / "official" / case / "author-signature.xml").read_bytes())
                self.assertEqual(d, (FIX / "official" / case / "signature1.xml").read_bytes())

    def test_resign_official_wgt(self):
        """Re-signer le .wgt du CLI redonne les mêmes signatures."""
        with tempfile.TemporaryDirectory() as td:
            out = signing.resign_wgt(FIX / "official" / "base" / "cli.wgt", Path(td) / "r.wgt", self.author, self.dist)
            files = signing.read_wgt(out)
            self.assertEqual(files["author-signature.xml"], (FIX / "official" / "base" / "author-signature.xml").read_bytes())
            self.assertEqual(files["signature1.xml"], (FIX / "official" / "base" / "signature1.xml").read_bytes())
            cli_names = [i.filename for i in zipfile.ZipFile(FIX / "official" / "base" / "cli.wgt").infolist()]
            self.assertEqual([i.filename for i in zipfile.ZipFile(out).infolist()], cli_names)

    def test_verify_with_real_c14n(self):
        """Contrôle indépendant (lxml : vraie C14N exclusive / 1.1) des empreintes et de la valeur RSA."""
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "app"
            shutil.copytree(FIX / "app" / "noms", work)
            a, d = signing.sign_dir(work, self.author, self.dist)
            files = {p.relative_to(work).as_posix(): p.read_bytes() for p in work.rglob("*") if p.is_file()}
            ra = signing.verify_signature_xml(a, files)
            rd = signing.verify_signature_xml(d, files)
            self.assertTrue(ra["ok"], ra)
            self.assertTrue(rd["ok"], rd)
            files["index.html"] = b"modifie"
            self.assertFalse(signing.verify_signature_xml(a, files)["ok"])

    def test_cli_fresh(self):
        """(lent, optionnel) Relance le CLI officiel isolé et compare."""
        cli = ROOT / "build" / "tizen-cli" / "tools" / "ide" / "bin" / "tizen.bat"
        if os.environ.get("SAVTV_TIZEN_CLI") != "1" or not cli.exists() or os.name != "nt":
            self.skipTest("SAVTV_TIZEN_CLI=1 et build/tizen-cli requis")
        with tempfile.TemporaryDirectory() as td:
            ref = Path(td) / "cli"
            shutil.copytree(FIX / "app" / "base", ref)
            p = subprocess.run(["cmd", "/c", str(cli), "package", "-t", "wgt", "-s", "savtvtest", "--", str(ref)],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
            self.assertEqual(p.returncode, 0, p.stdout[-500:])
            mine = Path(td) / "py"
            shutil.copytree(FIX / "app" / "base", mine)
            a, d = signing.sign_dir(mine, self.author, self.dist)
            self.assertEqual(a, (ref / "author-signature.xml").read_bytes())
            self.assertEqual(d, (ref / "signature1.xml").read_bytes())


# ===================================================================== certificats

class CertTests(unittest.TestCase):
    def test_local_profile_stable_and_chains(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = certs.tizen_profile("legacy", Path(td))
            p2 = certs.tizen_profile("new", Path(td))
            self.assertEqual(p1.author.leaf, p2.author.leaf)            # même auteur = mises à jour OK
            self.assertEqual(p1.author.certs[1].issuer.rfc4514_string().split(",")[0], "CN=Tizen Developers Root")
            self.assertEqual(p2.author.certs[1].issuer.rfc4514_string().split(",")[0], "CN=Tizen Developers Root Class")
            for p in (p1, p2):
                ca = p.author.certs[1]
                ca.public_key().verify(p.author.leaf.signature, p.author.leaf.tbs_certificate_bytes,
                                       padding.PKCS1v15(), p.author.leaf.signature_hash_algorithm)
            self.assertEqual(p1.distributor.leaf.subject.rfc4514_string().split(",")[0], "CN=Tizen Public Distributor Signer")
            self.assertEqual(p2.distributor.leaf.subject.rfc4514_string().split(",")[0], "CN=Tizen Studio Public Signer")

    def test_pick_chain(self):
        import datetime as dt
        self.assertEqual(certs.pick_chain(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)), "legacy")
        self.assertEqual(certs.pick_chain(dt.datetime(2027, 2, 1, tzinfo=dt.timezone.utc)), "new")

    def test_distributor_csr_lists_duids(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        csr = x509.load_pem_x509_csr(certs._distributor_csr(key, ["ABCDEFGHIJ12", "ZZZZZZZZZZ99"], "a@b.c"))
        san = csr.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        uris = san.get_values_for_type(x509.UniformResourceIdentifier)
        self.assertEqual(uris, ["URN:tizen:packageid=", "URN:tizen:deviceid=ABCDEFGHIJ12", "URN:tizen:deviceid=ZZZZZZZZZZ99"])
        self.assertTrue(csr.is_signature_valid)

    def test_samsung_login_loopback(self):
        port = free_port()
        login = certs.SamsungLogin(port=port, timeout=30).start()
        self.assertIn("clientId=v285zxnl3h", login.url)
        self.assertIn(f"localhost%3A{port}%2Fsignin%2Fcallback", login.url)
        code = json.dumps({"access_token": "tok", "userId": "u1", "inputEmailID": "x@y.z"})

        def post(state):
            body = f"state={state}&code={urllib.parse.quote(code)}".encode()
            req = urllib.request.Request(f"http://127.0.0.1:{port}/signin/callback", data=body, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                return e.code
        import urllib.parse  # noqa: F401
        self.assertEqual(post("mauvais"), 400)
        self.assertIsNone(login.result)
        self.assertEqual(post(login.state), 200)
        self.assertEqual(login.wait(5)["userId"], "u1")
        self.assertIs(certs.SamsungLogin.current(), login)
        certs.SamsungLogin._current = None


# ===================================================================== fausse télé

class FakeTV:
    """sdbd + API 8001 simulés. ``mode`` règle la réponse de vd_appinstall."""

    def __init__(self, tizen="3.0", year="17", dev_mode=True, dev_ip="127.0.0.1", require_auth=False):
        self.tizen, self.year, self.dev_mode, self.dev_ip = tizen, year, dev_mode, dev_ip
        self.require_auth = require_auth
        self.installed = None                 # {"version", "author"}
        self.files = {}
        self.shell_log = []
        self.mode = "ok"
        self.sdb_port, self.api_port = free_port(), free_port()
        self._stop = False
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", self.sdb_port))
        self.srv.listen(5)
        self.srv.settimeout(0.3)
        threading.Thread(target=self._accept, daemon=True).start()
        tv = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/api/v2/":
                    body = {"device": {"model": f"{tv.year}_TEST_UHD", "modelName": "QE00TEST", "OS": "Tizen",
                                       "developerMode": "1" if tv.dev_mode else "0", "developerIP": tv.dev_ip,
                                       "duid": "FAKEDUID12345", "name": "[TV] Test", "wifiMac": "aa:bb"}}
                elif self.path.startswith("/api/v2/applications/") and tv.installed:
                    body = {"id": APP_ID, "name": "Sav TV", "running": False,
                            "version": tv.installed["version"], "visible": True}
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                data = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", self.api_port), H)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self._stop = True
        self.http.shutdown()
        self.srv.close()

    # --- sdbd ---
    def _accept(self):
        while not self._stop:
            try:
                c, _ = self.srv.accept()
            except (socket.timeout, OSError):
                continue
            threading.Thread(target=self._conn, args=(c,), daemon=True).start()

    @staticmethod
    def _rx(c):
        h = b""
        while len(h) < 24:
            x = c.recv(24 - len(h))
            if not x:
                raise EOFError
            h += x
        cmd, a0, a1, ln, chk, magic = struct.unpack("<6I", h)
        assert magic == cmd ^ 0xFFFFFFFF
        p = b""
        while len(p) < ln:
            x = c.recv(ln - len(p))
            if not x:
                raise EOFError
            p += x
        assert sum(p) & 0xFFFFFFFF == chk
        return cmd, a0, a1, p

    def _conn(self, c):
        try:
            cmd, a0, a1, p = self._rx(c)
            assert cmd == sdbmod.A_CNXN and p.startswith(b"host::")
            if self.require_auth:
                c.sendall(sdbmod.pack_frame(sdbmod.A_AUTH, 1, 0, os.urandom(20)))
                cmd, a0, _, p = self._rx(c)
                assert cmd == sdbmod.A_AUTH and a0 == 2 and len(p) == 256
                c.sendall(sdbmod.pack_frame(sdbmod.A_AUTH, 1, 0, os.urandom(20)))
                cmd, a0, _, p = self._rx(c)
                assert cmd == sdbmod.A_AUTH and a0 == 3
                blob = base64.b64decode(p.split(b" ")[0])
                assert len(blob) == 524 and struct.unpack("<I", blob[:4])[0] == 64
            c.sendall(sdbmod.pack_frame(sdbmod.A_CNXN, 0x01000000, 4096, b"device::fake"))
            rid = 1000
            while True:
                cmd, a0, a1, p = self._rx(c)
                if cmd != sdbmod.A_OPEN:
                    continue
                rid += 1
                service = p.rstrip(b"\0").decode()
                c.sendall(sdbmod.pack_frame(sdbmod.A_OKAY, rid, a0))
                if service == "sync:":
                    self._sync(c, rid, a0)
                else:
                    out = self._service(service)
                    for i in range(0, len(out), 4096):
                        c.sendall(sdbmod.pack_frame(sdbmod.A_WRTE, rid, a0, out[i:i + 4096]))
                        while self._rx(c)[0] != sdbmod.A_OKAY:
                            pass
                    c.sendall(sdbmod.pack_frame(sdbmod.A_CLSE, rid, a0))
                    while self._rx(c)[0] != sdbmod.A_CLSE:
                        pass
        except (EOFError, OSError):
            pass
        finally:
            c.close()

    def _sync(self, c, rid, lid):
        buf = b""
        path = None
        data = b""
        while True:
            cmd, a0, a1, p = self._rx(c)
            if cmd == sdbmod.A_CLSE:
                return
            if cmd != sdbmod.A_WRTE:
                continue
            c.sendall(sdbmod.pack_frame(sdbmod.A_OKAY, rid, lid))
            buf += p
            while len(buf) >= 8:
                tag, ln = buf[:4], struct.unpack("<I", buf[4:8])[0]
                if tag == b"DONE":
                    buf = buf[8:]
                    self.files[path] = data
                    c.sendall(sdbmod.pack_frame(sdbmod.A_WRTE, rid, lid, b"OKAY\0\0\0\0"))
                    while self._rx(c)[0] != sdbmod.A_OKAY:
                        pass
                    while self._rx(c)[0] != sdbmod.A_CLSE:
                        pass
                    c.sendall(sdbmod.pack_frame(sdbmod.A_CLSE, rid, lid))
                    return
                if len(buf) < 8 + ln:
                    break
                body, buf = buf[8:8 + ln], buf[8 + ln:]
                if tag == b"SEND":
                    path = body.decode().rsplit(",", 1)[0]
                elif tag == b"DATA":
                    data += body

    def _service(self, service: str) -> bytes:
        if service == "capability:":
            txt = (f"secure_protocol:disabled\nplatform_version:{self.tizen}\nprofile_name:tv\n"
                   "sdk_toolpath:/home/owner/share/tmp/sdk_tools\n")
            return bytes([len(txt) & 0xFF, 0]) + txt.encode()
        cmd = service[len("shell:"):]
        self.shell_log.append(cmd)
        if cmd == "0 getduid":
            return b"FAKEDUID12345\n"
        if cmd.startswith("0 vd_appinstall"):
            _, _, app_id, path = cmd.split(" ")
            files = signing.read_wgt(self.files[path])
            author = files["author-signature.xml"]
            import re
            version = re.search(rb'version="([^"]+)"', files["config.xml"].split(b"<widget", 1)[1]).group(1).decode()
            leaf = re.search(rb"<X509Certificate>\s*([^<]+)</X509Certificate>", author).group(1)
            if self.mode == "silent":                     # « completed » sans rien changer
                return f"app_id[{app_id}] installing[100]\napp_id[{app_id}] install completed\n".encode()
            if self.installed and self.installed["author"] != leaf:
                return (f"app_id[{app_id}] install failed[118, -12], reason: Check certificate error : :Package with "
                        "the same id and different certificate has been already installed:<-12>\n").encode()
            if self.mode == "reject_cert":
                return (f"app_id[{app_id}] install failed[118, -12], reason: Check certificate error : :Invalid "
                        "certificate chain in signature:<-3>\n").encode()
            self.installed = {"version": version, "author": leaf}
            return f"app_id[{app_id}] installing[0]\napp_id[{app_id}] installing[100]\napp_id[{app_id}] install completed\nspend time for wascmd is [1500]ms\ncmd_ret:0\n".encode()
        if cmd.startswith("0 vd_appuninstall"):
            self.installed = None
            return b"app_id[SavTVlive1.savtv] uninstalling[100]\napp_id[SavTVlive1.savtv] uninstall completed\n"
        if cmd == "0 rmfile":
            return b"rmfile completed\n"
        return b""


class SdbClientTests(unittest.TestCase):
    def test_frames(self):
        f = sdbmod.pack_frame(sdbmod.A_OPEN, 1, 0, b"shell:x\0")
        self.assertEqual(sdbmod.parse_header(f[:24])[:4], (sdbmod.A_OPEN, 1, 0, 8))
        self.assertEqual(sdbmod.duid_from_output("Failed open device: x\nABCDEFGHIJ123\n"), "ABCDEFGHIJ123")

    def test_client_against_fake_sdbd(self):
        for auth in (False, True):
            tv = FakeTV(require_auth=auth)
            try:
                with tempfile.TemporaryDirectory() as td:
                    dev = sdbmod.SdbDevice("127.0.0.1", tv.sdb_port, key_path=Path(td) / "k.pem").connect()
                    self.assertEqual(dev.capability()["platform_version"], "3.0")
                    self.assertEqual(dev.duid(), "FAKEDUID12345")
                    blob = os.urandom(300_000)
                    seen = []
                    dev.push(blob, "/home/owner/share/tmp/sdk_tools/x.wgt", progress=seen.append)
                    self.assertEqual(tv.files["/home/owner/share/tmp/sdk_tools/x.wgt"], blob)
                    self.assertEqual(seen[-1], 100.0)
                    self.assertEqual(dev.shell("0 rmfile").strip(), "rmfile completed")
                    dev.close()
            finally:
                tv.close()

    def test_verdicts(self):
        v = sdbmod.install_verdict
        self.assertTrue(v("app_id[a] installing[100]\napp_id[a] install completed")["ok"])
        self.assertEqual(v("install failed[118, -12], reason: Check certificate error : :Package with the same id "
                           "and different certificate has been already installed:<-12>")["kind"], "cert_mismatch")
        self.assertEqual(v("install failed[118, -12], reason: Check certificate error : :Certificate in signature "
                           "is not valid yet:<-7>")["kind"], "cert_not_yet_valid")
        self.assertEqual(v("install failed[118, -22]")["kind"], "id_blocked")
        self.assertEqual(v("install failed[118, -19]")["kind"], "parse_error")
        self.assertEqual(v("install failed[116]")["kind"], "no_space")
        self.assertFalse(v("cmd_ret:0")["ok"])


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp(prefix="savtv_tizen_inst_")
        os.environ["SAVTV_TVSETUP_DATA"] = self.data
        self.tv = FakeTV()
        certs.CALLBACK_PORT = free_port()
        self._ports = (tvinfo.API_PORT, tvinfo.SDB_PORT)
        tvinfo.API_PORT, tvinfo.SDB_PORT = self.tv.api_port, self.tv.sdb_port
        self.src = Path(self.data) / "src"
        self.src.mkdir()
        (self.src / "index.html").write_text("<html>lanceur</html>", "utf-8")
        (self.src / "boot.js").write_text("var a=1;", "utf-8")
        shutil.copyfile(common.WEBAPP_SRC / "icon.png", self.src / "icon.png") if (common.WEBAPP_SRC / "icon.png").exists() \
            else (self.src / "icon.png").write_bytes(b"png")
        self.events = []
        tizen.tvinfo.read_app.__defaults__  # noqa: B018

    def tearDown(self):
        tvinfo.API_PORT, tvinfo.SDB_PORT = self._ports
        self.tv.close()
        certs.SamsungLogin._current = None

    def run_install(self, **params):
        return tizen.install({"ip": "127.0.0.1", "platform": "samsung"}, "http://127.0.0.1:9", self.events.append,
                             app_src=str(self.src), **params)

    def test_devmode_off_needs_user(self):
        self.tv.dev_mode = False
        self.tv.srv.close()                       # port sdb fermé
        with self.assertRaises(common.NeedUser) as cm:
            self.run_install()
        self.assertEqual(cm.exception.image, "samsung_devmode.png")
        self.assertTrue(any("127.0.0.1" in s for s in cm.exception.steps))

    def test_wrong_pc_ip_needs_user(self):
        self.tv.dev_ip = "10.9.9.9"
        self.tv.srv.close()
        with self.assertRaises(common.NeedUser) as cm:
            self.run_install()
        self.assertIn("autre ordinateur", cm.exception.message)

    def test_full_install_then_update(self):
        r = self.run_install()
        self.assertTrue(r["ok"])
        self.assertEqual(r["certificate"], "tizen")
        self.assertEqual(self.tv.installed["version"], r["version"])
        wgt = self.tv.files["/home/owner/share/tmp/sdk_tools/savtv.wgt"]
        files = signing.read_wgt(wgt)
        self.assertIn('id="SavTVlive1.savtv"', files["config.xml"].decode())
        self.assertTrue(signing.verify_signature_xml(files["author-signature.xml"], files)["ok"])
        self.assertTrue(signing.verify_signature_xml(files["signature1.xml"], files)["ok"])
        self.assertIn("0 vd_appinstall SavTVlive1.savtv /home/owner/share/tmp/sdk_tools/savtv.wgt", self.tv.shell_log)
        # deuxième passage = mise à jour : même auteur, version supérieure, pas de désinstallation
        r2 = self.run_install()
        self.assertTrue(r2["ok"])
        self.assertGreater(tvinfo.version_tuple(r2["version"]), tvinfo.version_tuple(r["version"]))
        self.assertFalse(any(c.startswith("0 vd_appuninstall") for c in self.tv.shell_log))

    def test_other_author_asks_then_uninstalls(self):
        self.tv.installed = {"version": "1.4.12", "author": b"AUTRE"}
        with self.assertRaises(common.NeedUser) as cm:
            self.run_install()
        self.assertEqual(cm.exception.field, "allow_uninstall")
        r = self.run_install(allow_uninstall=True)
        self.assertTrue(r["ok"])
        self.assertEqual(r["version"], "1.4.13")
        self.assertTrue(any(c.startswith("0 vd_appuninstall") for c in self.tv.shell_log))

    def test_silent_no_update_is_detected(self):
        self.tv.installed = None
        self.tv.mode = "silent"
        with self.assertRaises(common.InstallError):
            self.run_install()

    def test_tizen7_needs_samsung_login(self):
        self.tv.tizen, self.tv.year = "7.0", "23"
        with self.assertRaises(common.NeedUser) as cm:
            self.run_install(open_browser=False, )
        self.assertEqual(cm.exception.kind, "samsung_login")
        self.assertTrue(any("account.samsung.com" in s for s in cm.exception.steps))

    def test_tizen7_with_samsung_auth(self):
        """Flux Samsung complet avec un faux serveur de certificats (même forme de réponses)."""
        self.tv.tizen, self.tv.year = "7.0", "23"
        ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        import datetime as dt
        from cryptography.x509.oid import NameOID

        def sign(csr_pem, cn):
            csr = x509.load_pem_x509_csr(csr_pem)
            now = dt.datetime.now(dt.timezone.utc)
            b = (x509.CertificateBuilder().subject_name(csr.subject)
                 .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)]))
                 .public_key(csr.public_key()).serial_number(x509.random_serial_number())
                 .not_valid_before(now).not_valid_after(now + dt.timedelta(days=3650)))
            return b.sign(ca_key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)
        calls = []

        def fake_post(url, fields, filename, data, timeout=60):
            calls.append((url, dict(fields)))
            if url == certs.AUTHOR_URL:
                return sign(data, "Samsung VD Author CA")
            if url == certs.DIST_V1_URL:
                return b"<?xml version='1.0'?><profile duid='FAKEDUID12345'/>"
            return sign(data, "VD DEVELOPER Public CA Class")
        old = certs._post
        certs._post = fake_post
        try:
            r = self.run_install(samsung_auth=json.dumps({"access_token": "t", "userId": "u", "inputEmailID": "a@b.c"}))
        finally:
            certs._post = old
        self.assertTrue(r["ok"])
        self.assertEqual(r["certificate"], "samsung")
        self.assertEqual([c[0] for c in calls], [certs.AUTHOR_URL, certs.DIST_V1_URL, certs.DIST_V3_URL])
        self.assertEqual(calls[1][1]["privilege_level"], "public")
        prof = certs.samsung_profile("FAKEDUID12345")
        self.assertIsNotNone(prof)
        self.assertEqual(prof.duids, ("FAKEDUID12345",))

    def test_rejected_tizen_cert_falls_back(self):
        self.tv.mode = "reject_cert"
        with self.assertRaises(common.NeedUser) as cm:
            self.run_install(open_browser=False)
        self.assertEqual(cm.exception.kind, "samsung_login")
        st = json.loads((certs.store() / "tvs.json").read_text("utf-8"))["127.0.0.1"]
        self.assertTrue(st["tried_new_chain"])
        self.assertEqual(st["certificate"], "samsung")


class TvInfoTests(unittest.TestCase):
    def test_parse(self):
        d = tvinfo.parse_device_info(json.dumps({"device": {"model": "17_KANTM_UHD", "developerMode": "1",
                                                            "developerIP": "1.2.3.4", "duid": "X"}}))
        self.assertEqual((d["year"], d["tizen_guess"], d["developer_mode"]), (17, "3.0", True))
        self.assertIsNone(tvinfo.parse_device_info("<html>routeur</html>"))
        self.assertEqual(tvinfo.tizen_from_year(23), "7.0")


if __name__ == "__main__":
    unittest.main()
