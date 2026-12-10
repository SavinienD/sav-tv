"""Tests hors ligne de dlchain (chaîne de téléchargement) : python -m unittest test_dlchain -v (dans pc\)."""
import base64, hashlib, json, os, re, socket, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dlchain


class T(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp()

    def test_pbkdf2_format_qbittorrent(self):
        v = dlchain.pbkdf2('motdepasse')
        m = re.fullmatch(r'@ByteArray\(([^:]+):([^)]+)\)', v); self.assertTrue(m)
        salt, dk = base64.b64decode(m.group(1)), base64.b64decode(m.group(2))
        self.assertEqual(len(salt), 16)
        self.assertEqual(dk, hashlib.pbkdf2_hmac('sha512', b'motdepasse', salt, 100000, 64))

    def test_ini_set_garde_le_reste(self):
        p = os.path.join(self.d, 'q.ini')
        open(p, 'w', encoding='utf-8').write('[Preferences]\nGeneral\\Locale=en\nAutre=1\n\n[Meta]\nMigrationVersion=12\n')
        dlchain.ini_set(p, {'Preferences': {'General\\Locale': 'fr', 'WebUI\\Port': 18085}, 'LegalNotice': {'Accepted': 'true'}})
        s = open(p, encoding='utf-8').read()
        self.assertIn('General\\Locale=fr', s); self.assertNotIn('Locale=en', s); self.assertIn('Autre=1', s)
        self.assertIn('WebUI\\Port=18085', s); self.assertIn('MigrationVersion=12', s); self.assertIn('[LegalNotice]\nAccepted=true', s)

    def test_xml_set_garde_la_cle(self):
        p = os.path.join(self.d, 'config.xml')
        open(p, 'w', encoding='utf-8').write('<Config><ApiKey>0123456789abcdef0123456789abcdef</ApiKey><Port>7878</Port><Branch>master</Branch></Config>')
        c = dlchain.xml_set(p, {'ApiKey': 'ffffffffffffffffffffffffffffffff', 'Port': 17878, 'BindAddress': '127.0.0.1'})
        self.assertEqual(c['ApiKey'], '0123456789abcdef0123456789abcdef')
        self.assertEqual(c['Port'], '17878'); self.assertEqual(c['BindAddress'], '127.0.0.1'); self.assertEqual(c['Branch'], 'master')
        c = dlchain.xml_set(os.path.join(self.d, 'neuf', 'config.xml'), {'ApiKey': 'a' * 32})
        self.assertEqual(c['ApiKey'], 'a' * 32)

    def test_port_free(self):
        s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(1); port = s.getsockname()[1]
        try: self.assertFalse(dlchain.port_free(port))
        finally: s.close()

    def test_categories_propres_aux_indexeurs(self):
        """Les catégories maison (>= 100000) suivent leur catégorie standard dans les capacités : Séries -> Sonarr, Films -> Radarr."""
        caps = [{'name': 'Lime', 'capabilities': {'categories': [
                    {'id': 5000, 'subCategories': [{'id': 5070}]}, {'id': 112972}, {'id': 2000}, {'id': 100467}, {'id': 3000}, {'id': 104627}]}},
                {'name': 'TPB', 'capabilities': {'categories': [
                    {'id': 3000}, {'id': 100100}, {'id': 2000, 'subCategories': [{'id': 2040}]}, {'id': 100201}, {'id': 5000}, {'id': 100205}]}}]
        ch = dlchain.Chain(self.d, self.d)
        ch.api = lambda app, path, *a, **k: caps
        c = ch._sync_cats()
        self.assertIn(112972, c['sonarr']); self.assertIn(100205, c['sonarr']); self.assertIn(5000, c['sonarr'])
        self.assertIn(100467, c['radarr']); self.assertIn(100201, c['radarr'])
        for x in (104627, 100100): self.assertNotIn(x, c['sonarr'] + c['radarr'])
        self.assertNotIn(112972, c['radarr'])

    def test_chaine_externe_respectee(self):
        os.makedirs(os.path.join(self.d, 'tv-relais'))
        p = os.path.join(self.d, 'tv-relais', 'dl_keys.json')
        json.dump({'radarr': {'url': 'http://127.0.0.1:7878', 'key': 'x'}}, open(p, 'w'))
        ch = dlchain.Chain(self.d, self.d)
        self.assertTrue(ch.external()); self.assertEqual(ch.install()['etat'], 'externe')
        json.dump({'managed': 'savtv'}, open(p, 'w')); self.assertFalse(ch.external())

    def test_ini_ok(self):
        p = os.path.join(self.d, 'q.ini')
        dlchain.ini_set(p, {'WebUI': {'LocalHostAuth': 'false', 'Password_PBKDF2': '"%s"' % dlchain.pbkdf2('bon')},
                            'Preferences': {'WebUI\\LocalHostAuth': 'false', 'WebUI\\Password_PBKDF2': '"%s"' % dlchain.pbkdf2('bon')}})
        self.assertTrue(dlchain.ini_ok(p, 'bon')); self.assertFalse(dlchain.ini_ok(p, 'autre'))
        dlchain.ini_set(p, {'WebUI': {'LocalHostAuth': 'true'}}); self.assertFalse(dlchain.ini_ok(p, 'bon'))
        self.assertFalse(dlchain.ini_ok(os.path.join(self.d, 'absent.ini'), 'bon'))

    def test_etat_illisible_jamais_vide(self):
        """Un état illisible ne doit jamais passer pour une chaîne neuve (sinon nouveau mot de passe qBittorrent -> bannissement)."""
        ch = dlchain.Chain(self.d, self.d)
        self.assertEqual(ch.state(), {})                       # absent : chaîne neuve
        os.makedirs(ch.dl); open(ch.statef, 'w').write('{"qbt": ')   # tronqué
        dlchain.time.sleep, old = (lambda s: None), dlchain.time.sleep
        try: self.assertRaises(RuntimeError, ch.state)
        finally: dlchain.time.sleep = old

    def test_non_installe(self):
        self.assertEqual(dlchain.Chain(self.d, self.d).status()['etat'], 'non installé')


if __name__ == '__main__':
    unittest.main()
