"""Read only ZCode's local billing/balance snapshots. Never request a refresh."""
import json
import time
from functools import lru_cache
from pathlib import Path


ROOT = Path.home() / '.zcode'
APP = Path('/Applications/ZCode.app')
TAIL = 512 * 1024


@lru_cache(maxsize=4)
def _receipt(path, size, modified):
    """Cache only the time and numeric grant fields, never the raw receipt."""
    with path.open('rb') as stream:
        stream.seek(max(0, size - TAIL))
        tail = stream.read(TAIL)
    for line in reversed(tail.split(b'\n')):
        if b'/billing/balance' not in line or b'"payload"' not in line or len(line) > 65536:
            continue
        try:
            event = json.loads(line[line.index(b'{'):])
            if not event['url'].split('?', 1)[0].endswith('/zcode-plan/billing/balance'):
                continue
            payload = event['payload']
            if payload['code'] != 0 or event.get('success') is False:
                return ()
            data = payload['data']
            at, pools = data['server_time'], data['balances']
            if type(at) is not int or at <= 0 or not isinstance(pools, list):
                return ()
            grants = []
            for pool in pools:
                if pool.get('meter') != 'model_usage' or pool.get('unit_type') != 'token':
                    continue
                left, total, end = pool['remaining_units'], pool['total_units'], pool.get('expires_at')
                if type(left) is not int or type(total) is not int or not 0 <= left <= total <= 2**53-1:
                    return ()
                if end is not None and (type(end) is not int or not 0 < end < 253402300800):
                    return ()
                grants.append((left, end))
            return at, tuple(grants)
        except (KeyError, TypeError, AttributeError, ValueError, RecursionError):
            return ()
    return None


def provider():
    if not ROOT.is_dir() and not APP.is_dir():
        return None
    result = dict(app='ZCode', source='本机赠额记录', note='暂无赠额记录', items=[])
    folder = ROOT / 'v2/logs'
    if not folder.is_dir() or folder.is_symlink() or folder.parent.is_symlink():
        return result
    try:
        paths = [p for p in folder.glob('*.log') if not p.is_symlink() and p.is_file()]
        for path in sorted(paths, key=lambda p: p.stat().st_mtime_ns, reverse=True)[:3]:
            info = path.stat()
            receipt = _receipt(path, info.st_size, info.st_mtime_ns)
            if receipt is None:
                continue
            now = time.time()
            if not receipt or receipt[0] > now:
                result['note'] = '赠额记录待核实'
                return result
            at, grants = receipt
            active = [(left, end) for left, end in grants if end is None or end > now]
            if not active:
                result['note'] = '赠额已到期' if grants else '该记录无赠额'
                return result
            result['note'] = '仅含模型 Token 赠额'
            for i, (left, end) in enumerate(active, 1):
                label = '赠额' if len(active) == 1 else f'赠额 {i}'
                item = dict(label=label, value=left, unit='token', at=at, stale=now-at >= 900)
                if end is not None:
                    item['expiresAt'] = end
                result['items'].append(item)
            return result
    except OSError:
        result['note'] = '赠额记录不可读'
    return result
