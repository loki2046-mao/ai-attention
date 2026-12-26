"""Offline regression tests for the meeting controller and attention ledger.

Run python3 -I -B tests/test_meeting_history.py. Uses no client or account.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ai-attention'/'scripts'))
with patch.object(Path,'glob',side_effect=AssertionError('import must not scan meetings')):
    import attention
    import meeting

EMPTY={'items':[]}
NOW=1700123456


class MeetingTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home=Path(folder.name)
        self.store=home/'rounds'
        self.store.mkdir()
        self.time=NOW
        for mock in (
            patch.multiple(meeting,store=self.store,state={},active=False,paused=False,_cache={}),
            patch.object(meeting,'ask',side_effect=AssertionError('must stay offline')),
            patch.object(meeting.subprocess,'run',side_effect=AssertionError('client forbidden')),
            patch.object(attention,'path',home/'attention.json'),
            patch.object(attention.time,'time',side_effect=lambda:self.time),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def put(self,n=1,**kwargs):
        mid=f'20231231-200101-{n:06x}'
        row=dict(id=mid,topic='私人主题',stage='已交付',phase='done',mode='dialogue',
                 turns=[dict(role='draft',author='甲',text='隐私发言',round=0)],
                 lead='负责人',members=['甲','乙'],tracking=1,materialChars=8,
                 materials='不能转存的原文',images=['不应返回'],final='待你决定：用 A 吗？')
        row.update(kwargs)
        path=self.store/(mid+'.json')
        path.write_text(json.dumps(row,ensure_ascii=False),encoding='utf8')
        os.utime(path,(NOW+n,NOW+n))
        return mid

    def sync(self):
        return attention.sync(EMPTY,meeting.current(),history=meeting.history())

    def test_field(self):
        for report,expected in (
            ('待你决定：无。',''),('待你决定：\n- 无',''),('待你决定：\n1. 请选 A\n2. 选 B？','1. 请选 A\n2. 选 B？'),
            ('**待你决定：** A 或 B？\n- A\n- B','A 或 B？\n- A\n- B'),
            ('## 待你决定\n要彩色吗？','要彩色吗？'),('结论：好',None),
            ('待你决定：无。\n- 改成蓝色？',None),('待你决定：无，但要选色',None),
            ('待你决定：用 A 吗\n待你决定：无',None),('待确认：',None),
            ('待决定：\n下一步：定稿',None),('待你决定：无\n## 附件',None),
        ):
            with self.subTest(report=report):
                self.assertEqual(attention.decision_field({'final':report}),expected)

    def test_only_explicit_clear(self):
        self.put(1,final='待你决定：无。')
        unknown=self.put(2,final='待你决定：无\n还有个问题')
        self.put(3,phase='stopped',stage='已停止')
        rows=self.sync()['unresolved']
        self.assertEqual([(r['meetingId'],r['kind']) for r in rows],[(unknown,'stop')])

    def test_recovery_does_not_touch_files(self):
        a=self.put()
        saved=self.sync()['queue'][0]
        b=self.put(2,stage='正在评审',phase='review',final='')
        path=self.store/(b+'.json')
        before=path.read_bytes()
        rows=self.sync()['queue']
        self.assertEqual([(r['meetingId'],r['kind']) for r in rows],[(b,'stop'),(a,'decision')])
        self.assertEqual(rows[1]['rev'],saved['rev'])
        self.assertTrue(meeting.current()['interrupted'])
        self.assertFalse(meeting.current()['running'])
        self.assertEqual(path.read_bytes(),before)
        meeting.ask.assert_not_called()

    def test_live_does_not_change_when_reading_history(self):
        a=self.put()
        b=self.put(2,stage='正在讨论',phase='draft')
        meeting.state=dict(id=b,topic='当前会议',stage='正在讨论')
        meeting.active=True
        before=meeting.current()
        self.assertEqual([r['id'] for r in meeting.history()],[a])
        self.assertEqual([r['meetingId'] for r in self.sync()['queue']],[a])
        self.assertEqual(meeting.detail(a)['id'],a)
        self.assertRaises(ValueError,meeting.detail,b)
        self.assertEqual(meeting.current(),before)

    def test_legacy_records_do_not_create_backlog(self):
        self.put(1,tracking=0)
        tracked=self.put(2,tracking=0)
        self.assertEqual([r['meetingId'] for r in self.sync()['queue']],[tracked])
        self.put(3,tracking=0,final='待你决定：无')
        self.assertEqual([r['meetingId'] for r in self.sync()['queue']],[tracked])
        self.assertEqual(len(meeting.history()),3)

    def test_private_metadata_and_utf8(self):
        a=self.put()
        meeting.state=dict(id=a,stage='已交付',phase='done',topic='私人主题🐼',final='待你决定：颜色？')
        meeting.record()
        self.assertEqual(meeting.detail(a)['topic'],'私人主题🐼')
        self.sync()
        self.assertNotIn('私人',json.dumps(meeting.history(),ensure_ascii=False))
        self.assertNotIn('颜色',json.dumps(meeting.history(),ensure_ascii=False))
        self.assertNotIn(a,json.dumps(attention.read(),ensure_ascii=False))
        self.assertNotIn('颜色',json.dumps(attention.read(),ensure_ascii=False))
        b=self.put(2)
        self.assertNotIn('materials',meeting.detail(b))
        self.assertNotIn('images',meeting.detail(b))

    def test_ack_delay_resolve_and_reopen(self):
        mid=self.put()
        rev=self.sync()['queue'][0]['rev']
        attention.action({'cmd':'ack','rev':rev})
        self.time+=86401
        s=self.sync()
        self.assertFalse(s['queue'])
        self.assertTrue(s['unresolved'][0]['seen'])
        self.assertFalse(s['changes'])
        attention.action({'cmd':'later','rev':rev})
        self.assertEqual(self.sync()['unresolved'][0]['until'],self.time+1800)
        self.time+=1801
        self.assertEqual(self.sync()['queue'][0]['meetingId'],mid)
        attention.action({'cmd':'resolve','rev':rev})
        self.put(2,final='待你决定：无')
        self.time+=86401
        s=self.sync()
        self.assertFalse(s['unresolved'] or s['queue'])
        self.assertEqual(s['resolved'][0]['rev'],rev)
        self.assertRaises(ValueError,attention.action,{'cmd':'later','rev':rev})
        attention.action({'cmd':'reopen','rev':rev})
        self.assertEqual(self.sync()['queue'][0]['until'],0)
        self.assertFalse(self.sync()['resolved'])

    def test_only_local_decisions_can_be_resolved(self):
        row=dict(app='Demo',id='sample',title='任务',state='busy',ts=4,needs=True,requestRev=1)
        def read():return attention.sync({'items':[row]}, {})
        rev=read()['queue'][0]['rev']
        self.assertRaises(ValueError,attention.action,{'cmd':'resolve','rev':rev})
        attention.action({'cmd':'ack','rev':rev})
        self.time+=86401
        self.assertFalse(read()['queue'])
        row['requestRev']=2
        self.assertNotEqual(read()['queue'][0]['rev'],rev)

    def test_single_source_does_not_resurrect_hidden_meeting(self):
        self.put()
        rev=self.sync()['queue'][0]['rev']
        attention.action({'cmd':'resolve','rev':rev})
        self.time+=86401
        with patch.object(meeting,'_read',side_effect=AssertionError('restricted')):
            single=attention.sync(EMPTY,dict(running=False,paused=False,unavailable=True))
            self.assertFalse(single['unresolved'] or single['resolved'] or single['changes'])
        self.assertEqual(self.sync()['resolved'][0]['rev'],rev)

    def test_write_failure_does_not_dispatch_or_lose_previous_meeting(self):
        mid=self.put()
        meeting.state=dict(id=mid,topic='旧议题')
        with patch.object(Path,'replace',side_effect=OSError('disk full')):
            self.assertRaises(ValueError,meeting.start,'新议题','Codex')
        meeting.ask.assert_not_called()
        self.assertEqual(meeting.current()['id'],mid)
        self.assertFalse(list(self.store.glob('*.tmp')))
        self.assertEqual(meeting.detail(mid)['topic'],'私人主题')

    def test_unsaved_summary_cannot_look_successful(self):
        mid=self.put(stage='正在评审',phase='review',final='')
        meeting.state=dict(id=mid,topic='旧议题',mode='dialogue',lead='甲',members=['乙','丙'],stopping=False)
        with patch.object(meeting,'dialogue',return_value='待你决定：无'),patch.object(Path,'replace',side_effect=OSError):
            meeting.run()
        self.assertTrue(meeting.current()['unsaved'])
        self.assertTrue(meeting.detail(mid)['interrupted'])
        self.assertEqual(self.sync()['queue'][0]['kind'],'stop')
        self.assertFalse(list(self.store.glob('*.tmp')))

    def test_unreadable_and_malformed(self):
        mid=self.put()
        f=self.store/(mid+'.json')
        for bad in (b'[]',b'{',b'\x80',b' '*524289,json.dumps(dict(id=mid,topic='a',turns=[{}])).encode()):
            f.write_bytes(bad)
            self.assertTrue(meeting.history()[0]['unavailable'])
            self.assertTrue(meeting.current()['unavailable'])
            self.assertRaises(ValueError,meeting.detail,mid)
            self.assertEqual(f.read_bytes(),bad)
        for invalid in ('../x','C:\\bad','A.json','',None,0,[]):
            self.assertRaises(ValueError,meeting.detail,invalid)

    def test_file_links(self):
        mid=self.put()
        f=self.store/(mid+'.json')
        orig=f.rename(self.store.parent/'other')
        try:
            os.link(orig,f)
        except OSError:
            self.skipTest('hardlinks not supported')
        self.assertRaises(ValueError,meeting.detail,mid)
        f.unlink()
        try:f.symlink_to(orig)
        except OSError:self.skipTest('symlinks not supported')
        self.assertRaises(ValueError,meeting.detail,mid)

    def test_limit_and_hot_cache(self):
        ids=[self.put(i) for i in range(40)]
        with patch.object(meeting,'_read',wraps=meeting._read) as reader:
            self.assertEqual([h['id'] for h in meeting.history()],ids[-1:9:-1])
            self.assertEqual(reader.call_count,30)
            meeting.history()
            self.assertEqual(reader.call_count,30)
        self.assertEqual(len(list(self.store.glob('*.json'))),40)


if __name__=='__main__':
    unittest.main(verbosity=2)
