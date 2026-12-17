import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experiments'))
import telegram_demo


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            'TELEGRAM_BOT_TOKEN': 'test',
            'TELEGRAM_ALLOWED_USER_IDS': '1,2',
            'TELEGRAM_LIVE_ALLOWED_USER_IDS': '1',
            'TELEGRAM_LIVE_APPROVED': 'true',
            'TELEGRAM_DATA_MODE': 'dual',
            'TELEGRAM_MOCK_AI_BASE_URL': 'http://127.0.0.1:8003',
            'TELEGRAM_LIVE_AI_BASE_URL': 'http://127.0.0.1:8001',
            'TELEGRAM_MOCK_AI_SERVICE_KEY': 'mock-test-key',
            'TELEGRAM_LIVE_AI_SERVICE_KEY': 'live-test-key',
            'TELEGRAM_LIVE_BRANCH_ID': 'BR02',
            'TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES': 'rekanan',
            'TELEGRAM_LIVE_CUSTOMER_TYPE': 'rekanan',
        }

    def reject(self, changes):
        env = self.env.copy()
        for key, value in changes.items():
            if value is None: env.pop(key, None)
            else: env[key] = value
        with patch.dict(os.environ, env, clear=True), patch.object(telegram_demo.httpx, 'Client') as client, patch.object(telegram_demo, 'TrialQuota') as quota:
            with self.assertRaises((ValueError, KeyError)):
                telegram_demo.main()
            client.assert_not_called()
            quota.assert_not_called()

    def test_explicit_operator_approval(self):
        for value in (None, '', 'false', 'TRUE', '1'):
            with self.subTest(value=value):
                self.reject({'TELEGRAM_LIVE_APPROVED': value})

    def test_legacy_backend_requires_approval(self):
        self.reject({'TELEGRAM_DATA_MODE': 'backend', 'TELEGRAM_LIVE_APPROVED': None})

    def test_live_ids_must_be_subset(self):
        for value in (None, '', '3', '1,3', '0', '-1', '1.0', '1,,2', '4503599627370496'):
            with self.subTest(value=value):
                self.reject({'TELEGRAM_LIVE_ALLOWED_USER_IDS': value})
        self.assertEqual(telegram_demo.route_mode('dual', 3, {1,2}, {3}), 'mock')

    def test_invalid_general_ids(self):
        for value in ('', '0', '-1', 'abc', '1,', '1.0', '4503599627370496'):
            with self.subTest(value=value):
                self.reject({'TELEGRAM_ALLOWED_USER_IDS': value})

    def test_live_branch_must_be_explicit(self):
        for value in (None, '', 'BR99'):
            with self.subTest(value=value):
                self.reject({'TELEGRAM_LIVE_BRANCH_ID': value})

    def test_live_customer_scope_must_be_explicit(self):
        for changes in (
            {'TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES': None},
            {'TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES': 'admin'},
            {'TELEGRAM_LIVE_CUSTOMER_TYPE': None},
            {'TELEGRAM_LIVE_CUSTOMER_TYPE': 'umum'},
        ):
            with self.subTest(changes=changes):
                self.reject(changes)

    def test_dual_endpoint_separation(self):
        for url in ('http://127.0.0.1:8003', 'http://localhost:8001',
                    'https://example.com', 'http://127.0.0.1:8001/path',
                    'http://127.0.0.1:8001?x=1', 'http://user@127.0.0.1:8001'):
            with self.subTest(url=url):
                self.reject({'TELEGRAM_LIVE_AI_BASE_URL': url})

    def test_missing_credentials(self):
        for key in ('TELEGRAM_MOCK_AI_SERVICE_KEY','TELEGRAM_LIVE_AI_SERVICE_KEY'):
            for value in (None, '', ' '):
                with self.subTest(key=key, value=value):
                    self.reject({key: value})


if __name__ == '__main__':
    unittest.main()
