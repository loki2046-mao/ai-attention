"""Discover supported local session files, never run client programs."""
import datetime, json, os, sqlite3
from pathlib import Path
from extra import index
HOME=Path.home()
DAY=86400
# File name patterns are scoped to interactive sessions only.
LOGS={
 'Claude Code':('.claude/projects',('*/*.jsonl',)),
 'Cursor':('.cursor/projects',('*/agent-transcripts/*.jsonl','*/agent-transcripts/*/*.jsonl','*/agent-transcripts/*.txt')),
 'Kimi CLI':('.kimi/sessions',('*/*/wire.jsonl',)),
 'CodeBuddy':('.codebuddy/projects',('*/*.jsonl',)),
 'Gemini CLI':('.gemini/tmp',('*/chats/session-*.json','*/chats/session-*.jsonl')),
 'OpenClaw':('.openclaw/agents',('*/sessions/*.jsonl',)),
 'GitHub Copilot CLI':('.copilot/session-state',('*/events.jsonl',)),
 'Qwen Code':('.qwen/projects',('*/chats/*.jsonl','*/chats/*.json')),
 'Cline':('Library/Application Support/Code/User/globalStorage/saoudrizwan.claude-dev/tasks',('*/ui_messages.json',)),
 'Roo Code':('Library/Application Support/Code/User/globalStorage/rooveterinaryinc.roo-cline/tasks',('*/ui_messages.json',))
}

def folder(app):
    if app=='Claude Code' and os.getenv('CLAUDE_CONFIG_DIR'):
        return Path(os.environ['CLAUDE_CONFIG_DIR']).expanduser()/'projects'
    if app=='OpenClaw' and os.getenv('OPENCLAW_STATE_DIR'):
        return Path(os.environ['OPENCLAW_STATE_DIR']).expanduser()/'agents'
    if os.name=='nt' and LOGS[app][0].startswith('Library/Application Support/'):
        import winhost
        return winhost.support()/LOGS[app][0].split('/',2)[2]
    return HOME/LOGS[app][0]

def seconds(t,fallback):
    try:
        if isinstance(t,str):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')).timestamp()
        if isinstance(t,(float,int)) and t>0:return t/1000 if t>1e11 else t
    except (OverflowError,ValueError):pass
    return fallback

def stop(reason):
    if reason in ('end_turn','stop','stop_sequence','completed','endTurn'):return 'done'
    if reason in ('interrupted','aborted','cancelled','error','failed','max_tokens'):return 'stop'
    return 'unknown'

def event(app,d):
    k=d.get('type') or d.get('role')
    m=d.get('message') if isinstance(d.get('message'),dict) else {}
    if app=='Kimi CLI':
        return {'TurnEnd':'done','StepInterrupted':'stop','TurnCancelled':'stop','TurnBegin':'busy','StepBegin':'busy','ToolCall':'busy','ContentPart':'busy','ApprovalRequest':'unknown','ApprovalResponse':'unknown'}.get(m.get('type'))
    if app=='GitHub Copilot CLI':
        return {'assistant.turn_end':'done','session.error':'stop','abort':'stop','assistant.turn_start':'busy','tool.execution_start':'busy','user.message':'unknown'}.get(k)
    if app=='OpenClaw':
        if k!='message':return None
        return stop(m.get('stopReason')) if m.get('role')=='assistant' else 'unknown'
    if k=='acp-terminal-state':return stop(d.get('stopReason'))
    if k=='assistant':
        why=m.get('stop_reason') or d.get('stopReason')
        return 'busy' if why=='tool_use' else stop(why)
    if k in ('user','message','gemini','system_error','error','progress'):
        return 'stop' if k in ('error','system_error') else 'unknown'
    return None

def tail_state(app,p,mtime):
    if p.suffix!='.jsonl':return 'unknown',mtime
    with p.open('rb') as h:
        h.seek(max(0,h.seek(0,2)-131072))
        lines=h.readlines()
    for line in reversed(lines):
        try:d=json.loads(line)
        except (ValueError,UnicodeError):continue
        if not isinstance(d,dict):continue
        if app=='Claude Code' and d.get('isSidechain'):return None,mtime
        state=event(app,d)
        if state:return state,seconds(d.get('timestamp'),mtime)
    return 'unknown',mtime

def files(app,now,row):
    root=folder(app)
    if not root.is_dir():return '未发现',[]
    matches=[]
    for pattern in LOGS[app][1]:
        for p in root.glob(pattern):
            try:
                if p.name.startswith('agent-') or p.is_symlink() or not p.is_file():continue
                if not p.resolve().is_relative_to(root.resolve()):continue
                stat=p.stat()
                if stat.st_size:matches.append((stat.st_mtime,p))
            except OSError:continue
    rows=[]
    seen=set()
    for stamp,p in sorted(matches,reverse=True)[:100]:
        if now-stamp>=DAY:break
        key=p.parent if p.name in ('events.jsonl','ui_messages.json','wire.jsonl') else p.with_suffix('')
        if key in seen:continue
        try:state,stamp=tail_state(app,p,stamp)
        except OSError:continue
        if not state or not 0<=now-stamp<DAY:continue
        seen.add(key)
        if state=='busy' and now-stamp>=300:state='unknown'
        r=row(app,key,'会话',state,stamp)
        r['title']='会话 '+r['id'][:6]
        rows.append(r)
    return ('本地会话' if rows else '仅历史记录' if matches else '未发现会话'),rows

def opencode(now,row):
    path=Path(os.environ.get('XDG_DATA_HOME') or HOME/'.local/share')/'opencode/opencode.db'
    if not path.is_file():return '未发现',[]
    rows=[]
    with index(path) as db:
        sessions=list(db.execute("""select id,title,time_updated from session where coalesce(parent_id,'')=''
              and coalesce(time_archived,0)=0 order by time_updated desc limit 100"""))
        for ident,title,stamp in sessions:
            if not 0<=now-stamp/1000<DAY:continue
            last=db.execute("""select json_extract(data,'$.role'),json_extract(data,'$.finish'),json_extract(data,'$.time.completed')
              from message where session_id=? order by time_created desc limit 1""",(ident,)).fetchone()
            state=stop(last[1]) if last and last[0]=='assistant' and last[2] else 'unknown'
            rows.append(row('OpenCode',ident,title,state,stamp/1000))
    return ('本地会话' if rows else '仅历史记录' if sessions else '未发现会话'),rows

def append(items,sources,now,row,disabled):
    for app in [*LOGS,'OpenCode']:
        if app in disabled:
            sources[app]='已关闭'
            continue
        try:
            sources[app],rows=opencode(now,row) if app=='OpenCode' else files(app,now,row)
            items.extend(rows)
        except (OSError,sqlite3.Error,ValueError,TypeError,OverflowError,RuntimeError):
            sources[app]='数据不可读'

def visibility(sources,items,pinned):
    active={r['app'] for r in items}
    return [k for k,v in sources.items() if v!='已关闭' and (k in active or k in pinned)]
