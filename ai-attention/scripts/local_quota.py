"""Display only local quota snapshots. No accounts, chat files, network or refreshes."""
import base64
import json
import math
import os
import tempfile
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

GEMINI = Path.home() / '.ai-attention/gemini-limits.json'
SUPPORT = Path.home() / 'Library/Application Support'
if os.name=='nt':
    import winhost
    SUPPORT=winhost.support()
FRESH = 15 * 60
MAX_BYTES = 65536
# The upstream cache always creates a membership slot, even when unused.
# Never treat that legacy slot or a combined total as the monthly balance.
POOLS = {'limited': '月度通用积分', 'permanent': '永久积分'}


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _snapshot(path):
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError
    with path.open('rb') as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError
    return json.loads(raw)


def _item(label, value, unit, at, now, *, reset=None, expiry=None):
    if not _number(at) or not 0 < at <= now or not _number(value) or value < 0:
        raise ValueError
    if unit == '%' and value > 100:
        raise ValueError
    row = dict(label=label, value=value, unit=unit, at=at, stale=now-at >= FRESH)
    for key, end in (('resetsAt', reset), ('expiresAt', expiry)):
        if end is not None:
            if not _number(end) or end <= now:
                raise ValueError
            row[key] = end
    return row


def _cola(now):
    # Yuguang stores a normalized balance in its cache table. Never open the
    # billing history, read profile data, or load an application extension.
    path = SUPPORT / 'Yuguang/monitor.sqlite'
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError
    # Immutable SQLite cannot see a live WAL or a pending rollback journal.
    if any(p.exists() and p.stat().st_size for p in
           (Path(str(path) + '-wal'), Path(str(path) + '-journal'))):
        return [], '余光缓存正在写入'
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=.1)) as db:
        deadline = time.monotonic()+.15
        db.set_progress_handler(lambda: time.monotonic() >= deadline, 1000)
        db.execute('PRAGMA trusted_schema=OFF')
        rows = db.execute("SELECT ts, value FROM cache WHERE key='balance' AND length(value)<=? LIMIT 2",
                          (MAX_BYTES,)).fetchall()
    if len(rows) != 1:
        return [], '暂无可确认的积分余额'
    at, raw = rows[0]
    credits = json.loads(raw)['credits']
    items = []
    for key, label in POOLS.items():
        try:
            pool = credits[key]
            dates = []
            for field in ('next_expires_at', 'expires_at'):
                if pool.get(field) is not None:
                    d = datetime.fromisoformat(pool[field].replace('Z', '+00:00'))
                    if d.tzinfo is None:
                        raise ValueError
                    dates.append(d.timestamp())
            items.append(_item(label, pool['balance_credits'], '积分', at, now,
                               expiry=min(dates, default=None)))
        except (KeyError, ValueError, AttributeError, TypeError, OverflowError, OSError):
            continue
    return items, '分池记录，未核对账号' if items else '余额记录已到期或缺失'


def _grok(now):
    # Identify only the weekly quota cache by its encoded name before opening it.
    paths = []
    for f in (SUPPORT / 'Grok Bot/sand-client-persistence').glob('*.blob'):
        try:
            key = base64.b32decode(f.stem.upper() + '=' * (-len(f.stem) % 8))
        except ValueError:
            continue
        if key.endswith(b'.weekly-usage.cache'):
            paths.append(f)
            if len(paths) > 1:
                return [], '多个账号快照，无法确认当前账号'
    if not paths:
        raise FileNotFoundError
    data = _snapshot(paths[0])['value']['reading']
    used = data['usage']['percentUsed']
    stamp = data['readAtMs']
    end = data['usage'].get('nextResetMs')
    if not _number(stamp) or not _number(used) or not 0 <= used <= 100:
        raise ValueError
    at = stamp/1000
    if end is not None:
        if not _number(end) or end/1000 > at+7*86400+60:
            raise ValueError
        if end/1000 <= now:
            return [], '已过周重置时间，等待新的本机快照'
    elif now-at >= FRESH:
        return [], '周快照过旧且未记录重置时间'
    return [_item('周额度', round(100-used, 6), '%', at, now,
                  reset=end/1000 if end is not None else None)], '未核对账号'


# Known Yuguang/Gemini limits.json formats. Free text is never forwarded to a view.
_PCT = r'([0-9]{1,3}(?:\.[0-9]+)?)\s*%'
_CURRENT = re.compile(r'当前窗口剩余\s*' + _PCT + r'\s*·\s*页面重置时间\s*(\d{1,2}):(\d\d)')
_WEEK = re.compile(r'每周剩余\s*' + _PCT + r'\s*·\s*(\d{1,2})月(\d{1,2})日\s+(\d{1,2}):(\d\d)\s*重置')
_WINDOWS = {'周额度': r'每周(?:限额|额度)?|每週|本周|weekly(?: limit)?',
            '当前窗口': r'当前(?:用量|窗口|会话)|current session',
            '5 小时': r'(?:五|5)\s*小时(?:限额|额度)?|5[- ]hour(?: limit)?'}
_DIRECTION = r'(剩余|剩餘|已用|已使用|used|remaining)'


def _limit(text, at, now):
    if not isinstance(text, str) or len(text) > 300:
        return None
    d = datetime.fromtimestamp(at)
    m = _CURRENT.fullmatch(text)
    if m:
        # The native display omits the date. Only use the next occurrence of
        # the displayed local clock time, never a later day after an old reset.
        end = d.replace(hour=int(m[2]), minute=int(m[3]), second=0, microsecond=0)
        if end < d.replace(second=0, microsecond=0):
            end += timedelta(days=1)
        return _item('当前窗口', float(m[1]), '%', at, now, reset=end.timestamp())
    m = _WEEK.fullmatch(text)
    if m:
        for year in (d.year, d.year+1):
            end = datetime(year, *map(int, m.groups()[1:]))
            if at < end.timestamp() <= at + 7*86400+3600:
                return _item('周额度', float(m[1]), '%', at, now, reset=end.timestamp())
        return None
    # Browser captures can be bare percentages or mix adjacent windows.
    # Accept only one explicit label plus one direction, and only while fresh.
    if now-at >= FRESH:
        return None
    parts = [part.strip() for part in text.split('·')]
    if len(parts) != 2:
        return None
    label = next((name for name, pattern in _WINDOWS.items()
                  if re.fullmatch(pattern, parts[0], re.I)), None)
    if label is None:
        return None
    before = re.fullmatch(_DIRECTION + r'\s*' + _PCT, parts[1], re.I)
    after = re.fullmatch(_PCT + r'\s*' + _DIRECTION, parts[1], re.I)
    if not before and not after:
        return None
    direction, number = before.groups() if before else after.groups()[::-1]
    amount = float(number)
    if direction.lower() in ('used', '已用', '已使用'):
        amount = 100-amount
    return _item(label, round(amount, 6), '%', at, now)


def _gemini_rows(data, now):
    at, limits = data['time'], data['limits']
    if not _number(at) or not 0 < at <= now or not isinstance(limits, list):
        raise ValueError
    items = {}
    for text in limits:
        try:
            item = _limit(text, at, now)
        except (ValueError, OSError, OverflowError):
            continue
        if item:
            key = item['label']
            if items.get(key, item) != item:
                return [], '同一周期出现不同读数，无法确认'
            items[key] = item
    return list(items.values()), '独立应用，未核对账号' if items else '额度快照已过期或缺少明确读数'


def _gemini(now):
    # Select one complete snapshot. Never backfill a window from another account.
    snapshots = []
    for path in (GEMINI, SUPPORT / 'Yuguang/Gemini/limits.json'):
        try:
            data = _snapshot(path)
            at = data['time']
            if _number(at) and 0 < at <= now and isinstance(data['limits'], list):
                snapshots.append(data)
        except (OSError, TypeError, KeyError, ValueError, OverflowError, RecursionError):
            continue
    if not snapshots:
        raise FileNotFoundError
    return _gemini_rows(max(snapshots, key=lambda d: d['time']), now)


def _normalized_gemini(data, now):
    # Reconstruct the two allowlisted lines entirely from numbers. Do not
    # write raw accessibility data, arbitrary names, account fields or paths.
    if not isinstance(data, dict) or set(data) != {'time', 'current', 'week'}:
        raise ValueError
    at = data['time']
    if type(at) is not int or not 0 < at <= now:
        raise ValueError
    cur, week = data['current'], data['week']
    for parts, count in ((cur, 3), (week, 5)):
        if (not isinstance(parts, list) or len(parts)!=count or
                not _number(parts[0]) or not 0 <= parts[0] <= 100 or
                any(type(n) is not int or not 0 <= n <= 59 for n in parts[1:])):
            raise ValueError
    def left(used):
        return f'{100-used:.6f}'.rstrip('0').rstrip('.')
    lines = [f'当前窗口剩余 {left(cur[0])}% · 页面重置时间 {cur[1]:02d}:{cur[2]:02d}',
             f'每周剩余 {left(week[0])}% · {week[1]}月{week[2]}日 {week[3]:02d}:{week[4]:02d} 重置']
    if not all(_limit(line, at, now) for line in lines):
        raise ValueError
    return dict(time=at, limits=lines)


def remember_gemini(limits):
    """Cache a valid, newer observation. Polls of unchanged text do not renew it."""
    try:
        data = _normalized_gemini(limits, time.time())
        if GEMINI.is_symlink() or GEMINI.parent.is_symlink():
            return False
        try:
            old = _snapshot(GEMINI)
        except (FileNotFoundError, ValueError, RecursionError):
            old = None
        if isinstance(old, dict) and _number(old.get('time')):
            if old['time'] >= data['time'] or old.get('limits') == data['limits']:
                return False
        GEMINI.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=GEMINI.parent, delete=False) as f:
            temp = Path(f.name)
            try:
                if os.name!='nt':os.fchmod(f.fileno(), 0o600)
                f.write(json.dumps(data, ensure_ascii=False).encode())
                f.flush()
                os.replace(temp, GEMINI)
            finally:
                temp.unlink(missing_ok=True)
        return True
    except (OSError, TypeError, ValueError, OverflowError):
        return False


def providers(disabled=()):
    now = time.time()
    out = []
    for app, source, read in [('Cola', '余光积分余额快照', _cola),
                              ('Grok Bot', '本机周额度快照', _grok),
                              ('Gemini', '本机用量限额快照', _gemini)]:
        if app in disabled:
            continue
        try:
            items, note = read(now)
        except FileNotFoundError:
            items, note = [], '暂无本机快照'
        except (KeyError, TypeError, AttributeError, ValueError, OverflowError, OSError,
                sqlite3.Error, RecursionError):
            items, note = [], '本机快照暂不可读'
        if any(i['stale'] for i in items):
            note = '仅供回看，未核对账号'
        out.append(dict(app=app, source=source, note=note, items=items))
    return out
