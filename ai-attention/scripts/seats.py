"""Volatile text sessions created by this panel only. Never attach to existing chats."""
import json, os, threading, time, tempfile, subprocess, secrets, queue
from pathlib import Path

jobs={}
finished=('completed','cancelled','failed','uncertain')
DECISION_SECONDS=3600
def live():
    return any(j.state not in finished for j in jobs.values())
def view():
    return [j.snapshot() for j in list(jobs.values())[::-1]]
def post(d):
    if not isinstance(d,dict):raise ValueError
    if set(d) in ({'provider','topic'},{'provider','topic','mode'}):
        name,topic=d['provider'],d['topic']
        mode=d.get('mode','confirm')
        if mode not in ('confirm','direct'):raise ValueError
        if name not in ('Codex','Antigravity') or not isinstance(topic,str) or not 0<len(topic.strip())<=600:raise ValueError
        if sum(j.state not in finished for j in jobs.values())>=4:raise ValueError
        job=Seat(name,topic.strip(),mode)
        jobs[job.id]=job
        for x in list(jobs.values()):
            if len(jobs)>16 and x.state in finished:jobs.pop(x.id,None)
        threading.Thread(target=job.run,daemon=True).start()
        return job.id
    if set(d)!={'id','rev','op'} or not isinstance(d['id'],str) or d['id'] not in jobs:raise ValueError
    j=jobs[d['id']]
    j.action(d['rev'],d['op'])
    return j.id

class Seat:
    def __init__(self,name,topic,mode='confirm'):
        if mode not in ('confirm','direct'):raise ValueError
        self.mode=mode;self.cancel_choice=False;self.question=''
        self.name=name;self.topic=topic;self.codex=name=='Codex'
        self.id=secrets.token_hex(10);self.lock=threading.RLock()
        self.seq=0;self.q=queue.Queue();self.output='';self.part=''
        self.options=[];self.message='';self.session=None;self.turn=None
        self.interrupt=None;self.gate=None;self.confirmed=False;self.evidence=''
        self.update('starting','正在建立独立会话')
    def update(self,state,msg):
        with self.lock:
            self.state=state;self.message=msg;self.rev=secrets.token_hex(10);self.at=int(time.time())
            choice=state in ('waiting','review')
            self.expires_at=self.at+DECISION_SECONDS if choice else None
            self.deadline=time.monotonic()+(DECISION_SECONDS if choice else 30 if state=='stopping' else 300)
            if state in finished:
                self.gate=None;self.interrupt=None;self.evidence=''
    def snapshot(self):
        with self.lock:
            # A refresh can beat the worker's next timeout check, especially after wake.
            if self.expires_at is not None:self.expire()
            result=dict(id=self.id,rev=self.rev,state=self.state,at=self.at,app=self.name,title=self.topic,
              question=self.message,choices=self.options if self.state=='waiting' else [],
              answer=self.output,signal=self.evidence,mode=self.mode)
            if self.expires_at is not None:result['expiresAt']=self.expires_at
            return result
    def write(self,data):
        try:
            self.p.stdin.write((json.dumps(dict(data,jsonrpc='2.0'),ensure_ascii=False)+'\n').encode())
            self.p.stdin.flush()
        except (OSError,ValueError):
            self.disconnected()
            raise
    def disconnected(self):
        with self.lock:
            if self.state not in finished:
                self.update('uncertain','连接已断开，未收到中断回执' if self.state=='stopping' else '连接已断开，未确认本轮结果')
    def expire(self):
        with self.lock:
            if self.state in finished:return
            if time.monotonic()<self.deadline and (self.expires_at is None or time.time()<self.expires_at):return
            if self.state=='review':self.update('failed','方案确认已超时，保留本轮方案，未派发下一轮')
            elif self.state=='waiting':self.update('uncertain','等待回答已过期，未收到本轮结束回执')
            elif self.state=='stopping':self.update('uncertain','中断请求超时，未收到中断回执')
            else:self.update('uncertain','等待本轮结果超时，未确认任务状态')
    def send(self,method,params,notify=False):
        msg=dict(method=method,params=params)
        if not notify:
            self.seq+=1;msg['id']=self.seq
        self.write(msg)
        return msg.get('id')
    def action(self,rev,op):
        with self.lock:
            self.expire()
            if rev!=self.rev or self.state not in ('waiting','running','review'):raise ValueError
            if op=='stop':
                if self.state=='review':
                    self.update('cancelled','后续步骤已取消，上一轮已结束')
                else:
                    self.update('stopping','等待客户端确认中断')
                    if self.codex:self.interrupt=self.send('turn/interrupt',dict(threadId=self.session,turnId=self.turn))
                    else:self.send('session/cancel',dict(sessionId=self.session),True)
            elif self.state=='waiting' and type(op)==int and 0<=op<len(self.options):
                request,qid=self.gate
                self.write(dict(id=request,result={'answers':{qid:{'answers':[self.options[op]]}}}))
                self.gate=None;self.evidence=''
                self.cancel_choice=self.options[op].strip()=='取消'
                self.confirmed=not self.cancel_choice
                self.update('running','已回复取消，等待本轮结束' if self.cancel_choice else '已回复，等待本轮结果')
            elif self.state=='review' and op=='continue':
                self.confirmed=True;self.update('starting','正在同一会话中继续')
            else:raise ValueError
    def read_loop(self):
        try:
            for line in self.p.stdout:
                try:self.q.put(json.loads(line))
                except ValueError:continue
        finally:self.q.put(None)
    def receive(self,deadline):
        if time.monotonic()>deadline:raise TimeoutError
        msg=self.q.get(timeout=max(.1,deadline-time.monotonic()))
        if msg is None:raise EOFError
        return msg
    def call(self,method,params):
        i=self.send(method,params)
        deadline=time.monotonic()+70
        while True:
            try:m=self.receive(deadline)
            except queue.Empty:raise TimeoutError from None
            if 'method' in m and 'id' in m:
                self.reject(m)
                raise RuntimeError('会话准备阶段出现不支持的请求，已拒绝')
            elif m.get('id')==i:
                if 'error' in m:raise RuntimeError(method)
                return m.get('result') or {}
    def reject(self,m):
        if m['method']=='session/request_permission':
            self.write(dict(id=m['id'],result={'outcome':{'outcome':'cancelled'}}))
        else:self.write(dict(id=m['id'],error=dict(code=-32601,message='Not available in text mode')))
    def start(self,wd):
        info=dict(name='yuliang',title='余量',version='1.0.0')
        if self.codex:
            self.call('initialize',dict(clientInfo=info,capabilities={'experimentalApi':True}))
            self.send('initialized',{},True)
            account=self.call('account/read',dict(refreshToken=False)).get('account') or {}
            if account.get('type')!='chatgpt':raise RuntimeError('未确认 ChatGPT 订阅')
            s=self.call('thread/start',dict(cwd=wd,ephemeral=True,sandbox='read-only',approvalPolicy='never',
                developerInstructions='仅做文字任务。只允许 request_user_input 询问用户。不得运行命令、读写文件、访问网络或调用其他工具。',
                config={'features.shell_tool':False,'features.multi_agent':False,'web_search':'disabled'}))
            self.session=s['thread']['id'];self.model=s['model']
        else:
            self.call('initialize',dict(protocolVersion=1,clientInfo=info,clientCapabilities={}))
            s=self.call('session/new',dict(cwd=wd,mcpServers=[]))
            self.session=s['sessionId']
            if not any(v['modelId']=='gemini-4-neon-low' for v in s['models']['availableModels']):raise RuntimeError('低消耗模型不可用')
            self.call('session/set_model',dict(sessionId=self.session,modelId='gemini-4-neon-low'))
            self.call('session/set_mode',dict(sessionId=self.session,modeId='plan'))
    def begin(self):
        self.part=''
        base='这是独立文字任务。不要执行命令、读写文件、联网或联系其他人。仅就下面材料给出中文文本。'
        if self.mode=='direct':msg=base+'直接交付结果，无需例行确认。仅当确有关键歧义且支持阻塞式提问时才询问。任务如下：\n'+self.topic
        elif self.confirmed:msg=base+'用户选择继续，请按上轮约定完成，直接交付结果。'
        elif self.codex:msg=base+'先调用 request_user_input 提一个阻塞式选择题，两个选项标签为“继续”和“取消”，确认用户是否继续本次文字任务。不要用普通文字代替工具提问。选继续后直接完成任务，选取消只回答已取消。任务如下：\n'+self.topic
        else:msg=base+'第一轮只用一句话给出处理方案，先不交付成品。下一轮明确收到“继续”后再完成任务。任务如下：\n'+self.topic
        if self.codex:
            s=self.call('turn/start',dict(threadId=self.session,input=[dict(type='text',text=msg)],collaborationMode={'mode':'plan','settings':dict(model=self.model,reasoning_effort='low')}))
            self.turn=s['turn']['id']
        else:self.turn=self.send('session/prompt',dict(sessionId=self.session,prompt=[dict(type='text',text=msg)]))
        self.update('running','正在生成结果' if self.confirmed or self.mode=='direct' else '等待首轮回应')
    def input_gate(self,m,p):
        qs=p.get('questions')
        if (self.gate or self.cancel_choice or self.state not in ('running','stopping') or
            p.get('isBlocking') is not True or p.get('isSecret') or
            p.get('threadId')!=self.session or p.get('turnId')!=self.turn or
            type(m.get('id')) not in (int,str) or not isinstance(qs,list) or len(qs)!=1):return False
        q=qs[0]
        if not isinstance(q,dict) or q.get('isSecret'):return False
        if not all(isinstance(q.get(k),str) and q[k].strip() for k in ('id','question')):return False
        choices=q.get('options')
        if not isinstance(choices,list) or not 1<=len(choices)<=6:return False
        opts=[v.get('label') if isinstance(v,dict) else None for v in choices]
        if not all(isinstance(x,str) and x.strip() for x in opts) or len(set(opts))!=len(opts):return False
        self.gate=(m['id'],q['id']);self.options=opts;self.question=q['question']
        if self.state=='running':
            self.evidence='Codex 阻塞提问'
            self.update('waiting',self.question)
        return True
    def handle(self,m):
        if self.expires_at is not None:self.expire()
        if self.state in finished:return
        method=m.get('method');p=m.get('params') or {}
        if self.codex:
            if method and 'id' in m:
                if method=='item/tool/requestUserInput' and self.input_gate(m,p):return
                if p.get('threadId',self.session)!=self.session or p.get('turnId',self.turn)!=self.turn:
                    self.reject(m);return
                if self.state!='stopping':
                    self.send('turn/interrupt',dict(threadId=self.session,turnId=self.turn))
                self.reject(m)
                self.update('failed','已拒绝敏感或不支持的请求，未确认本轮中断');return
            if not method and self.interrupt is not None and m.get('id')==self.interrupt and 'error' in m:
                self.interrupt=None
                if self.gate:
                    self.evidence='Codex 阻塞提问'
                    self.update('waiting','中断未成功。'+self.question)
                else:self.update('running','中断未获确认，请检查状态')
                return
            if p.get('threadId')!=self.session:return
            if method=='serverRequest/resolved' and self.gate and p.get('requestId')==self.gate[0]:
                self.gate=None;self.evidence=''
                if self.state=='waiting':self.update('running','提问已结束')
            if method=='item/completed' and p.get('turnId')==self.turn and p['item'].get('type')=='agentMessage':
                self.part=p['item'].get('text','')
            if method=='turn/completed' and p['turn']['id']==self.turn:
                status=p['turn']['status']
                if status=='interrupted':self.update('cancelled','Codex 已确认中断')
                elif status=='completed':self.finish()
                else:self.update('failed','本轮未成功 · '+status)
        else:
            if method and 'id' in m:
                if self.state!='stopping':self.send('session/cancel',dict(sessionId=self.session),True)
                self.reject(m)
                self.update('failed','已拒绝授权或不支持的请求，未确认本轮中断');return
            if method=='session/update' and p.get('sessionId')==self.session:
                u=p['update']
                if u.get('sessionUpdate')=='agent_message_chunk':self.part=(self.part+u.get('content',{}).get('text',''))[:12000]
            elif not method and m.get('id')==self.turn:
                status=(m.get('result') or {}).get('stopReason')
                if status=='cancelled':self.update('cancelled','Antigravity 已确认中断')
                elif status=='end_turn':self.finish()
                else:self.update('failed','未收到完成回执 · '+str(status))
    def finish(self):
        if self.cancel_choice:
            self.update('cancelled','已回复取消，本轮已结束');return
        if self.codex and self.mode=='confirm' and not self.confirmed:
            self.update('failed','本轮结束，未收到有效确认，未采纳结果');return
        self.output=self.part.strip()[:12000]
        if not self.output:self.update('failed','没有收到文字结果')
        elif not self.codex and self.mode=='confirm' and not self.confirmed:
            if self.state=='stopping':
                self.update('cancelled','首轮方案已返回，后续任务未派发');return
            self.evidence='余量分步确认'
            self.update('review','方案已就绪。发出下一轮后可能无法撤回。')
        else:self.update('completed','已完成' if self.state!='stopping' else '中断前已完成')
    def run(self):
        env={k:v for k,v in os.environ.items() if k in ('HOME','USER','LOGNAME','TMPDIR','LANG','PATH','SHELL','LC_ALL')}
        env['PATH']=str(Path.home()/'.local/bin')+':/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'
        argv=['codex','app-server','--stdio','-c','mcp_servers={}','-c','features.shell_tool=false'] if self.codex else ['agy','acp','--include-default-customizations=false','--disable-telemetry','--sandbox']
        try:
            with tempfile.TemporaryDirectory(prefix='yl-text-') as wd:
                if os.name=='nt':
                    import winhost
                    argv,env=winhost.command(argv),winhost.client_env()
                self.p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=wd,env=env)
                try:
                    threading.Thread(target=self.read_loop,daemon=True).start()
                    self.start(wd);self.begin()
                    while self.state not in finished:
                        self.expire()
                        if self.state in finished:break
                        if self.state=='starting':self.begin()
                        try:m=self.receive(time.monotonic()+.5)
                        except queue.Empty:continue
                        with self.lock:self.handle(m)
                finally:
                    try:self.p.stdin.close()
                    except (OSError,ValueError):self.disconnected()
                    try:self.p.wait(4)
                    except subprocess.TimeoutExpired:
                        self.p.terminate()
                        try:self.p.wait(2)
                        except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
        except (EOFError,BrokenPipeError):
            self.disconnected()
        except TimeoutError:
            if self.state not in finished:self.update('uncertain','建立会话或请求超时，未确认结果')
        except Exception as e:
            if self.state not in finished:
                self.update('uncertain','会话未确认 · '+(str(e) if type(e)==RuntimeError else type(e).__name__))
