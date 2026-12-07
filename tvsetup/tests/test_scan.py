"""Tests de classification de scan.py sans réseau (sondes HTTP remplacées par des réponses types)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from savtv_tvsetup import scan  # noqa: E402

SAMSUNG = {"device": {"OS": "Tizen", "developerIP": "192.168.1.20", "developerMode": "1", "model": "19_MUSEL_UHD",
                      "modelName": "UE55RU7105", "name": "[TV] Salon", "wifiMac": "AA:BB:CC:DD:EE:FF"}, "name": "[TV] Salon"}


def fake_json(url, timeout=2.0):
    if ":8001/api/v2/" in url:
        return SAMSUNG
    return None


class T(unittest.TestCase):
    def setUp(self):
        self.p = [mock.patch.object(scan, "_json", side_effect=fake_json),
                  mock.patch.object(scan, "upnp_description", return_value={}),
                  mock.patch.object(scan, "_http", return_value=None)]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()

    def test_samsung(self):
        tv = scan.classify("192.168.1.30", {8001, 8002, 26101}, {"server": "Samsung-Linux/4.1", "st": set(), "usn": set(), "locations": set()}, None)
        self.assertEqual(tv["platform"], "samsung")
        self.assertEqual(tv["year"], 2019)
        self.assertEqual(tv["os_version"], "5.0")
        self.assertTrue(tv["dev_mode"])
        self.assertEqual(tv["dev_ip"], "192.168.1.20")
        self.assertEqual(tv["install"], "wgt")
        self.assertEqual(tv["mac"], "aa:bb:cc:dd:ee:ff")

    def test_lg(self):
        ss = {"server": "WebOS/4.1.0 UPnP/1.0", "st": {"urn:lge-com:service:webos-second-screen:1"}, "usn": set(), "locations": set()}
        tv = scan.classify("192.168.1.31", {3000, 3001}, ss, None)
        self.assertEqual((tv["platform"], tv["os_version"], tv["install"], tv["dev_mode"]), ("lg", "4.1.0", "ipk", False))
        tv = scan.classify("192.168.1.31", {3000, 3001, 9922}, ss, None)
        self.assertTrue(tv["dev_mode"])

    def test_android_tv_by_remote_service(self):
        md = {"services": {"_androidtvremote2._tcp": {"instance": "Salon", "port": 6466, "txt": {}},
                           "_googlecast._tcp": {"instance": "x", "port": 8009, "txt": {"md": "BRAVIA 4K", "fn": "Salon"}}}}
        tv = scan.classify("192.168.1.32", {8008, 8009, 6466}, None, md)
        self.assertEqual((tv["platform"], tv["install"], tv["model"], tv["name"]), ("android", "apk", "BRAVIA 4K", "Salon"))
        self.assertFalse(tv["dev_mode"])
        tv = scan.classify("192.168.1.32", {8008, 8009, 6466, 5555}, None, md)
        self.assertTrue(tv["dev_mode"])

    def test_plain_chromecast(self):
        md = {"services": {"_googlecast._tcp": {"instance": "x", "port": 8009, "txt": {"md": "Chromecast", "fn": "Chambre"}}}}
        tv = scan.classify("192.168.1.33", {8008, 8009}, None, md)
        self.assertEqual((tv["platform"], tv["install"]), ("cast", "cast"))

    def test_firetv(self):
        with mock.patch.object(scan, "upnp_description", return_value={"manufacturer": "Amazon", "modelName": "AFTMM", "friendlyName": "Fire TV de Maman"}):
            ss = {"server": "Linux", "st": {"urn:dial-multiscreen-org:service:dial:1"}, "usn": set(), "locations": {"http://192.168.1.34:60000/upnp/dev/x/desc"}}
            tv = scan.classify("192.168.1.34", {5555}, ss, None)
        self.assertEqual((tv["platform"], tv["install"], tv["brand"]), ("firetv", "apk", "Amazon"))

    def test_roku_and_others(self):
        with mock.patch.object(scan, "probe_roku", return_value={"platform": "roku", "brand": "TCL", "model": "65R635", "name": "Salon", "os": "Roku OS"}):
            tv = scan.classify("192.168.1.35", {8060}, None, None)
        self.assertEqual((tv["platform"], tv["install"]), ("roku", "web"))
        tv = scan.classify("192.168.1.36", {36669}, None, None)
        self.assertEqual((tv["platform"], tv["install"]), ("hisense", "web"))
        tv = scan.classify("192.168.1.37", set(), None, None)
        self.assertEqual(tv["platform"], "unknown")
        self.assertFalse(tv["is_tv"])

    def test_mdns_parse(self):
        import struct
        def name(n):
            return b"".join(bytes([len(p)]) + p.encode() for p in n.split(".")) + b"\x00"
        ptr_rd = name("Salon._googlecast._tcp.local")
        srv_rd = struct.pack(">HHH", 0, 0, 8009) + name("abc.local")
        txt_rd = bytes([7]) + b"md=Test" + bytes([8]) + b"fn=Salon"
        rr = lambda n, t, rd: name(n) + struct.pack(">HHIH", t, 1, 120, len(rd)) + rd  # noqa: E731
        pkt = struct.pack(">HHHHHH", 0, 0x8400, 0, 1, 0, 3) + rr("_googlecast._tcp.local", 12, ptr_rd) + \
            rr("Salon._googlecast._tcp.local", 33, srv_rd) + rr("Salon._googlecast._tcp.local", 16, txt_rd) + \
            rr("abc.local", 1, bytes([192, 168, 1, 40]))
        res = {}
        scan._parse_mdns(pkt, "192.168.1.99", res)
        svc = res["192.168.1.40"]["services"]["_googlecast._tcp"]
        self.assertEqual((svc["instance"], svc["port"], svc["txt"]["md"]), ("Salon", 8009, "Test"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
