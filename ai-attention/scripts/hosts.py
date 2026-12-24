"""Register the inspected release with one local skills folder, never a personalized project."""
import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import workshop as w

NAME = 'ai-attention'
FILES = (*w.FILES, '先点这里.html')
HOSTS = ('cola', 'codex', 'antigravity', 'workbuddy')
AFTER = {
    'cola': '回到当前 Cola 账号，下一轮指定 ai-attention。没有显示时检查本地技能是否启用。',
    'codex': '在 Codex 新对话中选 $ai-attention。与 Antigravity 共用一份安装。',
    'antigravity': '在 Antigravity 新会话里调用 ai-attention。CLI 可用 /skills reload 刷新。与 Codex 共用一份安装。',
    'workbuddy': '在 WorkBuddy 的「技能 → 已安装」检查并启用 ai-attention，再从新对话选用。已上传 ZIP 时不必重复安装。'
}

def where(host):
    home=Path.home()
    if host=='cola':
        raw=os.getenv('COLA_ACCOUNT_DIR','')
        if not raw or not Path(raw).is_absolute() or not Path(raw).is_dir():
            raise SystemExit('请在已选账号的本机 Cola 会话中操作。本进程没有可用的 COLA_ACCOUNT_DIR，未猜测或扫描账号。也可直接用解压目录里的 scripts/start.py。')
        return Path(raw)/'skills'/NAME
    return home/('.workbuddy' if host=='workbuddy' else '.agents')/'skills'/NAME

def files(folder):
    return {rel:w.file(folder,rel).read_bytes() for rel in FILES}

def current(dest, source):
    if not dest.exists() or not dest.is_dir():return False
    root=dest.resolve()
    if root==ROOT:return True
    try:return source==files(root)
    except (OSError,SystemExit):return False

def register(host, install):
    w.require(not (ROOT/w.STATE).exists(),'请从原版目录注册，不能把个人项目安装为共享技能。')
    source=files(ROOT)
    home=Path.home()
    dest=where(host)
    if current(dest,source):
        print('当前目录已识别到同一套文件，无需重复安装。')
    else:
        w.require(not dest.is_symlink() and not dest.exists(),
                  '同名目录已存在但内容不同或不完整，保留原件。可直接从新版解压目录运行 scripts/start.py，确认差异后再处理旧版。')
        if host in ('codex','antigravity'):
            other=(['.codex/skills'] if host=='codex' else ['.gemini/config/skills','.gemini/antigravity/skills'])
            for prefix in other:
                alt=home/prefix/NAME
                if alt.exists() or alt.is_symlink():
                    w.require(current(alt,source),'已有其他版本，未创建会冲突的同名技能。请先核对 '+prefix+'/ai-attention。')
                    print('已发现相同版本，跳过重复注册。',AFTER[host])
                    return
        if not install:
            print('原包文件齐全。尚未在目标目录发现安装。只检查，不写入。')
            return
        parent=dest.parent
        w.require(parent.resolve()==parent and ROOT not in dest.parents,'目标父目录是链接或位于分发包内，未改动。请核对实际安装位置。')
        parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        # Publish only checked files. Never copy client metadata, caches, or builds.
        with tempfile.TemporaryDirectory(prefix='.yuliang-',dir=parent.parent) as temporary:
            stage=Path(temporary).resolve()/NAME
            for rel,data in source.items():
                p=stage/rel
                p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                p.write_bytes(data)
                p.chmod(0o700 if p.suffix in ('.command','.sh','.zsh') else 0o600)
            w.require(files(stage)==source,'副本核对未通过，未安装。')
            w.require(not dest.exists() and not dest.is_symlink(),'已出现同名目录，未覆盖。')
            stage.rename(dest)
        w.require(current(dest,source),'安装目录核对未通过。')
        print('已复制并逐项核对技能文件。没有启动面板、改权限、安装菜单栏或调用模型。')
    print(AFTER[host])
    print('仍需在客户端确认技能出现。确认后说「用 ai-attention 带我做自己的余量工作台」。')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description='在当前用户本机注册一份余量 Skill。已能调用时无需再装。')
    group=ap.add_mutually_exclusive_group(required=True)
    for mode in ('check','install'):group.add_argument('--'+mode,choices=HOSTS)
    args=ap.parse_args()
    try:register(args.install or args.check,bool(args.install))
    except OSError as err:
        raise SystemExit('本机安装目录不可用。请核对是否在本机、技能目录可写、是否有同名版本。未修改客户端授权。错误代码 '+str(err.errno)) from None
