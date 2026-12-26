"""Read-only, local, no model calls. Never return transcripts or paths."""
import hashlib, json, os, sqlite3, subprocess, time
from pathlib import Path
from contextlib import closing
HOME=Path.home()
DAY=86400

import re
TARGETS={}
def row(app,key,name,status,stamp=0):
    original=str(key)
    key=hashlib.sha256((app+str(key)).encode()).hexdigest()[:16]
    if app in ('Codex','Grok Bot') and re.fullmatch(r'[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}',original):
        TARGETS[(app,key)]=original
    if app=='Gemini':TARGETS[(app,key)]=original
    return dict(app=app,id=key,title=' '.join(str(name or '无标题').split())[:52],state=status,ts=int(stamp))

def db(file):
    return closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True,timeout=.35))

def codex(now):
    root=HOME/'.codex'
    with db(root/'state_5.sqlite') as a,db(root/'thread_history_1.sqlite') as b:
        for tid,title,unread,path in a.execute("""SELECT id,title,first_unread_turn,rollout_path FROM threads
        LEFT JOIN thread_read_receipts ON thread_id=id WHERE thread_source='user' AND archived=0
        ORDER BY updated_at DESC LIMIT 100"""):
            last=b.execute('SELECT status,started_at,completed_at FROM thread_turns WHERE thread_id=? ORDER BY rollout_ordinal DESC LIMIT 1',(tid,)).fetchone()
            if not last:continue
            state,start,end=last
            stamp=end or start or 0
            if state=='inProgress' and start:
                try:
                    p=Path(path).resolve()
                    if (root/'sessions') in p.parents:stamp=max(start,p.stat().st_mtime)
                except OSError:pass
            if not 0<=now-stamp<DAY:continue
            status={'completed':'new' if unread else 'done','interrupted':'stop','failed':'stop',
                    'inProgress':'busy' if now-stamp<300 else 'unknown'}.get(state,'unknown')
            yield row('Codex',tid,title,status,stamp)

def cola(now):
    root=HOME/'.cola'
    logs=root/'logs'
    if not logs.exists():raise FileNotFoundError()
    names={}
    for f in (root/'accounts').glob('*/coding-cola/sessions.json'):
        for entry in json.loads(f.read_bytes())['sessions']:
            names[str(entry['id'])]=entry
    for f in [logs/'trace-desktop-local.jsonl',*logs.glob('trace-coding-cola-*.jsonl')]:
        if not f.exists() or now-f.stat().st_mtime>DAY:continue
        ident=f.stem.removeprefix('trace-coding-cola-')
        if ident!='trace-desktop-local' and ident not in names:continue
        with f.open('rb') as h:
            h.seek(max(0,f.stat().st_size-262144))
            for line in reversed(h.readlines()):
                if b'"runId"' not in line:continue
                try:x=json.loads(line)
                except ValueError:continue
                if not x.get('runStartTime') or x.get('depth',0):continue
                stamp=(x.get('endTime') or x['runStartTime'])/1000
                if now-stamp>DAY:break
                e=names.get(ident,{})
                if x['type']=='run_end':
                    state='new' if e.get('unreadCount') else 'done'
                else:
                    stamp=f.stat().st_mtime
                    state='busy' if now-stamp<300 else 'unknown'
                yield row('Cola',ident,e.get('title') or '主聊天',state,stamp)
                break

def grok_request(entry, now, written, version):
    # Grok Bot 1.14.0 last-roster v4 uses null or an object, not a flag.
    # This cache is evidence of a request, never authority to approve it.
    pending=entry.get('awaitingUserResponse')
    if pending is None or pending is False:
        return dict(needs=False)
    uncertain=dict(needs=False,candidate=True)
    if version!=4 or not isinstance(pending,dict):
        return uncertain
    tab,reason,since=(pending.get(k) for k in ('tabId','reason','since'))
    if not all(isinstance(t,str) and t.strip() for t in (tab,reason)):
        return uncertain
    if type(since) not in (float,int) or not (now-DAY)*1000<since<=now*1000:
        return uncertain
    if not 0<=now-written<300 or since>int(written*1000)+5000:
        return uncertain
    if entry.get('viewerIsOwner') is not True or entry.get('isGroup') is not False or entry.get('isHiddenFromSidebar'):
        return uncertain
    copy=pending.get('reasonCopy')
    if copy is not None and (not isinstance(copy,dict) or copy.get('kind')!='auto_review_approval'):
        return uncertain
    approval=copy is not None or bool(re.match(r'^Approval needed(?:\s*:|\s*$)',reason.strip()))
    kind='approval' if approval else 'input'
    revision=hashlib.sha256(f'{tab}|{int(since)}|{kind}'.encode()).hexdigest()[:20]
    return dict(needs=True,needsKind=kind,requestRev=revision)

def grok(now,sources=None,roster_ids=None):
    root=HOME/'Library/Application Support/Grok Bot/sand-client-persistence'
    if os.name=='nt':
        import winhost
        root=winhost.support()/'Grok Bot/sand-client-persistence'
    # Inspect only the roster, never parse message history blobs.
    for f in sorted(root.rglob('*.blob'),key=lambda f:f.stat().st_mtime,reverse=True):
        with f.open('rb') as h:
            if b'"rows"' not in h.read(90):continue
            h.seek(0)
            written=os.fstat(h.fileno()).st_mtime
            roster=json.load(h)
            rows=roster['value']['rows']
            if not isinstance(rows,list):raise ValueError
        fresh=0<=now-written<300
        if sources is not None:
            sources['Grok Bot']='名单快照' if fresh else '名单已过期'
        for e in rows:
            if not isinstance(e,dict) or not isinstance(e.get('id'),str) or e.get('isRemovedFromSidebar'):continue
            # A visible sidebar may have unread activity for a Bot whose last
            # cached timestamp predates the 24 h activity cutoff. Keep only a
            # name-to-ID lookup for navigation, never revive an old request.
            name=e.get('name')
            if roster_ids is not None and isinstance(name,str) and name and not e.get('isHiddenFromSidebar'):
                key=e['id'] if e.get('viewerIsOwner') is True and e.get('isGroup') is False else None
                roster_ids[name]=key if name not in roster_ids else None
            activity=e.get('lastActivityAt')
            pending=e.get('awaitingUserResponse')
            since=pending.get('since') if isinstance(pending,dict) else None
            stamps=[x for x in (activity,since) if type(x) in (float,int) and (now-DAY)*1000<x<=now*1000]
            if not stamps:continue
            ts=max(stamps)/1000
            yield dict(row('Grok Bot',e['id'],e.get('name'),'new' if fresh and e.get('hasUnread') is True else 'unknown',ts),
                       **grok_request(e,now,written,roster.get('schemaVersion')))
        return
    raise FileNotFoundError()

def merge(items,app,labels,*,sidebar_only=False,roster_ids=None):
    for label in dict.fromkeys(labels):
        if app=='Gemini':
            name,_,flag=label.rpartition('，')
            if flag not in ('进行中','准备就绪'):continue
            items.append(row(app,name,name.strip('“”'),'busy' if flag=='进行中' else 'new'))
        else:
            name,_,flag=label.rpartition(', ')
            if not name or flag not in ('工作中','未读动态'):continue
            name=name.removesuffix(', 未读动态')
            matched=(roster_ids or {}).get(name)
            if roster_ids is not None and name in roster_ids and not matched:continue
            key=matched or 'sidebar:'+name
            signal=row(app,key,name,'unknown')
            found=[r for r in items if r['app']==app and (r['id']==signal['id'] if roster_ids is not None else r['title']==name)]
            state='busy' if label.endswith('工作中') else 'new'
            if len(found)==1 and (state=='busy' or found[0]['state']!='busy'):found[0]['state']=state
            elif not found and (state=='busy' or sidebar_only or matched):
                items.append(dict(signal,state=state))

SINGLE = ('Codex','Cola','Antigravity','WorkBuddy','Gemini','Grok Bot')
SCOPED = '_yuliang_source_limit_v1'


class InvalidSources(ValueError):
    """Never interpret a failed settings read as consent to scan all sources."""


def source_policy():
    path=HOME/'.ai-attention/disabled.json'
    try:
        if path.is_symlink():raise InvalidSources
        config=json.loads(path.read_text(encoding='utf8'))
        if isinstance(config,list) and all(isinstance(k,str) for k in config):
            config=dict.fromkeys(config,'off')
        if not isinstance(config,dict):raise InvalidSources
        if SCOPED in config and not config[SCOPED]:raise InvalidSources
        policy=config.pop(SCOPED,{})
        if not isinstance(policy,dict):raise InvalidSources
        if policy:
            if set(policy)!={'only','previous'} or policy['only'] not in SINGLE:raise InvalidSources
            if not isinstance(policy['previous'],dict) or SCOPED in policy['previous']:raise InvalidSources
        for modes in (config,policy.get('previous',{})):
            if any(v not in ('pin','off','auto') for v in modes.values()):raise InvalidSources
        return config,policy
    except FileNotFoundError:return {},{}
    except (ValueError,RecursionError,OSError):
        raise InvalidSources('disabled.json 无法读取，已停止采集。请先备份并修复来源设置。') from None


def only_source():
    return source_policy()[1].get('only')


def excluded(only):
    import discover,extra
    return {*SINGLE,*discover.LOGS,*extra.ADAPTERS,'OpenCode'}-{only}


def preferences():
    modes,policy=source_policy()
    off={k for k,v in modes.items() if v=='off'}
    if policy:off.update(excluded(policy['only']))
    return off,{k for k,v in modes.items() if v=='pin'}-off


def save_policy(*,only=None,restore=False,changes=None):
    # Called only by the registry owner before serving or under the sources lock.
    from tempfile import NamedTemporaryFile
    modes,policy=source_policy()
    if only is not None:
        if only not in SINGLE or restore:raise InvalidSources
        policy={'only':only,'previous':policy.get('previous',modes)}
        modes={**dict.fromkeys(excluded(only)|set(policy['previous'])|set(modes),'off'),only:'pin'}
    elif restore:
        if not policy:raise InvalidSources('当前没有单来源限制。')
        modes,policy=policy['previous'],{}
    else:
        if not changes or SCOPED in changes or (policy and set(changes)!={policy['only']}):raise InvalidSources
        if any(v not in ('pin','off','auto') for v in changes.values()):raise InvalidSources
        modes.update(changes)
    data={k:v for k,v in modes.items() if v!='auto'}
    if policy:data[SCOPED]=policy
    folder=HOME/'.ai-attention'
    folder.mkdir(mode=0o700,exist_ok=True)
    with NamedTemporaryFile(dir=folder,delete=False,mode='w',encoding='utf8') as f:
        json.dump(data,f)
    try:os.replace(f.name,folder/'disabled.json')
    finally:Path(f.name).unlink(missing_ok=True)


def snapshot():
    TARGETS.clear()
    disabled,pinned=preferences()
    only=only_source()
    now=time.time()
    items=[]
    sources={}
    for app,fn in [('Codex',codex),('Cola',cola)]:
        if app in disabled:
            sources[app]="已关闭"
            continue
        paths={'Codex':'.codex/state_5.sqlite','Cola':'.cola/logs'}
        try:
            if not (HOME/paths[app]).exists():
                sources[app]='未发现'
                continue
            recent=list(fn(now))
            items.extend(recent)
            sources[app]={'Codex':'用户会话','Cola':'执行日志'}[app] if recent else '近 24h 无可见记录'
        except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError,sqlite3.Error):sources[app]='数据不可读'
    roster_ids={}
    if 'Grok Bot' not in disabled:
        try:items.extend(list(grok(now,sources,roster_ids)))
        except FileNotFoundError:sources['Grok Bot']='未发现名单'
        except (OSError,ValueError,TypeError,KeyError):sources['Grok Bot']='名单不可读'
    try:
        if os.name=='nt' or {'Gemini','Grok Bot'}<=disabled:raise OSError
        res=subprocess.run(['/usr/bin/swift',str(Path(__file__).with_name('sidebar.swift')),*sorted(disabled & {'Gemini','Grok Bot'})],capture_output=True,timeout=9,check=True)
        sidebar=json.loads(res.stdout)
    except (subprocess.SubprocessError,OSError,ValueError): sidebar={}
    for app in ('Gemini','Grok Bot'):
        if app in disabled:
            sources[app]="已关闭"
            continue
        info=sidebar.get(app,{'status':'Windows 暂无侧栏读取' if os.name=='nt' else '侧栏不可读'})
        if app=='Gemini' and 'limits' in info:
            import local_quota
            local_quota.remember_gemini(info['limits'])
        roster=sources.get(app)
        merge(items,app,info.get('items',[]),roster_ids=roster_ids,sidebar_only=roster in ('未发现名单','名单不可读','名单已过期'))
        sources[app]=(roster+' · ' if roster else '')+info['status'].replace('未运行','未检测到应用')
    import discover
    discover.append(items,sources,now,row,disabled)
    from extra import append
    append(items,sources,now,row,disabled,custom_sources=not only)
    for name in (disabled|pinned)-sources.keys():
        sources[name]='已关闭' if name in disabled else '未发现'
    if only:
        sources={only:sources[only]}
        pinned={only}
    modes={k:('off' if k in disabled else 'pin' if k in pinned else 'auto') for k in sources}
    return dict(only=only,at=int(now),items=items,sources=sources,modes=modes,visible=discover.visibility(sources,items,pinned))

if __name__=='__main__':
    s=snapshot()
    print(json.dumps(dict(sources={k:s['sources'][k] for k in s['visible']},counts={k:[i['state'] for i in s['items'] if i['app']==k] for k in s['visible']}),ensure_ascii=False))
