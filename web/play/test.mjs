import fs from 'node:fs'
import assert from 'node:assert/strict'
const bin=fs.readFileSync(process.argv[2]??new URL('../public/neoblood.wasm',import.meta.url))
const play = async steps => {
  const queue=steps.flatMap(step=>typeof step==='string'?[...step].map(x=>x.codePointAt(0)):step)
  let screen='', rev=0, leaves=0, mode=0, reports=0, dirty=false, images=0, count=0, art
  const {instance:{exports:api}}=await WebAssembly.instantiate(bin,{env:{
    nb_directory:()=>1,nb_release(){},nb_reserve:()=>-1,nb_start:()=>-1,nb_stop(){},
    nb_pty_open:()=>-1, nb_pty_stop(){}, nb_unpin(){},
    nb_paused:()=>0,nb_now:()=>BigInt(++count)*100000000n,
    nb_next(){
      let cmd=queue.shift()
      while(cmd instanceof RegExp || typeof cmd==='function'){
        if(cmd instanceof RegExp) assert.match(screen,cmd)
        else cmd({screen,leaves,mode,reports,dirty,rev,images,art})
        cmd=queue.shift()
      }
      return cmd??-1
    },
    nb_grid(p,n,b,count,caret,cols){
      screen=''
      const cells=new Uint32Array(memory.buffer,p,n*2)
      for(let i=0;i<n;i++){
        screen+=String.fromCodePoint(cells[2*i]||32)
        if(i%cols===cols-1) screen+='\n'
      }
    },
    nb_art(p,n,width){images++; assert(n>10000); art={rgb:new Uint8Array(memory.buffer,p,n),width}},
    nb_glyph(){},
    nb_info(p,n,m,d,r){rev=r; mode=m; dirty=!!d; reports++},
    nb_leave(){leaves++}
  }})
  const {memory}=api
  api.__wasm_call_ctors?.()
  api.nb_play(100,17,1)
  assert.equal(queue.length,0)
}
const hunt=0x110001, drill=0x110002, edit=0x110003, files=0x110004, find=0x110005;
const commands=0x110006, splits=0x110007, lesson=0x110008, review=0x110009;
// Sample the hunter's teal cloak on the real WASM board. Both steps must
// start where the previous pose settled, even after idle animation ticks.
const positions=[]
const hunter=({art:{rgb,width}})=>{
  let sum=0, count=0
  for(let i=0;i<rgb.length;i+=3){
    if(rgb[i]===0x37 && rgb[i+1]===0xdb && rgb[i+2]===0xaa){sum+=i/3%width;count++}
  }
  assert(count>0)
  positions.push(sum/count)
}
await play([hunt,' ',hunter,'w',hunter,0,hunter,0,0,0,0,hunter,'e',hunter,0,hunter,0,0,0,0,hunter])
for(const i of [0,3]){
  const [rest,start,middle,end]=positions.slice(i,i+4)
  assert(Math.abs(start-rest)<4 && start<middle && middle<end,positions.join(','))
}
await play([edit,':braki\r',/review.braki/,'\x1b',/namespace/])
await play([edit,'iXX\x13',/Saved/,'YY\x1b',/XXYYnamespace/,':e!\r',/XXnamespace/])
const resize=(cols,rows)=>0x200000+(rows<<8)+cols
await play([edit,'iXX',resize(132,37),/XXnamespace/,({screen})=>assert.equal(screen.split('\n').length,38),
  'YY\x1b',resize(60,23),/XXYYnamespace/,resize(0,0),/XXYYnamespace/,'u',({screen})=>assert(!screen.includes('XXnamespace'))])
await play([hunt,/FLOOR 1/,({images})=>assert(images>0),' m',/m close/,'mwefxxf+4jf>\r',/FLOOR 2/,' fWwewf)F(',/TURN 6/,
  edit,'iZZ\x1b:w\r',/Saved/,hunt,/FLOOR 2/,edit,/ZZnamespace/,':e!\r',/ZZnamespace/,
  files,/FILES/,'\x1b',find,0x110012,0x110011,'pulse',/pulse.c/,'\r',/puts/,splits,/VIEW/,commands,/EXTENSIONS/,lesson,/Hello,/]);
await play([drill,'jlkh',/slain/,'\rwwx',/slain/,'\rAsun\x1b',/slain/,'\rddu\x12',/slain/,
  '\r/hex\rndd',/slain/,'\rgccjVjd',/slain/,'\r\x17v\x17l\x17h\x17o',/slain/,
  '\rjgccjddAsun\x1b',/ALL EIGHT SLAIN/]);
const resume=0x110000,chat=0x11000a,transcript=0x11000b,notes=0x11000c,run=0x11000d,timeline=0x11000e
const flow=0x11000f,guard=0x110010
const isMode=value=>({mode})=>assert.equal(mode,value)
const exits=value=>({leaves})=>assert.equal(leaves,value)
await play([edit,' afbGemini\r',/BUILDER/,9,/Check the diff/,'\x1b\r',/Plan ready/,resize(156,43),'m',/Deep/,'\x0e\r',/deep/,'f',/High/,'\r','v',/Use agy/,'\x1be',/diagram\[Width guard\]/])
await play([edit,' aG\x1b wf',/WORKFLOW/,'iCheck width\x1b\r',isMode(9),/review.braki/])
await play([guard,/Width guard/,':accept\r',/std.num.min/])
await play([flow,isMode(8),/WORKFLOW/,/agy/,'\r',isMode(9),/review.braki/,...Array(106).fill(0),/10\/10 done/])
await play([review,' fb',/BUFFERS/,'\x1b',0x120003,105,65,66,/namespace/,
  'i',0x120004,67,97,102,233,/Caf.namespace/])
await play([edit,'iXX\x1b:q\r',exits(1),resume,isMode(0),/XXnamespace/,({dirty})=>assert(dirty),
  ':q!\r',exits(2),resume,/XXnamespace/,':wq\r',exits(3),resume,({dirty})=>assert(!dirty),
  ':e!\r',/XXnamespace/,splits,':qa\r',exits(4),resume,/XXnamespace/])
await play([hunt,' q',exits(0),/namespace/,hunt,':q\r',exits(1)])
await play([edit,'\x0c',/ACP PROVIDERS/,'\r',isMode(8),0x120003,88,89,90,/XYZ/,
  '\x1b\r',/Sample reply/,'\x08',isMode(0),' aj',/OPEN CHATS/])
await play([edit,'\x0ccursor',/Cursor Agent/,'\r',isMode(8),/ACP cursor/])
await play([edit,' au',isMode(8),/ACP cursor/,'hello\x1b\r',/Sample reply/])
await play([chat,isMode(8),'hello\x1b\r',/Sample reply/,'\x08',':chat codex\r',isMode(8),
  '\x08',':tasks\r',/namespace/,transcript,/Inspect viewport/,isMode(8)])
await play([notes,isMode(11),/notes/, ' rn ro',isMode(11),/underflow/,'\x1b xg',/:accept/,
  ':accept\r',/std.num.min/,'u',({screen})=>assert(!screen.includes('std.num.min'))])
await play([edit,':extension\r',':accept\r',/std.num.min/,':diff split\r',isMode(11)])
await play([edit,resize(132,37),' af',isMode(9),'r',/review.braki/,({images})=>assert(images>0),
  't',isMode(10),/Snapshot/,'g',isMode(9),'q',isMode(0),timeline,isMode(10),run,isMode(9),
  ...Array(105).fill(0),/10\/10 done/])
await play([edit,':parallel\r',isMode(9),'x',/cancelled/,'e',':braki\r\r',isMode(9)])
// Split orientation follows the available columns, including after review.
await play([notes,isMode(11),resize(63,26),splits,isMode(0),/VIEW   \/   pulse\.c/,
  ' wj',/EDIT   \/   pulse\.c/,resize(126,32),/VIEW .*viewport\.blood .*EDIT .*pulse\.c/])
await play([edit,resize(63,26),':vsplit\r',/VIEW/,':only\r:split\r',resize(126,32),
  ({screen})=>assert(!screen.split('\n')[0].includes('VIEW'))])
await play([edit,' xg','iTEST\x1b:accept\r',/Stale \/ wrong buffer/,/TESTnamespace/])
await play([edit,'\x0c\r/',/SKILLS/,'\r@',/ATTACH FILE/,'\rokay\x1b\r',/Sample reply/,
  ' am',/MODELS/,'\x0e\r',/Deep/, ' ao',/TOOL CALLS/,'\r',/Bound gutter/,
  '\x08 af',isMode(9),'r',/review.braki/,':q\r',exits(1),resume,isMode(0)])
// The first stage has no incoming edges. Once the run fans out, the
// native graph should animate between events with no input or state change.
let initial
await play([run,resize(132,37),...Array(11).fill(0),/3 running/,({art})=>{initial=art.rgb.slice()},0,
  ({art})=>assert(art.rgb.some((byte,i)=>byte!==initial[i]))])
// The accessible text updates on stage transitions, never on every animation tick.
await play([run,({reports})=>assert.equal(reports,1),0,0,0,({reports})=>assert.equal(reports,1),
  ...Array(10).fill(0),/1\/10 done/,({reports})=>assert.equal(reports,2)])
console.log('Passed Blood Hunt, drills, editor, exit/resume, native chat, review and workflow playback.')
