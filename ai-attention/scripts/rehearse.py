"""Exercise the real dialogue controller, using fixed lines instead of accounts."""
from pathlib import Path
import os, tempfile, time, sys
from unittest.mock import patch

def run():
    # Never consult the reader's controller, ledger or saved meetings.
    with tempfile.TemporaryDirectory(prefix='yuliang-play-') as folder, patch.dict(os.environ,HOME=folder,USERPROFILE=folder):
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        import meeting, attention
        if meeting.store.parent.parent != Path(folder) or attention.path.parent.parent != Path(folder):
            raise SystemExit('没有隔离数据目录，停止演示。')
        roles=['Codex','Gemini Neon','Opus 5.5','Gemini Neon','Opus 5.5','Gemini Neon','Codex']
        lines=['先出片头方案，再从手机观众的角度检查。','用三秒倒计时。','前三秒看不到内容，改成直接展示成品。\n【请修改】','改成先放成品，去掉倒计时。','静音时看不懂成品是什么，补一句标题。\n【请修改】','先放成品，加标题，去掉倒计时。','建议用加标题的成品开场。\n待你决定：用这个开场吗？']
        calls=[]
        def fixture(name,prompt):
            i=len(calls)
            if name!=roles[i] or (i and lines[i-1].splitlines()[0] not in prompt):
                raise RuntimeError('上一步的发言未完整交给下一位')
            calls.append(name)
            print(f'  {i+1}. {name}　{lines[i].splitlines()[0]}')
            return lines[i]
        print('离线排练 · 固定示例对白，无账号与模型调用。')
        with patch.object(meeting,'ask',fixture),patch.object(meeting.subprocess,'run',side_effect=RuntimeError('排练禁用客户端')):
            meeting.start('怎样拍这个开场？','Codex','dialogue',2,'Gemini Neon',fullRounds=True)
            end=time.monotonic()+5
            while meeting.current()['running'] and time.monotonic()<end:time.sleep(.01)
        result=meeting.current()
        if (result.get('stage')!='已交付' or calls!=roles or len(result['turns'])!=5 or
            attention.outcome(result)!='用这个开场吗？'):
            raise SystemExit('排练未通过，请检查讨论轮次、交接和待决定的提取。')
        saved=meeting.history()
        if (len(saved)!=1 or not saved[0]['needs'] or saved[0]['verify'] or
                meeting.detail(saved[0]['id'])['final']!=lines[-1]):
            raise SystemExit('排练未通过，请检查本机会议记录与中文读取。')
        print('排练通过。两轮讨论，提案与评审之间互传 4 次。最后只交给你一个决定。')
        print('要开真会，另查自己的 Codex 和反重力登录、模型权限、用量与材料范围。')
if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf8')
    run()
