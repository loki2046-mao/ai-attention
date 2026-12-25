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


def settings(root):
    raw = w.file(root, w.STATE)
    w.require(raw.stat().st_size < 65536, '个人配置太大，请先检查。')
    data = json.loads(raw.read_text(encoding='utf8'))
    w.require(isinstance(data, dict) and data.get('schema') == 1 and
              type(data.get('history')) is list, '旧版配置格式未知，没有覆盖。')
    return w.valid(data.get('current')), [w.valid(v) for v in data['history'][-24:]]


def make(dest, cfg):
    with redirect_stdout(io.StringIO()):
        w.init(dest, cfg)


def previous_console(path):
    # The first workbench release used a different personal-copy layout.
    entry=path/'scripts/start.py'
    return (entry.is_file() and not entry.is_symlink() and entry.resolve()==entry and
            entry.stat().st_size < 65536 and
            hashlib.sha256(entry.read_bytes().replace(b'\r\n',b'\n')).hexdigest() in {'35e6e99be133df9a2d109a4fc9afd1cc4f094722827038408d166f441312d2f1','fbb706f1ccddd686b0919bc8ff066ce0ffe94036c785b66595b4e6b7b762478e'})


def resolve_project(raw):
    raw = raw.expanduser().absolute()
    w.require(not raw.is_symlink(), '个人项目是链接。请核对后指定实际目录。')
    dest = raw.resolve()
    if dest == ROOT:
        w.require((ROOT/w.STATE).is_file(), '不能把分发版当成个人副本。')
    if not dest.exists():
        make(dest, w.DEFAULT.copy())
        print('已建立独立副本。')
    elif not (dest/'scripts/start.py').exists() or previous_console(dest):
        # Never execute a legacy project, even if it was personalized in another host.
        # Only migrate the four validated preferences, undo history and plain-text notes.
        old = dest
        w.require((old/'SKILL.md').is_file() and (old/'scripts/preview.py').is_file()
                  and (old/'assets/index.html').is_file() and 'name: ai-attention' in
                  w.file(old,'SKILL.md').read_text(encoding='utf8')[:320],
                  '此目录已有文件，未覆盖。请指定原个人副本或空闲的新项目路径。')
        configured = (old/w.STATE).is_file()
        if configured:
            cfg, history = settings(old)
        else:
            cfg, history = w.DEFAULT.copy(), []
        dest = old.with_name(old.name+('-v2' if previous_console(old) else '-console'))
        marker = {'source':old.name, 'schema':1}
        w.require(not dest.is_symlink(), '升级目录是链接，未写入。')
        if dest.exists():
            w.require(json.loads(w.file(dest,MARK).read_text(encoding='utf8')) == marker, '升级目录已占用，未覆盖。')
            if previous_console(dest):return resolve_project(dest)
            print('沿用上次升级后的个人项目，未重新导入旧版。')
        else:
            note = None
            if (old/RULES).exists():
                p = w.file(old,RULES)
                w.require(p.stat().st_size <= 128*1024, '个人说明较大，请先核对后再迁移。')
                note = p.read_text(encoding='utf8')
            make(dest, cfg)
            w.save(dest,cfg,cfg,history)
            if note is not None:
                w.atomic(dest/RULES, note)
            w.atomic(dest/MARK, json.dumps(marker,ensure_ascii=False))
            print('已带入个人设置。' if configured else '旧副本没有设置文件，沿用默认值。原来只写在卡片里的昵称需要重新指定。')
            print('已保留已有个人说明。旧页面与手改源码留在原目录，未执行或搬入新版。')
            print('原目录',old)
    return dest


def check_project(project, cfg):
    # Compare build inputs against a clean personalized copy before invoking any of
    # the project's scripts. A changed source tree needs a human/agent diff first.
    if project != ROOT:
        with tempfile.TemporaryDirectory(prefix='yuliang-check-') as d:
            baseline = Path(d).resolve()/'reference'
            make(baseline,cfg)
            def contents(path):
                content=path.read_bytes()
                return content.replace(b'\r\n',b'\n') if path.suffix in ('.py','.md','.html','.swift') else content
            different = [rel for rel in w.FILES if contents(w.file(project,rel)) !=
                         contents(baseline/rel) and rel not in ('scripts/preview.py','agents/openai.yaml','SKILL.md','references/build-your-tray.md')]
            w.require(not different,'发现自己修改的源码，请先核对后再操作。保留现有文件。差异为 '+', '.join(different))
        for folder in ('scripts','macos','macos/Sources','assets'):
            for item in (project/folder).iterdir():
                if folder=='macos' and item.name=='build':continue
                w.require(not item.is_symlink(), '项目包含链接，请先检查 '+item.name)
                if item.is_file() and item.suffix in ('.py','.so','.pyc','.dylib','.pyd'):
                    w.require(item.relative_to(project).as_posix() in w.FILES,'有额外的可执行模块，请先核对 '+item.name)
        w.require(not (project/'scripts/__pycache__').exists() or
                  not any((project/'scripts/__pycache__').glob('*.pyc')),
                  '工作副本有编译缓存，请检查来源。可在已核实的个人副本直接运行 start.py。')


def sample(project, no_open):
    studio.ROOT = project
    content = studio.render().encode('utf8')
    path = project/('工作台示例-'+hashlib.sha256(content).hexdigest()[:10]+'.html')
    if path.is_symlink() or path.exists():
        w.require(w.file(project,path.name).read_bytes()==content, '同名示例已经改过，未覆盖。')
    else:
        with path.open('xb') as f:
            f.write(content)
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
    cli=argparse.ArgumentParser(description='用独立副本开始，不安装应用、不登记登录启动。')
    default=ROOT if (ROOT/w.STATE).is_file() else Path.home()/'Projects/my-yuliang/ai-attention'
    cli.add_argument('--project',type=Path,default=default)
    cli.add_argument('--no-open',action='store_true',help='不打开浏览器')
    cli.add_argument('--no-build',action='store_true',help='跳过菜单栏编译')
    cli.add_argument('--live',action='store_true',help='仅本人同意后使用，启动真实的本机工作台并核对来源')
    cli.add_argument('--project-file',type=Path,help='将核实后的项目路径写入新文件，供本机交互入口使用')
    cli.add_argument('--guide',action='store_true',help='由本人在本机选择每一步')
    cli.add_argument('--tray',action='store_true',help='Windows 本机版同时启动托盘')
    cli.add_argument('--build-tray',action='store_true',help='仅构建 Windows 托盘')
    a=cli.parse_args()
    win=sys.platform=='win32'
    print('当前系统：'+('Windows' if win else 'macOS' if sys.platform=='darwin' else '其他系统，仅离线示例'))
    if not win and (a.tray or a.build_tray):cli.error('Windows 托盘仅适用于 Windows')
    if a.project_file and win:cli.error('--project-file 仅供 Mac 启动器')
    if a.tray and not a.live:cli.error('请先征得同意，使用 --live --tray')
    if a.guide and (a.tray or a.live or a.build_tray or not sys.stdin.isatty()):cli.error('请在本机终端单独使用 --guide')
    project=resolve_project(a.project)
    cfg,_=settings(project)
    print('个人项目',project)
    print('名称',cfg['name'],'· 专注',cfg['minutes'],'分钟 · 首页额度',('隐藏' if cfg['hide_quota'] else '显示'))
    check_project(project,cfg)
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
        a.live=True
        a.tray=mode=='2'
    if a.live:
        if sys.version_info < (3,10) or sys.platform not in ('darwin','win32'):
            raise SystemExit('本机版需要 macOS 或原生 Windows 和 Python 3.10+。仍可打开包内完整示例。')
        code=[sys.executable,'-E','-s','-B','-X','utf8']
        print('正在核对正在运行的面板和本版页面。',flush=True)
        opened=sp.run(code+['scripts/launch.py','--verify-page']+(['--no-open'] if a.no_open else []),
                      cwd=project,stdout=sp.DEVNULL if a.no_open else None)
        if not opened.returncode:
            sp.run(code+['scripts/panel.py','--status'],cwd=project,check=True)
            print('已核对页面版本。请在「接入管理」查看真实来源。未发现与暂无任务含义不同。')
        else:
            print('本机版未通过核验，保留原来的任务。可先查看带示例标记的界面。')
            sample(project,True)
    else:
        sample(project,a.no_open)
    if win:
        if a.live and opened.returncode:raise SystemExit(3)
        if a.tray or a.build_tray:
            import winhost
            winhost.tray(project,cfg,a.tray)
        elif not a.live:
            print('下一步：本人同意后用 py -3 -I -B -X utf8 scripts/start.py --live，想同时开启托盘加 --tray。')
        print('未修改登录启动设置，未派发任务。')
        return
    ok=a.no_build or build(project)
    if a.no_build:
        print('按要求跳过菜单栏编译。')
    print('未执行安装、登录启动设置或模型派单。')
    if not a.live:
        print('下一步只需确认是否读取本机支持的 AI 状态和标题。同意后在上面的个人项目运行 python3 -I -B scripts/start.py --live --no-build')
    if a.live and opened.returncode:
        raise SystemExit(3)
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
