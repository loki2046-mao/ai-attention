"""Local attention ledger. Persist opaque keys and signal metadata only."""
import hashlib, json, os, re, tempfile, time
from pathlib import Path
path=Path.home()/'.ai-attention'/'attention.json'
labels={'decision':'等你决定','stop':'中断','new':'新回复','done':'本轮结束','busy':'运行中'}
def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()[:24]
def read():
    try:return json.loads(path.read_text(encoding='utf8'))
    except FileNotFoundError:return {}
def save(s):
    path.parent.mkdir(mode=0o700,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as f:
        json.dump(s,f)
    os.replace(f.name,path)
def decision_field(m):
    """An explicit field in the chair's final report. Empty/missing is unknown."""
    if m.get('running') or m.get('error'):return None
    lines=[line for line in (m.get('final') or '').replace('**','').splitlines() if line.strip()]
    for i in reversed(range(len(lines))):
        field=re.fullmatch(r'(?:#+\s*)?(?:必须由用户决定的事|待你决定|待决定|待确认)\s*[：:]\s*(.*)',lines[i].strip())
        if not field:continue
        line=field[1].strip() or (lines[i+1].strip() if i+1<len(lines) else '')
        if not line or line.startswith(('#','|','>','`','：',':','---')) or re.match(r'^[^：: ]{1,8}[：:]',line) and not field[1]:return None
        if re.fullmatch(r'(?:无|暂无|没有|无需(?:你|用户)?(?:决定|确认|处理)|不需要(?:你|用户)?(?:决定|确认|处理)?)[。.!！]?',line):return ''
        return line
    return None
def outcome(m):
    return decision_field(m) or ''
def sync(snap,m,managed=(),*,persist=True):
    now=int(time.time())
    s=read()
    previous=s.get('records',{})
    records={k:v for k,v in previous.items() if now-v['at']<86400}
    rows=list(snap['items'])
    for j in managed:
        if j['state']=='cancelled':continue
        rows.append(dict(id=j['id'],app=j['app'],title=j['title'],ts=j['at'],managed=True,requestRev=j['rev'],
            needs=j['state'] in ('waiting','review'),needsKind={'review':'step','waiting':'input'}.get(j['state']),
            problem={'failed':'未完成','uncertain':'状态未确认'}.get(j['state']),
            state={'completed':'done','failed':'stop','uncertain':'stop'}.get(j['state'],'busy')))
    decision=outcome(m)
    if m.get('id') and m.get('phase')!='stopped':
        rows.append(dict(id=digest(m['id']),app='会议室',state='busy' if m.get('running') else 'stop' if m.get('error') else 'done',
            needs=bool(decision) and not m.get('running'),title=decision or m['topic'],ts=0,meeting=True))
    queue=[];changes=[]
    for r in rows:
        k=digest(r['app']+'|'+r['id'])
        state='decision' if r.get('needs') and r['state']!='stop' else r['state']
        if state not in labels:continue
        ts=int(r['ts'])
        if (state=='decision' or r.get('managed')) and r.get('requestRev'):
            ts=int(digest(str(r['requestRev']))[:12],16)
        old=records.get(k,{})
        if old.get('kind')==state and (not ts or old.get('ts')==ts or state=='busy'):
            item=old
        else:
            item=dict(kind=state,ts=ts,at=now,changed=bool('records' in s and (old or r.get('managed') or state=='decision' or ts>s.get('last',0) or not ts)))
        records[k]=item
        rev=digest(k+str(item['at'])+state+str(ts))
        row=dict(id=r['id'],app=r['app'],title=r['title'],kind=state,rev=rev,at=item['at'],route=r.get('route'),managed=r.get('managed',False),needsKind=r.get('needsKind'),meeting=r.get('meeting',False),until=item.get('until',0))
        if r.get('problem'):row['problem']=r['problem']
        if item['changed'] and state!='busy':changes.append(row)
        if state in ('decision','stop') and not item.get('seen'):queue.append(row)
    s.update(records=records,last=now)
    if persist and (records!=previous or not path.exists() or s.get('lastWrite',0)<now-60):
        s['lastWrite']=now
        save(s)
    return dict(queue=queue,changes=sorted(changes,key=lambda r:-r['at']),focus=s.get('focus',0),since=s.get('since',0))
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
    elif cmd in ('later','ack','undo'):
        for k,v in s.get('records',{}).items():
            if digest(k+str(v['at'])+v['kind']+str(v['ts']))==req.get('rev'):
                v.update(seen=cmd=='ack',until=now+1800 if cmd=='later' else 0)
                break
        else:raise ValueError
    else:raise ValueError
    save(s)
