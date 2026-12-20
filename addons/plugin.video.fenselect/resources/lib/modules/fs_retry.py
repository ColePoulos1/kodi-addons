"""Request budget and private, profile-local playback history."""

import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import closing

RECLICK_SECONDS = 120
MAX_ROUTES = 12
RETRY_SECONDS = 90


def _key(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def identity(item):
    # The enclosing row already scopes a torrent to one movie/episode. The
    # debrid resolver may only know the episode's path after opening the pack.
    torrent = item.get('fs_hash') or item.get('hash')
    if torrent:
        return _key('torrent', torrent.lower())
    provider = item.get('scrape_provider')
    handle = item.get('id')
    if provider == 'folders':
        handle = item.get('url_dl') or item.get('url')
    if not handle or '://' in str(handle) and provider != 'folders':
        handle = item.get('name')
    return _key(provider, str(handle).split('?')[0].replace('\\', '/'), bool(item.get('usenet')))


class Attempt:
    def __init__(self, profile, media_type, tmdb, season, episode):
        self.db = os.path.join(profile, 'playback.db')
        self.title = _key(media_type, str(tmdb), str(season), str(episode))
        self.token = uuid.uuid4().hex
        self.tried = set()
        self.skipped = set()
        self.rejected = []
        self.resume = None
        self.last = self.deadline = None
        self.count = 0
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS attempts '
                       '(title TEXT PRIMARY KEY, token TEXT, file TEXT, stopped REAL, skipped TEXT)')
            db.execute('INSERT OR IGNORE INTO attempts(title) VALUES (?)', (self.title,))
            db.execute('UPDATE attempts SET token=? WHERE title=?', (self.token, self.title))
            self.last, stopped, skipped = db.execute(
                'SELECT file, stopped, skipped FROM attempts WHERE title=?', (self.title,)).fetchone()
            if stopped and 0 <= time.time() - stopped <= RECLICK_SECONDS:
                self.skipped.update(json.loads(skipped))
                self.skipped.add(self.last)

    def current(self):
        with closing(sqlite3.connect(self.db)) as db:
            return bool(db.execute('SELECT 1 FROM attempts WHERE title=? AND token=?',
                                   (self.title, self.token)).fetchone())

    def stopped(self, item):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('UPDATE attempts SET file=?, stopped=?, skipped=? WHERE title=? AND token=?',
                       (identity(item), time.time(), json.dumps(sorted(self.skipped)), self.title, self.token))

    def exhausted(self):
        # The next explicit Play may start over, even inside the reclick window.
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('DELETE FROM attempts WHERE title=? AND token=?', (self.title, self.token))

    def order(self, sources):
        eligible = [item for item in sources if identity(item) not in self.skipped]
        return sorted(eligible, key=lambda item: identity(item) != self.last)

    def take(self, item):
        now = time.monotonic()
        if self.deadline is None:
            self.deadline = now + RETRY_SECONDS
        file = identity(item)
        route = (file, item.get('cache_provider'), item.get('scrape_provider'), item.get('pack_tier'))
        if (file in self.skipped or route in self.tried or self.count >= MAX_ROUTES - bool(self.rejected)
                or now >= self.deadline):
            return False
        self.count += 1
        self.tried.add(route)
        return True
