"""Export only the public Skill allow-list, never a working copy."""
import sys,zipfile,hashlib,shutil
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
root=repo/'ai-attention'
sys.path.insert(0,str(root/'scripts'))
import hosts,studio
assert not (root/'.yuliang-workshop.json').exists()
assert studio.render(linked_art=True)==(root/'先点这里.html').read_text(encoding='utf8')
dest=Path(sys.argv[1]).resolve()
dest.mkdir(exist_ok=True,parents=True)
z=dest/'ai-attention.zip'
payload=hosts.files(root)
assert len(payload)==len(hosts.FILES)
# agy 1.6.4 truncates longer instruction bodies. Check bytes, not characters.
body=payload['SKILL.md'].partition(b'\n---\n')[2].strip()
assert body and len(body)<=24000, f'SKILL.md body is {len(body)} bytes, move details to references/'
assert b'references/sources.md' in body and 'references/sources.md' in payload
print('Skill body bytes:',len(body))
with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as f:
    for name,data in payload.items():
        assert not set(Path(name).parts)&{'.git','build','__pycache__','..','windows-build'}
        assert not name.endswith(('.env','.exe','.sqlite','.jsonl','.pyc'))
        assert (Path.home().as_posix()+'/').encode() not in data
        if name.endswith('.py'):compile(data,name,'exec')
        if name.endswith(('.command','.sh','.zsh')):assert (root/name).stat().st_mode&0o100
        f.write(root/name,'ai-attention/'+name)
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None and len(f.filelist)==len(payload)
    for name,data in payload.items():assert data==f.read('ai-attention/'+name)
for s in ['LICENSE','NOTICE','QUICKSTART.txt']:shutil.copyfile(repo/s,dest/s)
print('PASS',len(payload),z.stat().st_size,hashlib.sha256(z.read_bytes()).hexdigest())
