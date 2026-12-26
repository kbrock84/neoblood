// Local teaching scenario. Only Blood can produce and apply the proposal.
// The four sample widths exercise the two known expressions, never arbitrary code.
export function assistant(root, send, open) {
  const $ = selector => root.querySelector(selector);
  const widths = [4, 6, 40, 100];
  let view, buffer, pending, questionOnLoad, running, checkedSource, diff=false, run=0;
  const messages=[];
  function clearChecks(message){
    $('.result').textContent=message;
    [...$('.lanes').children].forEach((el,i)=>{el.className='';el.textContent=widths[i]+' cols'});
  }
  function say(who,body) {
    const line=document.createElement('p');
    const name=document.createElement('strong');
    name.textContent=who;
    line.append(name,document.createTextNode(body));
    messages.push(line);
    $('.log').append(line);
    $('.log').scrollTop=$('.log').scrollHeight;
  }
  function chat(question){
    if(!buffer?.guard){questionOnLoad=question;return}
    const input=$('input');
    const prompt=question.trim();
    if(!prompt) return;
    input.value='';
    say('You',prompt);
    const g=buffer.guard;
    if(/^(\/help|help)$/i.test(prompt)){
      say('Guard','Try “explain”, “review”, “fix”, “test” or “tools”. This local example only knows viewport.blood.');
    }else if(/tool|read|inspect/i.test(prompt)){
      open('transcript');
    }else if(/test|run|parallel/i.test(prompt)){
      open('parallel');
    }else if(/patch|fix|review|guard|repair/i.test(prompt)){
      say('Guard',g.line ? 'Line '+g.line+' can underflow. I have a one-line patch for you to review.' : 'The original subtraction is gone. No patch to suggest.');
      open('review');
    }else{
      say('Guard',g.line ? 'At line '+g.line+', a six-cell gutter is wider than a four-cell window. Subtracting it from an unsigned width can underflow. Type “fix” to review a guard.' :
        'I cannot find the original subtraction. Type “tools” to inspect this buffer or “test” to try the example widths.');
    }
  }
  function check(){
    const serial=++run;
    const rev=buffer.rev;
    const {source,line}=buffer.guard;
    checkedSource=source;
    const fixed=source.includes('\n    cols - std.num.min(cols, gutter)\n');
    const rows=[...$('.lanes').children];
    running=true;
    $('.start').disabled=true;
    $('.result').textContent='Checking four input widths…';
    rows.forEach((el,i)=>{
      el.textContent=widths[i]+' cols · running';
      el.className='';
    });
    let finished=0;
    rows.forEach((el,i)=>setTimeout(()=>{
      if(run!==serial)return;
      const cols=widths[i];
      const ok=(!line && fixed) || (line && cols>=6);
      const result=ok ? Math.max(0,cols-6)+' available' : line ? 'underflow' : 'unknown expression';
      el.textContent=cols+' cols · '+result;
      el.className=ok?'pass':'fail';
      if(++finished===rows.length){
        running=false;
        $('.start').disabled=false;
        $('.result').textContent=rev!==buffer?.rev || source!==buffer?.guard?.source?'Buffer changed. Run again.':line?'One failure. Review the guard and rerun.':fixed?'All four sample widths pass.':'Edit the sample expression or undo with u.';
      }
    },350+i*160));
  }
  function paint(){
    if(!view)return;
    const g=buffer?.guard;
    const live=Boolean(g);
    $('.body').hidden=!live && view!=='chat';
    $('.return').hidden=live;
    if(!live) $('.location').textContent='';
    if(!live)return;
    $('.read').textContent=g.source;
    $('.location').textContent='viewport.blood · rev '+buffer.rev;
    $('.finding').textContent=g.line ? 'Line '+g.line+'  /  The gutter can exceed the available width. Clamp it before subtracting.' : 'No matching subtraction. Undo with u in the editor to try again.';
    $('.old').textContent=g.before;
    $('.new').textContent=g.after;
    $('.changes').hidden=!g.line;
    $('.apply').disabled=!g.line || buffer.mode!==0 || Boolean(pending);
    $('.start').disabled=running;
    if(g.line && buffer.mode!==0) $('.finding').textContent+=' Press Esc in the editor before applying.';
  }
  root.innerHTML=`<header><strong>GUARD</strong> Local simulation <span class="location"></span></header>
    <button class="return">Return to viewport.blood</button>
    <div class="body">
      <div data-pane="chat"><div class="log" role="log"></div>
        <form><input maxlength="220" aria-label="Local agent message" placeholder="Ask about the width bug…" autocomplete="off"><button>Send</button></form>
        <button data-ask="Explain the bug">Explain</button><button data-ask="Fix this">Propose fix</button><button data-ask="Test">Test widths</button>
      </div>
      <div data-pane="transcript"><details open><summary>read_file  /  viewport.blood</summary><pre class="read"></pre></details>
        <details><summary>width_guard  /  inspect</summary><p>Look for an unchecked subtraction in the current in-memory buffer. Edits require approval.</p></details>
        <button data-open="review">Review findings →</button>
      </div>
      <div data-pane="review"><p class="finding"></p><div class="changes">
        <div class="patch"><pre class="old"></pre><pre class="new"></pre></div>
        <button class="layout">Side by side</button><button class="apply">Apply in memory</button></div>
        <button data-open="parallel">Test widths →</button>
      </div>
      <div data-pane="parallel"><p>Width guard / four example inputs, six-cell gutter</p>
        <div class="lanes"><span>4 cols</span><span>6 cols</span><span>40 cols</span><span>100 cols</span></div>
        <p class="result" role="status">Run against the sample expression. No shell commands.</p>
        <button class="start">Run checks</button><button data-open="review">Review patch →</button>
      </div>
    </div>`;
  $('form').onsubmit=e=>{e.preventDefault();chat($('input').value)};
  root.onclick=e=>{
    const b=e.target.closest('button');
    if(!b)return;
    if(b.dataset.ask)chat(b.dataset.ask);
    if(b.dataset.open)open(b.dataset.open);
    if(b===$('.return'))open(view);
    if(b===$('.start'))check();
    if(b===$('.layout')){
      diff=!diff;
      $('.patch').classList.toggle('side',diff);
      b.textContent=diff?'Unified':'Side by side';
    }
    if(b===$('.apply')){
      pending=send([0x80000000+buffer.rev]);
      paint();
    }
  };
  return {
    show(id){
      view=id;
      if(id!=='chat')questionOnLoad=null;
      root.hidden=!id;
      if(!id)return;
      for(const pane of root.querySelectorAll('[data-pane]'))pane.hidden=pane.dataset.pane!==id;
      if(id==='chat' && !messages.length)say('Guard','I can inspect the width calculation, explain the bug and propose a fix. Try “review” or “test”.');
      paint();
    },
    update(info){
      if(checkedSource!==undefined && info.guard && checkedSource!==info.guard.source){
        run++;
        running=false;
        checkedSource=undefined;
        clearChecks('Buffer changed. Run checks to refresh.');
      }
      buffer=info;
      if(questionOnLoad && buffer.guard && view==='chat'){
        const prompt=questionOnLoad;
        questionOnLoad=null;
        chat(prompt);
      }
      if(pending && info.read>=pending)pending=null;
      paint();
    },
    reset(){
      run++;
      buffer=null;
      questionOnLoad=null;
      checkedSource=undefined;
      pending=null;
      running=false;
      messages.length=0;
      $('.log').replaceChildren();
      $('input').value='';
      $('.read').textContent='';
      clearChecks('Run against the sample expression. No shell commands.');
      diff=false;
      $('.patch').classList.remove('side');
      $('.layout').textContent='Side by side';
    }
  };
}
