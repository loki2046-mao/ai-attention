"""Isolated release smoke test. No account, external process or real conversation needed."""
import io,json,sys,os,sqlite3,tempfile,time,subprocess
from pathlib import Path
from unittest.mock import patch
from contextlib import closing,redirect_stdout
from datetime import datetime,timezone
root=Path(__file__).resolve().parents[1]
def run(*args,cwd=root,env=None):
    out=subprocess.run([sys.executable,'-I','-B','-X','utf8',*args],cwd=cwd,capture_output=True,encoding='utf8',env=env,timeout=70)
    assert not out.returncode,(args,out.stdout[-400:],out.stderr[-500:])
    return out.stdout
def db(path,sql):
    path.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(path)) as c:c.executescript(sql);c.commit()
def data(home):
    now=int(time.time())
    db(home/'.workbuddy/workbuddy.db',f"""create table sessions(id,custom_title,title,status,unread,last_activity_at,updated_at,created_at,deleted_at,is_background_automation);
    create table automation_runs(thread_id);
    insert into sessions values('abc','','仅供测试的标题','running',0,{now*1000},null,null,null,0);""")
    db(home/'.codex/state_5.sqlite',"""create table threads(id,title,rollout_path,thread_source,archived,updated_at);
    create table thread_read_receipts(thread_id,first_unread_turn);
    insert into threads values('t1','测试任务','dummy','user',0,1);""")
    db(home/'.codex/thread_history_1.sqlite',f"""create table thread_turns(thread_id,status,started_at,completed_at,rollout_ordinal);
    insert into thread_turns values('t1','completed',{now},{now},0);""")
    db(home/'.gemini/antigravity/conversation_summaries.db',f"""create table conversation_summaries(conversation_id,title,last_modified_time,status,not_fully_idle,killed,nesting_depth,parent_conversation_id);
    insert into conversation_summaries values('b','测试反重力','{datetime.now(timezone.utc).isoformat()}','CASCADE_RUN_STATUS_RUNNING',1,0,0,'');""")
    file=home/'.cola/logs/trace-desktop-local.jsonl'
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(json.dumps(dict(runId='a',type='run_end',runStartTime=now*1000)),encoding='utf8')

def guide(project,args,start,winhost):
    # Real guide path on Windows too. Neither a positive nor a negative answer
    # may actually open a browser, read client records or launch the tray here.
    def answer(values):
        reply=subprocess.CompletedProcess([],0,stdout=json.dumps(dict(panel='已连接',only='WorkBuddy')))
        with (patch.object(sys,'platform','win32'),patch.object(sys,'argv',args+['--guide']),
              patch.object(sys.stdin,'isatty',return_value=True),patch('builtins.input',side_effect=values),
              patch.object(subprocess,'run',return_value=reply) as child,
              patch.object(winhost,'tray') as build,redirect_stdout(io.StringIO())):
            start.main()
        return child,build
    child,build=answer(['1','测试工位🎧','#2244cc','30','1',''])
    child.assert_not_called()
    build.assert_not_called()
    cfg=start.settings(project)[0]
    assert cfg==dict(name='测试工位🎧',accent='#2244cc',minutes=30,hide_quota=True)
    page=(project/'先点这里.html').read_text(encoding='utf8')
    assert json.loads(page.split('id="yuliang-config" type="application/json">',1)[1].split('</script>',1)[0])==cfg
    child,build=answer(['','2',''])
    child.assert_not_called()
    build.assert_not_called()
    child,build=answer(['','2','4'])
    assert child.call_count==2
    command=child.call_args_list[0].args[0]
    assert command[command.index('--only')+1]=='WorkBuddy' and '--verify-page' in command
    build.assert_called_once_with(project,cfg,True)
    print('PASS Windows 引导、拒绝读取、单来源选择与保存。使用模拟输入和接入，当前系统',sys.platform)

def main(home):
    if (root/'.yuliang-workshop.json').exists():raise SystemExit('请从原始解压包运行自检，避免使用自己的副本。')
    for key in ('CLAUDE_CONFIG_DIR','OPENCLAW_STATE_DIR','CODEX_HOME','XDG_DATA_HOME','XDG_CONFIG_HOME','USERPROFILE','APPDATA','LOCALAPPDATA','COLA_ACCOUNT_DIR'):
        os.environ.pop(key,None)
    env=dict(HOME=str(home),USERPROFILE=str(home),APPDATA=str(home/'AppData/Roaming'),LOCALAPPDATA=str(home/'AppData/Local'),COLA_ACCOUNT_DIR=str(home/'cola-test'))
    (home/'cola-test').mkdir()
    os.environ.update(env)
    if Path.home()!=home or not __debug__:raise SystemExit('未建立隔离环境，停止。')
    project=home/'中文 项目'/'余量'
    sys.path.insert(0,str(root/'scripts'))
    import start, winhost, studio
    assert (root/'先点这里.html').read_text(encoding='utf8')==studio.render(linked_art=True)
    assert not (home/'.ai-attention').exists()
    for host in ['codex','antigravity','workbuddy','cola']:
        run('scripts/hosts.py','--install',host)
        run('scripts/hosts.py','--check',host)
    args=['scripts/start.py','--no-open','--no-build','--project',str(project)]
    run(*args)
    run('scripts/workshop.py','change','--name','小工位','--minutes','23','--hide-quota',cwd=project)
    assert '小工位' in run(*args)
    run('scripts/workshop.py','test',cwd=project,env={**os.environ,'PYTHONIOENCODING':'cp936'})
    assert '45' in run('scripts/workshop.py','undo',cwd=project)
    run(*args)
    guide(project,args,start,winhost)
    missing=sys.platform=='win32' and not winhost.compiler()
    if missing:print('SKIP 未找到 .NET Framework 编译器，继续核对网页工作台。')
    elif sys.platform=='win32':
        for build in [('scripts/start.py','--build-tray','--no-open'),('scripts/workshop.py','build')]:
            run(*build,cwd=project)
            exe,=(project/'windows-build').glob('*.exe')
            assert exe.name==winhost.tray_source(project,start.settings(project)[0])[1]
            subprocess.run([str(exe),'--self-check'],cwd=project,check=True,timeout=12)
        print('PASS 两条 Windows 托盘编译路径和登录项识别，未启动图标或读写注册表。')
    assert not (home/'.ai-attention').exists()
    print('PASS install, offline, personalized, reopen, undo, rehearsal')
    data(home)
    import panel, collect, quotas, launch
    # Run the real loopback handler, but prohibit accessibility probes and quota refresh.
    with patch.object(collect.subprocess,'run',side_effect=OSError),patch.object(quotas,'background',return_value=None):
        result=collect.snapshot()
        assert {'WorkBuddy','Codex','Antigravity','Cola'}<={item['app'] for item in result['items']},result['sources']
    # Exercise shared-service registration and reuse without invoking desktop integrations.
    code="""import sys,os
sys.path.insert(0,'scripts')
import panel,collect,quotas
def disabled(*a,**kw):raise OSError
collect.subprocess.run=disabled
quotas.background=lambda *a:None
sys.argv=['panel','--shared','--no-open']
panel.launch()"""
    proc=subprocess.Popen([sys.executable,'-I','-B','-X','utf8','-c',code],cwd=root,stdout=subprocess.PIPE)
    try:
        addr=winhost.readline(proc)
        assert panel.ready(addr)
        assert run('scripts/launch.py','--verify-page','--no-open').strip()==addr
        status=run('scripts/panel.py','--status')
        assert '仅供测试的标题' not in status and '127.0.0.1' not in status
        assert json.loads(status)['counts']['WorkBuddy']['busy']==1
        winhost.bridge('focus')
        assert panel.attention.read()['focus']>time.time()
        winhost.bridge('return')
        assert not panel.attention.read()['focus']
        output=io.StringIO()
        with redirect_stdout(output):winhost.bridge('summary')
        assert '进行中' in output.getvalue() and '仅供测试' not in output.getvalue() and addr not in output.getvalue()
        print('PASS loopback, reuse, status privacy, four adapters, focus')
    finally:
        proc.terminate();proc.wait(timeout=8)
    if missing:raise SystemExit('网页检查通过，托盘编译未验证。需要托盘时请核对系统 .NET Framework 编译器。')
if __name__=='__main__':
    print('用临时用户和模拟任务验证，不发起真实会议。')
    with tempfile.TemporaryDirectory() as temp:main(Path(temp).resolve())
    print('PASS 当前系统',sys.platform,'。真实客户端、托盘交互和登录启动仍需单独核对。')
