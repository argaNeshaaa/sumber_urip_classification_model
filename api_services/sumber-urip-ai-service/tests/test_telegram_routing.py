import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experiments'))
import telegram_demo
from telegram_quota import TrialQuota


class RoutingTests(unittest.TestCase):
    def test_route_matrix(self):
        for mode, uid, expected in [
            ('dual', 1, 'backend'), ('dual', 2, 'mock'),
            ('dual', 3, 'mock'), ('mock', 1, 'mock'),
            ('mock', 3, 'mock'), ('backend', 1, 'backend'),
            ('backend', 3, None),
        ]:
            with self.subTest(mode=mode, uid=uid):
                self.assertEqual(telegram_demo.route_mode(mode, uid, {1, 2}, {1}), expected)

    def test_dual_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'quota.sqlite3')
            env = {
                'TELEGRAM_BOT_TOKEN': 'test',
                'TELEGRAM_ALLOWED_USER_IDS': '1,2',
                'TELEGRAM_LIVE_ALLOWED_USER_IDS': '1',
                'TELEGRAM_LIVE_APPROVED': 'true',
                'TELEGRAM_LIVE_BRANCH_ID': 'BR02',
                'TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES': 'rekanan',
                'TELEGRAM_LIVE_CUSTOMER_TYPE': 'rekanan',
                'TELEGRAM_DATA_MODE': 'dual',
                'TELEGRAM_MOCK_AI_BASE_URL': 'http://127.0.0.1:8003',
                'TELEGRAM_LIVE_AI_BASE_URL': 'http://127.0.0.1:8001',
                'TELEGRAM_MOCK_AI_SERVICE_KEY': 'mock-test-key',
                'TELEGRAM_LIVE_AI_SERVICE_KEY': 'live-test-key',
                'TELEGRAM_QUOTA_DB': path,
            }
            updates, requests, sent = [], [], []
            def add(uid, message, kind='private', chat_id=None):
                updates.append({'update_id': len(updates)+1, 'message': {
                    'from': {'id': uid}, 'chat': {'id': uid if chat_id is None else chat_id, 'type': kind},
                    'text': message}})
            add(1, '/id')
            add(2, '/id')
            add(3, '/id')
            add(1, 'live query')
            add(2, 'allowed mock query')
            add(3, '/backend')
            for i in range(6):
                add(3, 'public query')
            add(3, 'forged identity', chat_id=1)
            add(3, '/id', chat_id=1)
            add(3, '/id', kind='group')
            add(3, '/id')
            add(1, 'group query', kind='group')

            class Response:
                def __init__(self, data): self.data = data
                def raise_for_status(self): pass
                def json(self): return self.data

            class Client:
                def __init__(self, base_url, **kw):
                    self.telegram = 'telegram.org' in base_url
                    self.mode = 'backend' if ':8001/' in base_url else 'mock'
                    self.polled = False
                def __enter__(self): return self
                def __exit__(self, *args): pass
                def get(self, *args, **kw): return Response({'data_mode': self.mode})
                def post(self, endpoint, **kw):
                    if self.telegram:
                        if endpoint == 'getUpdates':
                            if self.polled: raise KeyboardInterrupt
                            self.polled = True
                            return Response({'ok': True, 'result': updates})
                        sent.append(kw['json'])
                        return Response({'ok': True, 'result': {}})
                    requests.append((self.mode, kw['headers']['X-API-Key'], kw['json']))
                    return Response({'data_mode': self.mode, 'status': 'ready', 'answer': self.mode + ' answer'})

            with patch.dict(os.environ, env, clear=True), patch.object(telegram_demo.httpx, 'Client', Client):
                with self.assertRaises(KeyboardInterrupt):
                    telegram_demo.main()
            self.assertEqual([(m,k,p['message']) for m,k,p in requests],
                [('backend','live-test-key','live query'), ('mock','mock-test-key','allowed mock query')]
                + [('mock','mock-test-key','public query')]*5)
            for mode, key, payload in requests:
                branch, customer = ('BR02','rekanan') if mode=='backend' else ('BR03','umum')
                self.assertEqual(payload['branch_id'], branch)
                self.assertEqual(payload['allowed_branch_ids'], [branch])
                self.assertEqual(payload['customer_type'], customer)
                self.assertEqual(payload['allowed_customer_types'], [customer])
            id_replies=[x for x in sent if 'Telegram User ID Anda:' in x['text']]
            self.assertEqual([x['chat_id'] for x in id_replies], [1,2,3,3])
            for reply in id_replies:
                self.assertIn(f"ID Anda: {reply['chat_id']}.",reply['text'])
            self.assertIn('Akses backend disetujui',id_replies[0]['text'])
            self.assertIn('0/5',id_replies[-1]['text'])
            self.assertEqual(TrialQuota(path).remaining(3), 0)
            self.assertEqual(TrialQuota(path).remaining(1), 5)
            self.assertEqual(TrialQuota(path).remaining(2), 5)
            self.assertTrue(any('seluruh 5 pesan gratis' in x['text'] for x in sent))
            self.assertFalse(any(x['chat_id']==3 and 'backend answer' in x['text'] for x in sent))


if __name__ == '__main__':
    unittest.main()
