import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'addons/plugin.video.fenselect/resources/lib'))
from modules import fs_retry as retry

A = dict(hash='AAA', cache_provider='TorBox', scrape_provider='external')
CLOUD = dict(fs_hash='aaa', scrape_provider='tb_cloud')
B = dict(hash='BBB', cache_provider='TorBox', scrape_provider='external')


class RetryTests(unittest.TestCase):
    def setUp(self):
        profile = tempfile.TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        self.profile = profile.name

    def begin(self, episode=1):
        return retry.Attempt(self.profile, 'episode', '123', 1, episode)

    def test_stop_reclick_and_return(self):
        with patch.object(retry.time, 'time', return_value=100):
            self.begin().stopped(A)
            second = self.begin()
            self.assertEqual(second.order([CLOUD, A, B]), [B])
            second.stopped(B)
            self.assertEqual(self.begin().order([A, B]), [])
            self.assertEqual(self.begin(2).order([A, B]), [A, B])
        with patch.object(retry.time, 'time', return_value=221):
            self.assertEqual(self.begin().order([A, B]), [B, A])
            self.assertEqual(self.begin().order([A]), [A])

    def test_stale_stop(self):
        old = self.begin()
        self.begin().stopped(B)
        old.stopped(A)
        self.assertFalse(old.current())
        self.assertEqual(self.begin().order([A, B]), [A])

    def test_route_budget(self):
        attempt = self.begin()
        self.assertTrue(attempt.take(A))
        self.assertFalse(attempt.take(A))
        self.assertTrue(attempt.take(CLOUD))
        self.assertEqual(sum(attempt.take(dict(A, hash=str(i))) for i in range(50)),
                         retry.MAX_ROUTES - 2)
        attempt = self.begin()
        attempt.take(A)
        with patch.object(retry.time, 'monotonic', return_value=attempt.deadline):
            self.assertFalse(attempt.take(B))

    def test_signed_url_is_not_identity(self):
        self.assertEqual(retry.identity(dict(CLOUD, fs_hash='', id='https://example.invalid/a', name='movie')),
                         retry.identity(dict(CLOUD, fs_hash='', id='https://example.invalid/b', name='movie')))
