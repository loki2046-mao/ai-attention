"""Regression checks for upgrades, portable examples and scope handoff.

Run python3 -I -B -X utf8 tests/journey.py in a full local checkout.
No client input, live service, real host registration, build or browser.
"""
from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
from unittest.mock import patch
import zipfile

REPO=Path(__file__).resolve().parents[1]
RC2='2caf6b512b340e32c7a60d4836513897bf5dfd28'
RC1='d17323c889f47ee4a09c7b4b19b64dbe0d5dac5f'
OLD='0556ff0036256866116650630bbc7e933e9228eb'
V18='418020ef15d791a6e99b4bcc0e6883a9961e8017'
STATE='.yuliang-workshop.json'
PAGE='先点这里.html'
NOTE='references/my-version.md'


def tree(root):
    return {p.relative_to(root):hashlib.sha256(p.read_bytes()).digest()
            for p in root.rglob('*') if p.is_file()}


def original(home, commit):
    # Known release objects only. Do not fetch or run a user's personal copy.
    result=sp.run(['git','archive','--format=zip',commit,'ai-attention'],cwd=REPO,capture_output=True)
    if result.returncode:raise SystemExit('完整迁移测试需要有两份历史版本的本地仓库。缺少 '+commit)
    with zipfile.ZipFile(BytesIO(result.stdout)) as archive:archive.extractall(home/commit)
    return home/commit/'ai-attention'


def run(root,*args,fail=False):
    p=sp.run([sys.executable,'-I','-B','-X','utf8',*args],cwd=root,capture_output=True,encoding='utf8',timeout=30)
    assert bool(p.returncode)==fail,(p.stdout[-600:],p.stderr[-600:])
    return p.stdout+p.stderr


def begin(root,project,*args,**kwargs):
    return run(root,'scripts/start.py','--no-build','--no-open','--project',str(project),*args,**kwargs)


def edit(project,*changes):
    run(project,'scripts/workshop.py','change',*changes)


def test_upgrade(home,root,v18,old):
    project=home/'中文 工作台'
    begin(v18,project)
    edit(project,'--name','一号','--minutes','33','--hide-quota','--accent','#34AA02')
    edit(project,'--name','二号','--minutes','25')
    (project/NOTE).write_text('苹果和梨 🍐\n',encoding='utf8')
    (project/'scripts/launch.py').write_text('raise AssertionError("不得执行或迁移手改程序")')
    entry=project/'scripts/start.py'
    entry.write_bytes(entry.read_bytes().replace(b'\n',b'\r\n'))
    baseline=tree(project)
    latest=home/'中文 工作台-v3'
    assert str(latest) in begin(root,project)
    assert tree(project)==baseline
    assert (latest/STATE).read_bytes()==(project/STATE).read_bytes()
    assert (latest/NOTE).read_bytes()==(project/NOTE).read_bytes()
    assert (latest/'scripts/launch.py').read_bytes()==(root/'scripts/launch.py').read_bytes()
    assert not list(latest.glob('工作台示例-*.html'))
    page=latest/PAGE
    initial=page.read_bytes()
    edit(latest,'--name','三号','--minutes','27')
    assert page.read_bytes()!=initial
    again=tree(latest)
    assert str(latest) in begin(root,project)
    assert tree(latest)==again and not (home/(latest.name+'-v3')).exists()
    assert str(latest) in begin(root,latest)
    run(latest,'scripts/workshop.py','undo')
    assert page.read_bytes()==initial
    run(latest,'scripts/workshop.py','undo')
    assert json.loads((latest/STATE).read_text(encoding='utf8'))['current']=={
        'name':'一号','minutes':33,'hide_quota':True,'accent':'#34AA02'}
    page.write_text('DIY 页面',encoding='utf8')
    before=tree(latest)
    assert '未覆盖' in run(latest,'scripts/workshop.py','change','--name','改名','--minutes','29',fail=True)
    assert tree(latest)==before
    assert '未覆盖' in begin(root,project,fail=True)
    assert tree(latest)==before and tree(project)==baseline
    print('PASS v1.8.0 CRLF, settings, history, note, fixed page, edit/undo, protected DIY and rollback')

    first=home/'第一代'
    begin(old,first)
    (first/'scripts/start.py').unlink()  # mimic pre-workbench sibling
    begin(old,first)
    second=home/(first.name+'-console')
    edit(second,'--name','更早改的名字')
    begin(v18,first)
    third=home/(second.name+'-v2')
    edit(third,'--name','采用最后这次')
    previous=[tree(x) for x in [first,second,third]]
    fourth=home/(third.name+'-v3')
    for path in (first,second,third,fourth,first):
        assert str(fourth) in begin(root,path)
    assert json.loads((fourth/STATE).read_text(encoding='utf8'))['current']['name']=='采用最后这次'
    assert previous==[tree(x) for x in [first,second,third]]
    assert len(list(home.glob(first.name+'*')))==4
    print('PASS pre-workbench → -console → -v2 → -v3, every entry reuses most recent preferences')

    conflict=home/'同名'
    begin(v18,conflict)
    taken=home/'同名-v3'
    taken.mkdir()
    (taken/'private.txt').write_text('unchanged')
    assert '已占用' in begin(root,conflict,fail=True)
    assert [p.name for p in taken.iterdir()]==['private.txt']
    protected=fourth/'scripts/launch.py'
    protected.write_text('personal code')
    assert '~/Projects/my-yuliang/ai-attention-new' in begin(root,first,fail=True)
    assert protected.read_text()=='personal code'
    invalid=home/'配置损坏'
    begin(v18,invalid)
    (invalid/STATE).write_text('{')
    begin(root,invalid,fail=True)
    assert not (home/'配置损坏-v3').exists()
    if os.name!='nt':
        linked=home/'链接'
        begin(v18,linked)
        (home/'链接-v3').symlink_to(taken,target_is_directory=True)
        assert '链接' in begin(root,linked,fail=True)
        assert (taken/'private.txt').read_text()=='unchanged'
    print('PASS unrelated sibling, malformed legacy configuration, links and current-source edits')
    if sys.platform=='darwin':
        # Force the genuine launcher through the missing-build-tools branch.
        # Never call Xcode, the installer, launch services or the live backend.
        sandbox=home/'Mac 安装包'
        shutil.copytree(root,sandbox)
        (sandbox/'scripts/doctor.py').write_text('def report():return {"menu_prerequisites":False}\ndef describe(result):return "test"\n')
        target=home/'Mac 升级'
        begin(v18,target)
        result=sp.run(['/bin/zsh','-f','开始使用.command','--project',str(target)],cwd=sandbox,
                      capture_output=True,encoding='utf8',stdin=sp.DEVNULL,timeout=30)
        assert result.returncode==2 and '自动运行仅准备示例' in result.stdout,(result.stdout,result.stderr)
        assert (home/'Mac 升级-v3'/PAGE).is_file()
        # rc.1 → rc.2 → release, including a user-supplied name that ends in -v4.
        source=home/'个人 测试-v4'
        begin(home/RC1/'ai-attention',source)
        begin(original(home,RC2),source)
        mid=home/(source.name+'-v4')
        edit(mid,'--name','已保存','--minutes','33')
        before=tree(mid)
        final=home/(mid.name+'-v5')
        for entry in (source,mid,final):
            result=sp.run(['/bin/zsh','-f','开始使用.command','--project',str(entry)],cwd=sandbox,
                          capture_output=True,encoding='utf8',stdin=sp.DEVNULL,timeout=30)
            assert result.returncode==2 and '自动运行仅准备示例' in result.stdout,(result.stdout,result.stderr)
            assert (final/STATE).read_bytes()==(mid/STATE).read_bytes() and tree(mid)==before
        command=(root/'开始使用.command').read_text()
        check=command[command.index('valid_project_path() {'):command.index('if [[ ! -f "$receipt"')]
        script='project="$1"\n'+check+'\nvalid_project_path "$2"'
        for suffix in ('','-v4','-console-v2-v3-v4-v5','-v3-v5','-v2-v4'):
            assert not sp.run(['/bin/zsh','-f','-c',script,'zsh',str(source),str(source)+suffix]).returncode
        for suffix in ('-v4-v3','-v5-v5','-console-console','-v0','-v6','-other','/child'):
            assert sp.run(['/bin/zsh','-f','-c',script,'zsh',str(source),str(source)+suffix]).returncode==1
        print('PASS macOS .command receipt, rc.1 → rc.2 → release, rejected invalid sibling paths')


def test_handoff(home,root):
    sys.path.insert(0,str(root/'scripts'))
    import start
    project=home/'测试接入'
    run(root,'scripts/workshop.py','new',str(project),'--name','我的工位')
    assert json.loads((project/start.MANIFEST).read_text(encoding='utf8'))['generation']==start.GENERATION
    assert '我的工位' in begin(root,project)
    assert (project/PAGE).is_file()
    args=['scripts/start.py','--project',str(project),'--no-open','--no-build']
    def simulate(*flags,windows=False,guide=None,launch_ok=True,expected=None,bad_report=False,report_error=False,fail=False):
        calls=[]
        def fake(command,**kw):
            calls.append(command)
            if len(calls)==1:
                assert 'scripts/launch.py' in command and '--verify-page' in command
                return sp.CompletedProcess(command,0 if launch_ok else 3)
            assert command[-3:]==['scripts/panel.py','--status','--connected']
            if report_error:raise sp.CalledProcessError(1,command)
            return sp.CompletedProcess(command,0,stdout=json.dumps({'only':expected,'panel':'未连接' if bad_report else '已连接'}))
        with patch.object(sys,'platform','win32' if windows else 'darwin'),patch.object(sys,'argv',args+list(flags)), \
             patch.object(start.sp,'run',side_effect=fake),patch.object(sys.stdin,'isatty',return_value=True), \
             patch('builtins.input',side_effect=guide or []),redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            try:start.main()
            except SystemExit as e:assert fail and e.code,e
            else:assert not fail
        return calls
    for name in start.SOURCES:
        commands=simulate('--live','--only',name,expected=name)
        assert len(commands)==2 and commands[0][commands[0].index('--only')+1]==name
        assert len(simulate('--live','--only',name,launch_ok=False,fail=True))==1
    assert '--restore-sources' in simulate('--live','--restore-sources')[0]
    assert len(simulate('--live','--restore-sources',launch_ok=False,fail=True))==1
    assert len(simulate('--live','--only','Codex',expected='Cola',fail=True))==2
    assert len(simulate('--live','--only','Codex',expected='Codex',bad_report=True,fail=True))==2
    assert len(simulate('--live','--only','WorkBuddy',report_error=True,fail=True))==2
    for bad in (['--only','Codex'],['--restore-sources'],['--live','--only','other'],
                ['--live','--only','Codex','--restore-sources'],['--live','--on','Codex']):
        assert not simulate(*bad,fail=True)
    for answer in ('','7','all'):
        assert not simulate('--guide',windows=True,guide=['','1',answer])
    cmd=simulate('--guide',windows=True,guide=['','1','6'],expected='Grok Bot')[0]
    assert cmd[cmd.index('--only')+1]=='Grok Bot'
    print('PASS six exact scope arguments, restoration, no status retry, fail-closed and simulated Windows guide')


def test_hosts(home,root):
    account=home/'account'
    account.mkdir()
    os.environ['COLA_ACCOUNT_DIR']=str(account)
    for name in ['codex','antigravity','workbuddy','cola']:
        run(root,'scripts/hosts.py','--install',name)
        assert '无需重复' in run(root,'scripts/hosts.py','--check',name)
    protected=home/'.workbuddy/skills/ai-attention/scripts/launch.py'
    protected.write_text('hand-edited')
    assert '保留原件' in run(root,'scripts/hosts.py','--install','workbuddy',fail=True)
    assert protected.read_text()=='hand-edited'
    print('PASS four isolated host directories, duplicate registration and modified install protection')


def main(home):
    os.environ.update(HOME=str(home),USERPROFILE=str(home),APPDATA=str(home/'roaming'),LOCALAPPDATA=str(home/'local'))
    assert Path.home()==home
    root=home/'新版本'
    shutil.copytree(REPO/'ai-attention',root,ignore=shutil.ignore_patterns('__pycache__','build','windows-build'))
    # Freeze a consistent temporary export, even when the release is being prepared.
    (root/PAGE).unlink(missing_ok=True)
    run(root,'scripts/studio.py','--out',PAGE,'--linked-art')
    old=home/'交班体验'
    begin(original(home,RC1),old)
    edit(old,'--minutes','25','--hide-quota')
    before=tree(old)
    new=home/'交班体验-v4'
    assert str(new) in begin(root,old)
    assert tree(old)==before and (new/STATE).read_bytes()==(old/STATE).read_bytes()
    expected=(root/'scripts/attention.py').read_bytes().replace(b'focus=now+2700,since=now',b'focus=now+1500,since=now')
    assert b'focus=now+1500,since=now' in expected
    assert (new/'scripts/attention.py').read_bytes()==expected
    assert str(new) in begin(root,old) and not (home/'交班体验-v4-v4').exists()
    print('PASS generation 3 → 4 preserves personal settings and previous folder')
    test_hosts(home,root)
    test_handoff(home,root)
    test_upgrade(home,root,original(home,V18),original(home,OLD))
    assert not (home/'.ai-attention').exists()
    print('PASS isolation, no real source data or services')


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='yuliang-journey-') as folder:
        main(Path(folder).resolve())
