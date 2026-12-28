import fs from 'node:fs'
import assert from 'node:assert/strict'
const bin=fs.readFileSync(process.argv[2]??new URL('../public/neoblood.wasm',import.meta.url))
const decoder=new TextDecoder()
const play = async steps => {
  const read=(p,n)=>decoder.decode(new Uint8Array(memory.buffer,p,n))
  const queue=steps.flatMap(step=>typeof step==='string'?[...step].map(x=>x.codePointAt(0)):step)
  let screen='', rev=0, source='', images=0, count=0, art
  const {instance:{exports:api}}=await WebAssembly.instantiate(bin,{env:{
    nb_directory:()=>1,nb_release(){},nb_reserve:()=>-1,nb_start:()=>-1,nb_stop(){},
    nb_paused:()=>0,nb_now:()=>BigInt(++count)*100000000n,
    nb_next(){
      let cmd=queue.shift()
      while(cmd instanceof RegExp || typeof cmd==='function'){
        if(cmd instanceof RegExp) assert.match(screen,cmd)
        else cmd({screen,source,rev,images,art})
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
    nb_info(p,n,m,d,r){rev=r},
    nb_inspect(p,n){source=read(p,n)}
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
await play([hunt,hunter,'w',hunter,0,hunter,0,0,0,0,hunter,'e',hunter,0,hunter,0,0,0,0,hunter])
for(const i of [0,3]){
  const [rest,start,middle,end]=positions.slice(i,i+4)
  assert(Math.abs(start-rest)<4 && start<middle && middle<end,positions.join(','))
}
await play([edit,':braki\r',/Workflow runs require desktop Neoblood/,'\x1b',/namespace/])
await play([edit,'iXX\x13',/Saved/,'YY\x1b',/XXYYnamespace/,':e!\r',/XXnamespace/,
  ':chat\r',/F1 then c for chat or desktop ACP/,':chat codex\r',/F1 then c for chat or desktop ACP/])
const resize=(cols,rows)=>0x200000+(rows<<8)+cols
await play([edit,'iXX',resize(132,37),/XXnamespace/,({screen})=>assert.equal(screen.split('\n').length,38),
  'YY\x1b',resize(60,23),/XXYYnamespace/,resize(0,0),/XXYYnamespace/,'u',({source})=>assert(source.startsWith('namespace'))])
await play([hunt,/FLOOR 1/,({images})=>assert(images>0),'m',/m close/,'mwefxxf+4jf>\r',/FLOOR 2/,'fWwewf)F(',/TURN 6/,
  edit,'iZZ\x1b:w\r',/Saved/,hunt,/FLOOR 2/,edit,/ZZnamespace/,':e!\r',/ZZnamespace/,
  files,/FILES/,'\x1b',find,0x110012,0x110011,'pulse',/pulse.c/,'\r',/puts/,splits,/VIEW/,commands,/EXTENSIONS/,lesson,/Hello,/]);
await play([drill,'jlkh',/slain/,'\rwwx',/slain/,'\rAsun\x1b',/slain/,'\rddu\x12',/slain/,
  '\r/hex\rndd',/slain/,'\rgccjVjd',/slain/,'\r\x17v\x17l\x17h\x17o',/slain/,
  '\rjgccjddAsun\x1b',/ALL EIGHT SLAIN/]);
await play([review,' fb',/BUFFERS/,0x80000000,({source})=>assert(!source.includes('std.num.min')),'\x1b',
  0x120003,105,65,66,({source})=>assert(source.startsWith('namespace')),
  'i',0x120004,67,97,102,233,({source})=>assert(source.startsWith('Café'))]);
await play([review,0x80000001,({source})=>assert(!source.includes('std.num.min')),
  0x80000000,({source})=>assert(source.includes('std.num.min')),
  'u',({source})=>assert(!source.includes('std.num.min'))]);
console.log('Passed Blood Hunt, eight drills, memory files, finder, splits, guarded review and undo.');
