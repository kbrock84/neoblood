// Capture our actual wordmark and pixel scene without page controls.
import {createRequire} from 'node:module'
import {fileURLToPath} from 'node:url'
import {readFile} from 'node:fs/promises'
const {chromium}=createRequire(import.meta.url)('playwright')
const asset=name=>fileURLToPath(new URL('../public/'+name,import.meta.url))
const svg=async name=>'data:image/svg+xml;base64,'+(await readFile(asset(name))).toString('base64')
const mark=await svg('mark.svg')
const browser=await chromium.launch()
try {
  const page=await browser.newPage({viewport:{width:1200,height:630}})
  await page.setContent(`<style>
    body{margin:0;color:#f5ece4;background:#050405;font-family:"Liberation Mono",monospace}
    canvas{position:absolute;width:100%;height:100%;object-fit:cover;image-rendering:pixelated}
    main{position:absolute;top:115px;left:70px;width:600px}
    header{display:flex;align-items:center;gap:14px;font-size:19px;letter-spacing:2px}
    .word{display:block;margin:33px 0 0 -8px;width:100%}
    .cut{margin:-2px 0 47px -15px;background:#ff1434;width:600px;height:7px;
      transform:rotate(-1.2deg) skew(-22deg);box-shadow:14px -6px 0 -3px #ff1434,-19px 6px 0 -3px #ff1434}
    .cut:after{content:"";position:absolute;top:4px;left:80%;width:4px;height:22px;background:#ff1434;
      border-radius:0 0 6px 6px;transform:skew(21deg);box-shadow:12px -8px #ff1434,-330px -4px #ff1434}
    p{font:bold 38px/1.18 "Liberation Sans",Arial,sans-serif;letter-spacing:-1.3px;margin:0}
    b{color:#ff2945}
  </style>
  <canvas id="valley" width="960" height="600"></canvas>
  <main><header><img width="28" src="${mark}">neoblood.dev</header>
    <img class="word" src="${await svg('name.svg')}"><div class="cut"></div>
    <p>Modal editing<b>.</b><br>Parallel agents<b>.</b></p>
  </main>`)
  await page.addScriptTag({path:asset('valley.js')})
  await page.screenshot({path:asset('cover.png')})
  await page.setContent(`<style>body{margin:0;background:#090407;display:grid;height:100vh;place-items:center}img{height:78vh}</style><img src="${mark}">`)
  for(const width of [180,32]){
    await page.setViewportSize({width,height:width})
    await page.screenshot({path:asset(width===180?'apple-touch-icon.png':'favicon.png')})
  }
} finally {await browser.close()}
