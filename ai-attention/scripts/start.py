"""Prepare a working copy and the actual UI. The live connection is always explicit."""
import argparse
from contextlib import redirect_stdout
from pathlib import Path
import hashlib
import io
import json
import os
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doctor
import studio
import workshop as w

ROOT = HERE.parent
MARK = '.from-workshop.json'
RULES = 'references/my-version.md'
OFFLINE = '先点这里.html'
MANIFEST = '.yuliang-release.json'
# Increment for each release that changes files protected by check_project().
GENERATION = 4
SOURCES = ('Codex','Cola','Antigravity','WorkBuddy','Gemini','Grok Bot')
# Old releases predate the manifest. Hashing identifies their layout, not trust.
LEGACY = {
    '35e6e99be133df9a2d109a4fc9afd1cc4f094722827038408d166f441312d2f1':'-v2',
    'fbb706f1ccddd686b0919bc8ff066ce0ffe94036c785b66595b4e6b7b762478e':'-v2',
    '721906c2faaf773ed48e386f97ed014e7840f6c39ef268168393b9a05e42f5e8':'-v3',
}


def settings(root):
    raw = w.file(root, w.STATE)
    w.require(raw.stat().st_size < 65536, '个人配置太大，请先检查。')
    data = json.loads(raw.read_text(encoding='utf8'))
    w.require(isinstance(data, dict) and data.get('schema') == 1 and
              type(data.get('history')) is list, '旧版配置格式未知，没有覆盖。')
    return w.valid(data.get('current')), [w.valid(v) for v in data['history'][-24:]]


def signature(root):
    entry=w.file(root,'scripts/start.py')
    w.require(entry.stat().st_size<65536,'启动文件已改动，请先核对版本。')
    return hashlib.sha256(entry.read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def make(dest, cfg):
    with redirect_stdout(io.StringIO()):
        w.init(dest, cfg)


def stamp_release(dest):
    w.atomic(dest/MANIFEST,json.dumps(dict(schema=1,generation=GENERATION,start=signature(dest))))


def metadata(root,rel):
    path=w.file(root,rel)
    w.require(path.stat().st_size<4096,'升级标记异常，未写入。请核对 '+rel)
    data=json.loads(path.read_text(encoding='utf8'))
    w.require(isinstance(data,dict) and data.get('schema')==1,'无法识别升级记录，未覆盖。')
    return data


def upgrade_suffix(project):
    # A marker can only route us to a sibling. Never import code from a previous release.
    if (project/MANIFEST).exists() or (project/MANIFEST).is_symlink():
        info=metadata(project,MANIFEST)
        n=info.get('generation')
        w.require(type(n)==int and 3<=n<=GENERATION and info.get('start')==signature(project),
                  '版本记录与当前启动文件不符或项目版本更高，请核对后再操作。已保留原件。')
        return '-v'+str(n+1) if n<GENERATION else None
    entry=project/'scripts/start.py'
    if entry.exists() or entry.is_symlink():
        return LEGACY.get(signature(project))
    return '-console'


def next_project(old,suffix):
    dest=old.with_name(old.name+suffix)
    w.require(not dest.is_symlink(),'升级目录是链接，未写入。')
    marker={'source':old.name,'schema':1}
    if dest.exists():
        w.require((dest/MARK).exists() and metadata(dest,MARK)==marker,
                  '升级目录已占用或来源不符，未覆盖。请核对 '+str(dest))
    return dest,marker


def prepare(dest,old=None,marker=None):
    # Publish a complete sibling, never a half-initialized copy on a failed migration.
    w.require(ROOT not in dest.parents,'个人项目需放在分发目录之外。')
    cfg,history,note=w.DEFAULT.copy(),[],None
    if old:
        configured=(old/w.STATE).exists() or (old/w.STATE).is_symlink()
        w.require(configured or not (old/'scripts/start.py').exists(),
                  '旧版个人设置文件缺失，请检查原件，未用默认值覆盖。')
        if configured:cfg,history=settings(old)
        if (old/RULES).exists() or (old/RULES).is_symlink():
            p=w.file(old,RULES)
            w.require(p.stat().st_size <= 128*1024,'个人说明较大，请先核对后再迁移。')
            note=p.read_text(encoding='utf8')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.yuliang-stage-',dir=dest.parent) as tmp:
        stage=Path(tmp).resolve()/'copy'
        make(stage,cfg)
        if old:
            w.save(stage,cfg,cfg,history)
            if note is not None:w.atomic(stage/RULES,note)
            w.atomic(stage/MARK,json.dumps(marker,ensure_ascii=False))
        write_sample(stage)
        w.require(not dest.exists() and not dest.is_symlink(),'已出现同名目录，未覆盖。')
        stage.rename(dest)
    if old:
        print('已带入个人设置与撤回记录。' if configured else '旧副本没有设置文件，沿用默认值。只改在卡片里的昵称需要重新指定。')
        print('已有个人说明随副本保留。旧页面与手改源码留在原目录，未执行或搬入新版。')
        print('原目录',old)
    else:print('已建立独立副本。')


def resolve_project(raw):
    raw=raw.expanduser().absolute()
    w.require(not raw.is_symlink(),'个人项目是链接。请核对后指定实际目录。')
    dest=raw.resolve()
    if dest==ROOT:
        w.require((ROOT/w.STATE).is_file(),'不能把分发版当成个人副本。')
        return dest
    if not dest.exists():
        prepare(dest)
        return dest
    # Follow only recorded, strictly increasing generations. Restart from the
    # newest copy's preferences, even if an old bookmark opened the first one.
    previous=0
    for _ in range(GENERATION+1):
        suffix=upgrade_suffix(dest)
        if suffix is None:return dest
        rank=1 if suffix=='-console' else int(suffix[2:])
        w.require(rank>previous,'升级记录重复，请检查各级副本与原来的设置。')
        previous=rank
        old=dest
        w.require((old/'scripts/preview.py').is_file() and (old/'assets/index.html').is_file()
                  and (old/'SKILL.md').is_file() and 'name: ai-attention' in
                  w.file(old,'SKILL.md').read_text(encoding='utf8')[:320],
                  '此目录已有文件，未覆盖。请指定原个人副本或空闲的新项目路径。')
        dest,marker=next_project(old,suffix)
        if not dest.exists():
            prepare(dest,old,marker)
            return dest
        print('沿用上次升级后的个人项目，未重新导入旧版。')
    raise SystemExit('升级链异常，已停止。')


def check_project(project, cfg):
    # Compare build inputs against a clean personalized copy before invoking any of
    # the project's scripts. A changed source tree needs a human/agent diff first.
    if project != ROOT:
        with tempfile.TemporaryDirectory(prefix='yuliang-check-') as d:
            baseline = Path(d).resolve()/'reference'
            make(baseline,cfg)
            def contents(path):
                content=path.read_bytes()
                return content.replace(b'\r\n',b'\n') if path.suffix in ('.py','.md','.html','.swift','.command','.js','.cs','.cmd','.sh','.zsh','.plist','.yaml') else content
            different = [rel for rel in w.FILES if contents(w.file(project,rel)) !=
                         contents(baseline/rel) and rel not in ('scripts/preview.py','agents/openai.yaml','SKILL.md','references/build-your-tray.md')]
            w.require(not different,'个人代码与分发版不一致，请先核对后再操作。保留现有文件。差异为 '+', '.join(different))
        for folder in ('scripts','macos','macos/Sources','assets'):
            for item in (project/folder).iterdir():
                if folder=='macos' and item.name=='build':continue
                w.require(not item.is_symlink(), '项目包含链接，请先检查 '+item.name)
                if item.is_file() and item.suffix in ('.py','.so','.pyc','.dylib','.pyd'):
                    w.require(item.relative_to(project).as_posix() in w.FILES,'有额外的可执行模块，请先核对 '+item.name)
        w.require(not (project/'scripts/__pycache__').exists() or
                  not any((project/'scripts/__pycache__').glob('*.pyc')),
                  '工作副本有编译缓存，请检查来源。可在已核实的个人副本直接运行 start.py。')


def write_sample(project):
    # Store the checksum in the same atomic write as the portable page. Unknown
    # or manually edited files remain untouched. This is not a trust signature.
    w.file(project,w.STATE)
    before=studio.ROOT
    try:
        studio.ROOT=project
        page=studio.render()
    finally:
        studio.ROOT=before
    path=project/OFFLINE
    marker='\n<!-- yuliang-offline-sha256='
    def stamped(body):
        return body+marker+hashlib.sha256(body.encode('utf8')).hexdigest()+' -->\n'
    if path.exists() or path.is_symlink():
        current=w.file(project,OFFLINE)
        conflict='个人目录的「先点这里.html」有改动，未覆盖。请核对并将它另存改名后重试。'
        w.require(current.stat().st_size<32*1024*1024,conflict)
        existing=current.read_text(encoding='utf8')
        body,sep,_=existing.rpartition(marker)
        w.require(sep and existing==stamped(body),conflict)
        if body==page:return path
    w.atomic(path,stamped(page))
    return path


def sample(project, no_open):
    path=write_sample(project)
    print('完整工作台（示例数据）',path,flush=True)
    if not no_open:
        try:
            if sys.platform=='win32':
                os.startfile(str(path))
                print('已请求打开离线示例。')
            elif sys.platform == 'darwin' and sp.run(['/usr/bin/open', str(path)],capture_output=True).returncode == 0:
                print('已请求浏览器打开。请确认看到工位、待决定和换形象。')
            else:
                print('请双击上面的 HTML 文件。')
        except OSError:
            print('未能打开浏览器，请双击上面的 HTML 文件。')
    print('试一试「只看一个 AI」，再看「待决定」。这一步不读取本机任务，也不调用模型。')


def build(project):
    result = doctor.report()
    if not result['menu_prerequisites']:
        print('菜单栏尚未构建。工作台可以独立使用。')
        print(doctor.describe(result))
        return False
    w.require(not (project/'macos/build').is_symlink(), '构建路径是链接，未写入。')
    print('正在为这台 Mac 构建菜单栏。无需 Codex 或 agy。', flush=True)
    proc = sp.run([sys.executable,'-I','-B','scripts/workshop.py','build'],cwd=project,
                  stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
    if proc.returncode:
        print('菜单栏未构建成功，工作台仍可使用。',proc.stdout[-900:])
        return False
    print('已构建并检查签名与内置工作台',project/'macos/build/余量.app')
    return True


def main():
    cli=argparse.ArgumentParser(allow_abbrev=False,description='用独立副本开始，不安装应用、不登记登录启动。')
    default=ROOT if (ROOT/w.STATE).is_file() else Path.home()/'Projects/my-yuliang/ai-attention'
    cli.add_argument('--project',type=Path,default=default)
    cli.add_argument('--no-open',action='store_true',help='不打开浏览器')
    cli.add_argument('--no-build',action='store_true',help='跳过菜单栏编译')
    cli.add_argument('--live',action='store_true',help='仅本人同意后使用，启动真实的本机工作台并核对来源')
    scope=cli.add_mutually_exclusive_group()
    scope.add_argument('--only',choices=SOURCES,help='本人同意后仅接入这一项，对本机余量持续生效')
    scope.add_argument('--restore-sources',action='store_true',help='本人同意后恢复首次限定前的多来源偏好')
    cli.add_argument('--project-file',type=Path,help='将核实后的项目路径写入新文件，供本机交互入口使用')
    cli.add_argument('--guide',action='store_true',help='由本人在本机选择每一步')
    cli.add_argument('--tray',action='store_true',help='Windows 本机版同时启动托盘')
    cli.add_argument('--build-tray',action='store_true',help='仅构建 Windows 托盘')
    a=cli.parse_args()
    win=sys.platform=='win32'
    print('当前系统：'+('Windows' if win else 'macOS' if sys.platform=='darwin' else '其他系统，仅离线示例'))
    if (a.only or a.restore_sources) and not a.live:cli.error('--only 和 --restore-sources 只能和 --live 一起使用。')
    if not win and (a.tray or a.build_tray):cli.error('Windows 托盘仅适用于 Windows')
    if a.project_file and win:cli.error('--project-file 仅供 Mac 启动器')
    if a.tray and not a.live:cli.error('请先征得同意，使用 --live --tray')
    if a.guide and (a.tray or a.live or a.build_tray or not sys.stdin.isatty()):cli.error('请在本机终端单独使用 --guide')
    try:
        project=resolve_project(a.project)
        cfg,_=settings(project)
        check_project(project,cfg)
    except (OSError,ValueError,SystemExit) as err:
        python='py -3 -I -B -X utf8' if win else 'python3 -I -B'
        raise SystemExit(str(err)+'\n若要另建空白副本，先确认目录名未用过，再从新版原包运行 '+
                         python+' scripts/start.py --no-build --project "~/Projects/my-yuliang/ai-attention-new"。手改文件请先核对差异。') from None
    print('个人项目',project)
    print('名称',cfg['name'],'· 专注',cfg['minutes'],'分钟 · 首页额度',('隐藏' if cfg['hide_quota'] else '显示'))
    if a.guide:
        sample(project,a.no_open)
        print('第 1 步 · 点「只看一个 AI」查看待决定。可点「改成我的」预览外观。')
        if input('第 2 步 · 要把个人设置存到此副本吗？输入 1 修改，回车跳过：').strip()=='1':
            new=cfg.copy()
            for key,label in [('name','昵称'),('accent','主色 #RRGGBB'),('minutes','专注分钟 1–180')]:
                v=input(label+'（回车保留）: ').strip()
                if v:
                    if key=='minutes' and (not v.isdecimal() or len(v)>3):raise SystemExit('时长格式不符，未写入。')
                    new[key]=int(v) if key=='minutes' else v
            v=input('首页额度：1 隐藏，2 显示，回车保留：').strip()
            if v in ('1','2'):new['hide_quota']=v=='1'
            cfg0,history=settings(project)
            if new!=cfg0:w.save(project,cfg0,w.valid(new),history+[cfg0])
            cfg,_=settings(project)
            check_project(project,cfg)
            sample(project,a.no_open)
            print('已核对保存结果',cfg)
        if sys.platform not in ('darwin','win32'):return
        mode=input('第 3 步 · 是否允许读取本机支持的 AI 状态、标题和额度？回车仅示例，1 接入网页'+('，2 接入网页并构建启动托盘' if win else '')+'：').strip()
        if mode not in (('1','2') if win else ('1',)):return
        print('仅接入一项，选择会持续用于本机新版余量，包括菜单栏与托盘。期间不可开会。旧版不识别此限制。')
        print('改范围前请等任务结束并退出旧服务。要恢复之前的来源，单独确认后用 --live --restore-sources。')
        print('  '.join(f'{i} {app}' for i,app in enumerate(SOURCES,1)))
        choice=input('选一个编号同意读取，0 同意沿用已有范围（首次默认多来源），回车保留示例：').strip()
        if choice in [str(i) for i in range(1,len(SOURCES)+1)]:a.only=SOURCES[int(choice)-1]
        elif choice!='0':return
        a.live=True
        a.tray=mode=='2'
    if a.live:
        if sys.version_info < (3,10) or sys.platform not in ('darwin','win32'):
            raise SystemExit('本机版需要 macOS 或原生 Windows 和 Python 3.10+。仍可打开包内完整示例。')
        code=[sys.executable,'-I','-B','-X','utf8']
        flags=['--only',a.only] if a.only else ['--restore-sources'] if a.restore_sources else []
        print('正在核对正在运行的面板和本版页面。',flush=True)
        opened=sp.run(code+['scripts/launch.py','--verify-page']+flags+(['--no-open'] if a.no_open else []),
                      cwd=project,stdout=sp.DEVNULL if a.no_open else None)
        if opened.returncode:
            print('接入尚未通过核验。不会另试其他来源。请先检查正在运行的任务与旧服务，再按原范围重试。')
            raise SystemExit(3)
        try:
            report=sp.run(code+['scripts/panel.py','--status','--connected'],cwd=project,check=True,
                          stdout=sp.PIPE,encoding='utf8')
            status=json.loads(report.stdout)
        except (ValueError,sp.CalledProcessError):
            status=None
        if not (isinstance(status,dict) and status.get('panel')=='已连接' and 'only' in status
                and (not a.only or status['only']==a.only)
                and (not a.restore_sources or status['only'] is None)):
            print('未核实指定的本机服务与范围。已停止，不会尝试其他来源。')
            raise SystemExit(3)
        print(report.stdout.strip())
        print('已核对页面版本。请在「接入管理」查看真实来源。未发现与暂无任务含义不同。')
        if a.only:
            print('仅允许',a.only,'。此限制包括本机新版菜单栏和托盘。旧版不识别此限制。要恢复之前的来源，请另行确认后使用 --live --restore-sources。')
    else:
        sample(project,a.no_open)
    if win:
        if a.tray or a.build_tray:
            import winhost
            winhost.tray(project,cfg,a.tray)
        elif not a.live:
            print('下一步到「改成我的 → 只接一个 AI」单独选来源。Windows 想同时开启托盘，可在确认的指令末尾加 --tray。')
        print('未修改登录启动设置，未派发任务。')
        return
    ok=a.no_build or build(project)
    if a.no_build:
        print('按要求跳过菜单栏编译。')
    print('未执行安装、登录启动设置或模型派单。')
    if not a.live:
        print('下一步到「改成我的 → 只接一个 AI」选择来源。确认后再发送指令，保留示例可以直接退出。')
    if not ok and sys.platform=='darwin':
        raise SystemExit(2)
    if a.project_file:
        w.require(not any(c in str(project) for c in '\n\r'), '项目路径不能含换行。')
        out=a.project_file
        w.require(out.is_absolute() and out.parent.stat().st_uid==os.getuid() and
                  not out.parent.stat().st_mode & 0o077, '请使用本人专属的临时目录。')
        fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w',encoding='utf8') as f:
            f.write(str(project)+'\n')


if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, sp.SubprocessError) as e:
        raise SystemExit('未完成，请保留当前项目并检查。'+str(e)) from None
