"""Build one standalone, local-only teaching page. No profile, browser or service access."""
import argparse
import html
import os
import re
import unicodedata
from pathlib import Path
from string import Template

PAGE = Template(r"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>$name · 余量离线演示</title>
<style>
:root{--tone:$accent;--ink:#142639;--soft:#526475;--line:#162b3c;--wash:color-mix(in srgb,var(--tone) 8%,#f8fbfe);--key:color-mix(in srgb,var(--tone) 34%,#112239);--mint:#abf1d9;--sky:#caf0ff}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;font:16px/1.65 -apple-system,"PingFang SC",system-ui,sans-serif;color:var(--ink);background:linear-gradient(150deg,#f6fbfe,var(--wash));min-height:100vh}
h1,h2,h3,p{margin:0}button{font:inherit;font-size:15px;font-weight:650;cursor:pointer;border:1.5px solid var(--line);border-radius:13px;color:inherit;background:white;padding:9px 16px;transition:transform .18s}
button:hover{transform:translateY(-2px)}button:active{transform:translateY(1px)}button:focus-visible{outline:3px solid #6a58ec;outline-offset:4px}button[aria-pressed=true],.primary{background:var(--key);color:white}
main{max-width:1050px;margin:auto;padding:26px 28px 36px}
header,nav,.row,.buttons,.label,.brand{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,.row{justify-content:space-between}
.brand{font-size:23px;font-weight:850;letter-spacing:-.5px;overflow-wrap:anywhere}
.brand:before{content:"";width:18px;height:18px;background:var(--tone);border:3px solid var(--line);border-radius:7px;box-shadow:3px 3px 0 var(--mint)}
small,.note,footer,.tag{font-size:13px;color:var(--soft)}
.tag{font-weight:700;letter-spacing:.6px;border:1px solid #a5bac8;border-radius:30px;padding:4px 12px;background:white}
nav{margin:25px 0 18px}
nav button{border-radius:30px;padding:9px 21px}
.panel{display:grid;grid-template-columns:42% 58%;border:2px solid var(--line);border-radius:28px;box-shadow:0 5px var(--line);overflow:hidden;background:white}
.stage{display:flex;align-items:center;flex-direction:column;justify-content:space-between;position:relative;background:radial-gradient(#2854831c 1.4px,transparent 1.6px) 0 0/16px 16px,linear-gradient(144deg,var(--sky),#dbd9ff 63%,#e8e8ff);padding:32px 23px 21px;min-height:445px;border-right:2px solid var(--line)}
.stage h1{font-size:clamp(28px,3vw,36px);letter-spacing:-1.4px;font-weight:850;line-height:1.26;text-align:center}
.stage svg{width:min(100%,320px);height:auto;margin:8px auto;display:block;overflow:visible}
.stage .label{background:white;border-radius:14px;box-shadow:0 3px var(--ink);padding:6px 16px;justify-content:center;border:1.8px solid var(--ink);font-size:14px;font-weight:750}
.dot{display:inline-block;border:1px solid var(--ink);border-radius:50%;height:11px;width:11px;background:var(--tone)}
.inside{padding:30px 32px;display:flex;flex-direction:column;justify-content:center;gap:19px;min-width:0}
.kicker{font:700 13px/1.5 ui-monospace,monospace;letter-spacing:.7px;color:var(--soft)}
h2{font-size:clamp(23px,3.5vw,31px);line-height:1.3;margin-bottom:7px;letter-spacing:-.7px}
h3{font-size:16px}.steps{display:flex;gap:6px;padding:5px;background:#edf2f6;border-radius:16px}.steps button{flex:1;background:none;padding:7px 4px;border:0;font-size:14px;color:#475b6d}.steps button[aria-pressed=true]{background:white;box-shadow:0 1px 5px #21384d33;color:var(--ink)}
.mail{border-radius:18px;background:var(--wash);border:1px solid #cddce6;padding:16px 19px}
.mail p{margin-top:8px;font-size:17px;font-weight:600}
#badge{display:inline-block;padding:2px 11px;background:var(--mint);border-radius:9px;font-size:14px}
#why{color:#41566a;font-size:15px}
#status{min-height:152px}
.hint{margin:22px 0 20px;font-size:14px;color:#445a6e}
footer{padding-top:16px;border-top:1px solid #bdcfdd}footer b{color:var(--ink)}
code{font-size:13px;overflow-wrap:anywhere}
#board{display:grid;grid-template-columns:1fr 1fr;gap:13px;padding:24px 27px;border-radius:23px;border:2px solid var(--line);box-shadow:0 5px var(--line);background:white}
#board>div:first-child,#result,#board>.row{grid-column:1/-1}
.turn{min-height:106px;border:1px solid #cbd7e2;background:#f5f8fb;border-radius:16px;padding:14px 16px}
.turn b{display:block;font-size:14px;margin-bottom:5px}.turn[data-on=yes]{background:#daf6ed;border-color:#abd5ca}.turn:nth-child(odd)[data-on=yes]{background:#e9e7ff;border-color:#c7c6f0}
#result{border-radius:15px;padding:13px 16px;background:#132d43;color:white}
#result b{color:#a2f4db}
#press{background:var(--mint)}
@media(max-width:730px){main{padding:14px 14px 26px}.brand{font-size:20px}nav{margin:16px 0 13px;gap:7px}nav button{flex:1;padding:9px 0;font-size:14px}.panel{display:block;border-radius:22px}.stage{display:grid;grid-template-columns:1fr minmax(100px,40%);padding:14px 16px;min-height:0;border-right:none;border-bottom:2px solid var(--line);column-gap:5px}.stage h1{text-align:left;font-size:23px;align-self:end}.stage svg{grid-column:2;grid-row:1/3;margin:0;width:100%;max-height:136px}.stage .label{margin:10px 0 3px;align-self:start;justify-self:start;font-size:12px;padding:4px 8px;gap:5px}.inside{padding:19px 15px;gap:13px}.steps{gap:3px}.steps button{font-size:13px}.mail{padding:12px}.mail p{font-size:16px}button{padding:9px 12px}#board{padding:17px 13px;gap:9px}#board .turn{grid-column:1/-1;padding:9px 12px;min-height:60px;font-size:14px}#board .turn b{margin:0;font-size:13px}#board .row{gap:7px}#status{min-height:0}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
<main>
<header><div class="brand">$name</div><span class="tag">余量 · 离线演示 · 示例数据</span></header>
<nav aria-label="选择教程"><button id="one" aria-pressed="true">只用一个 AI</button><button id="many" aria-pressed="false">看两轮讨论</button></nav>
<section id="single">
<div class="panel">
<div class="stage">
<h1>这一条，<br>要我现在回吗？</h1>
<svg viewBox="0 0 340 262" aria-hidden="true">
<ellipse cx="164" cy="239" rx="129" ry="14" fill="#193b6430"/>
<g stroke="#142639" stroke-width="5" stroke-linejoin="round" stroke-linecap="round">
<path d="M230 190Q297 230 306 179Q309 159 324 171C348 221 270 254 224 210Z" fill="#fff"/>
<path d="M273 215l10 15m8-28 18 13" fill="none"/>
<path d="M58 115Q46 27 62 26Q75 21 114 57Q167 38 205 55Q255 11 262 30L258 116Q282 201 161 205Q38 202 58 115Z" fill="#fffaf4"/>
<path d="M69 63l2-20 24 20m132-1 21-18-1 26" stroke-width="3" fill="#ffa5aa"/>
<path d="M84 113Q49 17 161 17Q265 14 238 115" stroke-width="16" fill="none"/>
<path d="M84 113Q49 17 161 17Q265 14 238 115" stroke-width="7" fill="none" stroke="var(--tone)"/>
<rect x="39" y="88" width="37" height="65" rx="15" fill="var(--tone)" transform="rotate(-10 51 110)"/>
<rect x="243" y="88" width="37" height="65" rx="15" fill="var(--tone)" transform="rotate(10 265 110)"/>
<g fill="#e1f6ff"><circle cx="120" cy="112" r="29"/><circle cx="200" cy="112" r="29"/></g>
<path d="M149 112q11-10 22 0M115 109v9m80-9v9m-45 23q6 8 10 0 7 8 11 0" fill="none"/>
<path d="M94 138l13 4m108-2 13-5" stroke="#f49199" stroke-width="8"/>
<rect x="51" y="208" width="219" height="27" rx="14" fill="#a2afc6"/>
<path d="M60 169q-3-12 12-12h176q13 0 10 12l-14 60H75Z" fill="#f8fbff"/>
<path d="M152 189l9-8 9 8-9 10Z" fill="var(--tone)" stroke-width="3"/>
<path d="M81 224q-28-31-43-7-9 20 23 18h16q9 0 4-11zm157 0q28-31 43-7 9 20-23 18h-16q-9 0-4-11z" fill="#fffaf4"/>
<path d="M275 20h37q16 0 16 16v15q0 16-16 16h-10l-20 15 2-15h-9q-15 0-15-16V36q0-16 15-16Z" fill="#abf1d9"/>
</g>
<text id="mark" x="294" y="55" text-anchor="middle" fill="#142639" font-size="34" font-weight="900">✓</text>
</svg>
<span class="label"><i class="dot"></i><span id="cat">新回复 · 不用催我</span></span>
</div>
<div class="inside">
<div class="row"><span class="kicker">我的剪辑台　/　示例</span>$quota</div>
<div class="steps" aria-label="切换消息类型"><button data-state="0" aria-pressed="true">新回复</button><button data-state="1" aria-pressed="false">待决定</button><button data-state="2" aria-pressed="false">专注 $minutes 分钟</button></div>
<div id="status" aria-live="polite">
<div class="mail"><div class="row"><h3>剪辑助手</h3><b id="badge">待决定 0</b></div><p id="msg">横版和竖版都导出了，预览放在一起了。</p></div>
<p id="why" style="margin-top:13px">它只是在报进度。你可以先写完手里这段，晚点再验收。</p></div>
<div class="buttons"><button class="primary" id="next">换一条需要我选的</button><button id="later" hidden>稍后 30 分钟</button></div>
</div></div>
<p class="hint">点上方标签切换同一个助手的几种状态。专注仅影响余量内的提示，稍后只推迟这一条。这里用按钮快进时间。</p>
</section>
<section id="team" hidden>
<div id="board">
<div><h2>拍 AI 开会这段，怎么拍？</h2><p class="note">流程示意 · 没有模型在运行。按顺序点击，看看下一条意见会交给谁。</p></div>
<div class="turn"><b>第 1 轮　Gemini → Opus</b><span>等待提案</span></div>
<div class="turn"><b>第 1 轮　Opus → Gemini</b><span>等待评审</span></div>
<div class="turn"><b>第 2 轮　Gemini → Opus</b><span>等待改稿</span></div>
<div class="turn"><b>第 2 轮　Opus → Gemini</b><span>等待复核</span></div>
<div id="result" aria-live="polite"></div>
<div class="row"><strong id="counts"></strong><div class="buttons"><button id="restart">重新演示</button><button class="primary" id="advance">看第一趟</button><button id="press" hidden>就拍这场会</button></div></div>
</div>
<p class="hint">四趟只计算提案人和评审之间的往返。真实讨论还需要 Codex、Gemini Neon 和 Opus 5.5 可用的登录与额度，完整两轮共调用模型 7 次。</p>
</section>
<div style="background:#fff;border:1px solid var(--line);border-radius:20px;padding:20px;margin:16px 0 22px">
<h3>做一份你自己的</h3>
<p style="margin:6px 0 12px;font-size:14px">在 Mac 上，把解压出的整个 <b>ai-attention</b> 文件夹交给能读写本机文件、运行命令的 AI 助手。已装过 Skill 就直接说下面这段。即使没有安装入口，也可以请它先读文件夹内的 SKILL.md。</p>
<p id="startText" style="border-left:4px solid var(--key);padding-left:12px;user-select:all">请用 ai-attention 一步步带我做自己的余量。先问我用哪个 AI、哪一步最烦。拿我的场景做个能点的示例。等我试完，再按我的要求改个人副本。先别读真实对话、装软件或开真会。</p>
<button id="copyStart" style="margin-top:12px">复制给我的 AI</button>
<p class="note" style="margin-top:10px">例如，试完再说“我只写稿，改名叫写作间，专注 25 分钟，首页别显示额度。以后我说下班，先告诉我还要拍几个板。”</p>
</div>
<footer><b>这是练习页。</b> 所有内容均为示例，刷新即重置。不读取会话、不调用模型、不设置提醒。<br><b>要看自己的任务？</b> 回到 Skill 目录，用 <code>余量.command</code> 打开真实工作台。真实页面按本机权限读取进度，发起讨论前先确认订阅与用量。</footer>
</main>
<script>
'use strict'
const el=id=>document.getElementById(id), tabs=Array.from(document.querySelectorAll('[data-state]'))
let state=0
document.getElementById('copyStart').onclick=async function(){
 const p=document.getElementById('startText')
 try{await navigator.clipboard.writeText(p.textContent);this.textContent='已复制'}
 catch{window.getSelection().selectAllChildren(p);this.textContent='已选中，按 ⌘C 复制'}
}
const states=[
 ['新回复 · 不用催我','✓','待决定 0','横版和竖版都导出了，预览放在一起了。','它只是在报进度。你可以先写完手里这段，晚点再验收。','换一条需要我选的'],
 ['有一件等我定','?','待决定 1','片头保留三秒倒计时，还是直接切正片？','这次是你要求先确认再做的任务。选好以后，两个版本都能接着剪。','直接切正片'],
 ['我在专注','…','已暂存 1','片头保留三秒倒计时，还是直接切正片？','这条提问会留在余量里。结束专注再一起看，其他应用的通知不变。','结束专注，查看提问'],
 ['稍后处理','…','稍后 1','片头保留三秒倒计时，还是直接切正片？','同一个问题先收好，30 分钟后再看。它还没得到你的决定。','快进 30 分钟'],
 ['我选好了','✓','待决定 0','好的，横版和竖版都直接切正片。','两版片头只用选一次。等片子导出，仍要分别验收。这次选择仅用于演示。','再看一次新回复']
]
function show(n){
 state=n
 const a=states[n]
 ;['cat','mark','badge','msg','why','next'].forEach((id,i)=>el(id).textContent=a[i])
 el('badge').style.background=n===1?'#ffc4ae':'#abf1d9'
 el('later').hidden=n!==1
 tabs.forEach((b,i)=>b.setAttribute('aria-pressed',i===(n>2?1:n)))
}
tabs.forEach((b,i)=>b.addEventListener('click',()=>show(i)))
el('next').onclick=()=>show([1,4,1,1,0][state])
el('later').onclick=()=>show(3)
function mode(team){
 el('team').hidden=!team;el('single').hidden=team
 el('one').setAttribute('aria-pressed',!team);el('many').setAttribute('aria-pressed',team)
}
el('one').onclick=()=>mode(false);el('many').onclick=()=>mode(true)
const lines=['用片头倒计时当例子？','干嘛举例？直接拍咱俩这场会。','好，换成这场会。每传一趟，计数就加一。','还得把对话放上去，静音看才知道谁说了什么。']
const turns=Array.from(document.querySelectorAll('.turn')),blanks=turns.map(e=>e.querySelector('span').textContent)
let step=0
function meeting(n){
 step=n
 turns.forEach((x,i)=>{x.dataset.on=i<n?'yes':'no';x.querySelector('span').textContent=i<n?lines[i]:blanks[i]})
 el('counts').textContent='它俩互传 '+Math.min(n,4)+' 趟 · 我转发 0 趟 · 拍板 '+(n===6?1:0)+' 次'
 el('result').textContent=['Codex 分工。Gemini 出方案，Opus 5.5 看哪里讲不清。','方案已送达 Opus，等它挑毛病。','意见已交回 Gemini，你继续写稿。','改稿送回 Opus 复核。','Gemini 补上对白，接着交给 Codex 汇总。','Codex 汇总完了。会议这段就用眼前这场会，加上双方对白，行吗？','已选这场会。中间四趟不用你搬话，最后由你拍板一次。'][n]
 el('advance').hidden=n>=5;el('press').hidden=n!==5
 el('advance').textContent=['看第一趟','看第二趟','看第三趟','看第四趟','看负责人汇总'][n]||'继续'
}
el('advance').onclick=()=>meeting(Math.min(step+1,5));el('press').onclick=()=>meeting(6);el('restart').onclick=()=>meeting(0)
meeting(0)
</script>
</html>
""")

def main():
    p = argparse.ArgumentParser(description='在本机生成一份离线示例页，不读取个人数据或调用模型。')
    p.add_argument('--out', required=True, type=Path, help='要新建的 HTML 文件')
    p.add_argument('--writing',action='store_true',help='用写稿示例替换剪辑示例')
    p.add_argument('--name', default='余量')
    p.add_argument('--accent', default='#087C6A')
    p.add_argument('--minutes', type=int, default=45)
    p.add_argument('--hide-quota', action='store_true')
    args = p.parse_args()
    name = args.name.strip()
    if not name or len(name)>12 or any(unicodedata.category(c) in ('Cc','Cs') for c in args.name):
        p.error('名称请用 1 至 12 个字符，不含控制字符。')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',args.accent):
        p.error('强调色请用 #RRGGBB 格式。')
    if not 1<=args.minutes<=180:
        p.error('专注分钟数应在 1 到 180 之间。')
    if args.out.suffix.lower()!='.html':
        p.error('请指定一个新的 .html 文件。')
    template=PAGE
    if args.writing or re.search('文案|写作|稿|写字',name):
        from string import Template
        text=PAGE.template
        for before,after in [
            ('我的剪辑台','我的写作台'),('剪辑助手','写作助手'),
            ('横版和竖版都导出了，预览放在一起了。','两版开头都写好了，放在文末供你对照。'),
            ('片头保留三秒倒计时，还是直接切正片？','开头从那场会讲起，还是先送读者一句提示词？'),
            ('选好以后，两个版本都能接着剪。','选好以后，正文才好往下写。'),
            ('直接切正片','先送提示词'),('好的，横版和竖版都先送提示词。','好的，先放提示词，再写那场会。'),
            ('两版片头只用选一次。等片子导出，仍要分别验收。','这里只确定了开场。写完以后还得你再看一遍。')]:
            text=text.replace(before,after)
        template=Template(text)
    page=template.substitute(name=html.escape(name),accent=args.accent,minutes=args.minutes,
                         quota='' if args.hide_quota else '<small>示例额度剩余 62%</small>')
    try:
        fd=os.open(args.out, os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            f.write(page)
    except FileExistsError:
        p.error('指定的文件已经存在，请使用新的文件名。')
    except OSError as e:
        p.error('无法生成页面，请检查输出目录和写入权限。'+str(e))
    print('已生成离线示例页',args.out)
    print('请用浏览器打开。示例数据，不读取真实会话或调用模型。')

if __name__=='__main__':
    main()
