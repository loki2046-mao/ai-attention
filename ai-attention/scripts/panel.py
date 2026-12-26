if __name__=='__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import seats
import collect,hashlib
import attention
import meeting
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.client import HTTPConnection, HTTPException
from urllib.parse import urlsplit
from threading import Lock
from pathlib import Path
from collect import snapshot,preferences,HOME
import json,secrets,subprocess,sys,time,base64,os,re
if os.name=='nt':import winhost
else:import fcntl

def open_panel(url):
    if os.name=='nt':os.startfile(url)
    else:subprocess.run(['/usr/bin/open',url])

def looks_file():
    return HOME/'.ai-attention/looks.json'

def read_looks():
    try:
        d=json.loads(looks_file().read_text(encoding='utf8'))
    except FileNotFoundError:return {}
    if not isinstance(d,dict):raise ValueError
    return d

def change_look(app,value):
    if value is not None and not (type(value)==int and 0<=value<56):
        if not isinstance(value,str) or not value.startswith('data:image/png;base64,'):raise ValueError
        raw=base64.b64decode(value.split(',',1)[1],validate=True)
        if raw[:8]!=bytes.fromhex('89504e470d0a1a0a') or raw[12:24]!=bytes.fromhex('494844520000018000000180') or raw[-8:]!=bytes.fromhex('49454e44ae426082'):raise ValueError
    d=read_looks()
    if app=='_forget':
        if not isinstance(value,str):raise ValueError
        d['_saved']=[v for v in d.get('_saved',[]) if v!=value]
    elif value is None:d.pop(app,None)
    else:
        d[app]=value
        if isinstance(value,str):d['_saved']=list(dict.fromkeys([value,*d.get('_saved',[])]))
    path=looks_file()
    path.parent.mkdir(exist_ok=True,mode=0o700)
    tmp=path.with_name(secrets.token_hex(12)+'.tmp')
    try:
        with os.fdopen(os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',encoding='utf8') as f:json.dump(d,f,ensure_ascii=False)
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)


from collect import TARGETS
APPS={'Grok Bot':'Grok Bot','Codex':'ChatGPT','Gemini':'Gemini','Antigravity':'Antigravity','Cola':'Cola','WorkBuddy':'WorkBuddy','ZCode':'ZCode','豆包工作':'DoubaoWork','Cursor':'Cursor','CodeBuddy':'CodeBuddy'}
def jump(app,key):
    if os.name=='nt':return '请在 Windows 客户端内查看原对话'
    if app not in APPS or app in preferences()[0]:raise ValueError
    target=TARGETS.get((app,key))
    if target and app in ('Grok Bot','Codex'):
        bundle,prefix=('com.anysphere.sand','grokbot://app/v1/agent?id=') if app=='Grok Bot' else ('com.openai.codex','codex://threads/')
        if subprocess.run(['/usr/bin/open','-b',bundle,prefix+target],capture_output=True,timeout=5).returncode==0:
            return '已请求打开对应 Bot' if app=='Grok Bot' else '已请求打开对应对话'
    if subprocess.run(['/usr/bin/open','-a',APPS[app]],capture_output=True,timeout=5).returncode:return '未找到可打开的应用'
    if target and app=='Gemini':
        res=subprocess.run(['/usr/bin/swift',str(Path(__file__).with_name('sidebar.swift')),'--jump'],input=target.encode(),capture_output=True,timeout=9)
        if res.stdout==b'ok':return '已选择对应对话'
    return '已打开应用，请在侧栏选择对话'

IDLE_SECONDS = 180
def runtime_files():
    root=Path(__file__).resolve().parent
    files=['attention.py','collect.py','discover.py','extra.py','local_quota.py',
           'meeting.py','meeting_vision.py','panel.py','quotas.py','seats.py','sidebar.swift',
           'usage.py','zquota.py','../assets/index.html','../assets/office.png']
    if os.name=='nt':files.append('winhost.py')
    return [root/name for name in files]


def fingerprint():
    return [(s.st_ino,s.st_mtime_ns,s.st_size) for s in (p.stat() for p in runtime_files())]


def build_id():
    digest=hashlib.sha256()
    for p in runtime_files():
        digest.update(hashlib.sha256(p.read_bytes()).digest())
    return digest.hexdigest()


FILES=fingerprint()
BUILD=build_id()
def identity(url):
    return hashlib.sha256((BUILD+'|'+url).encode()).hexdigest()


def check_owner(url):
    try:return (HOME/'.ai-attention/panel.build').read_text(encoding='ascii')==identity(url)
    except (ValueError,OSError):return False


def meeting_state(only):
    return dict(running=False,paused=False,unavailable=True) if only else meeting.current()


def meeting_list(only):
    return [] if only else meeting.history()



def quota_summary(disabled, usage, refresh=False):
    try:
        import quotas
        result=quotas.providers(disabled,usage,refresh=refresh)
        json.dumps(result,allow_nan=False)
        return result
    except Exception:
        return []

def usage_summary():
    try:
        import usage
        result = usage.summary()
        if isinstance(result, dict):
            json.dumps(result, allow_nan=False)
            return result
    except Exception:
        # An optional meter must never make the task panel unavailable.
        pass
    return {}


class PanelServer(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self, handler):
        self.only=collect.only_source()
        super().__init__(('127.0.0.1', 0), handler)
        self.timeout = min(3, IDLE_SECONDS)
        self.last = time.monotonic()
        self.cached = -100
        self.data = None
        self.closing = False
        self.lifecycle = Lock()
        self.sources = Lock()  # snapshot, its TARGETS map, settings and cache
        self.ledger = Lock()   # attention.sync and action are read-modify-write
        self.tasks = Lock()    # seats.jobs is shared by all request threads

    def available(self):
        # Changed workshop settings invalidate the served HTML and controller.
        # Keep access to in-flight work, but polling an obsolete copy cannot
        # keep an idle owner alive forever. Never collect on a scope mismatch.
        try:
            if collect.only_source()!=self.only:return False
            if FILES==fingerprint() or BUILD==build_id():return True
        except collect.InvalidSources:return False
        except OSError:pass
        with self.tasks:
            return seats.live() or (not self.only and meeting.active)

    def touch(self):
        with self.lifecycle:
            if self.closing:
                return False
            self.last = time.monotonic()
            return True

    def idle(self):
        with self.lifecycle:
            if time.monotonic() - self.last < IDLE_SECONDS:
                return False
            with self.tasks:
                self.closing = not seats.live() and not meeting_state(self.only)['running']
            return self.closing

    def data_view(self):
        # One collection per cache window. A slow sidebar must not block
        # task controls, focus changes, the initial page or the health check.
        with self.sources:
            if collect.only_source()!=self.only:raise collect.InvalidSources
            if time.monotonic() - self.cached >= 8:
                snap = snapshot()
                codex = snap['sources'].get('Codex')
                snap['usage'] = usage_summary() if codex and codex != '已关闭' else {}
                off=preferences()[0]
                off.update(k for k,v in snap['sources'].items() if v=='已关闭')
                snap['quotas']=quota_summary(off,snap['usage'],refresh=True)
                snap['launch'] = [] if os.name=='nt' else [a for a in snap['visible'] if a in APPS]
                for r in snap['items']:
                    if os.name!='nt' and (r['app'], r['id']) in TARGETS:
                        r['route'] = {'Grok Bot':'打开 Bot','Gemini':'定位侧栏','Codex':'打开对话'}[r['app']]
                self.data = json.dumps(snap, ensure_ascii=False).encode()
                self.cached = time.monotonic()
            view = json.loads(self.data)
            m = meeting_state(self.only)
            history = meeting_list(self.only)
            with self.tasks:
                managed = seats.view()
            with self.ledger:
                view['attention'] = attention.sync(view, m, managed, history=history)
        view['managedBusy'] = sum(j['state'] in ('starting','running','stopping') for j in managed)
        view['managed'] = [{k:j[k] for k in ('id','app','title','state','at','rev')} for j in managed]
        view['meetingRunning'] = bool(m.get('running'))
        view['paused'] = m['paused']
        view['meetingStage'] = m.get('stage','') if m.get('running') else ''
        return view

    def change_sources(self, route, req):
        with self.sources:
            if self.data is None:
                raise ValueError
            snap = json.loads(self.data)
            if route == '/jump':
                if set(req) != {'app','id'}:raise ValueError
                app,key = req['app'],req['id']
                if app not in snap['visible'] or not isinstance(key,str):raise ValueError
                if key and not any(r['app']==app and r['id']==key for r in snap['items']):raise ValueError
                try:message=jump(app,key)
                except (OSError,subprocess.TimeoutExpired):message='打开超时，请检查应用'
                self.cached = -100
                return 200, message.encode()
            if route == '/look':
                if set(req)!={'app','value'} or (req['app']!='_forget' and req['app'] not in snap['sources']):raise ValueError
                change_look(req['app'],req['value'])
            else:
                valid = set(snap['sources'])
                if not all(k in valid and v in ('auto','pin','off') for k,v in req.items()):raise ValueError
                collect.save_policy(changes=req)
                self.cached = -100
            return 204, b''


_limits_open = Lock()
def show_gemini_limits():
    if os.name=='nt':return 503,b''
    if not _limits_open.acquire(blocking=False):return 409,b''
    try:
        import local_quota
        result=subprocess.run(['/usr/bin/swift',str(Path(__file__).with_name('sidebar.swift')),'--gemini-limits'],
            stdin=subprocess.DEVNULL,capture_output=True,timeout=17)
        if result.returncode==0:
            local_quota.remember_gemini(json.loads(result.stdout))
            return 204,b''
        return 503,b''
    except (OSError,ValueError,subprocess.SubprocessError):
        return 503,b''
    finally:_limits_open.release()


def main(registry=None):
    token='/'+secrets.token_urlsafe(24)
    assets=Path(__file__).resolve().parents[1]/'assets'
    html=(assets/'index.html').read_bytes()
    limits={'/limits':128,'/seats':4096,'/attention':65536,'/round':2900000,'/jump':1024,'/look':900000,'/select':8192}

    class Handler(BaseHTTPRequestHandler):
        # Browsers can open more than one connection before sending a request.
        # Bound incomplete headers, body reads and writes independently of work.
        timeout = 5

        def log_message(self,*args):pass

        def handle(self):
            try:super().handle()
            except (ConnectionError,TimeoutError):pass

        def respond(self, code, data=b'', mime='application/json'):
            self.send_response(code)
            if code != 204:
                self.send_header('Content-Type',mime+'; charset=utf-8')
                self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            if data:self.wfile.write(data)

        def do_POST(self):
            route = self.path[len(token):]
            if (self.headers.get('Host')!=host or not self.path.startswith(token) or route not in limits or
                self.headers.get('Origin')!='http://'+host or self.headers.get('Content-Type')!='application/json'):
                self.send_error(403)
                return
            try:
                # Finish reading and validating the body before taking any lock.
                size = int(self.headers.get('Content-Length','0'))
                if not 0 < size < limits[route]:raise ValueError
                body = self.rfile.read(size)
                if len(body) != size:raise ValueError
                req = json.loads(body)
                if not isinstance(req,dict):raise ValueError
                if not server.available():return self.respond(409,b'{"error":"check_settings"}')
                if not server.touch():
                    self.send_error(503)
                    return
                if collect.only_source()!=server.only:raise ValueError
                if server.only and (route=='/round' or req.get('cmd') in ('pause','resume','resolve','reopen')):raise ValueError
                code, data = 204, b''
                if route == '/limits':
                    if req!={'app':'Gemini'} or 'Gemini' in preferences()[0]:raise ValueError
                    code,data=show_gemini_limits()
                elif route == '/seats':
                    with server.tasks:
                        if req.get('provider') in preferences()[0]:raise ValueError
                        code, data = 202, seats.post(req).encode()
                elif route == '/attention':
                    if req.get('cmd') in ('pause','resume'):meeting.dispatch(req['cmd']=='pause')
                    else:
                        with server.ledger:attention.action(req)
                elif route == '/round':
                    if set(req)=={'cmd','id'}:
                        meeting.control(req['id'],req['cmd'])
                    elif set(req)=={'topic','lead'}:
                        meeting.start(req['topic'],req['lead'])
                    elif (set(req)-{'materials','images','fullRounds'}=={'topic','lead','mode','rounds','author'} and
                          isinstance(req.get('images',[]),list) and
                          req['mode']=='dialogue' and type(req['rounds']) is int and
                          isinstance(req['author'],str)):
                        meeting.start(**req)
                    else:raise ValueError
                    code = 202
                else:
                    code, data = server.change_sources(route,req)
            except (AttributeError,TypeError,ValueError,OSError,RecursionError):
                self.send_error(400)
                return
            self.respond(code,data,'text/plain')

        def do_GET(self):
            archive=re.fullmatch(re.escape(token)+r'/history/([a-zA-Z0-9_-]{1,64})',self.path)
            if self.headers.get('Host')!=host or (not archive and self.path not in (token,token+'/health',token+'/data',token+'/looks',token+'/office.png',token+'/round',token+'/seats',token+'/history')):
                self.send_error(404)
                return
            if not server.available():
                # A workshop update can coincide with the last reply. The old
                # open tab may save its result until idle exit, never on a
                # scope change. No writes, new reads, dispatch or lease renewal.
                if self.path==token+'/seats':
                    try:
                        if collect.only_source()==server.only:
                            with server.tasks:jobs=seats.view()
                            if jobs and all(j['state'] in seats.finished for j in jobs):
                                return self.respond(203,json.dumps(jobs).encode())
                    except collect.InvalidSources:pass
                return self.respond(409,b'{"error":"check_settings"}')
            if self.path!=token+'/health' and not server.touch():
                self.send_error(503)
                return
            try:
                if collect.only_source()!=server.only:raise collect.InvalidSources
                if self.path==token+'/health':
                    result = {'ok':not server.closing,'build':BUILD,'only':server.only}
                elif archive:
                    if server.only:return self.send_error(403)
                    try:result=meeting.detail(archive[1])
                    except (OSError,ValueError):return self.send_error(404)
                elif self.path==token+'/history':
                    result=meeting_list(server.only)
                elif self.path==token+'/seats':
                    with server.tasks:result=seats.view()
                elif self.path==token+'/round':
                    result=meeting_state(server.only)
                    result['decision']=attention.decision_field(result)
                elif self.path==token+'/office.png':
                    return self.respond(200,(assets/'office.png').read_bytes(),'image/png')
                elif self.path==token+'/looks':
                    result=read_looks()  # writers publish with atomic replace
                elif self.path==token:
                    return self.respond(200,html,'text/html')
                else:
                    result=server.data_view()
                data=json.dumps(result,ensure_ascii=False).encode()
            except collect.InvalidSources:
                return self.respond(409,b'{"error":"invalid_sources"}')
            except (ValueError,OSError,TypeError,KeyError,AttributeError,RecursionError):
                self.send_error(500)
                return
            self.respond(200,data)

    with PanelServer(Handler) as server:
        host='127.0.0.1:'+str(server.server_port)
        url='http://'+host+token
        if registry:
            path=HOME/'.ai-attention/panel.build'
            tmp=path.with_name(secrets.token_hex(12)+'.tmp')
            with tmp.open('x',encoding='ascii') as f:f.write(identity(url))
            tmp.replace(path)
            registry.seek(0)
            registry.truncate()
            registry.write(url.encode())
            registry.flush()
        print(url,flush=True)
        if '--no-open' not in sys.argv:open_panel(url)
        while not server.idle():server.handle_request()


def ready(url):
    addr = urlsplit(url)
    try:
        con = HTTPConnection('127.0.0.1',addr.port,timeout=.75)
        try:
            con.request('GET',addr.path+'/health')
            resp = con.getresponse()
            if resp.status!=200:return False
            info=json.loads(resp.read(512))
            return info.get('ok') is True and info.get('build')==BUILD and info.get('only')==collect.only_source()
        finally:con.close()
    except (ValueError,AttributeError,HTTPException,OSError):
        return False


def show_status(url=None):
    """Print only counts. Never print a task title, prompt, client identifier or panel URL."""
    from collections import Counter
    if url:
        addr=urlsplit(url)
        con=HTTPConnection('127.0.0.1',addr.port,timeout=18)
        try:
            con.request('GET',addr.path+'/data')
            resp=con.getresponse()
            if resp.status!=200:raise ValueError
            view=json.loads(resp.read())
        except (ValueError,HTTPException,OSError):
            raise SystemExit('无法核对正在运行的余量面板，待处理数量未知。')
        finally:con.close()
    else:
        view=snapshot()
        only=view.get('only')
        view['attention']=attention.sync(view,meeting_state(only),persist=False,history=meeting_list(only))
    entries=view['items']
    q=view['attention']['queue']
    unresolved=view['attention'].get('unresolved',q)
    estimate=view['attention'].get('handoff')
    handoff={k:estimate[k] for k in ('decisions','low','high','later','verify')} if estimate else None
    now=time.time()
    active=[x for x in q if x['until']<=now]
    print(json.dumps(dict(panel='已连接' if url else '未运行，仅读取本机来源',
        only=view.get('only'),handoff=handoff,
        unresolved=Counter(r['kind'] for r in unresolved),
        silenced=sum(bool(r.get('seen')) for r in unresolved),
        clients={k:view['sources'].get(k,'未接入' if view.get('only') else '当前服务未提供来源状态') for k in
                 ('Cola','Codex','Antigravity','WorkBuddy')},
        coverage={k:v for k,v in view['sources'].items() if
            (k in ('Cola','Codex','Antigravity','WorkBuddy') and v=='未发现') or
            any(mark in v for mark in ('过期','不可读','未获','未检测到应用','仅可见侧栏','已关闭','未发现名单','暂无可读记录','近 24h 无记录','近 24h 无可见记录'))},
        workbuddy=view['sources'].get('WorkBuddy','未接入' if view.get('only') else '当前服务未提供来源状态'),
        at=view['at'],sources={k:view['sources'][k] for k in view['visible']},
        counts={k:Counter(r['state'] for r in entries if r['app']==k) for k in view['visible']},
        tasks={k:Counter(j['state'] for j in view.get('managed',[]) if j['app']==k)
               for k in ('Codex','Antigravity')},
        reminders=Counter(r['app'] for r in active if r['kind']=='decision'),
        decisions=Counter(r['app'] for r in unresolved if r['kind']=='decision'),
        issues=Counter(r['app'] for r in unresolved if r['kind']=='stop'),
        unverified=sum(bool(x.get('candidate')) for x in entries),later=len(q)-len(active)),ensure_ascii=False))

def launch():
    # The menu and the Skill must see the same in-memory tasks. Only trust
    # a locked owner-only file and a strictly local URL, never a stale port.
    import argparse
    parser=argparse.ArgumentParser(allow_abbrev=False)
    mode=parser.add_mutually_exclusive_group()
    for name in ('--status','--usage','--quotas'):
        mode.add_argument(name,action='store_true')
    parser.add_argument('--connected',action='store_true')
    parser.add_argument('--shared',action='store_true')
    parser.add_argument('--tray',action='store_true')
    parser.add_argument('--no-open',action='store_true')
    scope=parser.add_mutually_exclusive_group()
    scope.add_argument('--only',choices=collect.SINGLE)
    scope.add_argument('--restore-sources',action='store_true')
    args=parser.parse_args()
    status=args.status
    if args.connected and not status:parser.error('--connected 仅可用于 --status。')
    if (status or args.quotas or args.usage) and (args.only or args.restore_sources):
        parser.error('只读查询不能更改来源。请从个人副本确认接入范围，再单独查询。')
    if args.quotas or args.usage:
        off=preferences()[0]
        result={} if 'Codex' in off else usage_summary()
        print(json.dumps(quota_summary(off,result) if args.quotas else result,ensure_ascii=False))
        return
    collect.source_policy()
    directory=HOME/'.ai-attention'
    def offline():
        if args.connected:raise SystemExit('本机面板未连接，未重新采集。')
        return show_status()
    if status and not (directory/'panel.lock').exists():return offline()
    directory.mkdir(mode=0o700,exist_ok=True)
    flags=os.O_RDONLY if status else os.O_CREAT|os.O_RDWR
    if os.name=='nt':
        winhost.path_guard(directory)
        winhost.path_guard(directory/'panel.lock')
    fd=os.open(directory/'panel.lock',flags|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0),0o600)
    with os.fdopen(fd,'rb' if status else 'r+b',buffering=0) as registry:
        stat=os.fstat(fd)
        if (os.name!='nt' and (stat.st_uid!=os.getuid() or stat.st_mode&0o077)) or stat.st_nlink!=1:
            raise PermissionError('余量的本机入口文件权限异常')
        deadline = time.monotonic()+3
        while time.monotonic() < deadline:
            try:
                if os.name=='nt':winhost.lock(registry,status)
                else:fcntl.flock(fd,(fcntl.LOCK_SH if status else fcntl.LOCK_EX)|fcntl.LOCK_NB)
            except BlockingIOError:
                registry.seek(0)
                raw=registry.read(128)
                if not re.fullmatch(rb'http://127\.0\.0\.1:[1-9]\d{0,4}/[a-zA-Z0-9_-]{32}',raw):
                    time.sleep(.1)
                    continue
                url=raw.decode()
                if not check_owner(url):
                    print('SERVICE_MISMATCH',flush=True)
                    raise SystemExit('已有工作台版本或个人设置不同，请先完成原任务，退出旧菜单栏和网页，等空闲约 3 分钟后重试。')
                if (args.only and (args.only!=collect.only_source() or args.only in preferences()[0])) or args.restore_sources:
                    print('SCOPE_CONFLICT',flush=True)
                    raise SystemExit('读取范围不同。请先完成原任务，退出旧菜单栏和网页，等空闲约 3 分钟后重试。')
                if not ready(url):
                    time.sleep(.1)
                    continue
                if status:return show_status(url)
                print(url,flush=True)
                if '--no-open' not in sys.argv:open_panel(url)
                if '--tray' in sys.argv:raise SystemExit(20)
                return
            else:
                if status:
                    if os.name!='nt':fcntl.flock(fd,fcntl.LOCK_UN)
                    return offline()
                if args.only or args.restore_sources:
                    collect.save_policy(only=args.only,restore=args.restore_sources)
                try:return main(registry)
                finally:registry.truncate(0)
        raise SystemExit('已有余量面板暂未响应，未另开服务。')

if __name__=='__main__':
    try:launch()
    except collect.InvalidSources as exc:
        print('INVALID_SOURCES',flush=True)
        raise SystemExit(str(exc) or '请检查来源设置。')
    except KeyboardInterrupt:pass
