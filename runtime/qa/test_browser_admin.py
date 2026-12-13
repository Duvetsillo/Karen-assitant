import unittest
from browser_companion.admin import make_device


class BrowserAdminTests(unittest.TestCase):
    def setUp(self):
        self.policy = {'devices': {}, 'projects': [], 'retention_days': 14, 'origin': 'https://192.168.100.115:19443',
                       'readers': {'karen': {'key_hash': 'kept'}}, 'operator_hash': 'preserved'}

    def test_provisioning_preserves_existing_security_and_never_activates_capture(self):
        updated, pairing = make_device(self.policy, 'a' * 32, 'Edge personal', ['@public-filtered'], ['manual', 'history'], 90, 0)
        self.assertFalse(pairing['capture_active'])
        self.assertNotIn(pairing['key'], str(updated))
        self.assertEqual(updated['readers'], self.policy['readers'])
        self.assertEqual(updated['operator_hash'], 'preserved')
        self.assertEqual(self.policy['devices'], {})
        self.assertEqual(pairing['expires'], 90 * 86400)
        with self.assertRaises(ValueError):
            make_device(updated, 'a' * 32, 'Edge personal', ['@public-filtered'], ['history'], 90)

    def test_invalid_origins_permissions_and_lifetimes_are_rejected(self):
        for extension, sources, days in [('z'*32,['history'],90), ('a'*32,['root'],90), ('a'*32,['history'],366)]:
            with self.subTest(extension=extension, days=days), self.assertRaises(ValueError):
                make_device(self.policy, extension, 'Edge', ['@public-filtered'], sources, days)
