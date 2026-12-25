"""Read numeric summaries from existing Codex Pulse caches, without starting it.

Pulse records local activity across sessions. Neither cache establishes the
currently signed-in account. Quota and token totals are independent measures.
"""
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

PULSE = Path.home() / 'Library/Application Support/Codex Pulse'
import os
if os.name=='nt':
    import winhost
    PULSE=winhost.support()/'Codex Pulse'
BEIJING = timezone(timedelta(hours=8))
WINDOWS = {300: 'fiveHour', 10080: 'week'}


def _rows(path, sql, params=()):
    try:
        if not path.is_file():
            return []
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=.1)) as db:
            # A locked, damaged, or unexpectedly unindexed cache must not block the panel.
            deadline = time.monotonic() + .25
            db.set_progress_handler(lambda: time.monotonic() >= deadline, 5000)
            return db.execute(sql, params).fetchall()
    except (OSError, sqlite3.Error):
        return []


@lru_cache(maxsize=1)
def _read(folder, day, minute):
    # Do not fill a missing window from an older observation or a different profile.
    limits = _rows(folder / 'quota.sqlite3', '''
        SELECT minutes, last, reset, ts FROM quota
        WHERE ts = (SELECT MAX(ts) FROM quota) AND minutes IN (300, 10080)
        GROUP BY minutes HAVING COUNT(*) = 1''')
    totals = _rows(folder / 'usage.sqlite3', '''
        SELECT SUM(CASE WHEN day = ? THEN tokens END), SUM(tokens), MAX(ts)
        FROM events WHERE day BETWEEN ? AND ?
        HAVING MIN(CASE WHEN typeof(tokens) = 'integer' AND tokens >= 0
                        AND typeof(ts) IN ('real','integer') AND ts > 0 THEN 1 ELSE 0 END) = 1''',
        (day, day[:8] + '01', day))
    return limits, totals


def summary():
    """Return only recorded values. Expiry is checked even on a cache hit."""
    now = time.time()
    day = datetime.fromtimestamp(now, BEIJING).date().isoformat()
    limits, totals = _read(PULSE, day, int(now // 60))
    result = dict(fiveHour=None, week=None, today=None, month=None, tokensAt=None)
    for minutes, used, reset, at in limits:
        if (minutes in WINDOWS and isinstance(used, (float, int)) and 0 <= used <= 100
                and isinstance(at, int) and 0 <= now - at < 900
                and isinstance(reset, int) and now < reset <= at + minutes * 60 + 60):
            result[WINDOWS[minutes]] = dict(remaining=round(100 - used, 6), resetsAt=reset, at=at)
    if totals:
        today, month, at = totals[0]
        if at <= now:
            result.update(today=today, month=month, tokensAt=int(at))
    return result if any(value is not None for value in result.values()) else {}
