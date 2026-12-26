"""No accounts, clients, models, service or real conversation files."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ai-attention'/'scripts'))
import attention
import collect
import extra

NOW=1700000000
FIELDS={'app','id','rev','kind','bucket','title','low','high','reason','managed','meeting','meetingId'}


def record(key,state='new',**fields):
    return dict(dict(app='本机',id=key,title='测试工件',state=state,ts=NOW-5),**fields)


def task(key,status,**fields):
    return dict(dict(app='Codex',id=key,title='内部工作',state=status,at=NOW,rev='job-'+key),**fields)


class Handoff(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home=Path(folder.name)
        self.now=NOW
        for mock in (
            patch.object(attention,'path',self.home/'attention.json'),
            patch.object(attention.time,'time',side_effect=lambda:self.now),
            patch.object(extra,'HOME',self.home),patch.object(extra,'ADAPTERS',{}),
            patch.object(collect,'snapshot',side_effect=AssertionError('offline only')),
            patch.object(collect.subprocess,'Popen',side_effect=AssertionError('offline only')),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def sync(self,items=(),jobs=(),meeting=None,history=(),**snap):
        data=attention.sync(dict(items=list(items),**snap),meeting or {},jobs,history=history)
        h=data['handoff']
        self.assertEqual(set(h),{'decisions','low','high','later','verify','rows'})
        self.assertEqual(h['decisions'],sum(i['kind']=='decision' for i in data['unresolved']))
        self.assertEqual(h['verify'],sum(i['bucket']=='check' for i in h['rows']))
        self.assertEqual(h['later'],sum(i['bucket']=='later' for i in h['rows']))
        self.assertEqual(h['low'],sum(i['low'] for i in h['rows']))
        self.assertEqual(h['high'],sum(i['high'] for i in h['rows']))
        for row in h['rows']:
            self.assertEqual(set(row),FIELDS)
            for key in ('app','id','rev','title','reason'):
                self.assertTrue(isinstance(row[key],str) and row[key])
            for key in ('meeting','managed'):self.assertIs(type(row[key]),bool)
            for key in ('low','high'):self.assertIs(type(row[key]),int)
            self.assertIsInstance(row['meetingId'],str)
            self.assertIn(row['kind'],('decision','new','done','check','stop'))
            if row['kind']!='decision':self.assertEqual((row['low'],row['high']),(0,0))
            else:self.assertTrue(0<row['low']<=row['high'])
        return h

    def test_empty_and_no_phantom_work(self):
        self.assertEqual(self.sync(),dict(decisions=0,low=0,high=0,verify=0,later=0,rows=[]))
        h=self.sync([record('idle','idle'),record('running','busy')],
                    [task('stop','cancelled'),task('start','starting')],
                    dict(id='running-meeting',topic='议题',running=True))
        self.assertFalse(h['rows'])

    def test_decision_ranges_and_no_transcript(self):
        jobs=[task('a','waiting',question='私人问题',choices=['选项甲','乙']),
              task('b','review',answer='私人方案'+'文'*996),
              task('c','waiting',question='q',choices=['A','B','C','D'])]
        items=[record('d','idle',needs=True,needsKind='approval'),record('e','new',needs=True)]
        m=dict(id='mid',topic='议题',final='私人汇总\n待你决定：\n1. 上线吗？\n2. 选什么颜色？')
        h=self.sync(items,jobs,m)
        spans={r['id']:(r['low'],r['high']) for r in h['rows']}
        self.assertEqual(spans,{'a':(1,2),'b':(4,8),'c':(2,4),'d':(2,5),'e':(2,4),attention.digest('mid'):(3,6)})
        self.assertEqual((h['decisions'],h['low'],h['high']),(6,14,29))
        for secret in ('私人问题','私人方案','选项甲','私人汇总'):
            self.assertNotIn(secret,json.dumps(h,ensure_ascii=False))
            self.assertNotIn(secret,json.dumps(attention.read(),ensure_ascii=False))
        self.assertNotIn('内部工作',json.dumps(attention.read(),ensure_ascii=False))

    def test_unknown_reply_and_result_are_separate(self):
        h=self.sync([record('new'),record('done','done',deliveryReported=True),record('issue','stop'),
                     record('stale','idle',candidate=True),record('unknown','unknown')])
        self.assertEqual((h['decisions'],h['later'],h['verify']),(0,1,4))
        self.assertEqual({r['id']:r['bucket'] for r in h['rows']},
                         {'new':'check','done':'later','issue':'check','stale':'check','unknown':'check'})

    def test_timing_overrides_declared_deferral(self):
        items=[record('later','idle',needs=True,canWait=True),record('digest',canWait=True),
               record('due','done',deliveryReported=True,dueAt=NOW+86400),
               record('blocked','done',deliveryReported=True,blocking=True),
               record('urgent','done',deliveryReported=True,urgent=True),
               record('time','done',deliveryReported=True,title='今晚 22:00 截止'),
               record('reply','idle',needs=True,canWait=True,needsKind='input'),
               record('approval','idle',needs=True,canWait=True,needsKind='approval'),
               record('overdue','idle',needs=True,canWait=True,dueAt=NOW-600),
               record('urgentlive','idle',needs=True,canWait=True,urgent=True),
               record('blockedlive','idle',needs=True,canWait=True,blocking=True)]
        h=self.sync(items,[task('timed','review')])
        groups={bucket:{r['id'] for r in h['rows'] if r['bucket']==bucket} for bucket in ('later','now','check')}
        self.assertEqual(groups['later'],{'later','digest'})
        self.assertEqual(groups['now'],{'reply','approval','overdue','urgentlive','blockedlive','timed'})
        self.assertEqual(groups['check'],{'urgent','blocked','due','time'})
        self.assertEqual(h['decisions'],7)

    def test_expiring_comes_first_and_status_contains_no_titles(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import panel
        rows=[record('regular','idle',needs=True),record('soon','idle',needs=True,dueAt=NOW+600)]
        h=self.sync(rows,[task('gate','review',expiresAt=NOW+100)])
        self.assertEqual([r['id'] for r in h['rows']],['gate','soon','regular'])
        output=StringIO()
        snap=dict(items=rows,visible=['本机'],sources={'本机':'本机扩展'},at=NOW)
        with patch.object(panel,'snapshot',return_value=snap),patch.object(panel,'meeting_state',return_value={}), \
                patch.object(panel,'meeting_list',return_value=[]),redirect_stdout(output):
            panel.show_status()
        brief=json.loads(output.getvalue())['handoff']
        self.assertEqual(brief,dict(decisions=2,low=4,high=8,later=0,verify=0))
        for field in ('测试工件','regular','soon','gate','任务中断'):
            self.assertNotIn(field,output.getvalue())

    def test_seen_and_snoozed_still_cost_time(self):
        for cmd in ('ack','later','undo'):
            items=[record('a','idle',needs=True,requestRev='gate')]
            row=self.sync(items)['rows'][0]
            attention.action({'cmd':cmd,'rev':row['rev']})
            self.assertEqual(self.sync(items)['rows'],[row])
        self.now+=86500
        self.assertEqual(self.sync(items)['decisions'],1)

    def test_resolved_meeting_and_history_do_not_double_count(self):
        m=dict(id='meeting-id',topic='测试',final='待你决定：是否上线？')
        old=dict(id=m['id'],at=NOW,tracking=True,needs=True)
        h=self.sync(meeting=m,history=[old,old])
        self.assertEqual(h['decisions'],1)
        row=h['rows'][0]
        self.assertTrue(row['meeting'])
        self.assertEqual(row['meetingId'],m['id'])
        attention.action({'cmd':'resolve','rev':row['rev']})
        self.assertFalse(self.sync(history=[old])['rows'])
        attention.action({'cmd':'reopen','rev':row['rev']})
        h=self.sync(history=[old,old])
        self.assertEqual(h['decisions'],1)
        self.assertNotIn('上线',h['rows'][0]['title'])

    def test_latest_wins_and_seen_completion_retires(self):
        old=record('a','idle',needs=True,ts=NOW-20)
        self.sync([old])
        latest=record('a','done',ts=NOW-1,deliveryReported=True)
        h=self.sync([latest,old,latest])
        self.assertEqual((h['decisions'],h['later']),(0,1))
        attention.action({'cmd':'seen','revs':[h['rows'][0]['rev']]})
        self.assertFalse(self.sync([latest])['rows'])
        self.assertEqual(self.sync([dict(latest,ts=NOW)])['later'],1)

    def test_expired_and_interrupted_are_checks(self):
        h=self.sync(jobs=[task('a','waiting',expiresAt=NOW),task('b','review',at=NOW-3601)],
                    meeting=dict(id='lost',topic='测试',error='未确认'),
                    history=[dict(id='another',at=NOW,tracking=True,verify=True)])
        self.assertEqual((h['decisions'],h['low'],h['high'],h['verify']),(0,0,0,4))

    def test_scope_drops_disabled_and_unselected_sources(self):
        items=[record('a','new',app='Codex'),record('b','new',app='Cola')]
        h=self.sync(items,modes={'Cola':'off'})
        self.assertEqual([r['app'] for r in h['rows']],['Codex'])
        h=self.sync(items,meeting=dict(id='ignored',final='待确认：选项'),jobs=[task('c','review')],only='Cola')
        self.assertEqual([r['app'] for r in h['rows']],['Cola'])

    def test_read_chat_is_not_a_delivery(self):
        rows=[record('r','done',app=name) for name in ('Codex','Cola','WorkBuddy','ZCode')]
        rows.extend([record('unconfirmed','done'),record('aged','done',deliveryReported=True,ts=NOW-301),
                     record('past','done',canWait=True,ts=NOW-86400)])
        self.assertFalse(self.sync(rows)['rows'])
        self.assertEqual(self.sync([record('c','done',canWait=True,ts=NOW-600)])['later'],1)
        self.assertFalse(self.sync(jobs=[task('a','completed',at=NOW-86400)])['rows'])
        self.assertFalse(self.sync(meeting=dict(id='old',final='待决定：无',archived=True,at=NOW-86400))['rows'])

    def test_meeting_clear_and_limited_service_warning(self):
        m=dict(id='m',topic='讨论方向',final='待你决定：无。')
        h=self.sync(meeting=m,jobs=[task('a','completed')])
        self.assertEqual(h['later'],2)
        done=next(r for r in h['rows'] if r['managed'])
        self.assertIn('保持工作台服务运行',done['reason'])
        for title in ('等你通过','今天发稿','明早确认','加急调整'):
            risk=self.sync(meeting=dict(m,topic=title))
            self.assertEqual((risk['later'],risk['verify']),(0,1))

    def test_single_seen_does_not_end_focus_summary(self):
        attention.action({'cmd':'focus'})
        jobs=[task('a','completed'),task('b','completed')]
        rev=self.sync(jobs=jobs)['rows'][0]['rev']
        attention.action({'cmd':'seen','rev':rev,'revs':[rev]})
        self.assertEqual(attention.read()['since'],NOW)
        self.assertEqual(self.sync(jobs=jobs)['later'],1)
        self.assertRaises(ValueError,attention.action,{'cmd':'seen','rev':rev,'revs':['bad']})

    def test_bridge_only_accepts_typed_metadata(self):
        root=self.home/'.ai-attention'/'agents'
        root.mkdir(parents=True)
        examples=[dict(id='a',title='可延后',ts=NOW-20,state='idle',needsDecision=True,canWait=True),
                  dict(id='b',title='阻塞中',ts=NOW-10,state='done',blocking=True),
                  dict(id='c',title='错误时间',ts=NOW,state='done',dueAt=NOW*1000),
                  dict(id='d',title='错误标志',ts=NOW,state='done',urgent='true'),
                  dict(id='e',title='陈旧信号',ts=NOW-301,state='new',canWait=True),
                  dict(id='f',title='临期',ts=NOW,state='done',dueAt=NOW+8)]
        (root/'我的项目.json').write_text(json.dumps(examples),encoding='utf8')
        items=[]
        extra.append(items,{},NOW,collect.row)
        h=self.sync(items)
        self.assertEqual((h['decisions'],h['verify'],h['later']),(1,5,1))
        self.assertEqual([i['title'] for i in h['rows'] if i['bucket']=='later'],['可延后'])


if __name__=='__main__':unittest.main(verbosity=2)
