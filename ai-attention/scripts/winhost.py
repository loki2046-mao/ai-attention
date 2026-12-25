"""Windows integration, imported only on the Windows path."""
import os, sys, stat, subprocess, time, threading, queue, tempfile, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def support():
    return Path(os.environ.get('APPDATA') or Path.home()/'AppData/Roaming')

def binary(name):
    # Never run a shell shim with untrusted task text. No cwd or relative PATH.
    paths = [Path(x.strip('"')) for x in os.get_exec_path() if x]
    paths += [Path.home()/'.local/bin', support()/'npm']
    for folder in paths:
        if not folder.is_absolute() or folder.resolve()==Path.cwd().resolve():continue
        file=folder/(name+'.exe')
        if file.is_file():return str(file)
    return None

def command(args):
    name=args[0]
    if name not in ('codex','agy'): raise ValueError('未知客户端')
    path=binary(name)
    if path:return [path,*args[1:]]
    if name=='codex':
        script=support()/'npm/node_modules/@openai/codex/bin/codex.js'
        node=binary('node')
        if node and script.is_file():return [node,str(script),*args[1:]]
    raise FileNotFoundError('未找到 '+name+' 的原生客户端')

def client_env():
    keys='SYSTEMROOT WINDIR SYSTEMDRIVE USERPROFILE HOMEDRIVE HOMEPATH USERNAME PATH PATHEXT LOCALAPPDATA APPDATA TEMP TMP PROGRAMFILES PROGRAMFILES(X86) PROGRAMDATA COMSPEC'.split()
    return {k:v for k,v in os.environ.items() if k.upper() in keys}

def path_guard(path):
    if path.is_symlink() or (path.exists() and getattr(path.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise PermissionError('工作台目录或文件是重解析点，请使用本机个人目录。')

def lock(registry, status):
    import msvcrt
    # Lock outside the 128-byte address so other processes can still read it.
    registry.seek(512)
    try:msvcrt.locking(registry.fileno(),msvcrt.LK_NBRLCK if status else msvcrt.LK_NBLCK,1)
    except OSError as e:
        if e.errno not in (13,11,36):raise
        raise BlockingIOError from e
    finally:registry.seek(0)

def readline(proc):
    result=queue.Queue(1)
    def reader():
        with proc.stdout:
            result.put(proc.stdout.readline(128))
    threading.Thread(target=reader,daemon=True).start()
    try:return result.get(timeout=12).decode('ascii').strip()
    except queue.Empty:raise SystemExit('启动超时。请检查本机 Python 环境。')

def compiler():
    win=Path(os.environ['SystemRoot'])/'Microsoft.NET'
    return next((p for sub in ('Framework64','Framework') if (p:=win/sub/'v4.0.30319/csc.exe').is_file()),None)

def tray(project, cfg, run):
    import hashlib
    source=(project/'scripts/Tray.cs').read_text(encoding='utf8')
    def quote(s):return '@"'+str(s).replace('"','""')+'"'
    import re
    values={'PYTHON':quote(sys.executable),'ROOT':quote(project),'MINUTES':str(cfg['minutes']),'NAME':quote(cfg['name'])}
    source=re.sub(r'/\*(PYTHON|ROOT|MINUTES|NAME)\*/',lambda m:values[m[1]],source)
    csc=compiler()
    if not csc:raise SystemExit('没有找到 Windows .NET Framework 编译器，仍可使用网页工作台。')
    folder=project/'windows-build'
    path_guard(folder)
    folder.mkdir(exist_ok=True)
    exe=folder/('YuLiang-'+hashlib.sha256(source.encode()).hexdigest()[:12]+'.exe')
    path_guard(exe)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        src=Path(tmp)/'Tray.cs'
        src.write_text(source,encoding='utf-8-sig')
        new=src.with_suffix('.exe')
        result=subprocess.run([str(csc),'/nologo','/target:winexe','/optimize+','/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/out:'+str(new),str(src)],cwd=tmp)
        if result.returncode or not new.exists():raise SystemExit('托盘构建未完成，请继续使用网页。')
        # No reuse of unknown binaries in a personal folder.
        try:os.replace(new,exe)
        except PermissionError:raise SystemExit('托盘程序被占用，请先查看通知区域，退出旧托盘后再重试。')
    print('已生成 Windows 托盘',exe)
    if run:
        subprocess.Popen([str(exe)],cwd=project,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        print('已请求启动。请检查任务栏右侧隐藏图标，双击打开工作台，右键可设置登录启动。')

def bridge(action):
    from launch import start_service,verify_page
    from http.client import HTTPConnection
    from urllib.parse import urlsplit
    address=None
    try:
        import re
        lockfile=Path.home()/'.ai-attention/panel.lock'
        path_guard(lockfile.parent)
        path_guard(lockfile)
        with lockfile.open('rb') as f:
            raw=f.read(128)
        if re.fullmatch(rb'http://127\.0\.0\.1:[1-9]\d{0,4}/[a-zA-Z0-9_-]{32}',raw):
            from panel import ready
            if ready(raw.decode()):address=raw.decode()
    except OSError:pass
    if not address:address=start_service()
    verify_page(address)
    if action in ('open','usage','room','manage','looks','attention'):
        os.startfile(address+('' if action=='open' else '#'+action))
        return
    u=urlsplit(address)
    conn=HTTPConnection('127.0.0.1',u.port,timeout=18)
    try:
        if action in ('focus','return'):
            conn.request('POST',u.path+'/attention',json.dumps(dict(cmd=action)),{'Origin':'http://'+u.netloc,'Content-Type':'application/json'})
            if conn.getresponse().status!=204:raise ValueError
            return
        if action!='summary':raise ValueError
        conn.request('GET',u.path+'/data')
        response=conn.getresponse()
        if response.status!=200:raise ValueError
        data=json.loads(response.read())
        a=data['attention']
        now=time.time()
        if a['focus']>now:print('专注中 · 还剩 %d 分钟'%int((a['focus']-now+59)//60))
        else:
            waiting=sum(x['kind']=='decision' and x['until']<=now for x in a['queue'])
            busy=sum(i['state']=='busy' for i in data['items'])+data.get('managedBusy',0)
            print('%d 待决定 · %d 进行中'%(waiting,busy) if data['items'] or waiting or busy else '暂无记录 · 查看接入管理')
    finally:conn.close()

if __name__=='__main__':
    if sys.platform!='win32':raise SystemExit('此入口仅供 Windows 托盘使用')
    sys.path.insert(0,str(ROOT/'scripts'))
    bridge(sys.argv[1])
