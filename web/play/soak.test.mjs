import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'

const {chromium}=createRequire(import.meta.url)('playwright')
const url=new URL('#tutor',process.argv[2] ?? 'http://127.0.0.1:8765/')
const browser=await chromium.launch()
try {
  const page=await browser.newPage({viewport:{width:1530,height:920}})
  page.setDefaultTimeout(10000)
  const cdp=await browser.newBrowserCDPSession()
  // Canvas allocations live outside the JS and WASM heaps.
  async function resident(){
    if(process.platform!=='linux')return 0
    const {processInfo}=await cdp.send('SystemInfo.getProcessInfo')
    return Math.max(...processInfo.filter(p=>p.type==='renderer').map(({id})=>{
      const status=readFileSync(`/proc/${id}/status`,'utf8')
      return Math.ceil(Number(status.match(/VmRSS:\s+(\d+)/)[1])/1024)
    }))
  }
  let workers=0
  page.on('worker',()=>workers++)
  await page.goto(url.href)
  const floor=async n=>page.waitForFunction(n=>document.querySelector('#accessible').textContent.includes('FLOOR '+n),n)
  await floor(1)
  await page.keyboard.type(' wefxxf+4jf>')
  await page.keyboard.press('Enter')
  await floor(2)
  await page.keyboard.press('Space')
  const start=await resident()
  let peak=start
  for(let i=0;i<20;i++){
    // Interleave idle animation, normal input and the map overlay. Waiting
    // for each overlay proves the preceding input reached the editor.
    await page.keyboard.type('hlhlhlhlm')
    await page.waitForFunction(()=>document.querySelector('#accessible').textContent.includes('m close'))
    await page.keyboard.press('m')
    await floor(2)
    await page.waitForTimeout(260)
    peak=Math.max(peak,await resident())
    assert.ok(peak-start<256,`Chromium renderer grew from ${start} to ${peak} MiB`)
  }
  assert.equal(workers,1)
  assert.equal(page.url(),url.href)
  assert(await page.locator('#terminal').isVisible())
  console.log('PASS 200 sustained tutor inputs, one worker',peak?`(renderer ${start} to ${peak} MiB peak)`:'')
}finally{
  await browser.close()
}
