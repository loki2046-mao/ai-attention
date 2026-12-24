"""Locate a known menu bundle after a relaunch. Do not start, install or register by default."""
import argparse
from pathlib import Path
import os, plistlib, shutil, subprocess, sys

SKILL = Path(__file__).resolve().parents[1]
PORTABLE = 'local.ai-attention.yuliang'
COMPANION = 'local.hiloki.yuliang'

def candidates(skill, home):
    # In a development checkout the companion uses the neighboring service and art.
    if (skill.parent / 'control/build-menu.sh').is_file():
        yield '项目版', skill.parent / '余量.app', COMPANION
    yield '用户应用', home / 'Applications/余量.app', PORTABLE
    yield '已构建', skill / 'macos/build/余量.app', PORTABLE
    yield '共享应用', Path('/Applications/余量.app'), PORTABLE

def check(bundle, expected):
    if bundle.is_symlink() or not bundle.is_dir():
        return '路径无效'
    contents = bundle / 'Contents'
    try:
        info = plistlib.loads((contents/'Info.plist').read_bytes())
        if (not isinstance(info,dict) or info.get('CFBundleIdentifier') != expected
            or info.get('CFBundleExecutable') != 'YuLiangTray'):
            return '同名应用，跳过'
        exe = contents / 'MacOS/YuLiangTray'
        if not exe.is_file() or exe.is_symlink() or not os.access(exe,os.X_OK):
            return '缺少可执行程序'
        if expected == PORTABLE:
            root = contents / 'Resources/skill'
            if not (contents / 'Resources/launch-panel.zsh').is_file():
                return '缺少启动器'
        else:
            root = bundle.parent / 'ai-attention'
            if not all((bundle.parent/'control'/p).is_file() for p in ['Quiet.png','OnDuty.png','loki-ip-live.jpg']):
                return '项目版需要保留原目录的 control 配图'
        if not all((root / p).is_file() for p in ['scripts/panel.py','scripts/attention.py','assets/index.html','assets/office.png']):
            return '缺少工作台文件'
        if subprocess.run(['/usr/bin/codesign','--verify','--strict',str(bundle)],timeout=12,
                          capture_output=True).returncode:
            return '签名校验失败'
    except (OSError, ValueError, plistlib.InvalidFileException,subprocess.TimeoutExpired):
        return '无法核验应用'
    return ''

def main():
    cli = argparse.ArgumentParser(description='检查菜单栏程序、找回入口。不会安装或开启登录启动。')
    cli.add_argument('--open',action='store_true',help='打开已核验的本机菜单栏程序')
    args = cli.parse_args()
    if sys.platform != 'darwin':
        raise SystemExit('菜单栏组件需要 macOS。')
    print('当前 Python',sys.version.split()[0], '· 本机源码', '可用' if (SKILL/'macos/build.sh').is_file() else '未找到')
    for name, bundle, expected in candidates(SKILL,Path.home()):
        if not bundle.exists() and not bundle.is_symlink():
            continue
        error = check(bundle, expected)
        if error:
            print(name, error)
            continue
        print(name, bundle, '· 文件和签名已核验')
        if args.open:
            result = subprocess.run(['/usr/bin/open',str(bundle)],capture_output=True)
            if result.returncode:
                raise SystemExit('系统未能打开应用，请在 Finder 检查提示。')
            print('系统已接收打开请求。请核实菜单栏图标与读数。')
        return
    print('未找到可用的菜单栏应用。已装 Skill 也需要单独构建，见 references/build-your-tray.md。')
    sys.exit(2)

if __name__ == '__main__':
    main()
