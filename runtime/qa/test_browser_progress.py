import unittest
import uuid
from browser_companion.progress import normalize


class BrowserProgressTests(unittest.TestCase):
    def setUp(self):
        self.report = {'job_id': str(uuid.uuid4()), 'start': 0, 'end': 1000000,
                       'status': 'delivered', 'scanned': 50, 'filtered': 2, 'prepared': 48, 'windows_done': 2}

    def test_reported_completion_does_not_assert_complete_history(self):
        result = normalize(self.report, 0, 1000)
        self.assertFalse(result['complete_history_verified'])
        self.assertEqual(result['provenance'], 'browser_reported')

    def test_reports_never_accept_page_content_or_extend_dates_and_limits(self):
        for patch in [{'url': 'https://example.com'}, {'end': float('inf')}, {'prepared': -1}, {'status': 'verified'}, {'scanned': True}]:
            with self.subTest(patch=patch), self.assertRaises((ValueError, PermissionError)):
                normalize({**self.report, **patch}, 0, 1000)
        with self.assertRaises(PermissionError):
            normalize(self.report, 10, 1000)
