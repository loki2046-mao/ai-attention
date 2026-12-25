"""Quota providers. UI reads snapshots only. Optional refreshes run off the request path."""
import json
import math
import os
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from http.client import HTTPConnection
from pathlib import Path

HOME = Path.home()
ROOT = HOME / '.ai-attention'
AG_CACHE = ROOT / 'antigravity-usage.json'
PREFS = ROOT / 'quota-refresh.json'
TTL = 900
PERIOD = 600
LOCK = threading.Lock()
_RUNNING = set()
_LAST = {}
GROUPS = {'Gemini Models': 'Gemini 组', 'Claude and GPT models': 'Claude / GPT 组',
          'Claude Models': 'Claude 组', 'Claude models': 'Claude 组'}
LENGTHS = {'5h': ('5 小时', 5*3600), 'weekly': ('周', 7*86400)}

def number(x):
    return type(x) in (int, float) and math.isfinite(x)

def local(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536: return {}
    try: return json.loads(path.read_bytes())
    except (OSError, ValueError, RecursionError): return {}

def atomic(path, obj):
    path.parent.mkdir(exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
        json.dump(obj,f,allow_nan=False)
    os.replace(f.name,path)

def normalize(data, at):
    if data.get('status')!='SUCCESS':return []
    groups=data['command']['data']['groups']
    result={}
    for group in groups:
        name=GROUPS.get(group.get('name'))
        if not name:continue
        # Use the model list when it unambiguously narrows the group.
        desc=group.get('description') or ''
        if name=='Claude / GPT 组' and 'Claude' in desc and 'GPT' not in desc:name='Claude 组'
        for b in group['buckets']:
            window=b.get('window')
            x=b.get('remaining_fraction')
            if window not in LENGTHS or not number(x) or not 0<=x<=1:continue
            end=None
            if b.get('reset_time'):
                try:
                    stamp=datetime.fromisoformat(b['reset_time'].replace('Z','+00:00'))
                    if stamp.tzinfo is None:continue
                    end=stamp.timestamp()
                    if not at<end<=at+LENGTHS[window][1]+120:continue
                except (ValueError,AttributeError,OSError,OverflowError):continue
            label=name+' · '+LENGTHS[window][0]
            if label in result:return []
            result[label]=dict(label=label,at=at,value=round(x*100,3),unit='%')
            if end:result[label]['resetsAt']=end
    return list(result.values())

def refresh_ag():
    exe=next((p for p in (HOME/'.local/bin/agy',Path('/opt/homebrew/bin/agy'),Path('/usr/local/bin/agy'))
              if p.is_file() and os.access(p,os.X_OK)),None)
    if os.name=='nt':
        import winhost
        exe=winhost.binary('agy')
    if not exe:return
    env={k:v for k,v in os.environ.items() if k in ('HOME','USER','LOGNAME','TMPDIR','LANG','PATH','SHELL','LC_ALL','LC_CTYPE')}
    if os.name=='nt':env=winhost.client_env()
    # No prompts, account secrets, application installs or model fallbacks.
    with tempfile.TemporaryDirectory(prefix='yl-quota-') as wd:
        reply=subprocess.run([str(exe),'usage','--json'],env=env,cwd=wd,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=30)
    if reply.returncode or len(reply.stdout)>262144:return
    rows=normalize(json.loads(reply.stdout),int(time.time()))
    if rows:atomic(AG_CACHE,rows)

def ag():
    now=time.time()
    cache=local(AG_CACHE)
    valid={n+' · '+w[0] for n in GROUPS.values() for w in LENGTHS.values()}
    items=[]
    for row in cache if isinstance(cache,list) else []:
        if not isinstance(row,dict):continue
        at,value,end=row.get('at'),row.get('value'),row.get('resetsAt')
        if row.get('label') not in valid or not number(at) or not 0<at<=now:continue
        if not number(value) or not 0<=value<=100:continue
        if end is not None and (not number(end) or end<=now):continue
        if end is None and now-at>=TTL:continue
        item=dict(label=row['label'],value=value,unit='%',at=at,stale=now-at>=TTL)
        if end:item['resetsAt']=end
        items.append(item)
    return dict(app='Antigravity',source='反重力 CLI',items=items,
                note='组内共享，与独立 Gemini 分开' if items else '暂无有效的分组额度')

def refresh_cola():
    # Ask only the already running local Yuguang service for a normal overview.
    # The account and billing adapters belong to Yuguang. Read the resulting cache separately.
    def read(path):
        conn=HTTPConnection('127.0.0.1',19685,timeout=24)
        try:
            conn.request('GET',path)
            res=conn.getresponse()
            if res.status!=200:return {}
            if path=='/api/health':return json.loads(res.read(1024))
            res.read(1000000)
        finally:conn.close()
    service=read('/api/health')
    if service.get('ok') is True and service.get('app')=='cola-monitor':read('/api/glance')

def background(disabled):
    # Off on a clean install. Never let a provider delay controls or other providers.
    try: prefs=local(PREFS)
    except OSError:return
    if not isinstance(prefs,dict):return
    def work(name,read):
        try:read()
        except Exception:pass
        finally:
            with LOCK:_RUNNING.discard(name)
    for app,read in [('Antigravity',refresh_ag),('Cola',refresh_cola)]:
        if app in disabled or prefs.get(app) is not True:continue
        with LOCK:
            if app in _RUNNING or time.monotonic()-_LAST.get(app,-1e6)<PERIOD:continue
            _LAST[app]=time.monotonic()
            _RUNNING.add(app)
        threading.Thread(target=work,args=(app,read),daemon=True).start()

def codex(data):
    rows=[]
    for key,label in [('fiveHour','5 小时'),('week','周额度')]:
        w=data.get(key)
        if not isinstance(w,dict):continue
        at,x,end=w.get('at'),w.get('remaining'),w.get('resetsAt')
        if (all(number(v) for v in (at,x,end)) and 0<=x<=100 and
                0<=time.time()-at<TTL and end>time.time()):
            rows.append(dict(label=label,unit='%',at=at,value=x,resetsAt=end,stale=False))
    return dict(app='Codex',source='Codex Pulse',items=rows,
                note='本机记录，未核对账号' if rows else '暂无有效的额度记录')

def providers(disabled,usage,*,refresh=False):
    def isolated(fn):
        try:return fn()
        except Exception:return None
    if refresh:isolated(lambda:background(disabled))
    result=[]
    if 'Codex' not in disabled:result.append(isolated(lambda:codex(usage)))
    if 'Antigravity' not in disabled:result.append(isolated(ag))
    def others():
        import local_quota
        return local_quota.providers(disabled)
    result.extend(isolated(others) or [])
    if 'ZCode' not in disabled:
        def zcode():
            import zquota
            return zquota.provider()
        result.append(isolated(zcode))
    return [p for p in result if p and p['app'] not in disabled]
