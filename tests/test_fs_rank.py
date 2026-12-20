import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'addons/plugin.video.fenselect/resources/lib'))
from modules.fs_rank import rank, rate


def candidate(gb, tags='WEB'):
    return dict(extraInfo=tags, quality='1080p', fs_bytes=gb * 1e9, fs_size='exact')


class Policy(unittest.TestCase):
    def test_movie(self):
        web, tiny, disc = candidate(7.2), candidate(1.2, 'BLURAY'), candidate(7.2, 'BLURAY')
        sources = [tiny, web, disc]
        for profile in (0, 1):
            self.assertEqual(rank(sources, dict(duration=7200), profile, []), [disc, web, tiny])
        self.assertEqual(sources, [tiny, web, disc])

    def test_animation(self):
        large, small = candidate(2.2), candidate(.55)
        meta = dict(ep_duration=1320, genre=['Animation'])
        for profile in (0, 2):
            self.assertIs(rank([large, small], meta, profile, [])[0], small)

    def test_pack(self):
        pack = dict(candidate(1.8), package='season', size=40)
        self.assertEqual(rate(pack, 2700), (40, 1))
        self.assertEqual(rate(dict(pack, fs_size='estimate'), 2700), (40, .5))
        for source in [dict(pack, fs_size='aggregate'), dict(size=40, package='season'), dict(size='nan')]:
            self.assertEqual(rate(source, 2700), (0, 0))

    def test_unknown_duration_and_preferences(self):
        first, second = candidate(5, 'ATMOS'), candidate(2, 'HEVC')
        self.assertIs(rank([first, second], {}, 0, [])[0], first)
        self.assertIs(rank([first, second], {}, 0, ['HEVC', 'ATMOS'])[0], second)

    def test_restoration(self):
        large, small = candidate(16), candidate(6)
        large['name'] = 'Restoration'
        self.assertIs(rank([small, large], dict(year=1935, duration=7200), 1, [])[0], large)
