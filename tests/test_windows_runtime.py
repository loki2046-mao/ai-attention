"""Windows process and tray contracts with no registry, client or UI access.

Run python3 -I -B -X utf8 tests/test_windows_runtime.py on any host.
The shipped selfcheck also compiles and runs a pure C# check on Windows.
"""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL=Path(__file__).resolve().parents[1]/'ai-attention'


class WindowsRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.home=Path(tmp.name).resolve()
        env=patch.dict(os.environ,HOME=str(cls.home),USERPROFILE=str(cls.home),
                       APPDATA=str(cls.home/'roaming'),LOCALAPPDATA=str(cls.home/'local'))
        env.start()
        cls.addClassCleanup(env.stop)
        assert Path.home()==cls.home
        sys.path.insert(0,str(SKILL/'scripts'))
        cls.addClassCleanup(sys.path.remove,str(SKILL/'scripts'))
        global start,winhost,launch
        import start,winhost,launch
        cls.project=cls.home/'中文 副本 & test!'
        cls.cfg=dict(start.w.DEFAULT,name='小"🎧',minutes=30)
        start.make(cls.project,cls.cfg)
        cls.binary=winhost.tray_source(cls.project,cls.cfg)[1]

    def test_isolated_workshop_build_and_unicode(self):
        # Exercise the same module loading as the console's -I build before
        # substituting the final native build. No compiler or registry needed.
        code="""import sys,runpy
from unittest.mock import patch
w=runpy.run_path('scripts/workshop.py')
with patch.object(sys,'platform','win32'),patch('winhost.tray') as tray:
    w['build'].__globals__['test']=lambda cfg:None
    w['build'](w['DEFAULT'])
    tray.assert_called_once_with(w['ROOT'],w['DEFAULT'],False)
"""
        env=dict(os.environ,PYTHONIOENCODING='cp936',PYTHONUTF8='0')
        for args in (['-c',code],['scripts/workshop.py','test']):
            child=subprocess.run([sys.executable,'-I','-B','-X','utf8',*args],cwd=self.project,
                                 env=env,timeout=40,capture_output=True,encoding='utf8')
            self.assertEqual(child.returncode,0,child.stderr[-400:])
        self.assertIn('实测专注时长 30 分钟',child.stdout)
        self.assertFalse((self.home/'.ai-attention').exists())

    def test_compiler_is_local_and_unicode(self):
        with patch.object(winhost,'compiler',return_value=None):
            with self.assertRaisesRegex(SystemExit,'网页工作台'):
                winhost.tray(self.project,self.cfg,False)
        compiler=self.home/'csc.exe'
        def fake_csc(command,**options):
            self.assertEqual(command[0],str(compiler))
            self.assertTrue(options.get('capture_output'))
            data=Path(command[-1]).read_bytes()
            self.assertTrue(data.startswith(b'\xef\xbb\xbf'))
            source=data.decode('utf-8-sig')
            self.assertIn('@"小""🎧"',source)
            self.assertIn('中文 副本 & test!',source)
            self.assertIn('"专注 "+30+" 分钟"',source)
            Path(command[-1]).with_suffix('.exe').write_bytes(b'fake')
            return subprocess.CompletedProcess(command,0,stdout='警告'.encode('cp936'))
        with (patch.object(winhost,'compiler',return_value=compiler),
              patch.object(subprocess,'run',side_effect=fake_csc),
              patch.object(subprocess,'Popen',side_effect=AssertionError('unexpected launch')),
              redirect_stdout(io.StringIO())):
            exe=winhost.tray(self.project,self.cfg,False)
        self.assertEqual(exe.name,self.binary)
        self.assertEqual(exe.read_bytes(),b'fake')
        self.assertNotEqual(self.binary,winhost.tray_source(self.project,dict(self.cfg,minutes=31))[1])

    def test_stale_tray_stops_before_service(self):
        with patch.object(winhost,'ROOT',self.project),patch.object(launch,'start_service') as service:
            for args in (['summary'],['summary','YuLiang-old.exe'],['focus','wrong']):
                self.assertEqual(winhost.tray_request(args),44)
            service.assert_not_called()

    def test_incompatible_owner_never_read_or_send(self):
        with (patch.object(winhost,'ROOT',self.project),patch.object(launch,'start_service') as service,
              patch.object(launch,'verify_page') as verify,patch('http.client.HTTPConnection') as http,
              patch.object(os,'startfile',create=True) as open_page):
            for action in ('open','focus','return','summary','room','handoff'):
                service.side_effect=SystemExit('已有工作台的读取范围不同。')
                self.assertEqual(winhost.tray_request([action,self.binary]),43)
                service.side_effect=None
                service.return_value='http://127.0.0.1:12345/synthetic'
                verify.side_effect=SystemExit('已有工作台的页面不同。')
                self.assertEqual(winhost.tray_request([action,self.binary]),42)
            http.assert_not_called()
            open_page.assert_not_called()
            self.assertEqual(verify.call_count,6)

    def test_verified_handoff_no_task_request(self):
        addr='http://127.0.0.1:12345/synthetic'
        with (patch.object(winhost,'ROOT',self.project),patch.object(launch,'start_service',return_value=addr),
              patch.object(launch,'verify_page') as verify,patch('http.client.HTTPConnection') as http,
              patch.object(os,'startfile',create=True) as open_page):
            self.assertEqual(winhost.tray_request(['handoff',self.binary]),0)
            verify.assert_called_once_with(addr)
            open_page.assert_called_once_with(addr+'#handoff')
            http.assert_not_called()

    def test_counts_focus_and_no_private_content(self):
        attention=dict(focus=0,queue=[],unresolved=[dict(kind='decision',seen=True),dict(kind='stop')])
        data=dict(attention=attention,only='WorkBuddy',items=[dict(state='busy',title='不应进入托盘')])
        self.assertEqual(winhost.tray_summary(data,100),'WorkBuddy · 1 待决定 · 1 进行中')
        attention['focus']=100.25
        self.assertEqual(winhost.tray_summary(data,100),'WorkBuddy · 专注中 · 还剩 1 分钟')
        data.update(items=[],only='不应进入托盘')
        attention['unresolved']=[]
        self.assertEqual(winhost.tray_summary(data,101),'暂无记录 · 查看接入管理')

    def test_cmd_encoding_and_check_mode(self):
        raw=(SKILL/'start-windows.cmd').read_bytes()
        lines=raw.decode('ascii').replace('\r\n','\n')
        self.assertNotIn('\r',lines)
        self.assertIn('if defined checkonly goto done',lines)
        self.assertIn('scripts\\selfcheck.py\nset "result=%errorlevel%"',lines)
        self.assertTrue(lines.endswith('if not defined checkonly pause\nexit /b %result%\n'))


if __name__=='__main__':unittest.main(verbosity=2)
