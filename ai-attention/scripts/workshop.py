"""Create and tune an editable copy. Never installs, launches, or edits the installed skill."""
from pathlib import Path
import argparse, json, os, plistlib, re, shutil, subprocess, sys, tempfile

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'scripts') not in sys.path:sys.path.insert(0,str(ROOT/'scripts'))
PYTHON=[sys.executable,'-I','-B','-X','utf8']
STATE='.yuliang-workshop.json'
DEFAULT={'name':'余量','accent':'#087C6A','minutes':45,'hide_quota':False}
FILES=['SKILL.md','agents/openai.yaml','assets/index.html','assets/office.png','余量.command','会议室.command','开始使用.command','scripts/sidebar.swift','references/build-your-tray.md','references/clients.md','references/sources.md']
FILES+=['scripts/'+x+'.py' for x in 'attention collect discover extra launch meeting meeting_vision panel seats usage quotas zquota local_quota tray demo doctor workshop rehearse preview studio start hosts'.split()]
FILES+=['scripts/studio.js','start-windows.cmd','scripts/Tray.cs','scripts/winhost.py','scripts/selfcheck.py','references/windows.md']
FILES+=['macos/'+x for x in 'Info.plist README.md build.sh install.sh launch-panel.zsh test.py'.split()]
FILES+=['macos/Sources/'+x+'.swift' for x in 'main Brand Menu Canopy Desk Quota Login'.split()]

def require(ok,msg):
    if not ok:raise SystemExit(msg)
def valid(v):
    require(isinstance(v,dict) and set(v)==set(DEFAULT),'请检查个人配置字段。')
    name=v['name']
    require(type(name)==str and 1<=len(name)<=12 and name.strip() and all(c.isprintable() for c in name),'昵称限 1 到 12 个可见字符。')
    require(type(v['accent'])==str and re.fullmatch(r'#[0-9A-Fa-f]{6}',v['accent']),'颜色应为 #RRGGBB。')
    require(type(v['minutes'])==int and 1<=v['minutes']<=180,'专注时间应在 1 到 180 分钟内。')
    require(type(v['hide_quota'])==bool,'额度开关应为布尔值。')
    return v
def file(root,rel):
    path=root/rel
    require(path.resolve()==path and not path.is_symlink() and path.is_file(),'文件缺失或有链接，请保留原件并检查 '+rel)
    return path
def atomic(p,text):
    with tempfile.NamedTemporaryFile('w',dir=p.parent,encoding='utf8',newline='\n',delete=False) as f:
        f.write(text)
    os.replace(f.name,p)
def render_console(html,config):
    # The same self-contained page runs from the project and the signed app.
    # Never embed the private history or interpolate a nickname as markup or code.
    marker='<script id="yuliang-config" type="application/json">'
    require(html.count(marker)==1,'工作台缺少唯一的个人设置入口。请先更新个人副本，保留原来的改动。')
    prefix,_,rest=html.partition(marker)
    previous,end,suffix=rest.partition('</script>')
    require(end and '\n' not in previous,'工作台个人设置段已被修改，未执行替换。')
    encoded=json.dumps(valid(config),ensure_ascii=False,separators=(',',':'))
    encoded=encoded.replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    return prefix+marker+encoded+end+suffix
def timer(root,old,new):
    # Only replace known anchors. Abort on edited anchors before writing anything.
    edits={}
    for rel,before,after,count in (
        ('scripts/attention.py',f'focus=now+{old*60},since=now',f'focus=now+{new*60},since=now',1),
        ('assets/index.html',f'id="focusTime">专注 {old} 分钟<',f'id="focusTime">专注 {new} 分钟<',1),
        ('assets/index.html',f"clockText(a.focus):'专注 {old} 分钟'",f"clockText(a.focus):'专注 {new} 分钟'",1),
        ('macos/Sources/Canopy.swift',f'专注 {old} 分钟',f'专注 {new} 分钟',1),
        ('macos/Sources/Canopy.swift',f'已开启 {old} 分钟专注',f'已开启 {new} 分钟专注',1),
        ('SKILL.md',f'专注 {old} 分钟用于',f'专注 {new} 分钟用于',1)):
        p=file(root,rel)
        source=p.read_text(encoding='utf8')
        s=edits[p][1] if p in edits else source
        require(s.count(before)==count,'已自行修改 '+rel+' 的专注逻辑，请先核对差异。未执行替换。')
        if old!=new:edits[p]=(source,s.replace(before,after))
    return edits
def save(root,old,current,history):
    edits=timer(root,old['minutes'],current['minutes'])
    page=file(root,'assets/index.html')
    original=page.read_text(encoding='utf8')
    updated=render_console(edits.get(page,(None,original))[1],current)
    if updated!=original:edits[page]=(original,updated)
    target=root/STATE
    require(not target.is_symlink(),'不写入链接。')
    edits[target]=(target.read_text(encoding='utf8') if target.exists() else None,json.dumps({'schema':1,'current':current,'history':history[-24:]},ensure_ascii=False,indent=2)+'\n')
    done=[]
    try:
        for p,(_,text) in edits.items():
            atomic(p,text)
            done.append(p)
        if (root/'先点这里.html').exists() or (root/'先点这里.html').is_symlink():
            import start
            start.write_sample(root)
    except BaseException:
        for p in reversed(done):
            if edits[p][0] is not None:atomic(p,edits[p][0])
        raise
def init(dest,config):
    require(not (ROOT/STATE).exists(),'请从原始 Skill 创建副本，已有副本可用 change 继续改。')
    dest=dest.expanduser().absolute()
    require(not dest.exists() and not dest.is_symlink(),'目标已存在，保留原件。进入现有副本运行 show 或另选新目录。')
    require(ROOT not in dest.resolve().parents,'项目副本放在已安装 Skill 目录之外。')
    for rel in FILES:file(ROOT,rel)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest=dest.parent.resolve()/dest.name
    dest.mkdir(mode=0o700)
    for rel in FILES:
        out=dest/rel
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(file(ROOT,rel),out)
    rules=dest/'references/my-version.md'
    rules.write_text('# 我的余量\n\n这里只记我主动指定的使用习惯和验收标准。不要写对话原文、凭据或临时链接。\n\n## 哪件事最想省掉\n\n## 什么情况才需要我\n\n## 我会怎样验证\n',encoding='utf8')
    save(dest,DEFAULT,config,[] if config==DEFAULT else [DEFAULT])
    import start
    start.stamp_release(dest)
    print('个人副本已创建，原版保留。下一步进入',dest)
    py='py -3' if sys.platform=='win32' else 'python3'
    print(f'个人规则在 references/my-version.md。先运行 {py} -I -B -X utf8 scripts/workshop.py test')
def test(cfg):
    html=file(ROOT,'assets/index.html').read_text(encoding='utf8')
    require(html==render_console(html,cfg),'工作台没有同步个人设置，请先检查个人副本。')
    # demo imports sibling modules. Keep its script directory but exclude user site and Python overrides.
    subprocess.run([sys.executable,'-E','-s','-B','-X','utf8','scripts/demo.py'],cwd=ROOT,check=True)
    subprocess.run([*PYTHON,'scripts/rehearse.py'],cwd=ROOT,check=True)
    # Exercise the actual duration. Do not even import the ledger in the owner's environment.
    with tempfile.TemporaryDirectory() as tmp:
        code="""import sys, pathlib
sys.path.insert(0,str(pathlib.Path.cwd()/'scripts'))
import attention
assert attention.path.parent.parent==pathlib.Path(sys.argv[1])
attention.action({'cmd':'focus'})
s=attention.read()
assert s['focus']-s['since']==60*int(sys.argv[2])
attention.action({'cmd':'return'})
assert not attention.read()['focus']
"""
        subprocess.run([*PYTHON,'-c',code,tmp,str(cfg['minutes'])],cwd=ROOT,env={**{k:v for k,v in os.environ.items() if k in ('SYSTEMROOT','WINDIR','TEMP','TMP')},'HOME':tmp,'USERPROFILE':tmp,'PATH':os.defpath},check=True)
    print('实测专注时长',cfg['minutes'],'分钟，计时、网页和菜单栏文案一致。未打开真实工作台。')
def build(cfg):
    if sys.platform=='win32':
        import winhost
        test(cfg)
        return winhost.tray(ROOT,cfg,False)
    test(cfg)
    env={k:v for k,v in os.environ.items() if not k.startswith('YULIANG_')}
    env.update(YULIANG_NAME=cfg['name'],YULIANG_ACCENT=cfg['accent'],YULIANG_HIDE_QUOTA=str(int(cfg['hide_quota'])))
    subprocess.run(['/bin/zsh','-f','macos/build.sh'],cwd=ROOT,env=env,check=True)
    app=ROOT/'macos/build/余量.app/Contents'
    p=plistlib.loads((app/'Info.plist').read_bytes())
    require((p['TrayName'],p['TrayAccent'],p['TrayHideQuota'])==(cfg['name'],cfg['accent'][1:],cfg['hide_quota']),'应用配置与个人设置不符。')
    for rel in ('scripts/attention.py','assets/index.html'):
        require((app/'Resources/skill'/rel).read_bytes()==file(ROOT,rel).read_bytes(),'应用没有带上最新的 '+rel)
    print('已验证构建。尚未安装或启用登录启动。')
def cli():
    parser=argparse.ArgumentParser(description='在副本中定制余量，不读真实任务。')
    sub=parser.add_subparsers(dest='cmd',required=True)
    for op in ('new','change'):
        p=sub.add_parser(op)
        if op=='new':p.add_argument('destination',type=Path)
        p.add_argument('--name');p.add_argument('--minutes',type=int);p.add_argument('--accent')
        g=p.add_mutually_exclusive_group()
        g.add_argument('--hide-quota',dest='hide_quota',action='store_true',default=None)
        g.add_argument('--show-quota',dest='hide_quota',action='store_false',default=None)
    for op in ('show','undo','test','build'):sub.add_parser(op)
    view=sub.add_parser('preview');view.add_argument('--out',required=True);view.add_argument('--writing',action='store_true')
    a=parser.parse_args()
    changes={k:v for k,v in vars(a).items() if k in DEFAULT and v is not None}
    if a.cmd=='new':return init(a.destination,valid({**DEFAULT,**changes}))
    require((ROOT/STATE).is_file(),'当前是原版，请先用 new 在自己的项目目录创建副本，再进入副本继续。')
    state=json.loads(file(ROOT,STATE).read_text(encoding='utf8'))
    require(state.get('schema')==1 and isinstance(state.get('history'),list),'个人配置格式错误。')
    cfg=valid(state['current']);history=state['history']
    if a.cmd in ('change','undo'):
        if a.cmd=='undo':
            require(history,'还没有可撤回的设置。')
            nxt=valid(history.pop())
        else:
            nxt=valid({**cfg,**changes})
            if cfg!=nxt:history.append(cfg)
        if cfg!=nxt:
            save(ROOT,cfg,nxt,history)
            print('已更新个人工作台。已运行的服务需重新启动，菜单栏或托盘请先退出再重新构建。')
        cfg=nxt
    timer(ROOT,cfg['minutes'],cfg['minutes'])
    print('昵称',cfg['name'],'· 颜色',cfg['accent'],'· 专注',cfg['minutes'],'分钟 · 首页额度',('隐藏' if cfg['hide_quota'] else '显示'))
    if a.cmd=='test':test(cfg)
    if a.cmd=='build':build(cfg)
    if a.cmd=='preview':
        args=['--name='+cfg['name'],'--accent='+cfg['accent'],'--minutes',str(cfg['minutes']),'--out',a.out]
        if cfg['hide_quota']:args.append('--hide-quota')
        if a.writing:args.append('--writing')
        subprocess.run([*PYTHON,'scripts/preview.py',*args],cwd=ROOT,check=True)
if __name__=='__main__':cli()
