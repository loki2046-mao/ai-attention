"""Read-only dependency report. Runs on Python 3.9+. No project imports or login probes."""
import argparse
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import subprocess

# Keep in sync with macos/launch-panel.zsh and scripts/meeting.py, not the caller's PATH.
PYTHONS = (
    '/opt/homebrew/bin/python3', '/usr/local/bin/python3',
    '/Library/Frameworks/Python.framework/Versions/Current/bin/python3',
    '~/.local/bin/python3', '/opt/local/bin/python3', '/usr/bin/python3',
)
CLIENT_DIRS = ('~/.local/bin', '/opt/homebrew/bin', '/usr/local/bin',
               '/usr/bin', '/bin', '/usr/sbin', '/sbin')


def executable(path):
    return path.is_file() and os.access(path, os.X_OK)


def probe(*args):
    # Do not inherit credentials, PYTHONPATH, shell startup files or the caller's cwd.
    env = {'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'LC_ALL': 'C'}
    try:
        reply = subprocess.run(args, env=env, cwd='/', stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               timeout=6, check=True)
        return reply.stdout.decode('utf-8', 'replace').strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def find_python(developer):
    for candidate in PYTHONS:
        # The Apple command-line-tools shim can show an installation prompt.
        if candidate == '/usr/bin/python3' and not developer:
            continue
        path = Path(candidate).expanduser()
        if executable(path) and probe(str(path), '-I', '-S', '-B', '-c',
                                     'import sqlite3,sys; print(int(sys.version_info >= (3,10)))') == '1':
            return True
    return False


def toolchain(developer):
    """Xcode 15 or its standalone CLT need Apple Swift 5.9+ and the macOS 14+ SDK."""
    if not developer:
        return False, False
    dev = Path(developer)
    full = (dev / 'Toolchains/XcodeDefault.xctoolchain').is_dir()
    binaries = (dev / 'Toolchains/XcodeDefault.xctoolchain' if full else dev) / 'usr/bin'
    sdks = (dev / 'Platforms/MacOSX.platform/Developer' if full else dev) / 'SDKs'
    swift = False
    if all(executable(binaries / tool) for tool in ('swift', 'swiftc')):
        match = re.search(r'Apple Swift version (\d+)\.(\d+)', probe(str(binaries / 'swiftc'), '-version'))
        swift = bool(match and tuple(map(int, match.groups())) >= (5, 9))
    try:
        with (sdks / 'MacOSX.sdk/SDKSettings.plist').open('rb') as f:
            sdk = int(str(plistlib.load(f)['Version']).split('.')[0]) >= 14
    except (OSError, ValueError, TypeError, KeyError, plistlib.InvalidFileException):
        sdk = False
    return swift, sdk


def report():
    if platform.system()=='Windows':
        import sys,importlib.util
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        import winhost
        def available(tool):
            try:return bool(winhost.command([tool]))
            except OSError:return False
        return dict(platform='Windows',python310_sqlite=sys.version_info>=(3,10) and bool(importlib.util.find_spec('sqlite3')),
                    windows_tray=bool(winhost.compiler()),menu_prerequisites=False,
                    codex=available('codex'),agy=available('agy'),account_checked=False)
    darwin = platform.system() == 'Darwin'
    os_version = platform.mac_ver()[0].split('.')[0] if darwin else ''
    mac14 = os_version.isdecimal() and int(os_version) >= 14
    developer = probe('/usr/bin/xcode-select', '-p') if darwin else ''
    swift, sdk = toolchain(developer)
    python = darwin and find_python(developer)

    def present(name):
        # File presence only. Do not run agy or codex, even with --version.
        return darwin and any(executable(Path(d).expanduser() / name) for d in CLIENT_DIRS)

    return dict(macos14=mac14, python310_sqlite=python, developer_selected=bool(developer),
                swift59=swift, sdk14=sdk, menu_prerequisites=mac14 and python and swift and sdk,
                codex=present('codex'), agy=present('agy'), account_checked=False)


def describe(r):
    def item(key, text):
        return ('已找到' if r[key] else '未检出') + '　' + text

    if r.get('platform')=='Windows':
        return '\n'.join(['余量 · Windows 环境检查',item('python310_sqlite','Python 3.10+ 和 SQLite'),
            item('windows_tray','系统 .NET Framework 编译器（仅托盘需要）'),item('codex','Codex'),item('agy','反重力 agy'),
            '未读取账号，未调用模型。可以先用网页工作台。'])
    return '\n'.join([
        '余量 · 只读环境检查',
        item('python310_sqlite', 'Python 3.10+ 与 sqlite3（工作台需要，按访达路径查找）'),
        item('macos14', 'macOS 14 或更新版本'),
        item('developer_selected', 'Xcode 或独立命令行工具的当前选择'),
        item('swift59', 'Apple Swift 5.9+'),
        item('sdk14', 'macOS 14+ SDK'),
        '菜单栏的基础条件齐备，尚未验证编译。' if r['menu_prerequisites'] else
        '菜单栏构建条件未齐，请核对上面的缺项。编译需要 Xcode 15 或更新版本的命令行工具。',
        '以下两项仅用于实际派单。看面板和运行演示都不要求开会。',
        item('codex', '会议搜索路径中的 codex'),
        item('agy', '会议搜索路径中的 agy'),
        '没有启动客户端、读取账号或调用模型。实际开会还需本人确认 ChatGPT 登录、反重力模型权限和费用。',
    ])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='检查余量的本机运行条件，不读取账号和会话。')
    parser.add_argument('--json', action='store_true', help='只输出布尔值，不含本机路径。')
    args = parser.parse_args()
    result = report()
    print(json.dumps(result) if args.json else describe(result))
