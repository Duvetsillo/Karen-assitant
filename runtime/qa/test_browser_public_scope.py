from datetime import datetime, timezone
import unittest
import uuid
from browser_companion.privacy import clean_record


class PublicScopeTests(unittest.TestCase):
    def row(self, url, kind='history'):
        return {'id': str(uuid.uuid4()), 'kind': kind, 'url': url, 'title': 'Public guide',
                'query': '', 'at': datetime.now(timezone.utc).isoformat(), 'project': ''}

    def test_global_scope_requires_explicit_marker(self):
        row = self.row('https://www.wikipedia.org/?discard=1')
        with self.assertRaises(PermissionError):
            clean_record(row, ['docs.python.org'])
        self.assertEqual(clean_record(row, ['@public-filtered'])['url'], 'https://www.wikipedia.org/')

    def test_global_scope_never_overrides_local_sensitive_or_workspace_exclusions(self):
        for url in ['http://www.wikipedia.org/', 'https://127.0.0.1/', 'https://router.lan/',
                    'https://host.corp/', 'https://host.home.arpa/', 'https://host.ts.net/',
                    'https://mail.google.com/', 'https://paypal.com/', 'https://github.com/private/project',
                    'https://example.com/login', 'https://a:b@example.com/']:
            with self.subTest(url=url), self.assertRaises((ValueError, PermissionError)):
                clean_record(self.row(url), ['@public-filtered'])
