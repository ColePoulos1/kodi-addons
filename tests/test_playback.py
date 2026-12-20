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
