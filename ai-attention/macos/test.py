"""Build under a disposable home. Neither test path opens the GUI or the real data endpoint."""
from http.client import HTTPConnection
from pathlib import Path
import argparse
import json
import os
import plistlib
import re
import select
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent


def smoke(resources, env):
    # The only HTTP reads are /health and the bundled static page. Never call /data.
    command = ['/bin/zsh', '-f', str(resources / 'launch-panel.zsh')]
    worker = subprocess.Popen(command, cwd='/', env=env, stdout=subprocess.PIPE)
    try:
        assert select.select([worker.stdout], [], [], 15)[0], '本机面板未就绪'
        raw = worker.stdout.readline(128).strip()
        assert re.fullmatch(rb'http://127\.0\.0\.1:[1-9][0-9]{0,4}/[A-Za-z0-9_-]{32}', raw)
        assert (Path(env['HOME']) / '.ai-attention/panel.lock').read_bytes() == raw
        address = urlsplit(raw.decode('ascii'))
        conn = HTTPConnection('127.0.0.1', address.port, timeout=5)
        try:
            conn.request('GET', address.path + '/health')
            assert json.loads(conn.getresponse().read())['ok'] is True
            conn.request('GET', address.path)
            assert conn.getresponse().read() == (resources / 'skill/assets/index.html').read_bytes()
        finally:
            conn.close()
        second = subprocess.run(command, cwd='/', env=env, stdout=subprocess.PIPE, timeout=12)
        assert second.returncode == 20 and second.stdout.strip() == raw, '应复用同一面板'
    finally:
        if worker.poll() is None:
            worker.terminate()
        worker.wait(timeout=5)
        worker.stdout.close()


def run(loopback):
    with TemporaryDirectory(prefix='yuliang-test-') as root:
        folder = Path(root)
        home = folder / '临时 用户'
        home.mkdir()
        build = folder / 'build 本机'
        env = dict(HOME=str(home), PATH='/usr/bin:/bin:/usr/sbin:/sbin', TMPDIR=root,
                   LANG='en_US.UTF-8', YULIANG_BUILD_DIR=str(build))

        def script(name, expect=True, **options):
            p = subprocess.run(['/bin/zsh', '-f', str(HERE / name)], cwd='/',
                               env={**env, **options}, timeout=300)
            assert (p.returncode == 0) == expect, name

        script('build.sh', False, YULIANG_HIDE_QUOTA='bad')
        script('build.sh', False, YULIANG_ACCENT='invalid')
        script('build.sh')
        app = build / '余量.app'
        plist = app / 'Contents/Info.plist'
        config = plistlib.loads(plist.read_bytes())
        assert not config['TrayHideQuota'] and config['TrayName'] == '余量'
        assert config['CFBundleIdentifier'] == 'local.ai-attention.yuliang'
        assert config['CFBundleExecutable'] == 'YuLiangTray'
        script('build.sh', YULIANG_HIDE_QUOTA='1', YULIANG_NAME='小分队', YULIANG_ACCENT='#007AB5')
        config = plistlib.loads(plist.read_bytes())
        assert config['TrayHideQuota'] and config['TrayName'] == '小分队'
        assert config['TrayAccent'] == '007AB5'
        script('install.sh')
        target = home / 'Applications/余量.app'
        assert (target / 'Contents/Info.plist').read_bytes() == plist.read_bytes()
        script('install.sh', False)
        assert not (home / 'Library/LaunchAgents').exists()
        app.rename(folder / '原构建已移动.app')
        subprocess.run(['/usr/bin/codesign', '--verify', '--strict', str(target)], check=True)
        executable = target / 'Contents/MacOS/YuLiangTray'
        read = subprocess.run([str(executable), '--login-status'], capture_output=True,
                              text=True, timeout=12, env=env, check=True)
        assert read.stdout.strip() in {'notRegistered', 'enabled', 'requiresApproval', 'notFound', 'unknown'}
        invalid = subprocess.run([str(executable), '--login-status', '--invalid'], capture_output=True,
                                 timeout=12, env=env)
        assert invalid.returncode == 64 and not (home / '.ai-attention/panel.lock').exists()
        resources = target / 'Contents/Resources'
        icon = (resources / 'YuLiang.icns').read_bytes()
        assert icon[:4] == b'icns' and int.from_bytes(icon[4:8], 'big') == len(icon)
        for path in (resources / 'skill').rglob('*'):
            assert not path.is_symlink() and path.suffix not in ('.pyc', '.json', '.sqlite', '.log')
            if path.is_file():
                assert path.read_bytes() == (HERE.parent / path.relative_to(resources / 'skill')).read_bytes()
        if loopback:
            smoke(resources, env)
            print('隔离面板启动、静态工作台和端口复用通过。')
        print('默认构建、自定义构建、签名、独立安装与同名保护通过。')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--loopback', action='store_true', help='额外验证隔离的本机面板')
    if not __debug__:
        raise SystemExit('请不要使用 -O 运行测试。')
    run(parser.parse_args().loopback)
