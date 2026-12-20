"""Per-title playback language decisions. Kodi imports are deferred for testing."""
import json
import os
import sqlite3
from contextlib import closing


def _rpc(method, **params):
    import xbmc
    request = dict(jsonrpc='2.0', id=1, method=method, params=params)
    return json.loads(xbmc.executeJSONRPC(json.dumps(request))).get('result') or {}


def _code(value):
    import xbmc
    value = (value or '').strip().lower().replace('_', '-').split('-')[0]
    if value in ('', 'und', 'mul', 'zxx', 'default', 'original', 'forced_only', 'none'):
        return ''
    return (xbmc.convertLanguage(value, xbmc.ISO_639_2) or '').lower()


def _name(code):
    import xbmc
    return xbmc.convertLanguage(code, xbmc.ENGLISH_NAME) or code


def _saved(kind, tmdb_id, mode=None):
    from modules.kodi_utils import addon_profile
    if not tmdb_id:
        return 0
    path = os.path.join(addon_profile(), 'languages.db')
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS choices(kind TEXT, id INTEGER, mode INTEGER, PRIMARY KEY(kind,id))')
        key = (kind, tmdb_id)
        if mode == 0:
            db.execute('DELETE FROM choices WHERE kind=? AND id=?', key)
        elif mode:
            db.execute('INSERT OR REPLACE INTO choices VALUES (?,?,?)', key + (mode,))
        row = db.execute('SELECT mode FROM choices WHERE kind=? AND id=?', key).fetchone()
        return row[0] if row else 0


def override(params):
    from xbmcgui import Dialog
    mode = Dialog().select('Audio and subtitles', ['Prefer Sub', 'Prefer Dub', 'Forget choice'])
    if mode >= 0:
        _saved(params['kind'], params['tmdb_id'], (1, 2, 0)[mode])


def _anime(meta):
    tags = meta.get('keywords') or []
    if isinstance(tags, dict):
        tags = tags.get('results') or tags.get('keywords') or []
    return any(tag.get('id') == 210024 for tag in tags if isinstance(tag, dict))


def _labels(choice):
    return ['Sub · %s audio, %s subtitles' % (_name(choice['original']), _name(choice['sub'])),
            'Dub · %s audio' % _name(choice['dub'])]


def choose(meta):
    import xbmc
    from modules import settings
    from xbmcgui import Dialog
    original = _code(meta.get('original_language'))
    if not original:
        return None

    def preferred(setting):
        return _code(_rpc('Settings.GetSettingValue', setting='locale.' + setting).get('value'))

    audio = preferred('audiolanguage') or _code(xbmc.getLanguage())
    if not audio or audio == original:
        return None
    choice = dict(original=original, dub=audio, sub=preferred('subtitlelanguage') or audio)
    kind = 'movie' if meta.get('media_type', meta.get('mediatype')) == 'movie' else 'tv'
    key = (kind, meta.get('tmdb_id'))
    mode = _saved(*key) or settings.fs_language('anime' if _anime(meta) else kind)
    if not mode:
        mode = Dialog().select('Audio and subtitles', _labels(choice)) + 1
        if not mode:
            return False
        _saved(*key, mode)
    choice['mode'] = mode
    return choice


def alternative(choice):
    from xbmcgui import Dialog
    if not choice or choice.get('fallback'):
        return False
    mode = 3 - choice['mode']
    if Dialog().yesno('Requested tracks unavailable', 'Try ' + _labels(choice)[mode - 1] + '?'):
        return dict(choice, mode=mode, fallback=True)
    return False


def _track(streams, code, subtitle=False):
    """Return a Kodi stream index, None for unknown, or -1 for a mismatch."""
    unknown = False
    for stream in streams:
        if subtitle and (stream.get('isforced') or 'forced' in stream.get('name', '').lower()):
            continue
        language = _code(stream.get('language'))
        if not language:
            unknown = True
        elif language == code:
            return stream.get('index')
    return None if unknown else -1


def _indices(streams, choice):
    sub = choice['mode'] == 1
    audio = choice['original'] if sub else choice['dub']
    return (_track(streams.get('audiostreams', []), audio) if streams.get('audiostreams') else None,
            _track(streams['subtitles'], choice['sub'], True) if sub and 'subtitles' in streams else None)


def order(sources, choice):
    if not choice:
        return sources

    def priority(source):
        audio, subtitle = _indices(source, choice)
        if -1 in (audio, subtitle):
            return 2
        return int(audio is None or (choice['mode'] == 1 and subtitle is None))

    return sorted(sources, key=priority)


def apply(player, choice):
    if not choice:
        return True
    try:
        streams = _rpc('Player.GetProperties', playerid=1, properties=['audiostreams', 'subtitles'])
        audio, subtitle = _indices(streams, choice)
        if -1 in (audio, subtitle):
            return False
        if audio is not None:
            player.setAudioStream(audio)
        if subtitle is not None:
            player.setSubtitleStream(subtitle)
            player.showSubtitles(True)
    except (RuntimeError, ValueError, TypeError, KeyError):
        # Kodi cannot always enumerate streams during startup.
        pass
    return True
