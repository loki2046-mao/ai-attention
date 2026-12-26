"""Actual loopback requests, fake monotonic time and synthetic inputs on either OS."""
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]/'ai-attention'


def check_owner(scenario):
    # Only run in an isolated copy. Do not import any adapter before isolation.
    project=Path.cwd().resolve()
    assert __debug__ and project!=ROOT and project.parent==Path.home().resolve()
    sys.path.insert(0,str(project/'scripts'))
    import panel,workshop
    assert panel.HOME.resolve()==project.parent
    assert Path(panel.__file__).resolve().parents[1]==project
    calls=[]
    def forbidden(*args,**kwargs):
        calls.append('external')
        raise AssertionError('no clients allowed')
    def sample():
        calls.append('snapshot')
        return dict(at=1,items=[],sources={},visible=[])
    panel.collect.snapshot=panel.open_panel=panel.usage_summary=forbidden
    panel.subprocess.run=panel.subprocess.Popen=forbidden
    panel.snapshot=sample
    panel.quota_summary=lambda *args,**kw:[]
    panel.meeting_list=lambda only:[]
    panel.meeting_state=lambda only:dict(running=panel.meeting.active,paused=False)

    # Keep real HTTP, locking, file fingerprints, handle_request and idle logic.
    # Only the panel's monotonic clock advances. Network timeouts remain real.
    class Clock:
        now=0
        def monotonic(self):return self.now
        def __getattr__(self,name):return getattr(time,name)
    clock=panel.time=Clock()
    panel.IDLE_SECONDS=180
    ready=queue.Queue()
    class Server(panel.PanelServer):
        def __init__(self,*args):
            super().__init__(*args)
            self.timeout=.04
            ready.put(self)
    panel.PanelServer=Server
    panel.print=lambda text,**kw:ready.put(text)
    sys.argv=['panel.py','--shared','--no-open']
    def launch():
        try:panel.launch()
        except BaseException as exc:ready.put(exc)
    def take():
        item=ready.get(timeout=5)
        if isinstance(item,BaseException):raise item
        return item
    worker=threading.Thread(target=launch,daemon=True)
    worker.start()
    server=take()
    url=take()
    assert panel.check_owner(url)
    addr=urlsplit(url)
    assert addr.hostname=='127.0.0.1'
    def request(at,path,expected,body=None):
        clock.now=at
        conn=HTTPConnection('127.0.0.1',addr.port,timeout=4)
        try:
            conn.request('POST' if body else 'GET',addr.path+path,json.dumps(body) if body else None,
                         {'Origin':'http://'+addr.netloc,'Content-Type':'application/json'})
            response=conn.getresponse()
            content=response.read()
            assert response.status==expected,(path,response.status,expected)
            if expected==409:assert b'items' not in content
        finally:conn.close()
    if scenario=='health':
        for at in (60,120,179):
            request(at,'/health',200)
            assert server.last==0 and not calls
    else:
        for at in (120,240):
            request(at,'/data',200)
            assert server.last==at
        assert calls==['snapshot','snapshot']
        if scenario=='scope':
            panel.collect.save_policy(only='WorkBuddy')
        else:
            cfg=workshop.DEFAULT
            workshop.save(project,cfg,dict(cfg,name='夜班🎧',minutes=12),[cfg])
            assert panel.build_id()!=panel.BUILD
        if scenario=='inflight':
            panel.meeting.active=True
            request(300,'/data',200)
            assert server.last==300
            panel.meeting.active=False
        job=panel.seats.Seat('Codex','mock')
        job.update('completed','模拟结果')
        panel.seats.jobs[job.id]=job
        before=server.last
        request(before+10,'/seats',409 if scenario=='scope' else 203)
        count=len(calls)
        for gap,path in ((60,'/data'),(90,'/health'),(120,'/data'),(179,'/data')):
            request(before+gap,path,409)
        request(before+179,'/attention',409,dict(cmd='focus'))
        assert server.last==before and len(calls)==count
        assert not panel.attention.read().get('focus')
    clock.now=server.last+181
    worker.join(timeout=3)
    if not ready.empty():take()
    assert not worker.is_alive() and server.closing and 'external' not in calls


class Lifecycle(unittest.TestCase):
    def exercise(self,scenario):
        with tempfile.TemporaryDirectory() as temp:
            home=Path(temp).resolve()
            project=home/'控制台 副本'
            for folder in ('scripts','assets'):
                shutil.copytree(ROOT/folder,project/folder,ignore=shutil.ignore_patterns('__pycache__'))
            for rel in ('macos/Sources/Canopy.swift','SKILL.md'):
                (project/rel).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/rel,project/rel)
            env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),
                     APPDATA=str(home/'Roaming'),LOCALAPPDATA=str(home/'Local'))
            result=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(Path(__file__).resolve()),
                                   '--isolated',scenario],env=env,cwd=project,
                                   capture_output=True,encoding='utf8',timeout=18)
            self.assertEqual(result.returncode,0,result.stderr[-1200:])

    def test_health_does_not_extend_lease(self):self.exercise('health')
    def test_valid_data_keeps_alive_until_workshop_changes(self):self.exercise('changed')
    def test_running_meeting_keeps_access_until_finished(self):self.exercise('inflight')
    def test_scope_changes_reject_cached_data(self):self.exercise('scope')


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--isolated':check_owner(sys.argv[2])
    else:unittest.main(verbosity=2)
