const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright')
const {pathToFileURL}=require('node:url'),path=require('node:path'),assert=require('node:assert/strict')
;(async()=>{
const browser=await chromium.launch({channel:'chrome',headless:true})
try{
for(const platform of ['Win32','MacIntel']){
 const p=await browser.newPage()
 const errors=[]
 p.on('pageerror',e=>errors.push(String(e)))
 await p.route(/^https?:/,r=>{errors.push('network');return r.abort()})
 await p.addInitScript(x=>{Object.defineProperty(navigator,'platform',{value:x});Object.defineProperty(navigator,'userAgentData',{value:undefined})},platform)
 await p.goto(pathToFileURL(path.resolve('ai-attention/先点这里.html')).href)
 await p.click('#studioMine',{timeout:3500})
 let n=0
 for(const host of ['codex','cola','antigravity','workbuddy']){
   await p.click('[data-host="'+host+'"]')
   for (const step of ['start','install','save']){
    await p.click('[data-step="'+step+'"]')
    const text=await p.inputValue('#draftText')
    assert(text.length>15)
    if(host==='workbuddy' && step==='install')assert(text.includes('ZIP')||text.includes('上传'))
    else assert(text.includes(platform==='Win32'?'py -3 -I -B -X utf8':'python3 -I -B'),text)
    if(platform==='Win32')assert(!text.includes('Mac 上重新构建'))
    n++
   }
 }
 assert.deepEqual(errors,[])
 console.log(platform,n,'instruction checks')
 await p.close()
}
}finally{await browser.close()}
})()
