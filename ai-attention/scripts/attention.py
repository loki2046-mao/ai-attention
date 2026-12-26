"""Local attention ledger. Persist opaque keys and signal metadata only."""
import hashlib, json, os, re, tempfile, time
from pathlib import Path
path=Path.home()/'.ai-attention'/'attention.json'
labels={'decision':'等你决定','stop':'中断','new':'新回复','done':'本轮结束','busy':'运行中'}
LATER_SECONDS=1800
REVIEW_BUFFER=50  # allow time for a refresh and a reply after the reminder
def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()[:24]
def read():
    try:return json.loads(path.read_text(encoding='utf8'))
    except FileNotFoundError:return {}
def save(s):
    path.parent.mkdir(mode=0o700,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf8') as f:
        json.dump(s,f)
    os.replace(f.name,path)
_FIELD=re.compile(r'(?:#+\s*)?(?:必须由用户决定的事|待你决定|待决定|待确认)\s*(?:[：:]\s*(.*))?')
_NONE=re.compile(r'(?:无|暂无|没有|无需(?:你|用户)?(?:决定|确认|处理)|不需要(?:你|用户)?(?:决定|确认|处理)?)')
_BULLET=re.compile(r'^(?:[-*+•]\s+|\d+[.、)）]\s*)')
def decision_field(m):
    """One final explicit field. None = verify, '' = explicitly clear, text = one meeting to review."""
    if (m.get('running') or m.get('error') or m.get('phase') in ('failed','stopped')
            or not isinstance(m.get('final'),str)):return None
    lines=[line.strip() for line in m['final'].replace('**','').splitlines() if line.strip()]
    fields=[(i,field) for i,line in enumerate(lines) if (field:=_FIELD.fullmatch(_BULLET.sub('',line)))]
    if len(fields)!=1:return None
    i,field=fields[0]
    if field[1] is None and not _BULLET.sub('',lines[i]).startswith('#'):return None
    values=([field[1]] if field[1] else [])+lines[i+1:]
    if not values:return None
    for n,value in enumerate(values):
        text=_BULLET.sub('',value).strip()
        if not text or text.startswith(('#','|','>','`','：',':','---')):return None
        if _NONE.fullmatch(text.rstrip('。.!！')):return '' if len(values)==1 else None
        prefix=_NONE.match(text)
        if prefix and re.match(r'[，,。！!；;\s]',text[prefix.end():]):return None
        if re.match(r'^(?:一句话结论|分歧与裁决|结论|备注|建议|风险|下一步|总结)[：:]',text):return None
        if not n and not field[1] and text==value and re.match(r'^[^：: ]{1,8}[：:]',value):return None
    return '\n'.join(values)
def outcome(m):
    return decision_field(m) or ''
def _meeting_rows(m,history,previous):
    """Keep tracked meetings visible without announcing a backlog on upgrade."""
    current=m.get('id')
    if current and m.get('phase')!='stopped':
        decision=decision_field(m)
        running=m.get('running')
        state='busy' if running else 'stop' if decision is None else 'done'
        yield dict(id=digest(current),app='会议室',state=state,meetingId='' if m.get('unsaved') else current,
                   needs=bool(decision),title=decision or m.get('topic') or '会议记录',ts=0,
                   meeting=True,problem='待核实' if state=='stop' else None)
    included={current}
    for h in history:
        mid=h.get('id')
        if not mid or mid in included or not (h.get('needs') or h.get('verify')):continue
        included.add(mid)
        ident=digest(mid)
        if not h.get('tracking') and digest('会议室|'+ident) not in previous:continue
        when=time.strftime('%m-%d %H:%M:%S',time.localtime(h['at'])) if h.get('at',0)>0 else ''
        yield dict(id=ident,app='会议室',state='stop' if h.get('verify') else 'done',meetingId=mid,
                   needs=h.get('needs'),title=f'历史会议 {when}',ts=0,meeting=True,
                   problem='待核实' if h.get('verify') else None)

def sync(snap,m,managed=(),*,history=(),persist=True):
    now=int(time.time())
    s=read()
    previous=s.get('records',{})
    limited=bool(m.get('unavailable') and not m.get('id'))
    # Managed tasks live in the serving process. Do not retain stale actions
    # when a task is explicitly cancelled, evicted or lost on service restart.
    records={k:v for k,v in previous.items() if not v.get('managed') and (now-v['at']<86400 or (limited and v.get('meeting')))}
    rows=list(snap['items'])
    for j in managed:
        if j['state']=='cancelled':continue
        status=j['state']
        expires=None
        if status in ('waiting','review'):
            from seats import DECISION_SECONDS
            expires=j.get('expiresAt',j['at']+DECISION_SECONDS)
            if expires<=now:
                status='failed' if status=='review' else 'uncertain'
                expires=None
        rows.append(dict(id=j['id'],app=j['app'],title=j['title'],ts=j['at'],managed=True,requestRev=j['rev'],
            needs=expires is not None,expiresAt=expires,needsKind={'review':'step','waiting':'input'}.get(status),
            problem={'failed':'未完成','uncertain':'状态未确认'}.get(status),
            state={'completed':'done','failed':'stop','uncertain':'stop'}.get(status,'busy')))
    rows.extend(_meeting_rows(m,history,previous))
    queue=[];changes=[];unresolved=[];resolved=[]
    for r in rows:
        k=digest(r['app']+'|'+r['id'])
        state='decision' if r.get('needs') and r['state']!='stop' else r['state']
        if state not in labels:continue
        ts=int(r['ts'])
        if (state=='decision' or r.get('managed')) and r.get('requestRev'):
            ts=int(digest(str(r['requestRev']))[:12],16)
        # Retire stale absent entries only. A still-visible request keeps its
        # revision, acknowledgement and reminder time across day boundaries.
        old=previous.get(k,{})
        if old.get('kind')==state and (not ts or old.get('ts')==ts or state=='busy'):
            item=old
        else:
            item=dict(kind=state,ts=ts,at=now,changed=bool('records' in s and (old or r.get('managed') or state=='decision' or ts>s.get('last',0) or not ts)))
        if r.get('meeting'):item=dict(item,meeting=True)
        if r.get('managed'):
            item=dict(item,managed=True)
            if r.get('expiresAt') is not None:
                item['expiresAt']=r['expiresAt']
                # An older version may already have delayed beyond the deadline.
                if item.get('until',0)+REVIEW_BUFFER>=r['expiresAt']:item['until']=0
        records[k]=item
        rev=digest(k+str(item['at'])+state+str(item['ts']))
        row=dict(id=r['id'],app=r['app'],title=r['title'],kind=state,rev=rev,at=item['at'],route=r.get('route'),managed=r.get('managed',False),needsKind=r.get('needsKind'),meeting=r.get('meeting',False),until=item.get('until',0),seen=bool(item.get('seen')),meetingId=r.get('meetingId',''))
        if r.get('problem'):row['problem']=r['problem']
        if 'expiresAt' in item:row['expiresAt']=item['expiresAt']
        if item.get('resolved') and r.get('meeting'):
            resolved.append(row)
            continue
        if item['changed'] and state!='busy':changes.append(row)
        if state in ('decision','stop'):
            unresolved.append(row)
            if not item.get('seen'):queue.append(row)
    s.update(records=records,last=now)
    if persist and (records!=previous or not path.exists() or s.get('lastWrite',0)<now-60):
        s['lastWrite']=now
        save(s)
    return dict(queue=queue,unresolved=unresolved,resolved=resolved,changes=sorted(changes,key=lambda r:-r['at']),focus=s.get('focus',0),since=s.get('since',0))
def action(req):
    if not isinstance(req,dict):raise ValueError
    s=read();now=int(time.time());cmd=req.get('cmd')
    if cmd=='focus':s.update(focus=now+2700,since=now)
    elif cmd=='return':s['focus']=0
    elif cmd=='seen':
        revs=req.get('revs')
        if not isinstance(revs,list):raise ValueError
        s['since']=0
        for k,v in s.get('records',{}).items():
            if digest(k+str(v['at'])+v['kind']+str(v['ts'])) in revs:v['changed']=False
    elif cmd in ('later','ack','undo','resolve','reopen'):
        for k,v in s.get('records',{}).items():
            if digest(k+str(v['at'])+v['kind']+str(v['ts']))==req.get('rev'):
                if 'expiresAt' in v:
                    remaining=v['expiresAt']-now
                    if remaining<=0 or (cmd=='later' and remaining<=LATER_SECONDS+REVIEW_BUFFER):raise ValueError
                if cmd in ('resolve','reopen'):
                    if not v.get('meeting') or v['kind'] not in ('decision','stop'):raise ValueError
                    v.update(resolved=cmd=='resolve',changed=False)
                elif v.get('resolved'):raise ValueError
                if cmd=='ack':v['changed']=False
                v.update(seen=cmd=='ack',until=now+LATER_SECONDS if cmd=='later' else 0)
                break
        else:raise ValueError
    else:raise ValueError
    save(s)
