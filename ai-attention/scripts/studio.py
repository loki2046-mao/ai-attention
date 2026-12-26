"""Export the real workbench with a disposable local model in place of every HTTP route."""
from pathlib import Path
import argparse
import base64
import json
import os
import re

ROOT = Path(__file__).resolve().parent.parent
STATE = '.yuliang-workshop.json'
DEFAULT = dict(name='余量', accent='#087C6A', hide_quota=False, minutes=45)
BOOT = "loadLooks();if(location.hash!=='#room')pollRound();update()"
POLICY = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; object-src 'none'; base-uri 'none'">"""
STRIP = """
<style>
#offlineGuide{margin-bottom:15px;padding:10px 15px;background:#f1f8ff;color:#172e42;border:1.5px solid #203849;border-left:6px solid var(--practice);border-radius:15px;font-size:14px}
#offlineGuide>div{display:flex;flex-wrap:wrap;align-items:center;gap:5px 12px}
#offlineGuide b{color:#102739}#offlineGuide summary{margin:0 0 0 auto;font-size:14px;color:#1c4975;font-weight:750;text-decoration:underline;text-underline-offset:3px}
#offlineGuide details{padding:0;margin:0 0 0 auto}#offlineGuide details[open]{width:100%}#offlineGuide details[open] summary{display:inline-flex;float:none}
#offlineGuide p{margin:6px 0;line-height:1.65}#offlineGuide button{font-size:14px;font-weight:750;color:#154a77;text-decoration:underline;text-underline-offset:3px}
#offlineGuide button[aria-pressed=true]{color:#153f30}
#offlineGuide #studioMine{background:#173653;color:#fff;border-radius:99px;text-decoration:none;padding:4px 13px}
#studioDraft{padding-top:13px;margin-top:12px;border-top:1px solid #afc8dc}
#studioDraft .draftRow{display:flex;flex-wrap:wrap;align-items:center;gap:9px 12px}
#studioDraft .draftCols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:16px 25px;margin-top:12px}
#studioDraft .draftFields label,#studioDraft label[for=draftText]{padding:0;border:none}
#studioDraft .draftChoices{display:inline-flex;align-items:stretch;flex-wrap:wrap;background:#dfeefa;border-radius:12px;padding:4px;gap:3px}
#studioDraft .draftChoices button{font-size:13px;text-decoration:none;padding:6px 13px;line-height:1.45;border-radius:9px;transition:background .15s}
#studioDraft .draftChoices button:hover{background:#fff9}
#studioDraft .draftChoices button[aria-pressed=true]{background:white;color:#132f4c;box-shadow:0 1px 3px #154a7733}
#studioDraft .draftChoices button[aria-pressed=true]:before{content:'';display:inline-block;width:7px;height:7px;background:#087c6a;border-radius:50%;vertical-align:2px;margin-right:5px}
#draftConnect{margin-top:10px;padding:10px 12px;border:1px solid #a9cadb;border-radius:12px;background:white;font-size:13px}
#draftConnect label{display:flex;gap:8px;align-items:center;margin:0;padding:0;border:0;color:#153751}
#draftConnect select{background:#f1f8ff;color:#153751;padding:6px;border:1px solid #92acbf;border-radius:8px;font:inherit;max-width:100%}
#draftConnect input{flex:none}#draftConnect p{color:#354e63}
#studioDraft #draftGuide{font-size:13px;color:#294b66;overflow-wrap:anywhere}
#studioDraft .draftActions{margin-top:6px}
#studioDraft .draftSide{min-width:0}
#studioDraft .draftFields{display:grid;grid-template-columns:minmax(120px,1fr) minmax(110px,.8fr);gap:10px}
#studioDraft .draftFields label{font-weight:650;align-items:flex-start;font-size:13px;display:flex;flex-direction:column;gap:4px;min-width:0}
#studioDraft input:not([type=checkbox]),#studioDraft textarea{font:inherit;color:#193349;background:white;border:1px solid #92acbf;border-radius:9px;padding:6px 9px;width:100%;max-width:100%;min-width:0}
#studioDraft input:not([type=checkbox]){height:36px;font-size:15px}
#studioDraft input[type=color]{cursor:pointer;width:48px;padding:3px}
#studioDraft .draftFields .draftCheck{flex-direction:row;align-items:center;align-self:end;min-height:36px;gap:7px}
#studioDraft input[type=checkbox]{width:18px;height:18px;accent-color:#154a77}
#studioDraft textarea{display:block;resize:vertical;height:146px;line-height:1.52;font-size:14px;user-select:text}
#studioDraft .draftRow .template,#studioDraft #studioCopy{border:1px solid #9ab7cb;padding:6px 12px;border-radius:20px;background:white;text-decoration:none;font-size:13px}
#studioDraft .template[aria-pressed=true],#studioDraft #studioCopy{color:#fff;background:#163e63;border-color:#163e63}
#studioDraft #studioCopy:disabled{opacity:.48;cursor:not-allowed}
#studioDraft #draftTiny{margin-top:14px;font-size:13px;color:#324e68}
#draftTiny i{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--practice);border:1px solid #193349}
#studioDraft .draftTinyRow{display:flex;gap:7px;align-items:center;flex-wrap:wrap}
#studioDraft label[for=draftText]{display:block;font-size:13px;margin:8px 0 5px;font-weight:700}
#studioDraft #draftInfo{font-size:13px;color:#2c536e;overflow-wrap:anywhere}
#studioDraft #draftInfo[data-invalid=yes]{color:#9c2a33}
@media(max-width:960px){#studioDraft .draftChoices button{padding:6px 8px}#studioDraft .draftRow .template{padding:6px 9px}#studioDraft .draftRow{gap:7px}}
@media(max-width:790px){#studioDraft .draftSide{grid-row:1}#studioDraft .draftActions{margin-bottom:5px}#studioDraft .draftChoices{display:grid;grid-template-columns:repeat(3,1fr);width:100%}#studioDraft #draftHosts{grid-template-columns:repeat(2,1fr)}#studioDraft .draftChoices button{font-size:12px;padding:7px 1px}}
@media(max-width:790px){#studioDraft .draftCols{grid-template-columns:1fr}#studioDraft .draftRow{gap:7px}#studioDraft .draftRow .template{padding:6px 10px}#studioDraft .draftRow b{width:100%}#studioDraft .draftFields{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}#studioDraft input:not([type=checkbox]){font-size:16px}#studioDraft .draftFields label{font-size:12px}}

#offlineGuide .cue{padding:8px 12px;border-radius:9px;background:white;border:1px solid #b9c9d7;user-select:text}
#offlineGuide button:focus-visible{outline:3px solid #3088cd;outline-offset:2px}
dialog[open]::before{content:"离线示例 · 仅在当前页面试用";display:block;font-size:12px;line-height:1.5;color:#41627b;margin:0 0 9px;font-weight:700;letter-spacing:.2px}
#studio .fitting #upload,#studio .fitting #upload+input+small,#attachments,#createTask{display:none!important}
#room #studioPick{background:#c1f2dc;display:block;margin:13px 0 4px;font-weight:750;white-space:normal}
#offlineGuide [hidden],#usageButton[hidden]{display:none!important}
@media(max-width:650px){#offlineGuide{padding:8px 11px;font-size:13px}#offlineGuide details{margin-left:0}#offlineGuide summary,#offlineGuide button{font-size:13px}}
</style>
<section id="offlineGuide" aria-label="离线工作台说明"><div>
<b>离线工作台 · 示例数据</b><span>不读会话，不调用模型。刷新页面后还原。</span>
<button id="studioSolo" title="仅筛选示例中的 Codex，不改变真实来源" type="button" aria-pressed="false">只看一个 AI</button>
<button id="studioMine" type="button" aria-controls="studioDraft" aria-expanded="false">改成我的</button>
<details><summary>怎么用自己的任务？</summary>
<p>「只看一个 AI」用 Codex 举例。点「改成我的」选帮你搭工作台的工具，先试「开始使用」。装好技能或保存设置后，仍然看到的是示例。</p>
<p>想看自己的任务，再选「只接一个 AI」指定读取来源。比如请 WorkBuddy 搭面板，只接 Codex。助手须能在这台电脑上运行命令。</p>
<p>单来源模式会保留到你主动恢复，期间不能开会。真实会议需要额外的模型、订阅和额度，另行确认后再发起。</p>
</details></div>
<section id="studioDraft" aria-label="试搭个人工作台" hidden>
<div class="draftRow"><b>找哪个工具帮你搭？</b>
<div class="draftChoices" id="draftHosts" role="group" aria-label="选择工具">
<button type="button" data-host="cola" aria-pressed="true">Cola</button>
<button type="button" data-host="codex" aria-pressed="false">Codex</button>
<button type="button" data-host="antigravity" aria-pressed="false">Antigravity</button>
<button type="button" data-host="workbuddy" aria-pressed="false">WorkBuddy</button>
</div></div>
<p id="draftGuide" aria-live="polite"></p>
<div class="draftCols">
<div><div class="draftRow"><b>试搭</b>
<button class="template" data-draft="write" type="button" aria-pressed="false">写稿专注</button>
<button class="template" data-draft="track" type="button" aria-pressed="false">追进度</button>
<button class="template" data-draft="own" type="button" aria-pressed="true">我自己设</button>
<button id="draftReset" type="button">还原</button></div>
<p>改完可在下方预览。让工具执行后才能保存。</p>
<div class="draftFields">
<label>昵称 · 1 到 12 个字<input id="draftName" type="text" autocomplete="off" spellcheck="false" placeholder="给工作台起个名"></label>
<label>专注 · 1 到 180 分钟<input id="draftTime" type="number" min="1" max="180" step="1" inputmode="numeric" autocomplete="off"></label>
<label>强调色<span class="draftTinyRow"><input id="draftColor" type="color" autocomplete="off"><span id="draftHex"></span></span></label>
<label class="draftCheck"><input id="draftQuota" type="checkbox" autocomplete="off">首页显示额度</label>
</div>
<div id="draftTiny"><i></i> <span id="draftEffect"></span></div>
</div>
<div class="draftSide"><div class="draftChoices" role="group" aria-label="选择要复制的内容">
<button type="button" data-step="install" aria-pressed="false">首次安装</button>
<button type="button" data-step="start" aria-pressed="true">开始使用</button>
<button type="button" data-step="save" aria-pressed="false">保存设置</button>
<button type="button" data-step="connect" aria-pressed="false">只接一个 AI</button>
</div>
<div id="draftConnect" hidden>
<label>允许读取哪一个？
<select id="draftSource" autocomplete="off">
<option value="">请选择来源</option>
<option>Codex</option><option>Cola</option><option>Antigravity</option><option>WorkBuddy</option><option>Gemini</option><option>Grok Bot</option>
</select></label>
<p>仅在本机读取该来源的索引、日志、缓存或可见侧栏，显示任务状态、标题和可用额度。范围持续用于新版网页、菜单栏和托盘，期间不能开会。请先等已有任务结束并退出旧版。旧版不识别此限制。</p>
<p>想恢复时告诉助手「恢复第一次限定前的来源」。之前没设置过会恢复默认多来源，需另行同意。</p>
<label><input type="checkbox" id="draftConsent" autocomplete="off" disabled><span id="draftPermission">选好来源后再确认</span></label>
</div>
<label for="draftText" id="draftLabel">复制到所选工具的对话里</label>
<textarea readonly id="draftText" autocomplete="off" spellcheck="false"></textarea>
<div class="draftRow draftActions"><button type="button" id="studioCopy">复制指令</button><button type="button" id="draftSelect">选中全文</button>
<span id="draftInfo" role="status">只复制文字，不自动接入或安装。</span></div>
</div></div></section></section>
"""

def safe(rel):
    p=ROOT/rel
    if p.resolve()!=p or not p.is_file():
        raise ValueError('缺少本地文件或路径是链接，请检查 '+rel)
    return p

def config():
    path=ROOT/STATE
    if not path.exists() and not path.is_symlink():
        return DEFAULT.copy()
    record=json.loads(safe(STATE).read_text(encoding='utf-8'))
    if not isinstance(record,dict) or record.get('schema')!=1:
        raise ValueError('未知的个人配置格式。')
    cfg=record.get('current')
    if (not isinstance(cfg,dict) or set(cfg)!=set(DEFAULT)
        or not isinstance(cfg['name'],str) or not 1<=len(cfg['name'])<=12
        or not cfg['name'].strip() or not cfg['name'].isprintable()
        or not isinstance(cfg['accent'],str) or not re.fullmatch('#[a-fA-F0-9]{6}',cfg['accent'])
        or type(cfg['minutes']) is not int or not 1<=cfg['minutes']<=180
        or type(cfg['hide_quota']) is not bool):
        raise ValueError('请先检查个人副本的昵称、颜色、专注时长和额度开关。')
    return cfg

def once(text,old,new):
    if text.count(old)!=1:
        raise ValueError('工作台版本不匹配，请检查同一版的 assets 和 scripts 目录。')
    return text.replace(old,new,1)

def render(linked_art=False):
    cfg=config()
    page=safe('assets/index.html').read_text(encoding='utf-8')
    js=safe('scripts/studio.js').read_text(encoding='utf-8')
    marker='<script id="yuliang-config" type="application/json">'
    if page.count(marker)!=1:
        raise ValueError('工作台缺少个人设置标记，请使用同一版本的脚本和页面。')
    prefix,_,rest=page.partition(marker)
    _,end,suffix=rest.partition('</script>')
    if not end:
        raise ValueError('工作台个人设置不完整。')
    page=prefix+marker+'__STUDIO_PROFILE__'+end+suffix
    sheet=safe('assets/office.png').read_bytes()
    if not sheet.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('工作台图鉴不是有效的 PNG。')
    policy,atlas=POLICY,''
    if linked_art:
        # The package already ships the PNG. Only file: images are added to the allowlist.
        policy=once(policy,'img-src data:;', 'img-src data: file:;')
        page=once(page,'${location.pathname}/office.png','./assets/office.png')
    else:
        # Personal exports remain portable single files. Share one embedded atlas.
        atlas=('<svg aria-hidden="true" style="position:absolute;width:0;height:0;overflow:hidden">'
               '<defs><image id="studioAtlas" width="1774" height="887" href="data:image/png;base64,'
               +base64.b64encode(sheet).decode('ascii')+'"/></defs></svg>')
        old='<image href="${location.pathname}/office.png" x="${100-x*96/r}" y="${100-y*96/r}" width="${1774*96/r}" height="${887*96/r}"/>'
        page=once(page,old,'<use href="#studioAtlas" transform="translate(${100-x*96/r} ${100-y*96/r}) scale(${96/r})"/>')
    page=once(page,'<meta charset="utf-8">','<meta charset="utf-8">'+policy)
    page=once(page,'<main>','<main style="--practice:'+cfg['accent']+'">'+STRIP+atlas)
    page=re.sub(r"location\.pathname\s*\+\s*'(/\w+)'",r"'\1'",page)
    page=page.replace('fetch(', 'studioSandbox.request(')
    if re.search(r'\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\b|location\.pathname|\bsendBeacon\b',page):
        raise ValueError('工作台出现未适配的外部请求，已停止生成。')
    page=page.replace("const calls='已派 '+m.calls+' / '+m.maxCalls+' 次';","const calls='演示 '+m.calls+' 个步骤 · 实际调用 0 次';")
    page=page.replace("m.id?'查看会议':'开会'","m.id?'查看示例会议':'开会'")
    page=page.replace("'发起讨论'","'演示这场讨论'").replace("'＋ 新议题'","'换一种讨论方式'")
    page=page.replace('已保存，可以继续选择其他成员。','已在本页更换形象，刷新后还原。')
    page=page.replace('点击一条记录打开对应位置','点工位可筛选。示例不会启动实际应用。')
    page=page.replace('读取本机中…','正在准备示例…').replace('本机监测 · 最近 24 小时及可见侧栏 · 每 15 秒更新 · 点工位或消息打开，切到应用可能会将消息标为已读。','离线示例 · 点工位查看记录，点换形象试穿。')
    page=re.sub(r'专注 \d+ 分钟','专注 '+str(cfg['minutes'])+' 分钟',page)
    page=once(page,"clockText(a.focus):'专注 "+str(cfg['minutes'])+" 分钟';",
              "clockText(a.focus):'专注 '+studioConfig.minutes+' 分钟';")
    opts=json.dumps(cfg,ensure_ascii=True,sort_keys=True).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    page=once(page,BOOT,';\nconst studioConfig=consoleSettings;\n'+js+'\n'+BOOT)
    page=once(page,'__STUDIO_PROFILE__',opts)
    return page

def main():
    cli=argparse.ArgumentParser(description='生成余量完整离线工作台，使用示例数据，不启动本机服务。')
    cli.add_argument('--out',type=Path,required=True,help='新建 .html 文件，不覆盖已有内容')
    cli.add_argument('--linked-art',action='store_true',help='仅供分发包使用，HTML 通过相对路径读取同目录的 assets/office.png')
    args=cli.parse_args()
    if args.out.suffix.lower()!='.html':
        cli.error('输出文件应以 .html 结尾。')
    try:
        page=render(linked_art=args.linked_art)
        fd=os.open(args.out,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            f.write(page)
    except FileExistsError:
        cli.error('文件已存在，请指定新的 HTML 文件名。')
    except (OSError,ValueError) as e:
        cli.error(str(e))
    print('已生成完整离线工作台',args.out)
    if args.linked_art:
        print('请保留同目录的 assets/office.png，解压完整文件夹后再打开。')
    print('双击打开示例数据。未读取真实任务、调用模型或安装菜单栏。')

if __name__=='__main__':
    main()
