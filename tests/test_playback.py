"""Drive the built resolver and Kodi callbacks without network access."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'build/plugin.video.fenselect/resources/lib/modules'
sys.path.insert(0, str(ROOT / 'addons/plugin.video.fenselect/resources/lib'))
from modules import fs_retry
import modules


def methods(file, names, env):
    tree = ast.parse((LIB / (file + '.py')).read_text())
    tree.body = [node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name in names]
    exec(compile(tree, file, 'exec'), env)
    return type(file, (), {name: env[name] for name in names})


@unittest.skipUnless(LIB.exists(), 'Run tools/build.py first')
class PlaybackTests(unittest.TestCase):
    def setUp(self):
        profile = tempfile.TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        language = Mock()
        language.order.side_effect = lambda items, choice: items
        mocked = patch.object(modules, 'fs_language', language, create=True)
        mocked.start()
        self.addCleanup(mocked.stop)
        player = methods('player', ['fs_active', 'onPlayBackStopped', 'onPlayBackError'], {})
        player.fs_stopped = player.fs_error = player.fs_internal = False
        player.current_point = 42
        player.run = lambda p, url, src, num_episodes: self.open(p, src)
        self.env = env = dict(FenLightPlayer=player, kodi_utils=Mock(addon_profile=lambda: profile.name),
                               xbmc_monitor=lambda: Mock(abortRequested=lambda: False),
                               hide_busy_dialog=Mock(), sleep=Mock(), notification=Mock())
        source = methods('sources', ['play_file', 'playback_failed_action'], env)
        self.src = src = source()
        src.tmdb_id, src.media_type, src.season, src.episode = 42, 'episode', 1, 2
        src.background = src.limit_resolve = src.in_pack_fast_path = src.prescrape = False
        src.resolve_dialog_made = True
        src.progress_dialog = Mock(iscanceled=lambda: False)
        src.meta, src.failed_debrids, src.num_episodes = {}, set(), 1
        src.continue_resolve_check = lambda: True
        src.get_playback_percent = lambda no_seek: 0
        src._kill_progress_dialog = Mock()
        src.resolve_sources = Mock(return_value=True)
        self.items = [dict(scrape_provider='tb_cloud', quality='4K', size_label='', extraInfo='',
                           display_name=name, name=name, id=name) for name in 'ABC']

    def open(self, player, src):
        player.sources_object, player.playing_item = src, src.playing_item
        if player.playing_item['name'] == 'B':
            player.onPlayBackError()
        else:
            player.onPlayBackStopped()

    def test_stop_does_not_retry(self):
        self.src.play_file(self.items)
        self.assertEqual(self.src.resolve_sources.call_count, 1)
        self.assertTrue(self.src.cancel_all_playback)

    def test_resolve_failure_then_error_then_stop(self):
        self.src.resolve_sources.side_effect = [False, True, True]
        self.src.play_file(self.items)
        self.assertEqual(self.src.resolve_sources.call_count, 3)
        self.assertEqual(self.src.playback_percent, 42)
        self.assertTrue(self.src.cancel_all_playback)

    def test_exhaustion(self):
        self.src.resolve_sources.return_value = False
        self.src.play_file(self.items)
        self.assertEqual(self.src.resolve_sources.call_count, 3)
        self.env['notification'].assert_called_once()


@unittest.skipUnless(LIB.exists(), 'Run tools/build.py first')
class SelectionTests(unittest.TestCase):
    def setUp(self):
        env = dict(settings=Mock(fs_profile=lambda: 0), filter_keys={'3d': '[B]3D[/B]'},
                   filter_status=lambda key: 1, audio_filters=lambda: [], preferred_autoplay=lambda: [],
                   sort_to_top=lambda provider: True, cloud_scrapers=('tb_cloud',),
                   string_to_float=lambda value, fallback: float(value),
                   get_setting=lambda key, default: default)
        source = methods('sources', ['play_source', 'filter_results', 'filter_audio', 'special_filter'], env)
        self.src = src = source()
        src.autoplay, src.background = True, False
        src.meta = dict(duration=7200)
        src.media_type = 'movie'
        src.filter_size_method, src.include_unknown_size = 2, True
        src.folders_ignore_filters = True
        src.quality_filter = ['1080p']
        src._get_quality_rank = lambda quality: 2
        src.play_file = src.display_results = lambda items: items
        self.web = dict(scrape_provider='external', quality='1080p', fs_bytes=7200000000,
                        fs_size='exact', extraInfo='WEB')
        self.disc = dict(self.web, fs_bytes=1200000000, extraInfo='BLURAY')
        mocks = patch.dict(sys.modules, {'modules.display_capability': Mock(detect=lambda: None)})
        mocks.start()
        self.addCleanup(mocks.stop)

    def test_movie_manual_and_auto(self):
        items = [self.disc, self.web]
        self.src.autoplay = False
        self.assertIs(self.src.play_source(items), items)
        self.src.autoplay = True
        self.assertEqual(self.src.play_source(items), [self.web, self.disc])
        self.assertEqual(items, [self.disc, self.web])

    def test_background_pack_exclusions_and_pin(self):
        self.src.media_type = 'episode'
        self.src.background = True
        self.src.meta['ep_duration'] = 2700
        pack = dict(self.disc, from_pack_cache=True, scrape_provider='tb_cloud')
        items = [dict(pack, extraInfo='[B]3D[/B]'), dict(pack, fs_bytes=10000000001),
                 dict(pack, quality='4K'), self.web, pack]
        self.assertEqual(self.src.play_source(items), [pack, self.web])
