import {renderer} from './paint.js';
import {assistant} from './guard.js';

const $=selector=>document.querySelector(selector);
const area=$('#next'), panel=$('#playground'), canvas=$('#terminal');
const pad=$('#pad'), status=$('#status'), hint=$('#hint');
const agentViews=['chat','transcript','review','parallel'];
const scenes={hunt:1,practice:2,edit:3,project:4,find:5,code:6,panes:7,tutor:8};
const descriptions={
  hunt:'Read the stone. Jump along your row with w, b and e. Press f or F to light letters on the right or left. Try w e fx x, then f+ to take a flask. Drink with p. Descend with 4j f> Enter. On floor 2, try fW then w e w f) F(.',
  practice:'Follow the hints on screen. Start with j l k h then Enter. R retries a drill. Use the Ctrl-W button for window commands.',
  edit:'Press i to type or paste, Ctrl-S to save or Esc then :w and Enter. u undoes. Space f b lists open buffers.',
  project:'Move with j k. Enter opens the file. v opens it in a split. Press / to filter, Esc to leave.',
  find:'Type a filename, use Ctrl-N or Ctrl-P to move, Enter to open. Try Space f g to search saved text.',
  panes:'Press Space w l to move right or Space w h to move left. Space w o keeps one pane. The Ctrl-W button also works when your browser reserves the shortcut.',
  code:'Search built-in extensions and press Enter to inspect a choice. Esc returns to editing.',
  tutor:'Move to Hello with 5G, append your name with A, press Esc and undo with u.',
  chat:'Talk to the local width guard. Ask for a fix, review the suggested line and run the sample checks.',
  transcript:'Open or collapse tool output. Editing viewport.blood changes the displayed file.',
  review:'Apply the guard to the current revision. Focus the editor and press u to undo. All edits stay in memory.',
  parallel:'Try the four widths, review and apply the guard, then run again. This simulation evaluates the two sample expressions only.'
};

const actions={'Ctrl-W':23,'Ctrl-R':18,'Ctrl-N':14,'Ctrl-P':16,Enter:13,Esc:27,Space:32,Backspace:127};
let lastNavigation=0;
let worker,queue,guard,scene='edit',ready=false,visible=false,watchdog;
const guide=$('#guide'), launcher=$('#launcher'), menu=$('#menu');
const choices=[...launcher.querySelectorAll('[data-scene]')];
let previousFocus, lastSize;
const paint=renderer(canvas);
const huntMotion=$('#hunt-motion');
let animateHunt=true;
const motion=()=>scene==='hunt' ? animateHunt : !document.body.classList.contains('paused');
function send(keys){
  if(!queue)return;
  const write=Atomics.load(queue,0), room=queue.length-4;
  if(keys.length+write-Atomics.load(queue,1)>room){status.textContent='Input full · slow down';return}
  keys.forEach((key,i)=>queue[4+(write+i)%room]=key);
  Atomics.store(queue,0,write+keys.length);
  Atomics.notify(queue,0);
  return write+keys.length;
}
function focus(){
  const target=scene==='chat' ? $('#helper input') : canvas;
  target.focus({preventScroll:true});
}
function pause(){
  huntMotion.hidden=scene!=='hunt' || !launcher.hidden || !queue;
  huntMotion.textContent=animateHunt?'Pause motion':'Play motion';
  if(!queue)return;
  const wasPaused=Atomics.exchange(queue,2,document.hidden || !visible || !launcher.hidden || !motion() ? 1 : 0);
  // A resume during a redraw must also wake the next blocking wait.
  if(wasPaused && !Atomics.load(queue,2))send([0]);
  else Atomics.notify(queue,0);
}
function setGuide(open){
  guide.hidden=!open;
  $('#keys').setAttribute('aria-expanded',String(open));
}
function choose(name,active=true,navigate=true){
  scene=name;
  panel.dataset.scene=name;
  const agent=agentViews.includes(name);
  if(agent && innerHeight<540)setGuide(false);
  guard.show(agent?name:null);
  hint.textContent=descriptions[name];
  pad.replaceChildren();
  const keys=name==='hunt' ? 'h j k l w b e f F x + p 4 > m ? Enter Esc' :
    name==='practice' ? 'h j k l w x A s u n d Esc Enter R Ctrl-R Ctrl-W' :
    'Esc Space h j k l i u Enter Ctrl-W Ctrl-N Ctrl-P';
  for(const label of keys.split(' ')){
    const key=document.createElement('button');
    key.textContent=label;
    key.onclick=()=>{send([actions[label]??label.codePointAt(0)]);canvas.focus({preventScroll:true})};
    pad.append(key);
  }

  if(navigate){
    if(!worker)start();
    lastNavigation=send([0x110000+(agent?9:scenes[name])]);
  }
  pause();
  if(active)focus();
}
function fit(){
  if(!visible || !queue || !canvas.clientWidth || !canvas.clientHeight)return;
  // Ask the editor for more rows and columns instead of stretching its pixels.
  const cols=Math.max(60,Math.min(210,Math.floor(canvas.clientWidth/9)));
  const rows=Math.max(23,Math.min(80,Math.floor(canvas.clientHeight*cols/(2*canvas.clientWidth))));
  const size=0x200000+rows*256+cols;
  if(size!==lastSize && send([size]))lastSize=size;
}
function setOpen(on){
  if(on===visible)return;
  visible=on;
  if(on)previousFocus=document.activeElement;
  area.classList.toggle('playing',on);
  panel.hidden=!on;
  for(const node of document.querySelectorAll('main>section:not(#next),footer'))node.inert=on;
  if(!on){
    if(document.fullscreenElement)document.exitFullscreen();
    previousFocus?.focus({preventScroll:true});
  }
  pause();
}
function setMenu(show){
  launcher.hidden=!show;
  panel.classList.toggle('choosing',show);
  menu.setAttribute('aria-expanded',String(show));
  menu.hidden=show && !worker;
  menu.textContent=show?'Resume':'F1 Menu';
  pause();
  if(show){
    const selected=choices.find(b=>b.dataset.scene===scene) || choices[0];
    selected.focus();
  }
}
function splash(){
  panel.classList.remove('still');
  setOpen(true);
  if(!worker)status.textContent='Blood WASM';
  setMenu(true);
}
function resume(){
  if(!worker)return;
  setMenu(false);
  fit();
  focus();
}
function open(name){
  panel.classList.remove('still');
  setOpen(true);
  setMenu(false);
  choose(name);
  fit();
}
function route(){
  if(location.hash==='#editor')splash();
  else if(location.hash==='#tutor')open('hunt');
  else if(location.hash==='#checks')open('parallel');
  else setOpen(false);
}
function failure(reason){
  clearTimeout(watchdog);
  worker?.terminate();
  queue=null;worker=null;ready=false;
  setMenu(false);
  panel.classList.add('still');
  status.textContent='Session interrupted. Retry to start fresh.';
  $('#reset').textContent='Retry';
  if(visible)$('#reset').focus();
  console.warn('Neoblood playground',reason);
}
function start(){
  lastSize=0;
  status.textContent='Loading Blood WASM…';
  const cols=100;
  const width=cols*16,height=24*32;
  canvas.width=width;canvas.height=height;
  queue=new Int32Array(new SharedArrayBuffer((4096+4)*4));
  worker=new Worker('/terminal.js');
  watchdog=setTimeout(()=>failure('Timed out'),20000);
  worker.onerror=event=>{if(event.target===worker)failure(event.message)};
  worker.onmessage=({target,data:{frame,info,read,error}})=>{
    if(target!==worker)return;
    if(error){failure(error);return}
    let report;
    try { report=paint(frame,info) }
    catch(error){failure(error);return}
    Atomics.store(queue,3,0);
    Atomics.notify(queue,3);
    if(!ready){
      clearTimeout(watchdog);ready=true;
      $('#reset').textContent='Reset';
      fit();
    }
    if(!info)return;
    $('#accessible').textContent=report;
    const data={...info,read};
    const mode=['Normal','Blood Hunt','Practice','Insert','Command','Files','Find','Menu'][data.mode];
    status.textContent=(data.file || mode)+(data.file?'  /  '+mode:'')+(data.dirty?'  [+]':'');
    guard.update(data);
    if(data.read<lastNavigation)return;
    // Keyboard commands can switch buffers without opening the launcher.
    const actual=['','hunt','practice'][data.mode];
    if(actual && actual!==scene){
      choose(actual,false,false);
    }else if(!actual && data.mode!==7 && (scene==='hunt'||scene==='practice')){
      choose('edit',false,false);
    }else if(data.mode===5 && scene!=='project'){
      choose('project',false,false);
    }else if(data.mode===6 && scene!=='find'){
      choose('find',false,false);
    }else if(['project','find','edit','panes'].includes(scene) && data.mode<5){
      const view=data.split?'panes':'edit';
      if(scene!==view)choose(view,false,false);
    }
  };
  worker.postMessage({buffer:queue.buffer,cols,seed:crypto.getRandomValues(new Uint32Array(1))[0],motion:true});
  pause();
}

function init(){
  guard=assistant($('#helper'),send,open);
  menu.onclick=()=>launcher.hidden?splash():resume();
  // The game's clock is independent of decorative motion on the site.
  huntMotion.onclick=()=>{animateHunt=!animateHunt;pause();focus()};
  for(const b of choices){
    b.onclick=()=>open(b.dataset.scene);
    b.setAttribute('aria-keyshortcuts',b.querySelector('kbd').textContent);
  }
  area.addEventListener('keydown',e=>{
    if(e.isComposing || e.altKey || e.ctrlKey || e.metaKey)return;
    if(e.key==='F1' && !menu.hidden){
      e.preventDefault();
      if(!e.repeat)menu.click();
      return;
    }
    if(launcher.hidden)return;
    const key=e.key.toLowerCase();
    const b=choices.find(item=>item.getAttribute('aria-keyshortcuts')===key);
    if(b){e.preventDefault();b.click();return}
    if(key==='escape'){e.preventDefault();resume();return}
    const direction={j:1,k:-1,arrowup:-1,arrowdown:1}[key];
    if(direction){
      e.preventDefault();
      const count=choices.length;
      choices[(choices.indexOf(document.activeElement)+direction+count)%count].focus();
    }
  });
  window.addEventListener('hashchange',route);
  const jump=$('.jump');
  jump.hidden=false;
  jump.onclick=()=>{
    const id=$('#inside [aria-pressed="true"]').dataset.id;
    open(id==='timeline'?'parallel':id);
  };
  canvas.onpointerdown=()=>canvas.focus({preventScroll:true});
  canvas.onkeydown=e=>{
    if(e.isComposing || e.altKey || e.metaKey || e.key==='Tab')return;
    const arrows={ArrowUp:0x110011,ArrowDown:0x110012,ArrowLeft:0x110013,ArrowRight:0x110014};
    let k=actions[e.key]??({Escape:27})[e.key]??arrows[e.key];
    if(e.ctrlKey){
      if(!/^[bdfhnprsuw]$/i.test(e.key))return;
      k=e.key.toLowerCase().charCodeAt(0)-96;
    }else if([...e.key].length===1) k=e.key.codePointAt(0);
    if(k==null)return;
    e.preventDefault();
    send([k]);
  };
  $('#capture').onclick=()=>{
    if(location.hash==='#checks'){
      history.replaceState(null,'','#agents');
      $('#agents').scrollIntoView();
    }
    else if(location.hash==='#editor'||location.hash==='#tutor')history.replaceState(null,'',location.pathname+location.search);
    setOpen(false);
  };
  $('#keys').onclick=()=>{
    setGuide(guide.hidden);
    canvas.focus({preventScroll:true});
  };
  $('#expand').hidden=!document.fullscreenEnabled;
  $('#expand').onclick=async()=>{
    if(document.fullscreenElement)await document.exitFullscreen();
    else{await area.requestFullscreen();if(launcher.hidden)focus()}
  };
  document.addEventListener('fullscreenchange',()=>{$('#expand').textContent=document.fullscreenElement?'Exit full screen':'Full screen'});
  $('#reset').onclick=()=>{
    if(ready && !window.confirm('Reset this session? The run, chats and all in-memory edits will be lost.'))return;
    clearTimeout(watchdog);worker?.terminate();worker=null;ready=false;
    status.textContent='Restarting…';
    guard.reset();
    open(scene);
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
  new ResizeObserver(fit).observe(canvas);
  route();
}

if(crossOriginIsolated && window.Worker) init();
else {
  for(const link of document.querySelectorAll('[href="#editor"]'))link.href='#inside';
  const fallback=$('.try-agent');
  fallback.href='/parallel.png';
  fallback.textContent='View desktop graph ↗';
  if(location.hash==='#checks')$('#agents').scrollIntoView();
  for(const link of document.querySelectorAll('[href="#tutor"]'))link.href='/hunt.png';
  if(location.hash==='#editor'||location.hash==='#tutor')$('#inside').scrollIntoView();
  guide.hidden=false;
  hint.textContent='The editor needs a recent browser in a standalone tab. Desktop walkthroughs are available below.';
  panel.hidden=false;panel.classList.add('unsupported');
}
