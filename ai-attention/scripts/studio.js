// This script is inserted into the offline export only. No persistence, clients or network.
const studioSandbox=(()=>{
  'use strict';
  const tick=()=>Math.floor(Date.now()/1000),at=tick(),state={
    focus:0,since:0,paused:false,meeting:null,chosen:false,solo:false,
    modes:Object.fromEntries(order.map(name=>[name,'auto'])),
    looks:{Codex:48,Gemini:50,Antigravity:54,Cola:52,WorkBuddy:51,'Grok Bot':53},
    read:new Set(),hidden:new Set(),later:{}
  };
  const demo=['Codex','Gemini','Antigravity','Cola','WorkBuddy','Grok Bot'];
  const starter=[
    ['Codex','new','竖版预览已导出，等你有空再看。'],
    ['Gemini','busy','整理采访提纲，合并重复的问题。'],
    ['Antigravity','busy','检查新片头的两种尺寸。'],
    ['Cola','new','海报排了两版，图和标题都放好了。'],
    ['WorkBuddy','done','整理好的镜头清单已交付。'],
    ['Grok Bot','idle','已看完昨天的选题，暂时没开新活。']
  ].map(([app,state,title],i)=>({app,state,title,ts:at-90-i*78,id:'record-'+i}));
  const job={id:'sample-task',app:'Codex',mode:'confirm',state:'waiting',at:at-12,
             rev:'edit-1',title:'片头怎么剪？横版和竖版共用这次决定。',
             question:'保留三秒倒计时，还是直接切正片？',choices:['保留倒计时','直接切正片']};
  const delivery={id:'sample-delivery',app:'Codex',mode:'direct',state:'completed',at:at-240,
    rev:'delivery-1',title:'采访逐字稿已整理好',answer:'已按说话人分段，三处听不清的片段单独标出了时间。'};
  function visible(){
    return order.filter(k=>state.solo?k==='Codex':state.modes[k]==='pin'||(state.modes[k]==='auto'&&demo.includes(k)));
  }
  function jobs(){return visible().includes(job.app)?[job,delivery]:[]}
  // Fixed scenarios mirror the server's handoff bands. No inference from
  // user data and no synthetic service calls in an exported example.
  function examplePlan(queue,items){
    const rows=[],add=(x,kind,bucket,reason,low=0,high=0)=>rows.push({
      app:x.app,id:x.id,rev:x.rev||x.id,title:x.title,managed:!!x.managed,meeting:!!x.meeting,
      meetingId:'',kind,bucket,reason,low,high
    });
    for(const x of queue){
      if(x.kind==='stop')add(x,'stop','check','状态未确认');
      else if(x.meeting)add(x,'decision','now','核对会议汇总并拍板',3,6);
      else add(x,'decision','now','限时 · 需要你回答 · 2 个选项',1,2)
    }
    for(const x of items)if(x.state==='new')add(x,'new','check','只有新动态，是否要回复未知');
    for(const x of jobs()){
      if(x.state==='completed'&&!state.read.has(x.rev))add({...x,managed:true},'done','later','已交付，明天看需保持工作台服务运行')
    }
    return {rows,decisions:queue.filter(x=>x.kind==='decision').length,low:rows.reduce((n,r)=>n+r.low,0),high:rows.reduce((n,r)=>n+r.high,0),
      verify:rows.filter(x=>x.bucket==='check').length,later:rows.filter(x=>x.bucket==='later').length}
  }
  function snapshot(){
    const members=visible(),modes=state.solo?Object.fromEntries(order.map(k=>[k,k==='Codex'?'auto':'off'])):state.modes;
    const items=starter.filter(row=>members.includes(row.app));
    const now=tick(),queue=[];
    if(job.state==='waiting'&&now>=job.at+3600){job.state='uncertain';job.rev='edit-expired';job.question='示例问题已超时，请核对结果。'}
    if(jobs().length&&job.state==='uncertain')queue.push({app:job.app,id:job.id,rev:job.rev,at:job.at,kind:'stop',managed:true,title:job.question});
    if(jobs().length&&job.state==='waiting')queue.push({app:job.app,id:job.id,rev:job.rev,at:job.at,
        kind:'decision',needsKind:'input',managed:true,expiresAt:job.at+3600,title:job.question});
    if(state.meeting&&!state.chosen)queue.push({app:'会议室',id:state.meeting.id,meeting:true,rev:state.meeting.id,
        kind:'decision',title:state.meeting.decision,at:state.meeting.at});
    const changes=items.filter(i=>i.state==='new').map(i=>({...i,kind:'new',rev:i.id,at:i.ts}));
    const attention={focus:state.focus,since:state.since,handoff:examplePlan(queue,items),
      unresolved:queue.map(i=>({...i,until:state.later[i.rev]||0,seen:state.hidden.has(i.rev)})),
      queue:queue.filter(i=>!state.hidden.has(i.rev)).map(i=>({...i,until:state.later[i.rev]||0})),
      changes:changes.filter(i=>!state.read.has(i.rev))};
    const sources=Object.fromEntries(order.map(k=>[k,modes[k]==='off'?'已关闭':demo.includes(k)?'示例记录':'未加入示例 · 可试选常驻']));
    const groups=[['Codex','5 小时',62,3],['Codex','周额度',39,82],['Gemini','周额度',71,51],['Cola','月度通用积分',1280,287]];
    const quotas=[...new Set(groups.map(x=>x[0]))].filter(k=>members.includes(k)).map(app=>({
      app,source:'示例数字，未读取账号',items:groups.filter(x=>x[0]===app).map(([,label,value,hours])=>({
        label,value,unit:app==='Cola'?'积分':'%',at:now-6,resetsAt:now+hours*3600}))}));
    return {at:now,sources,modes,visible:members,launch:[],items,managed:jobs(),attention,paused:state.paused,
      quotas,usage:{},meetingStage:state.meeting?'会议示例已结束':''};
  }
  function makeRound(body){
    const lead=body.lead,roster=roomNames.filter(k=>k!==lead),author=body.author||roster[0],critic=roster.find(k=>k!==author);
    const count=body.rounds||2,duet=body.mode==='dialogue';
    const turns=[{author,role:'draft',round:0,text:'用片头倒计时举例，先提三秒，再改成一秒。'}];
    const revisions=[
     ['那只是两份独立意见。咱俩正好在互相改方案，直接拍这场会呢？','换成这次讨论。画面里每传一次意见，次数就加一。'],
     ['只有次数还不够。关掉声音，观众怎么看出是谁改了哪一句？','把双方说过的话放回卡片里，改动前后都能对照。'],
     ['还得看出写稿的人一直在忙自己的事。','让稿子在旁边接着写，最后只弹出一次需要人选的方案。']
    ];
    for(let i=0;i<count;i++){
      turns.push({author:critic,role:'review',round:i+1,text:revisions[i][0]});
      turns.push({author,role:'revision',round:i+1,text:revisions[i][1]});
    }
    const decision=duet?'片子里的会议，就拍刚才这场讨论吗？':'片头直接切入工作台，行吗？';
    const summary=duet?'它俩互传 '+(count*2)+' 趟，我转发 0 趟。最后只找我拍板一次。':'两位分别给出建议，交给负责人一起看。';
    const result={topic:body.topic,id:'sample-'+(++roundId),at:tick(),lead,members:[author,critic],stage:'离线示例',decision,
      mode:duet?'dialogue':'parallel',round:count,rounds:count,fullRounds:body.fullRounds,reason:'complete',phase:'done',
      plan:'请给出一条静音也能看懂的拍摄方案。',turns:duet?turns:[],calls:duet?count*2+3:4,maxCalls:duet?count*2+3:4,
      first:'片头留三秒倒计时。',second:'直接让观众看到工作台。',
      final:'## '+body.topic+'\n一句话结论：'+summary+'\n分歧与裁决：'+(duet?revisions[count-1][1]:'省去倒计时。')+'\n待决定：'+decision};
    state.chosen=false;state.meeting=result;
  }
  let roundId=0;
  const topic='怎么让人静音也能看懂，两个 AI 在自己讨论？';
  function act(body){
    const r=body.rev;
    switch(body.cmd){
      case 'focus':state.since=tick();state.focus=state.since+60*studioConfig.minutes;break;
      case 'return':state.focus=0;break;
      case 'pause':state.paused=true;break;
      case 'resume':state.paused=false;break;
      case 'ack':state.hidden.add(r);delete state.later[r];break;
      case 'seen':for(const rev of body.revs)state.read.add(rev);break;
      case 'later':state.later[r]=tick()+1800;break;
      case 'undo':delete state.later[r];state.hidden.delete(r);break;
    }
  }
  // The production renderers still consume the same shapes. Return fresh copies as a server would.
  async function request(route,options={}){
    const body=options.body?JSON.parse(options.body):null;
    let value={},text='';
    if(route==='/data')value=snapshot();
    else if(route==='/history')value=[];
    else if(route==='/looks')value=state.looks;
    else if(route==='/look'){
      if(body.value===null)delete state.looks[body.app];
      else if(order.includes(body.app)&&Number.isInteger(body.value))state.looks[body.app]=body.value;
      else throw Error('仅可试用内置形象');
    }else if(route==='/select'){
      for(const k of order)if(['auto','pin','off'].includes(body[k]))state.modes[k]=body[k];
      state.solo=false;syncSolo();
    }else if(route==='/attention')act(body);
    else if(route==='/seats'){
      if(body&&body.id===job.id&&job.state==='waiting'){
        job.state=body.op==='stop'?'cancelled':'completed';job.rev='edit-2';job.at=tick();
        job.question=job.state==='cancelled'?'已取消本次示例。':'示例已确认 · '+job.choices[body.op]+'。横竖两版都采用这个选择。';
        text=job.id;
      }
      value=jobs();
    }else if(route==='/round'){
      if(body&&body.topic){
        makeRound({...body,topic});
        setTimeout(()=>update(),0);
      }
      value={...state.meeting,paused:state.paused,running:false};
    }else if(route==='/jump')text='仅供练习，不会打开真实应用。';
    else throw Error('不支持的示例操作');
    const snapshotJSON=JSON.stringify(value);
    return {ok:true,json:async()=>JSON.parse(snapshotJSON),text:async()=>text};
  }
  function syncSolo(){
    $('studioSolo').textContent=state.solo?'恢复全部工位':'只看一个 AI';
    $('studioSolo').setAttribute('aria-pressed',state.solo);
  }
  $('studioSolo').onclick=()=>{state.solo=!state.solo;syncSolo();app='';tab='focus';update()};
  document.title=studioConfig.name+' · 离线工作台';
  $('goal').value=topic;$('goal').readOnly=true;$('fullRounds').checked=true;
  $('images').disabled=$('imageFile').disabled=$('materials').disabled=$('taskText').disabled=true;
  $('upload').disabled=$('pickImages').disabled=true;
  $('modal').querySelector('p').textContent='模拟选择工位。常驻会保留空工位，关闭会隐藏这个成员。刷新页面后恢复。';
  $('save').textContent='应用到示例';
  $('sessions').querySelector('p').textContent='试着回答这条示例问题。你的选择只影响本页，不会发给模型。';
  $('sessions').lastElementChild.replaceChildren($('taskBrand'),' · 要创建真实任务，请在本机工作台操作。');
  $('usageTitle').textContent='额度与用量 · 示例';
  $('sessionButton').title='试试回答工作台上的示例任务，不会提交给模型';
  $('dress').title='试换内置形象，刷新后还原';
  $('studio').querySelector('.fitting small').textContent='仅可切换内置形象';
  $('createTask').querySelector('summary').textContent='离线示例不新建真实任务';
  $('refresh').textContent='↻ 更新示例';
  const configure=configureRoom;
  configureRoom=()=>{
    configure();
    $('roundInfo').textContent='演示使用固定议题和预写对白。真实讨论还需要 Codex 与 Antigravity 账号、模型权限和可用额度。';
    $('roundBudget').textContent='离线演示 · 不调用模型';
  };
  configureRoom();
  $('author').onchange=$('leader').onchange=$('fullRounds').onchange=configureRoom;
  const previousRender=renderMeeting;
  renderMeeting=m=>{
    previousRender(m);
    if($('turnHistory'))$('turnHistory').open=true;
    const pick=roomAction('studioPick',m.mode==='dialogue'?'就拍这场会':'直接切工作台',()=>{
      state.chosen=true;
      state.meeting.decision='';
      state.meeting.final='## 已拍板 · 示例\n一句话结论：已采用方案。没有发送真实任务。';
      pollRound();update();
    });
    pick.className='pill';
    if(m.decision)$('minutes').querySelector('.brief').append(pick);
  };
  const previousMode=viewMode;
  viewMode=edit=>{previousMode(edit);if(edit)$('goal').value=topic};
  return {request};
})();

// Changes here stay in the page's object graph. The handoff is plain text.
(()=>{
  const original={...studioConfig}, presets={
    write:{name:'专心写稿',minutes:25,accent:'#1466cc',hide_quota:true},
    track:{name:'进度小站',minutes:15,accent:'#07765c',hide_quota:false}
  };
  const panel=$('studioDraft'),toggle=$('studioMine'),name=$('draftName'),time=$('draftTime'),
        color=$('draftColor'),quota=$('draftQuota'),info=$('draftInfo'),copy=$('studioCopy'),
        text=$('draftText'),manual=$('draftSelect'),templates=panel.querySelectorAll('[data-draft]');
  const mark=key=>templates.forEach(b=>b.setAttribute('aria-pressed',key===b.dataset.draft));
  const msg=(str,bad=false)=>{info.textContent=str;info.dataset.invalid=bad?'yes':'no'};
  const hosts={
    cola:['Cola','在 Cola 本机对话里安装。下一轮输入 /，找 ai-attention。'],
    codex:['Codex','和 Antigravity 共用技能目录。新开对话，输入 $ai-attention。'],
    antigravity:['Antigravity','和 Codex 共用技能目录。新开对话，点名使用 ai-attention。'],
    workbuddy:['WorkBuddy','在「技能 → 添加 → 上传技能」选择原始 ZIP。启用后新开对话。']
  };
  const hostButtons=panel.querySelectorAll('[data-host]'),steps=panel.querySelectorAll('[data-step]');
  const source=$('draftSource'),consent=$('draftConsent');
  let host='cola',step='start',invalid='';
  function resetConsent(){consent.checked=false;source.value=''}
  resetConsent();
  source.onchange=()=>{consent.checked=false;instruction()};
  consent.onchange=()=>instruction();
  function instruction(){
    const [tool,hint]=hosts[host],upload=host==='workbuddy';
    hostButtons.forEach(b=>b.setAttribute('aria-pressed',b.dataset.host===host));
    steps.forEach(b=>b.setAttribute('aria-pressed',b.dataset.step===step));
    $('draftGuide').textContent=(/^Win/i.test(navigator.platform)?'Windows · 可双击 start-windows.cmd。 ':'')+hint+' 已能用就跳过安装。';
    copy.textContent='复制给 '+tool;
    const connect=step==='connect',selected=source.value;
    if(!connect)resetConsent();
    $('draftConnect').hidden=!connect;
    consent.disabled=!connect||!selected;
    $('draftPermission').textContent=selected?'同意只读取 '+selected+'，生成给 '+tool+' 的指令':'选好来源后再确认';
    copy.disabled=manual.disabled=connect?(!selected||!consent.checked):step==='save'&&!!invalid;
    const direct=host==='codex'?'$ai-attention':'ai-attention';
    const windows=/^Win/i.test(navigator.platform)||navigator.userAgentData?.platform==='Windows';
    const python=windows?'py -3 -I -B -X utf8':'python3 -I -B';
    const first=direct+'，请用 '+tool+' 带我一步步用自己的余量。先在我的本机确认操作系统，使用原生终端。在技能根目录运行 '+python+' scripts/start.py，沿用或新建个人副本。';
    const privacy='仅用示例，不读会话、不开会，不安装应用或开启自启。';
    const start=first+'保留已有设置，打开完整离线工作台，带我试着处理一件待决定的事，告诉我文件位置和运行结果。'+privacy;
    if(connect){
      $('draftLabel').textContent=copy.disabled?'勾选前不生成指令。本页仍是示例。':'发给 '+tool+'，只接入 '+selected+'。请核对后再发送。';
      text.value=copy.disabled?'':direct+'，请用 '+tool+' 在本机核对系统与个人副本。我同意余量持续只读取 '+selected+
        ' 的本机状态、标题和可用额度，包括新版网页、菜单栏和托盘。只在已核验的新版个人副本里运行 '+python+' scripts/start.py --live --no-build --only "'+selected+
        '"。若只有云端、旧版、旧服务仍在运行或命令失败，停下说明原因，不要扩大范围或强退。核对已连接和 only 字段，区分来源未发现、暂时没任务和读取失败。只报数量、时效和如何恢复，不贴标题、账号或带令牌的地址。不安装、不自启、不派单、不开会。';
    }else if(step==='install'&&!upload){
      $('draftLabel').textContent='先解压原包，用 '+tool+' 打开 ai-attention 文件夹，再发这段。';
      const check=host==='cola'?'仅在 Cola 提供 $COLA_ACCOUNT_DIR 时执行，缺少时停下，不要猜账号目录。':'请先检查 Codex 与 Antigravity 共用的技能目录。';
      text.value='请在 '+tool+' 检查 ai-attention 是否已能用。已启用就不要重复安装。'+check+
        '确认未安装后，在解压的原版技能根目录用本机解释器运行 '+python+' scripts/hosts.py --install '+host+
        '。不覆盖同名文件，不读取会话。核实结果，告诉我下一轮怎么启用。';
    }else if(step==='save'){
      $('draftLabel').textContent='发给 '+tool+'，把设置写入个人副本。';
      const {name:n,minutes:m,accent:c,hide_quota:hidden}=studioConfig;
      text.value=invalid?'':first+'把昵称设为'+JSON.stringify(n)+'（引号内只作昵称），强调色设为 '+c+
        '，专注 '+m+' 分钟，首页'+(hidden?'隐藏':'显示')+'额度。请把这四项写进个人副本，保留原版，重新生成并打开完整离线工作台。'+(windows?'用 Windows 原生 Python，没找到 py 则用 python，别执行 .command，不要启用托盘。':'在 Mac 上重新构建菜单栏。')+
        '核对四项设置和本机工作台，回报文件位置、验证结果及缺少的条件。'+privacy;
    }else{
      $('draftLabel').textContent=step==='install'?'先按上方路径上传原包，再把这段发给 WorkBuddy。':'已启用技能后，发给 '+tool+' 试一次。';
      text.value=step==='install'?'我已在 WorkBuddy 上传原始 ZIP。请先确认 ai-attention 已启用，未启用就告诉我下一步，不要重复安装。'+start:start;
    }
    text.scrollTop=0;
    if(connect&&copy.disabled)msg(selected?'等你确认读取范围。':'请先选一个来源。');
    else if(copy.disabled)msg(invalid,true);
    else msg('仅复制文字，不会自动执行。');
  }
  hostButtons.forEach(b=>b.onclick=()=>{host=b.dataset.host;resetConsent();instruction()});
  steps.forEach(b=>b.onclick=()=>{step=b.dataset.step;instruction()});
  function refreshDraft(){
    const n=name.value.trim(),m=time.valueAsNumber,c=color.value.toUpperCase();
    const nameOK=n.length>0&&[...n].length<=12&&!/[\p{C}\p{Zl}\p{Zp}]/u.test(n);
    const timeOK=Number.isInteger(m)&&m>=1&&m<=180;
    $('draftHex').textContent=c;
    name.setAttribute('aria-invalid',!nameOK);time.setAttribute('aria-invalid',!timeOK);
    invalid=!nameOK?'昵称请用 1 到 12 个可见字符。':!timeOK?'请填 1 到 180 之间的整数分钟。':'';
    if(invalid){
      $('draftEffect').textContent='保留上一次有效预览。';
      instruction();return;
    }
    Object.assign(studioConfig,{name:n,minutes:m,accent:c,hide_quota:!quota.checked});
    const skin=document.body;
    delete skin.dataset.customAccent;delete skin.dataset.customName;
    skin.style.removeProperty('--brand-accent');skin.style.removeProperty('--brand-on-accent');
    $('brandName').textContent=$('taskBrand').textContent=n;
    applyConsoleSettings(studioConfig);
    document.title=n+' · 离线工作台';
    document.querySelector('main').style.setProperty('--practice',c);
    if(data)dashboard();
    const display=quota.checked?'首页显示额度':'首页隐藏额度';
    $('draftEffect').textContent=n+' · 专注 '+m+' 分钟 · '+display;
    instruction();
  }
  function fill(cfg,key){
    name.value=cfg.name;time.value=cfg.minutes;color.value=cfg.accent;quota.checked=!cfg.hide_quota;
    mark(key);refreshDraft();
  }
  let drafted=false;
  toggle.onclick=()=>{
    panel.hidden=!panel.hidden;toggle.setAttribute('aria-expanded',!panel.hidden);
    toggle.textContent=panel.hidden?'改成我的':'收起试搭';
    if(panel.hidden){resetConsent();instruction()}
    else{
      $('offlineGuide').querySelector('details').open=false;
      if(!drafted){drafted=true;fill(original,'own')}
    }
  };
  templates.forEach(b=>b.onclick=()=>{
    const key=b.dataset.draft;step='save';
    if(key==='own'){mark(key);instruction();name.focus();name.select()}
    else fill(presets[key],key);
  });
  for(const input of [name,time,color,quota])input.addEventListener('input',()=>{step='save';mark('own');refreshDraft()});
  $('draftReset').onclick=()=>{step='start';fill(original,'own')};
  function selectText(){
    text.focus();text.select();text.setSelectionRange(0,text.value.length);
    msg('已选中，按 ⌘C 或 Ctrl+C 复制。');
  }
  manual.onclick=selectText;
  copy.onclick=async()=>{
    if(copy.disabled||!text.value)return;
    const prompt=text.value;
    try{
      await navigator.clipboard.writeText(prompt);
      if(text.value===prompt)msg('已复制，请到 '+hosts[host][0]+' 粘贴并发送。');
    }catch{if(text.value===prompt)selectText()}
  };
})();
