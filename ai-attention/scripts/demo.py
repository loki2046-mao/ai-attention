"""An isolated walkthrough of the real file adapter, decision ledger and focus timer."""
import json, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
import extra, collect, attention

def run():
    now = int(time.time())
    with tempfile.TemporaryDirectory(prefix='yuliang-demo-') as temp:
        home = Path(temp)
        agent = home/'.ai-attention/agents/我的剪辑台.json'
        agent.parent.mkdir(parents=True)
        with patch.object(extra,'HOME',home), patch.object(extra,'ADAPTERS',{}), patch.object(attention,'path',home/'.ai-attention/attention.json'):
            def sample(states, wait=0, issue=0, uncertain=0, delayed=0):
                # Exercise the actual adapter. Never call snapshot() or a live client.
                agent.write_text(json.dumps(states,ensure_ascii=False),encoding='utf8')
                items,sources=[],{}
                extra.append(items,sources,now,collect.row)
                ledger=attention.sync({'items':items},{})
                queue=ledger['queue']
                active=[r for r in queue if r['until'] <= now]
                got=(sum(r['kind']=='decision' for r in active),sum(r['kind']=='stop' for r in active),
                     sum(bool(r.get('candidate')) for r in items),len(queue)-len(active))
                if got != (wait,issue,uncertain,delayed):
                    raise RuntimeError(f'模拟信号不符合预期，结果 {got}')
                return ledger
            base=dict(id='task-a',title='演示片',ts=now)
            pick=dict(base,state='idle',needsDecision=True,requestId='choose-1')
            reply=dict(base,id='task-b',state='new')
            sample([dict(base,state='busy'),reply])
            print('1   视频在导出，另一条有新回复。待决定 0。')
            q=sample([pick,reply],wait=1)
            print('2   需要本人选一个片尾。待决定 1，新回复没有混进来。')
            attention.action({'cmd':'later','rev':q['queue'][0]['rev']})
            sample([pick,reply],delayed=1)
            print('3   稍后 30 分钟。同一个问题没有反复出现。')
            attention.action({'cmd':'focus'})
            focused=sample([dict(pick,requestId='choose-2')],wait=1)
            if not focused['focus'] > now: raise RuntimeError('专注计时未启动')
            attention.action({'cmd':'return'})
            print('4   专注时保留新问题，结束专注再看。')
            sample([dict(pick,ts=now-301)],uncertain=1)
            sample([dict(pick,state='stop')],issue=1)
            sample([dict(pick,state='done')])
            print('5   过期先核实，中断单列，已完成清掉等待。')
    print('演示通过。使用临时目录，未连接实际应用或改动个人数据。')

if __name__=='__main__':run()
