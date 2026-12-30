import {renderer} from './paint.js';

const $=selector=>document.querySelector(selector);
const area=$('#next'), panel=$('#playground'), canvas=$('#terminal');
const pad=$('#pad'), status=$('#status'), hint=$('#hint'), guide=$('#guide');
const huntMotion=$('#hunt-motion'), touch=$('#touch');
const paint=renderer(canvas);
const intro=$('#first-cut');

// Entry points are only for links from the site. All subsequent navigation,
// including quit, is decided by the editor in the worker.
const entry={edit:0,hunt:1,practice:2,project:4,find:5,code:6,panes:7,
  chat:10,transcript:11,review:12,parallel:13,timeline:14,flow:15,guard:16};
const modes=['Normal','Blood Hunt','Practice','Insert','Command','Files','Find','Picker',
  'Chat','Workflow','Timeline','Review','Visual','Builder'];
const hints={
  edit:'Press i to type or paste. Esc returns to Normal. Use :w to save, u to undo and :q to return to the site. Press Space for commands, Space e for files, Space ff to find, Space aj for chats, Space af for agents or Space t for Blood Hunt.',
  hunt:'Press Space to start the floor. Jump along your row with w, b and e. Press f or F to light letters. Try w e fx x, then f+ for a flask. Drink with p. Descend with 4j f> Enter. Press ? for help or q to leave the dungeon.',
  practice:'Follow the hints on screen. Start with j l k h then Enter. R retries a drill. Use the Ctrl-W button for window commands.',
  project:'Move with j and k. Enter opens the file. v opens it in a split. Press / to filter, Esc to leave.',
  find:'Type a filename. Ctrl-N and Ctrl-P move the selection. Enter opens it. Try Space fg to search saved text.',
  panes:'Space wh and wl move left and right. Space wj and wk move down and up. Space wo keeps one pane. Use the Ctrl-W button if the browser reserves that shortcut.',
  chat:'Type a message in Insert. Esc returns to Normal. Enter sends in Normal. In Normal, Space wf toggles workflow mode. Send to watch the viewport checks run. Ctrl-H returns to the file. Agents and runs are simulated locally.',
  parallel:'Press r to run the sample or b to design a plan. In an empty builder, Tab fills a prompt. Esc then Enter sends it. Try m for models, f for effort and v for step settings. This tab always simulates the width checks.',
  review:'Inspect the proposed change before applying it. Use u in the editor to undo.'
};
const actions={Tab:9,'Ctrl-G':7,'Ctrl-O':15,'Ctrl-W':23,'Ctrl-V':22,'Ctrl-R':18,'Ctrl-N':14,'Ctrl-P':16,'Ctrl-H':8,'Ctrl-L':12,Enter:13,Esc:27,Space:32,Backspace:127};
let worker,queue,ready=false,visible=false,watchdog,previousFocus,lastSize;
let destination='edit', view, example=false, animateHunt=true;

function send(keys){
  if(!queue)return;
  if(keys[0] && keys[0]<0x200000 && keys[0]!==0x110000)intro.hidden=true;
  const write=Atomics.load(queue,0), room=queue.length-4;
  if(keys.length+write-Atomics.load(queue,1)>room){status.textContent='Input full · slow down';return}
  keys.forEach((key,i)=>queue[4+(write+i)%room]=key);
  Atomics.store(queue,0,write+keys.length);
  Atomics.notify(queue,0);
  return true;
}
function focus(){canvas.focus({preventScroll:true})}
function pause(){
  huntMotion.hidden=view!=='hunt' || !queue;
  huntMotion.textContent=animateHunt?'Pause motion':'Play motion';
  if(!queue)return;
  // Pausing the landing page must never block workflow updates in the editor.
  const animate=view!=='hunt' || animateHunt;
  const wasPaused=Atomics.exchange(queue,2,document.hidden || !visible || !animate ? 1 : 0);
  // A resume during a redraw must also wake the next blocking wait.
  if(wasPaused && !Atomics.load(queue,2))send([0]);
  else Atomics.notify(queue,0);
}
function guideFor(info){
  const next=({1:'hunt',2:'practice',5:'project',6:'find',8:'chat',9:'parallel',10:'parallel',11:'review',13:'parallel'})[info.mode]
    || (info.split?'panes':'edit');
  example=info.mode===13;
  $('#shortcuts').hidden=info.mode!==0;
  $('#simulated').hidden=![8,9,10,11,13].includes(info.mode);
  if(view===next)return;
  view=next;
  panel.dataset.view=view;
  hint.textContent=hints[view];
  pad.replaceChildren();
  const keys=view==='hunt' ? 'Space h j k l w b e f F x + p 4 > m ? Enter q Esc' :
    view==='parallel' ? 'Esc Space b Tab Enter i m f v r g t Ctrl-G Ctrl-H Ctrl-O Ctrl-L' :
    view==='practice' ? 'h j k l w x A s u n d Esc Enter R Ctrl-R Ctrl-W' :
    'Esc Space : h j k l i u Enter Ctrl-G Ctrl-V Ctrl-W Ctrl-N Ctrl-P Ctrl-H Ctrl-L';
  for(const label of keys.split(' ')){
    const key=document.createElement('button');
    key.textContent=label;
    key.onclick=()=>{send([actions[label]??label.codePointAt(0)]);focus()};
    pad.append(key);
  }
  pause();
}
function fit(){
  if(!visible || !queue || !canvas.clientWidth || !canvas.clientHeight)return;
  const cols=Math.max(60,Math.min(210,Math.floor(canvas.clientWidth/9)));
  const rows=Math.max(23,Math.min(80,Math.floor(canvas.clientHeight*cols/(2*canvas.clientWidth))));
  const pitch=Math.min(32,Math.ceil(canvas.clientWidth*devicePixelRatio/cols));
  const size=0x200000+pitch*65536+rows*256+cols;
  // Even if the grid is unchanged, zoom and monitor changes need a new raster.
  if(send([size===lastSize ? 0 : size]))lastSize=size;
}
function watchDensity(){
  matchMedia(`(resolution: ${devicePixelRatio}dppx)`).addEventListener('change',()=>{
    watchDensity();
    fit();
  },{once:true});
}
function setOpen(on){
  if(on===visible)return;
  visible=on;
  if(on)previousFocus=document.activeElement;
  area.classList.toggle('playing',on);
  panel.hidden=!on;
  if(!on)intro.hidden=true;
  for(const node of document.querySelectorAll('main>section:not(#next),footer'))node.inert=on;
  if(!on){
    if(document.fullscreenElement)document.exitFullscreen();
    previousFocus?.focus({preventScroll:true});
  }
  pause();
}
function leave(home){
  const hash=location.hash;
  setOpen(false);
  if(home || ['#editor','#tutor','#checks'].includes(hash)){
    const target=!home && hash==='#checks' ? '#agents' : '';
    history.replaceState(null,'',location.pathname+location.search+target);
    if(target)$('#agents').scrollIntoView();
  }
  if(home){
    $('.primary').focus({preventScroll:true});
    window.scrollTo(0,0);
  }
}
function open(name){
  destination=name;
  panel.classList.remove('still');
  setOpen(true);
  if(!worker)start();
  fit();
  send([0x110000+entry[name]]);
  focus();
}
function route(){
  if(location.hash==='#editor')open('edit');
  else if(location.hash==='#tutor')open('hunt');
  else if(location.hash==='#checks')open('parallel');
  else setOpen(false);
}
function failure(reason){
  clearTimeout(watchdog);
  worker?.terminate();
  queue=null;worker=null;ready=false;
  panel.classList.add('still');
  status.textContent='Session interrupted. Retry to start fresh.';
  $('#reset').textContent='Retry';
  if(visible)$('#reset').focus();
  console.warn('Neoblood editor',reason);
}
function start(){
  view=null;example=false;lastSize=0;
  intro.hidden=destination!=='edit';
  $('#shortcuts').hidden=true;
  status.textContent='Loading Blood WASM…';
  const cols=100;
  queue=new Int32Array(new SharedArrayBuffer((4096+4)*4));
  worker=new Worker('/terminal.js');
  watchdog=setTimeout(()=>failure('Timed out'),20000);
  worker.onerror=event=>{if(event.target===worker)failure(event.message)};
  worker.onmessage=({target,data:{frame,info,error,quit}})=>{
    if(target!==worker)return;
    if(error){failure(error);return}
    if(quit){if(visible)leave(true);return}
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
    const mode=modes[info.mode];
    status.textContent=(info.file?info.file+'  /  ':'')+mode+(info.dirty?'  [+]':'');
    guideFor(info);
  };
  worker.postMessage({buffer:queue.buffer,cols,seed:crypto.getRandomValues(new Uint32Array(1))[0],motion:true});
  pause();
}

function init(){
  huntMotion.onclick=()=>{animateHunt=!animateHunt;pause();focus()};
  window.addEventListener('hashchange',route);
  const jump=$('.jump');
  jump.hidden=false;
  jump.onclick=()=>open($('#inside [aria-pressed="true"]').dataset.id);
  canvas.onpointerdown=()=>{intro.hidden=true;focus()};
  $('#dismiss').onclick=()=>{intro.hidden=true;focus()};
  for(const button of panel.querySelectorAll('[data-go]')){
    button.onclick=()=>{
      send([0x110000+entry[button.dataset.go]]);
      focus();
    };
  }
  canvas.onkeydown=e=>{
    if(e.isComposing || e.altKey || e.metaKey)return;
    // Tab inserts the advertised example only in an empty builder.
    // Shift-Tab always leaves the terminal.
    if(e.key==='Tab'){
      if(example && !e.shiftKey && !e.ctrlKey){e.preventDefault();send([9])}
      return;
    }
    const arrows={ArrowUp:0x110011,ArrowDown:0x110012,ArrowLeft:0x110013,ArrowRight:0x110014};
    if((view==='chat'||view==='parallel') && !e.ctrlKey){arrows.PageUp=0x110015;arrows.PageDown=0x110016}
    let k=actions[e.key]??({Escape:27})[e.key]??arrows[e.key];
    if(e.ctrlKey){
      if(e.key==='[') k=27;
      else if((view==='chat' && /^g$/i.test(e.key)) || (view==='parallel' && /^[ago]$/i.test(e.key))) k=e.key.toLowerCase().charCodeAt(0)-96;
      else if(/^[bdfhlnprsuw]$/i.test(e.key)) k=e.key.toLowerCase().charCodeAt(0)-96;
      else return;
    }else if([...e.key].length===1) k=e.key.codePointAt(0);
    if(k==null)return;
    e.preventDefault();
    send([k]);
  };
  $('#capture').onclick=()=>leave(false);
  $('#keys').onclick=()=>{
    intro.hidden=true;
    guide.hidden=!guide.hidden;
    $('#keys').setAttribute('aria-expanded',String(!guide.hidden));
    focus();
  };
  $('#expand').hidden=!document.fullscreenEnabled;
  $('#expand').onclick=async()=>{
    if(document.fullscreenElement)await document.exitFullscreen();
    else await area.requestFullscreen();
    focus();
  };
  document.addEventListener('fullscreenchange',()=>{$('#expand').textContent=document.fullscreenElement?'Exit full screen':'Full screen'});
  $('#reset').onclick=()=>{
    if(ready && !window.confirm('Reset this session? The run, chats and all in-memory edits will be lost.'))return;
    clearTimeout(watchdog);worker?.terminate();worker=null;queue=null;ready=false;
    $('#accessible').textContent='';
    open(destination);
  };
  function paste(event){
    event.preventDefault();
    const value=event.clipboardData?.getData('text/plain')?.replace(/\r\n?/g,'\n');
    if(!value)return;
    if(value.length>4092){status.textContent='Paste up to 4092 characters at a time';return}
    const chars=Array.from(value,c=>c.codePointAt(0));
    send([0x120000+chars.length,...chars]);
  }
  canvas.onpaste=touch.onpaste=paste;
  for(const button of document.querySelectorAll('#touchbar button')){
    button.onpointerdown=event=>event.preventDefault();
    button.onclick=()=>{
      send([actions[button.textContent]]);
      if(document.activeElement!==touch)focus();
    };
  }
  touch.oninput=e=>{
    if(e.isComposing)return;
    send([...touch.value].map(s=>s.codePointAt(0)));
    touch.value='';
  };
  touch.onkeydown=e=>{
    if(e.key==='Enter'||e.key==='Backspace'||e.key==='Escape'){
      e.preventDefault();
      send([e.key==='Escape'?27:actions[e.key]]);
    }
  };
  document.addEventListener('visibilitychange',pause);
  watchDensity();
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
