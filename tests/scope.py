"""Test scope at read boundaries and through the real loopback API. Use a disposable HOME."""
import json, sys, os, tempfile, subprocess, time, contextlib
from unittest.mock import patch
from http.client import HTTPConnection
from urllib.parse import urlsplit
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'ai-attention'
sys.path.insert(0,str(ROOT/'scripts'))
def check(home):
    os.environ.update(HOME=str(home),USERPROFILE=str(home))
    import collect, extra, discover, local_quota, panel, quotas, selfcheck, meeting
    assert collect.HOME == home
    selfcheck.data(home)
    folder=home/'.ai-attention'
    folder.mkdir(exist_ok=True)
    prefs=folder/'disabled.json'
    original={'Codex':'off','WorkBuddy':'pin','Test':'off'}
    prefs.write_text(json.dumps(original))
    for k in collect.SINGLE:
        collect.save_policy(only=k)
        with contextlib.ExitStack() as stack:
            sentinels=[]
            def forbid(obj,name):
                sentinels.append(stack.enter_context(patch.object(obj,name,side_effect=AssertionError(name))))
            for name,alias in [('Codex','codex'),('Cola','cola'),('Grok Bot','grok')]:
                if name!=k:forbid(collect,alias)
            for fn in ('opencode','files'):forbid(discover,fn)
            for fn in ('history','current','start'):forbid(meeting,fn)
            forbid(extra,'custom')
            if k!='Codex':forbid(panel,'usage_summary')
            if k!='Antigravity':forbid(quotas,'ag')
            for name,fn in [('Cola','_cola'),('Gemini','_gemini'),('Grok Bot','_grok')]:
                if k!=name:forbid(local_quota,fn)
            def sidebar(args,**opts):
                assert k in ('Gemini','Grok Bot')
                assert set(args[2:])=={'Gemini','Grok Bot'}-{k}
                return subprocess.CompletedProcess(args,0,b'{}')
            hook=stack.enter_context(patch.object(collect.subprocess,'run',side_effect=sidebar))
            for name,(fn,label) in extra.ADAPTERS.items():
                if k==name:continue
                def denied():raise AssertionError('forbidden adapter')
                stack.enter_context(patch.dict(extra.ADAPTERS,{name:(denied,label)}))
            server=object.__new__(panel.PanelServer)
            server.only=k
            server.cached=-100
            from threading import Lock
            server.sources,server.ledger,server.tasks=Lock(),Lock(),Lock()
            snap=server.data_view()
            assert set(snap['sources'])=={k} and snap['visible']==[k]
            assert all(x['app']==k for x in snap['items']+snap['quotas'])
            assert not any(x.called for x in sentinels)
            if os.name!='nt':assert hook.call_count==int(k in ('Gemini','Grok Bot'))
            assert not snap['usage'] or k=='Codex'
            try:server.change_sources('/select',{'ZCode':'pin'})
            except ValueError:pass
            else:raise AssertionError('scope widened')
            server.change_sources('/select',{k:'off'})
            snap=server.data_view()
            assert not (snap['visible'] or snap['items'] or snap['quotas'])
    collect.save_policy(restore=True)
    assert json.loads(prefs.read_text())==original
    for bad in ('{','null','{"Cola":true}', '["Codex",null]','{"_yuliang_source_limit_v1":{}}'):
        prefs.write_text(bad)
        try:collect.save_policy(only='Cola')
        except collect.InvalidSources:pass
        else:raise AssertionError('invalid config broadened access')
        assert prefs.read_text()==bad
    prefs.write_text(json.dumps(original))
    print('PASS six single sources, disabled readers, quota isolation, selection, restoration, malformed policy')
    def sub(*args):
        return subprocess.run([sys.executable,'-I','-B','-X','utf8',*args],cwd=ROOT,capture_output=True,encoding='utf8',timeout=22)
    def call(path,body=None):
        c=HTTPConnection('127.0.0.1',addr.port,timeout=4)
        c.request('POST' if body else 'GET',addr.path+path,json.dumps(body) if body else None,
            headers={'Origin':'http://'+addr.netloc,'Content-Type':'application/json'})
        res=c.getresponse()
        text=res.read()
        c.close()
        return res.status,json.loads(text) if text and res.status==200 else None
    assert sub('scripts/panel.py','--status','--connected').returncode
    for args in (['--usage','--only','WorkBuddy'],['--quotas','--only','WorkBuddy'],['--sta'],['--connected']):
        res=sub('scripts/panel.py',*args)
        assert res.returncode==2 and not res.stdout
    for full in (False,True):
        if full:
            mid='20260511-090800-9595bc'
            meeting.store.mkdir(exist_ok=True)
            (meeting.store/(mid+'.json')).write_text(json.dumps(dict(id=mid,tracking=1,stage='已交付',topic='私人题目',final='待决定：选哪个方案？')))
        # Disable external UI and optional background helpers in the child under test.
        code="""import sys
sys.path.insert(0,'scripts')
import panel, collect, quotas
def deny(*a,**kw):raise OSError
collect.subprocess.run=deny
quotas.background=lambda *args:None
sys.argv[0]='panel'
panel.launch()"""
        flags=['--restore-sources'] if full else ['--only','WorkBuddy']
        proc=subprocess.Popen([sys.executable,'-I','-B','-X','utf8','-c',code,'--shared','--no-open',*flags],
                             cwd=ROOT,stdout=subprocess.PIPE)
        try:
            import winhost
            addr=urlsplit(winhost.readline(proc))
            assert addr.port
            status,data=call('/data')
            assert status==200
            assert call('/health')[1]['build']==panel.BUILD
            if full:
                assert call('/history')[1][0]['id']==mid
                assert '私人题目' not in str(call('/history')[1])
                assert call('/history/'+mid)[1]['topic']=='私人题目'
                row=data['attention']['unresolved'][0]
                assert row['meetingId']==mid
                for cmd,amount in [('later',1),('ack',1),('resolve',0),('reopen',1)]:
                    assert call('/attention',{'cmd':cmd,'rev':row['rev']})[0]==204
                    assert len(call('/data')[1]['attention']['unresolved'])==amount
            else:
                assert set(data['sources'])=={'WorkBuddy'}
                assert call('/history')[1]==[] and call('/round')[1]['unavailable']
                assert call('/history/1234')[0]==403
                assert call('/select',{'Codex':'auto'})[0]==400
                assert call('/attention',{'cmd':'pause'})[0]==400
                repeat=sub('scripts/launch.py','--verify-page','--no-open','--only','WorkBuddy')
                assert repeat.returncode==0,repeat.stderr
                conflict=sub('scripts/launch.py','--no-open','--only','Codex')
                assert conflict.returncode and '读取范围' in conflict.stderr
                assert json.loads(sub('scripts/panel.py','--status','--connected').stdout)['only']=='WorkBuddy'
                path=folder/'panel.build'
                path.write_text('mismatch')
                mismatch=sub('scripts/launch.py','--no-open')
                assert mismatch.returncode and '已有工作台' in mismatch.stderr
                saved=prefs.read_text()
                prefs.write_text('invalid')
                assert call('/data')[0]==409
                prefs.write_text(saved)
            assert call('/history/../../else')[0]==404
        finally:
            proc.terminate()
            proc.wait(timeout=8)
    print('PASS loopback ownership, reuse, conflict, closed access, archive, reversible handling')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as t:check(Path(t).resolve())
