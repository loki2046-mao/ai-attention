"""Open the local panel without tying its lifetime to the caller's terminal."""
import argparse
from http.client import HTTPConnection, HTTPException
from urllib.parse import urlsplit
from pathlib import Path
import re
import os, select
import subprocess
import sys

SKILL = Path(__file__).resolve().parents[1]
if __name__=='__main__':sys.path.insert(0,str(SKILL/'scripts'))
SECTIONS = ('attention','tasks','room','usage','manage','looks','looks-cow')


def start_service():
    if sys.version_info < (3, 10):
        raise SystemExit('余量需要 Python 3.10 或更新版本。')
    from panel import ready
    proc = subprocess.Popen([sys.executable, '-B', 'scripts/panel.py', '--shared', '--no-open'],
        cwd=SKILL, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, **({'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}))
    if os.name=='nt':
        import winhost
        address=winhost.readline(proc)
    else:
        with proc.stdout:
            if not select.select([proc.stdout], [], [], 8)[0]:
                raise SystemExit('余量启动超时，请检查本机 Python 环境。未另开服务。')
            address = proc.stdout.readline(128).decode().strip()
    if not re.fullmatch(r'http://127\.0\.0\.1:[1-9]\d{0,4}/[a-zA-Z0-9_-]{32}',address) or not ready(address):
        raise SystemExit('本机面板暂不可用。请检查 Python 和共享服务，未重发任何任务。')
    return address


def verify_page(address):
    """Do not claim a new configuration is live while an earlier build owns the port."""
    url=urlsplit(address)
    expected=(SKILL/'assets/index.html').read_bytes()
    conn=HTTPConnection('127.0.0.1',url.port,timeout=5)
    try:
        conn.request('GET',url.path)
        response=conn.getresponse()
        if response.status!=200 or response.read(len(expected)+1)!=expected:
            raise SystemExit('已有工作台与当前副本的页面不同。未关闭任务或另开服务。请先保存并完成原任务，退出旧菜单栏、关掉旧工作台，等空闲服务退出后再打开当前版本。')
    except (OSError,HTTPException):
        raise SystemExit('无法确认当前工作台版本，请稍后核对原服务。没有重发任务。') from None
    finally:
        conn.close()


def main():
    parser=argparse.ArgumentParser(description='余量本机入口')
    parser.add_argument('--section',choices=SECTIONS)
    parser.add_argument('--no-open',action='store_true',help='仅返回本机入口')
    parser.add_argument('--verify-page',action='store_true',help='确认正在运行的服务提供本副本的工作台页面')
    args=parser.parse_args()
    address=start_service()
    if args.verify_page:verify_page(address)
    if args.section:address+='#'+args.section
    if args.no_open:
        print(address)
    elif os.name=='nt':os.startfile(address)
    elif subprocess.run(['/usr/bin/open',address],capture_output=True).returncode:
        raise SystemExit('浏览器未能打开，请在本机使用 --no-open 查看入口。')


if __name__=='__main__':
    main()
