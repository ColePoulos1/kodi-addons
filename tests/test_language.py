import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'addons/plugin.video.fenselect/resources/lib'))
from modules import fs_language as language


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.profile = tempfile.TemporaryDirectory()
        self.addCleanup(self.profile.cleanup)
        self.dialog = Mock()
        self.settings = Mock()
        self.settings.fs_language.return_value = 0
        kodi = Mock()
        kodi.convertLanguage.side_effect = lambda value, _: {'ja': 'jpn', 'en': 'eng'}.get(value, value)
        modules = {
            'xbmc': kodi, 'xbmcgui': Mock(Dialog=Mock(return_value=self.dialog)),
            'modules.settings': self.settings,
            'modules.kodi_utils': Mock(addon_profile=lambda: self.profile.name)
        }
        mocks = patch.dict(sys.modules, modules)
        mocks.start()
        self.addCleanup(mocks.stop)
        rpc = patch.object(language, '_rpc', return_value={'value': 'en'})
        self.rpc = rpc.start()
        self.addCleanup(rpc.stop)
        self.meta = dict(tmdb_id=12, media_type='episode', original_language='ja', genre='Animation')

    def test_cancel_and_remember_across_episodes(self):
        self.dialog.select.side_effect = [-1, 0, 2, 1]
        self.assertIs(language.choose(self.meta), False)
        self.settings.fs_language.assert_called_with('tv')
        first = language.choose(self.meta)
        self.assertEqual(first, language.choose(dict(self.meta, episode=2)))
        self.assertEqual(self.dialog.select.call_count, 2)
        language.override(dict(kind='tv', tmdb_id='12'))
        self.assertEqual(language.choose(self.meta)['mode'], 2)

    def test_movie_anime_keyword_and_matching_audio(self):
        self.settings.fs_language.return_value = 1
        language.choose(dict(self.meta, media_type='movie', keywords={'keywords': [{'id': 210024}]}))
        self.settings.fs_language.assert_called_once_with('anime')
        self.assertIsNone(language.choose({}))
        self.assertIsNone(language.choose(dict(self.meta, original_language='en')))
        self.dialog.select.assert_not_called()

    def test_dual_audio_forced_subtitles_and_alternative(self):
        self.settings.fs_language.return_value = 1
        choice = language.choose(self.meta)
        player = Mock()
        streams = dict(audiostreams=[dict(index=0, language='eng'), dict(index=1, language='jpn')],
                       subtitles=[dict(index=0, language='eng', isforced=True)])
        self.rpc.return_value = streams
        self.assertFalse(language.apply(player, choice))
        self.dialog.yesno.return_value = True
        dub = language.alternative(choice)
        self.assertTrue(language.apply(player, dub))
        self.assertFalse(language.alternative(dub))
        self.dialog.yesno.assert_called_once()
        player.setAudioStream.assert_called_with(0)
        player.setSubtitleStream.assert_not_called()
        streams['subtitles'].append(dict(index=1, language='en'))
        self.assertTrue(language.apply(player, choice))
        player.setAudioStream.assert_called_with(1)
        player.setSubtitleStream.assert_called_once_with(1)
        player.showSubtitles.assert_called_once_with(True)
        self.assertEqual(language.order([{}, streams], choice), [streams, {}])
        self.rpc.return_value = {}
        self.assertTrue(language.apply(player, choice))
