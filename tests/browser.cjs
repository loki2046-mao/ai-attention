// Exercise the actual offline UI without changing the checked-in export.
const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright')
const {pathToFileURL}=require('node:url'),path=require('node:path'),assert=require('node:assert/strict')
const fs=require('node:fs'),os=require('node:os'),{execFileSync}=require('node:child_process')
const source=path.resolve(__dirname,'../ai-attention')
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'yuliang-browser-'))
const sample=path.join(temp,'先点这里.html')
;(async()=>{
let browser
try{
 fs.mkdirSync(path.join(temp,'assets'))
 fs.copyFileSync(path.join(source,'assets/office.png'),path.join(temp,'assets/office.png'))
 execFileSync(process.env.PYTHON||(process.platform==='win32'?'python':'python3'),
   ['-I','-B','-X','utf8','scripts/studio.py','--linked-art','--out',sample],
   {cwd:source,env:{...process.env,HOME:temp,USERPROFILE:temp}})
 browser=await chromium.launch({channel:'chrome',headless:true})
 for(const platform of ['Win32','MacIntel']){
  const p=await browser.newPage()
  const errors=[]
  p.setDefaultTimeout(5000)
  p.on('pageerror',e=>errors.push(String(e)))
  await p.route(/^https?:/,r=>{errors.push('network');return r.abort()})
  await p.addInitScript(x=>{
    Object.defineProperty(navigator,'platform',{value:x})
    Object.defineProperty(navigator,'userAgentData',{value:undefined})
    Object.defineProperty(navigator,'clipboard',{value:{writeText:()=>Promise.reject(Error('denied'))}})
  },platform)
  await p.goto(pathToFileURL(sample).href)
  assert.deepEqual(errors,[])
  await p.click('#studioSolo')
  await p.waitForFunction(()=>document.querySelector('#briefing').textContent.includes('1 件等我拍板'))
  await p.click('#studioMine')
  const python=platform==='Win32'?'py -3 -I -B -X utf8':'python3 -I -B'
  const mustWait=async()=>{
    assert.equal(await p.inputValue('#draftText'),'')
    assert(await p.isDisabled('#studioCopy'))
    assert(await p.isDisabled('#draftSelect'))
    assert(!await p.isChecked('#draftConsent'))
  }
  let n=0,scopes=0
  for(const host of ['codex','cola','antigravity','workbuddy']){
    await p.click('[data-host="'+host+'"]')
    for (const step of ['start','install','save']){
     await p.click('[data-step="'+step+'"]')
     const text=await p.inputValue('#draftText')
     assert(text.length>15)
     assert(!text.includes('--live'))
     if(host==='workbuddy' && step==='install')assert(text.includes('ZIP')||text.includes('上传'))
     else assert(text.includes(python),text)
     if(platform==='Win32')assert(!text.includes('Mac 上重新构建'))
     n++
    }
    await p.click('[data-step="connect"]')
    await mustWait()
    assert(await p.isDisabled('#draftConsent'))
    for(const name of ['Codex','Cola','Antigravity','WorkBuddy','Gemini','Grok Bot']){
      await p.selectOption('#draftSource',name)
      await mustWait()
      await p.check('#draftConsent')
      const text=await p.inputValue('#draftText')
      assert(text.includes(python+' scripts/start.py --live --no-build --only "'+name+'"'),text)
      assert(!text.includes('--restore-sources'))
      assert(text.includes('停下')&&text.includes('持续只读取'))
      assert(await p.isEnabled('#studioCopy'))
      scopes++
    }
    await p.click('#studioCopy')
    await p.waitForFunction(()=>document.querySelector('#draftInfo').textContent.includes('已选中'))
    await p.click('[data-host="'+host+'"]')
    await mustWait()
  }
  await p.click('[data-draft="write"]')
  assert((await p.inputValue('#draftText')).includes('专注 25 分钟'))
  assert((await p.innerText('#focusTime')).includes('25 分钟'))
  await p.fill('#draftTime','181')
  assert(await p.isDisabled('#studioCopy'))
  await p.fill('#draftTime','30')
  assert((await p.inputValue('#draftText')).includes('专注 30 分钟'))
  await p.click('#draftReset')
  assert((await p.innerText('#focusTime')).includes('45 分钟'))
  await p.click('#studioMine')
  await p.click('#focusTime')
  await p.waitForFunction(()=>document.querySelector('#focusTime').textContent.includes('结束专注'))
  await p.click('#focusTime')
  await p.waitForFunction(()=>document.querySelector('#focusTime').textContent.includes('45 分钟'))
  await p.reload()
  await p.click('#studioMine')
  await p.click('[data-step="connect"]')
  await mustWait()
  assert.deepEqual(errors,[])
  console.log(platform,n,'offline instructions,',scopes,'confirmed single-source instructions, presets, focus and consent reset')
  await p.close()
 }
}finally{
 if(browser)await browser.close()
 fs.rmSync(temp,{recursive:true,force:true})
}
})()
