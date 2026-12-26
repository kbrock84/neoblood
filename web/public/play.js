import {assistant} from './guard.js';

const $=selector=>document.querySelector(selector);
const area=$('#next'), panel=$('#playground'), canvas=$('#terminal');
const pad=$('#pad'), status=$('#status'), hint=$('#hint');
const agentTabs=['chat','transcript','review','parallel'];
const scenes={hunt:1,practice:2,edit:3,project:4,find:5,code:6,panes:7,tutor:8};
const descriptions={
  hunt:'Click the game, then move with h j k l. Try 5l then x to kill the bat. Jump with 4w then l and Enter for floor two. Press m for the map, ? for help.',
  practice:'Follow the hints on screen. Start with j l k h then Enter. R retries a drill. Use the Ctrl-W button for window commands.',
  edit:'Press i to type or paste, Esc to return to Normal mode, :w then Enter to save. u undoes. Space f b lists open buffers.',
  project:'Move with j k. Enter opens the file. v opens it in a split. Press / to filter, Esc to leave.',
  find:'Type a filename, use Ctrl-N or Ctrl-P to move, Enter to open. Try Space f g to search saved text.',
  panes:'Ctrl-W then l moves right, Ctrl-W then h moves left. Use the Ctrl-W button if your browser reserves that shortcut. Space w o keeps one pane.',
  code:'Search built-in extensions and press Enter to inspect a choice. Esc returns to editing.',
  tutor:'Move to Hello with 5G, append your name with A, press Esc and undo with u.',
  chat:'Talk to the local width guard. Ask for a fix, review the suggested line and run the sample checks.',
  transcript:'Open or collapse tool output. Editing viewport.blood changes the displayed file.',
  review:'Apply the guard to the current revision. Focus the editor and press u to undo. All edits stay in memory.',
  parallel:'Try the four widths, review and apply the guard, then run again. This simulation evaluates the two sample expressions only.'
};
const local={edit:'Editor',project:'Files',find:'Find',panes:'Splits',code:'Extensions',tutor:'First Cut'};
const actions={'Ctrl-W':23,'Ctrl-R':18,'Ctrl-N':14,'Ctrl-P':16,Enter:13,Esc:27,Space:32,Backspace:127};
let lastNavigation=0;
let worker,queue,guard,scene='hunt',ready=false,visible=false,snapshot=false,watchdog;
const context=canvas.getContext('bitmaprenderer');
const motion=()=>!document.body.classList.contains('paused');
function send(keys){
  if(!queue)return;
  const write=Atomics.load(queue,0), room=queue.length-3;
  if(keys.length+write-Atomics.load(queue,1)>room){status.textContent='Input full · slow down';return}
  keys.forEach((key,i)=>queue[3+(write+i)%room]=key);
  Atomics.store(queue,0,write+keys.length);
  Atomics.notify(queue,0);
  return write+keys.length;
}
function focus(){
  const target=scene==='chat' ? $('#helper input') : canvas;
  target.focus({preventScroll:true});
}
function pause(){
  if(!queue)return;
  const wasPaused=Atomics.exchange(queue,2,document.hidden || !visible || snapshot || !motion() ? 1 : 0);
  // A resume during a redraw must also wake the next blocking wait.
  if(wasPaused && !Atomics.load(queue,2))send([0]);
  else Atomics.notify(queue,0);
}
function choose(name,active=true,navigate=true){
  scene=name;
  const extra=Boolean(local[name]);
  area.classList.toggle('local',extra);
  for(const b of area.querySelectorAll('.switch button')) b.setAttribute('aria-pressed',String((b.dataset.id||b.dataset.scene)===(name==='tutor'||name==='code'?'edit':name)));
  const agent=agentTabs.includes(name);
  guard.show(agent?name:null);
  hint.textContent=descriptions[name];
  pad.replaceChildren();
  const keys=name==='hunt' ? 'h j k l 5 x 4 w m ? Enter Esc' :
    name==='practice' ? 'h j k l w x A s u n d Esc Enter R Ctrl-R Ctrl-W' :
    'Esc Space h j k l i u Enter Ctrl-W Ctrl-N Ctrl-P';
  for(const label of keys.split(' ')){
    const key=document.createElement('button');
    key.textContent=label;
    key.onclick=()=>{send([actions[label]??label.codePointAt(0)]);canvas.focus({preventScroll:true})};
    pad.append(key);
  }
  $('#capture').hidden=extra;
  toggleShot(false);
  if(navigate){
    if(!worker)start();
    lastNavigation=send([0x110000+(agent?9:scenes[name])]);
  }
  if(active)focus();
}
function open(name){
  const button=area.querySelector('[data-id="'+name+'"]');
  if(button)button.click();
  else choose(name);
}
function toggleShot(value){
  snapshot=value;
  area.classList.toggle('playing',!value);
  panel.classList.toggle('still',value);
  $('#capture').textContent=value?'Resume':'Screenshot';
  pause();
}
function failure(reason){
  clearTimeout(watchdog);
  worker?.terminate();
  queue=null;worker=null;ready=false;
  area.classList.remove('playing','local');
  panel.classList.add('still');
  status.textContent='Playground unavailable · see desktop examples below';
  $('#reset').textContent='Retry';
  $('#capture').hidden=true;
  if(document.fullscreenElement===panel)document.exitFullscreen();
  console.warn('Neoblood playground',reason);
}
function start(){
  const cols=innerWidth<700?72:100;
  const width=cols*16,height=24*32;
  canvas.width=width;canvas.height=height;
  queue=new Int32Array(new SharedArrayBuffer(4096*4));
  worker=new Worker('/terminal.js');
  watchdog=setTimeout(()=>failure('Timed out'),20000);
  worker.onerror=event=>failure(event.message);
  worker.onmessage=({data})=>{
    if(data.error){failure(data.error);return}
    if(data.bitmap){
      context.transferFromImageBitmap(data.bitmap);
      if(!ready){
        clearTimeout(watchdog);ready=true;
        $('#reset').textContent='Reset';
        toggleShot(snapshot);
      }
      return;
    }
    $('#accessible').textContent=data.report;
    const mode=['Normal','Blood Hunt','Practice','Insert','Command','Files','Find','Menu'][data.mode];
    status.textContent=(data.file || mode)+(data.file?'  /  '+mode:'')+(data.dirty?'  [+]':'');
    guard.update(data);
    if(data.read<lastNavigation)return;
    // Keyboard commands can switch buffers without a click on the example bar.
    const actual=['','hunt','practice'][data.mode];
    if(actual && actual!==scene){
      show(area.querySelector('[data-id="'+actual+'"]'));
      choose(actual,false,false);
    }else if(!actual && data.mode!==7 && (scene==='hunt'||scene==='practice')){
      choose('edit',false,false);
    }else if(data.mode===5 && scene!=='project'){
      choose('project',false,false);
    }else if(data.mode===6 && scene!=='find'){
      choose('find',false,false);
    }else if((scene==='project'||scene==='find') && data.mode<5){
      choose('edit',false,false);
    }
  };
  const display=new OffscreenCanvas(width,height);
  worker.postMessage({canvas:display,buffer:queue.buffer,cols,seed:crypto.getRandomValues(new Uint32Array(1))[0],motion:true},[display]);
  pause();
}

function init(){
  const button=(label,id)=>{
    const b=document.createElement('button');
    b.dataset.scene=id;b.textContent=label;
    b.onclick=()=>choose(id);
    return b;
  };
  area.querySelector('[data-id="practice"]').after(...Object.entries(local).slice(0,4).map(([id,label])=>button(label,id)));
  panel.hidden=false;
  area.classList.add('playing');
  guard=assistant($('#helper'),send,open);
  area.addEventListener('click',e=>{
    const b=e.target.closest('[data-id]');
    if(b)choose(b.dataset.id);
  });
  for(const link of document.querySelectorAll('[href="#tutor"]'))link.addEventListener('click',()=>choose('hunt'));
  window.addEventListener('hashchange',()=>{if(location.hash==='#tutor')choose('hunt')});
  const jump=document.createElement('button');
  jump.className='jump';jump.textContent='Try in the playground ↑';
  jump.onclick=()=>{
    const key=$('#inside [aria-pressed="true"]').dataset.id;
    open(({agent:'chat',workbench:'parallel'})[key]||key);
    area.scrollIntoView({block:'start'});
  };
  $('#inside figure').after(jump);
  canvas.onpointerdown=()=>canvas.focus({preventScroll:true});
  canvas.onkeydown=e=>{
    if(e.isComposing || e.altKey || e.metaKey || e.key==='Tab')return;
    const arrows={ArrowUp:0x110011,ArrowDown:0x110012,ArrowLeft:0x110013,ArrowRight:0x110014};
    let k=actions[e.key]??({Escape:27})[e.key]??arrows[e.key];
    if(e.ctrlKey){
      if(!/^[bdfhnpruw]$/i.test(e.key))return;
      k=e.key.toLowerCase().charCodeAt(0)-96;
    }else if([...e.key].length===1) k=e.key.codePointAt(0);
    if(k==null)return;
    e.preventDefault();
    send([k]);
  };
  $('#capture').onclick=()=>{toggleShot(!snapshot);if(!snapshot)focus()};
  $('#expand').hidden=!document.fullscreenEnabled;
  $('#expand').onclick=async()=>{
    if(document.fullscreenElement)await document.exitFullscreen();
    else{toggleShot(false);await panel.requestFullscreen();focus()}
  };
  document.addEventListener('fullscreenchange',()=>{$('#expand').textContent=document.fullscreenElement?'Exit':'Expand'});
  $('#reset').onclick=()=>{
    if(ready && !window.confirm('Reset this session? The run, chats and all in-memory edits will be lost.'))return;
    clearTimeout(watchdog);worker?.terminate();worker=null;ready=false;
    status.textContent='Restarting…';
    guard.reset();
    choose(scene);
  };
  const keys=$('#touch');
  function paste(event){
    event.preventDefault();
    const value=event.clipboardData?.getData('text/plain')?.replace(/\r\n?/g,'\n');
    if(!value)return;
    if(value.length>4092){status.textContent='Paste up to 4092 characters at a time';return}
    const chars=Array.from(value,c=>c.codePointAt(0));
    send([0x120000+chars.length,...chars]);
  }
  canvas.onpaste=keys.onpaste=paste;
  keys.oninput=e=>{
    if(e.isComposing)return;
    send([...keys.value].map(s=>s.codePointAt(0)));
    keys.value='';
  };
  keys.onkeydown=e=>{
    if(e.key==='Enter'||e.key==='Backspace'){
      e.preventDefault();
      send([actions[e.key]]);
    }
  };
  document.addEventListener('visibilitychange',pause);
  $('#motion').addEventListener('click',pause);
  new IntersectionObserver(([entry])=>{
    visible=entry.isIntersecting;
    if(visible && !worker && !panel.classList.contains('still'))choose(scene,false);
    pause();
  }).observe(panel);
}

if(crossOriginIsolated && context && window.OffscreenCanvas && window.Worker) init();
else {
  hint.textContent='Live play needs a recent browser in a standalone tab. The desktop walkthroughs are available below.';
  panel.hidden=false;panel.classList.add('unsupported');
}
