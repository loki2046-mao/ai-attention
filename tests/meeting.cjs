// No local service, model, saved profile or real records. Every request is intercepted.
const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright')
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs')
const root=path.resolve(__dirname,'../ai-attention/assets')
const prefix='http://127.0.0.1:31981/test'
const at=Math.floor(Date.now()/1000),id='20250101-225900-aabc01',bad='20250101-225901-aabc02'
const rec={id,at,archived:true,stage:'已交付',phase:'done',topic:'之前的议题',decision:'问题一\n问题二',
  final:'<img src=x onerror="alert(1)">',mode:'dialogue',lead:'Codex',turns:[{round:0,author:'甲',text:'原始发言'}]}
const live={id:'20250101-225902-aabc03',running:true,stage:'讨论中',mode:'dialogue',topic:'当前议题',
  members:['甲','乙'],turns:[],lead:'Codex',rounds:2,calls:1,maxCalls:7}
const row={app:'会议室',meeting:true,meetingId:id,kind:'decision',at,title:'待你决定',until:0,rev:'test'}
const data={at,sources:{Codex:'模拟'},visible:['Codex'],modes:{Codex:'auto'},launch:[],managed:[],items:[],
  quotas:[],usage:{},attention:{focus:0,queue:[row],unresolved:[row],changes:[],resolved:[]}}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{
    for(const width of [375,1180]){
      const page=await browser.newPage({viewport:{width,height:820}})
      const errors=[],details=[],actions=[]
      page.setDefaultTimeout(5000)
      page.on('pageerror',e=>errors.push(String(e)))
      await page.route('**/*',async r=>{
        const req=r.request(),url=req.url()
        if(url===prefix+'/attention'&&req.method()==='POST'){
          const {cmd,rev}=req.postDataJSON()
          if(!['resolve','reopen'].includes(cmd)||rev!==row.rev){errors.push(cmd);return r.abort()}
          actions.push(cmd)
          data.attention.queue=data.attention.unresolved=cmd==='resolve'?[]:[row]
          data.attention.resolved=cmd==='resolve'?[row]:[]
          return r.fulfill({status:204})
        }
        if(req.method()!=='GET'||!url.startsWith(prefix)){errors.push(url);return r.abort()}
        const suffix=url.slice(prefix.length)
        if(!suffix)return r.fulfill({path:path.join(root,'index.html'),contentType:'text/html; charset=utf-8'})
        if(suffix==='/office.png')return r.fulfill({path:path.join(root,'office.png')})
        if(suffix==='/history/'+id){details.push(id);return r.fulfill({json:rec})}
        if(suffix==='/history/'+bad)return r.fulfill({status:404})
        // Retain one legacy response. A current service returns its per-meeting planning band.
        if(width===1180&&suffix==='/data'){
          const entries=data.attention.unresolved
          data.attention.handoff={decisions:entries.length,later:0,verify:0,low:3*entries.length,high:6*entries.length,
            rows:entries.map(item=>({...item,id:'meeting-k',low:3,high:6,bucket:'now',reason:'核对会议汇总并拍板'}))}
        }
        const payload={'/round':live,'/looks':{},'/data':data,
          '/history':[{id,at,needs:true},{id:bad,at:at-1,unavailable:true}]}[suffix]
        if(!payload){errors.push(url);return r.abort()}
        return r.fulfill({json:payload})
      })
      await page.goto(prefix)
      await page.click('#meet')
      await page.waitForSelector('#minutes .brief')
      assert.match(await page.innerText('#room'),/当前议题/)
      await page.click('#showRecords')
      await page.locator('.archiveRow').first().click()
      await page.waitForSelector('.archiveDecision')
      assert.match(await page.innerText('#archive'),/问题一\n问题二/)
      assert.equal(await page.locator('#archive img').count(),0)
      assert.equal(await page.isVisible('#minutes'),false)
      assert.equal(await page.isVisible('#roundStop'),false)
      assert.equal(await page.evaluate(()=>document.getElementById('room').scrollWidth<=document.getElementById('room').clientWidth),true)
      await page.click('#allRecords')
      await page.locator('.archiveRow').last().click()
      await page.getByText(/无法读取指定记录/).waitFor()
      await page.click('#showRecords')
      assert.match(await page.innerText('#room'),/当前议题/)
      await page.click('#leave')
      await page.click('#privacy')
      await page.click('#meet')
      assert.doesNotMatch(await page.innerText('#room'),/当前议题/)
      await page.click('#showRecords')
      await page.locator('.archiveRow').first().click()
      assert.doesNotMatch(await page.innerText('#room'),/之前的议题|问题一/)
      assert.equal(details.length,1)
      await page.click('#leave')
      await page.click('#privacy')
      await page.goto(prefix+'#meeting-'+id)
      await page.waitForSelector('.archiveDecision')
      assert.match(await page.innerText('#room'),/之前的议题/)
      assert.doesNotMatch(await page.innerText('#room'),/当前议题/)
      await page.click('#leave')
      await page.click('#night')
      const handoff=page.locator('#handoffRows')
      assert.match(await page.innerText('#briefing'),width===1180?/粗估 3–6 分钟/:/暂不估时/)
      if(width===1180)assert.match(await handoff.innerText(),/核对会议汇总并拍板/)
      await handoff.getByText('查看这场会').click()
      await page.waitForSelector('.archiveDecision')
      assert.match(await page.innerText('#room'),/之前的议题/)
      await page.click('#leave')
      await handoff.getByText('我已处理').click()
      await handoff.locator('summary').click()
      assert.doesNotMatch(await page.innerText('#briefing'),/粗估 3–6 分钟/)
      await handoff.getByText('重新列入待办').click()
      await handoff.getByText('我已处理').waitFor()
      if(width===1180)assert.match(await page.innerText('#briefing'),/粗估 3–6 分钟/)
      assert.deepEqual(actions,['resolve','reopen'])
      assert.deepEqual(errors,[])
      await page.close()
      console.log('PASS',width,'history, privacy, bad record, direct link, resolve and reopen')
    }
  }finally{await browser.close()}
})()
