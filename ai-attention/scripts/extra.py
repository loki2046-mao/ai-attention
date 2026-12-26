"""Local adapters. Keep file contents, transcript bodies and account ids out of the panel."""
import datetime, hashlib, json, sqlite3, time, os
from pathlib import Path
from contextlib import contextmanager
HOME=Path.home()
DAY=86400

@contextmanager
def index(path):
    uri=path.as_uri()+'?mode=ro'
    # Closed WAL databases on macOS sometimes have no shm. Don't ignore a live WAL.
    if not Path(str(path)+'-wal').exists() and not Path(str(path)+'-shm').exists():
        uri+='&immutable=1'
    c=sqlite3.connect(uri,uri=True,timeout=.5)
    try:yield c
    finally:c.close()

def ag():
    with index(HOME/'.gemini/antigravity/conversation_summaries.db') as c:
        # The same ACP job can also appear in the desktop activity database.
        # Only omit the panel's own temporary working directories.
        columns={col[1] for col in c.execute('pragma table_info(conversation_summaries)')}
        own=''
        if 'workspace_uris' in columns:
            own=""" and coalesce(workspace_uris,'') not like '%/T/yl-text-________"]'
                and coalesce(workspace_uris,'') not like '%/tmp/yl-text-________"]' """
        for ident,name,ts,flag,busy,killed in c.execute("""select conversation_id,title,last_modified_time,status,not_fully_idle,killed from conversation_summaries
          where coalesce(nesting_depth,0)=0 and coalesce(parent_conversation_id,'')='' """+own+"""order by last_modified_time desc limit 120"""):
            stamp=datetime.datetime.fromisoformat(ts.replace('Z','+00:00')).timestamp()
            state='unknown'
            if killed or flag in ('CASCADE_RUN_STATUS_ERROR','CASCADE_RUN_STATUS_CANCELLED'):state='stop'
            elif flag=='CASCADE_RUN_STATUS_RUNNING' and busy:
                state='busy'
                if ident.replace('-','').isalnum():
                    for suffix in ('.db','.db-wal'):
                        try:stamp=max(stamp,(HOME/'.gemini/antigravity/conversations'/(ident+suffix)).stat().st_mtime)
                        except OSError:pass
            elif flag=='CASCADE_RUN_STATUS_IDLE' and not busy:state='idle'
            yield ident,name,state,stamp

def wb():
    with index(HOME/'.workbuddy/workbuddy.db') as c:
        for ident,name,status,unread,stamp in c.execute("""select id,coalesce(nullif(custom_title,''),title),status,unread,coalesce(last_activity_at,updated_at,created_at)
            from sessions where coalesce(deleted_at,0)<=0 and coalesce(is_background_automation,0)=0 and id not in
            (select thread_id from automation_runs where thread_id is not null) order by 5 desc limit 100"""):
            state={'completed':'new' if unread else 'done','failed':'stop','interrupted':'stop','running':'busy'}.get(status,'unknown')
            # "active" can remain for weeks. A terminal record is more useful.
            if state=='unknown' and stamp/1000>time.time()-DAY and ident.replace('-','').isalnum():
                log=next((HOME/'.workbuddy/projects').glob('*/'+ident+'.jsonl'),None)
                if log:
                    with log.open('rb') as f:
                        f.seek(max(0,log.stat().st_size-65536))
                        for line in reversed(f.readlines()):
                            try:event=json.loads(line)
                            except ValueError:continue
                            if event.get('type')=='acp-terminal-state':
                                state={'end_turn':'done','cancelled':'stop','canceled':'stop'}.get(event.get('stopReason'),'unknown')
                                break
                            if event.get('type')=='message':break
            yield ident,name,state,stamp/1000

def zcode():
    with index(HOME/'.zcode/cli/db/db.sqlite') as c:
        for ident,name,outcome,stamp in c.execute("""select id,title,last_outcome,time_updated from session
          where coalesce(parent_id,'')='' and coalesce(time_deleted,0)=0 and coalesce(time_archived,0)=0
          and task_type='interactive' order by time_updated desc limit 100"""):
            latest=c.execute("""select json_extract(data,'$.role'),json_extract(data,'$.time.completed'),time_created
              from message where session_id=? order by time_created desc limit 1""",(ident,)).fetchone()
            state={'completed':'done','interrupted':'stop','error':'stop','running':'busy'}.get(outcome,'unknown')
            if latest and latest[0]=='user' and state=='done':state='unknown'
            yield ident,name,state,max(stamp,latest[2] if latest else 0)/1000

def doubao():
    folder=HOME/'Library/Application Support/DoubaoWork/coding/snapshot'
    if os.name=='nt':
        import winhost
        folder=winhost.support()/'DoubaoWork/coding/snapshot'
    if not folder.is_dir():raise FileNotFoundError
    byid={}
    for f in sorted(folder.glob('*/*/*/*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:120]:
        # Bounded metadata prefix; never deserialize fileContents.
        with f.open('rb') as h:prefix=h.read(4096).decode('utf8','ignore')
        if '"execution"' not in prefix:continue
        try:meta=json.JSONDecoder().raw_decode(prefix.split('"execution"',1)[1].lstrip(' \r\n\t:'))[0]
        except ValueError:continue
        ident=str(meta.get('conversationId') or f.parents[1].name)
        start=meta.get('startedAtMs') or 0
        end=meta.get('endedAtMs') or 0
        if not start:continue
        if ident not in byid or start>byid[ident][0]:byid[ident]=(start,end)
    for ident,(start,end) in byid.items():
        yield ident,'工作快照 · '+ident[-4:],'done' if end>=start else 'unknown',max(end,start)/1000

def custom(disabled):
    # Optional local status bridge; never run user-provided commands.
    path=HOME/'.ai-attention/agents'
    if not path.is_dir():return
    for p in sorted(path.glob('*.json'))[:40]:
        if p.stem in disabled:
            yield p.stem,[]
            continue
        try:
            if p.is_symlink() or not p.is_file() or p.stat().st_size>128000:
                yield p.stem,None
                continue
            data=json.loads(p.read_bytes())
            yield p.stem,data if isinstance(data,list) else None
        except (ValueError,OSError,RecursionError):
            yield p.stem,None

ADAPTERS={'Antigravity':(ag,'会话状态'),'WorkBuddy':(wb,'会话索引'),'ZCode':(zcode,'最近结果'),'豆包工作':(doubao,'仅执行快照')}
def append(items,sources,now,row,disabled=(),*,custom_sources=True):
    for name,(fn,mode) in ADAPTERS.items():
        if name in disabled:
            sources[name]="已关闭"
            continue
        paths={'Antigravity':'.gemini/antigravity/conversation_summaries.db','WorkBuddy':'.workbuddy/workbuddy.db','ZCode':'.zcode/cli/db/db.sqlite','豆包工作':'Library/Application Support/DoubaoWork/coding/snapshot'}
        try:
            if os.name=='nt' and name=='豆包工作':
                import winhost
                paths[name]=winhost.support()/'DoubaoWork/coding/snapshot'
            if name in paths and not (HOME/paths[name]).exists():
                sources[name]='未发现'
                continue
            records=list(fn())
            recent=[r for r in records if 0<=now-r[3]<DAY]
            sources[name]=mode if recent else ('近 24h 无记录' if records else '暂无可读记录')
            for ident,title,state,ts in recent:
                if state=='busy' and now-ts>300:state='unknown'
                items.append(row(name,ident,title,state,ts))
        except (sqlite3.Error,OSError,TypeError,KeyError,AttributeError,ValueError):
            sources[name]='未找到或不可读'
    if not custom_sources:return
    reserved={name.casefold() for name in sources} | {'__proto__','constructor','prototype','会议室','_yuliang_source_limit_v1'}
    for app,records in custom(disabled):
        if app.casefold() in reserved or not app.strip():continue
        if records is None:
            sources[app]='本机扩展不可读'
            continue
        sources[app]='已关闭' if app in disabled else '本机扩展'
        latest={}
        for record in records[:150]:
            if not isinstance(record,dict):continue
            key=record.get('id')
            ts=record.get('ts')
            if not isinstance(key,str) or not key.strip() or type(ts) not in (int,float) or not 0<=now-ts<DAY:continue
            if key not in latest or ts>=latest[key]['ts']:latest[key]=record
        for key,record in latest.items():
            ts=record['ts']
            fresh=now-ts<300
            state=record.get('state')
            if state not in ('busy','new','stop','unknown','idle','done') or (state=='busy' and not fresh):state='unknown'
            pending=record.get('needsDecision') is True and state not in ('done','stop')
            if pending and fresh and state=='busy':state='idle'
            item=dict(row(app,key,record.get('title'),state,ts),needs=pending and fresh)
            if pending and not fresh:item['candidate']=True
            if state=='done':
                item['deliveryReported']=True
                if record.get('needsDecision') is True:item['timingUnknown']=True
            if item['needs'] and 'needsKind' in record:
                if record['needsKind'] in ('input','step','approval'):item['needsKind']=record['needsKind']
                else:item['timingUnknown']=True
            # Only typed scheduling hints are accepted. A stale heartbeat
            # cannot grant permission to defer a live request or notification.
            for flag in ('canWait','urgent','blocking'):
                if flag not in record:continue
                value=record[flag]
                if type(value) is not bool:item['timingUnknown']=True
                elif flag!='canWait' or not value or fresh or state=='done':item[flag]=value
            if 'dueAt' in record:
                due=record['dueAt']
                if type(due) in (int,float) and 0<due<253402300800:item['dueAt']=int(due)
                else:item['timingUnknown']=True
            request=record.get('requestId')
            if item['needs'] and isinstance(request,str) and request.strip():
                # A heartbeat changes the timestamp, not the identity of the request.
                item['requestRev']=hashlib.sha256(request.encode()).hexdigest()[:20]
            items.append(item)
