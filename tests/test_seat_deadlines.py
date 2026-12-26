"""Answer deadlines and local reminder actions. No provider or background process."""
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ai-attention'/'scripts'))
import attention
import seats

NOW=1700000000

class DeadlineTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.now=NOW
        self.elapsed=0
        for mock in (
            patch.object(attention,'path',Path(temp.name)/'attention.json'),
            patch.object(seats,'jobs',{}),
            patch.object(seats.time,'time',side_effect=lambda:self.now),
            patch.object(seats.time,'monotonic',side_effect=lambda:self.elapsed),
            patch.object(seats.subprocess,'Popen',side_effect=AssertionError('offline only')),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def new(self,status):
        j=seats.Seat('Codex' if status=='waiting' else 'Antigravity','模拟任务')
        j.output='方案原文'
        j.update(status,'待你决定')
        seats.jobs[j.id]=j
        return j

    def sync(self):
        return attention.sync({'items':[]},{},seats.view())

    def test_limit_and_recovery(self):
        self.new('waiting')
        row=self.sync()['queue'][0]
        self.assertEqual(row['expiresAt'],NOW+3600)
        action={'cmd':'later','rev':row['rev']}
        self.now=NOW+1749
        attention.action(action)
        self.assertEqual(self.sync()['queue'][0]['until'],self.now+1800)
        self.now+=1
        self.assertRaises(ValueError,attention.action,action)
        self.assertEqual(self.sync()['queue'][0]['until'],NOW+3549)
        attention.action(dict(action,cmd='undo'))
        self.assertEqual(self.sync()['queue'][0]['until'],0)
        self.now=NOW+3600
        self.assertRaises(ValueError,attention.action,dict(action,cmd='ack'))
        s=self.sync()
        self.assertEqual(s['queue'][0]['kind'],'stop')
        self.assertEqual(seats.view()[0]['state'],'uncertain')
        self.assertNotIn('expiresAt',s['queue'][0])

    def test_review_timeout_keeps_proposal_and_resets_ack(self):
        j=self.new('review')
        previous=j.rev
        row=self.sync()['queue'][0]
        attention.action({'cmd':'ack','rev':row['rev']})
        self.assertFalse(self.sync()['queue'])
        self.assertEqual(self.sync()['unresolved'][0]['expiresAt'],NOW+3600)
        # Simulate a machine asleep while the monotonic clock is suspended.
        self.now=NOW+3600
        s=self.sync()
        self.assertEqual((j.state,s['queue'][0]['kind']),('failed','stop'))
        self.assertNotIn('expiresAt',j.snapshot())
        self.assertEqual(j.snapshot()['answer'],'方案原文')
        self.assertIn('未派发',j.snapshot()['question'])
        self.assertRaises(ValueError,j.action,previous,'continue')
        self.assertFalse(j.confirmed)
        self.assertNotEqual(row['rev'],s['queue'][0]['rev'])
        self.assertRaises(ValueError,attention.action,{'cmd':'later','rev':row['rev']})

    def test_explicit_cancel_and_restart_remove_only_managed_rows(self):
        j=self.new('review')
        row=self.sync()['unresolved'][0]
        j.action(j.rev,'stop')
        self.assertEqual(j.state,'cancelled')
        self.assertFalse(self.sync()['unresolved'])
        self.assertRaises(ValueError,attention.action,{'cmd':'later','rev':row['rev']})
        self.new('waiting')
        row=self.sync()['unresolved'][0]
        seats.jobs.clear()
        s=self.sync()
        self.assertFalse(s['unresolved'] or s['changes'] or s['queue'])
        self.assertRaises(ValueError,attention.action,{'cmd':'ack','rev':row['rev']})

    def test_migrates_invalid_old_reminder(self):
        self.new('review')
        row=self.sync()['unresolved'][0]
        saved=attention.read()
        record=next(iter(saved['records'].values()))
        record.pop('expiresAt')
        record.pop('managed')
        record['until']=NOW+3700
        attention.save(saved)
        restored=self.sync()['unresolved'][0]
        self.assertEqual((restored['rev'],restored['until'],restored['expiresAt']),(row['rev'],0,NOW+3600))

    def test_clock_rollback_and_expired_snapshot(self):
        j=self.new('review')
        snapshot=j.snapshot()
        self.elapsed=3600
        self.assertRaises(ValueError,j.action,j.rev,'continue')
        self.assertEqual(j.state,'failed')
        self.now=NOW+3700
        s=attention.sync({'items':[]},{},[snapshot])
        self.assertEqual(s['unresolved'][0]['kind'],'stop')

    def test_no_artificial_deadline_for_other_requests(self):
        external=dict(app='只读',title='测试',id='a',state='busy',needs=True,ts=NOW-7000)
        job=self.new('review')
        job.action(job.rev,'continue')
        self.assertNotIn('expiresAt',job.snapshot())
        s=attention.sync({'items':[external]},dict(id='sample',final='待决定：是否继续？'),seats.view())
        self.assertEqual(len(s['unresolved']),2)
        for row in s['unresolved']:
            self.assertNotIn('expiresAt',row)
            attention.action({'cmd':'later','rev':row['rev']})

if __name__=='__main__':unittest.main(verbosity=2)
