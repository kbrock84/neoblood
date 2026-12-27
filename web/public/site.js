const select = selector => document.querySelector(selector);
const motion = select('#motion');
for (let i=0; i<42; i++) {
  const spark = document.createElement('i');
  spark.style.left = Math.random()*100+'%';
  spark.style.top = 36+Math.random()*70+'%';
  spark.style.animationDelay = -Math.random()*10+'s';
  spark.style.animationDuration = 6+Math.random()*8+'s';
  select('.embers').append(spark);
}
function toggle(paused) {
  document.body.classList.toggle('paused',paused);
  motion.textContent = paused ? '▷  Play motion' : 'Ⅱ  Pause motion';
}
toggle(matchMedia('(prefers-reduced-motion: reduce)').matches);
motion.hidden = false;
motion.onclick = () => toggle(!document.body.classList.contains('paused'));

const previews = {
  hunt: {
    title: 'Blood Hunt', pr: 41, branch: 'endless-hunt', args: '',
    alt: select('#next img').alt, caption: select('#next figcaption').innerHTML,
    tip: select('#next .tip').innerHTML, needs: select('#next .needs').innerHTML
  },
  practice: {
    title: 'Practice', pr: 41, branch: 'endless-hunt', args: ' --demo',
    alt: 'The Vesper Bat guards a two-line practice buffer with letters A, B, C and D.',
    caption: 'From the demo, type <kbd>:Practice</kbd> and press <kbd>Enter</kbd>, or press <kbd>Space p t</kbd>. Trace the cage with <kbd>j</kbd> <kbd>l</kbd> <kbd>k</kbd> <kbd>h</kbd> to defeat the bat.',
    tip: 'Press <kbd>Enter</kbd> for the Fang Hound. Jump twice with <kbd>w</kbd>, then cut the splinter out with <kbd>x</kbd>. Press <kbd>R</kbd> to retry a drill.',
    needs: 'The eight drills use scratch buffers. The same build includes Blood Hunt. Use <kbd>:Tutor</kbd> to start a run.'
  },
  chat: {
    title: 'Agent chats', pr: 66, branch: 'agent-feed', args: ' examples/pulse.c',
    alt: 'Open chats picker with New chat, a Codex draft and a Claude conversation.',
    caption: 'Press <kbd>Space a j</kbd> to switch conversations or choose <b>New chat</b>. <kbd>Ctrl-L</kbd> moves into the draft and <kbd>Ctrl-H</kbd> returns to the editor. Press <kbd>Esc</kbd> then <kbd>Enter</kbd> to send.',
    tip: 'In Normal mode, <kbd>Space a m</kbd> selects a model and <kbd>Space a e</kbd> sets effort when available. Type <kbd>/</kbd> for skills or <kbd>@</kbd> for files in a draft.',
    needs: 'Use an <a href="https://github.com/kbrock84/neoblood/tree/feat/agent-feed#opencode-and-acp">installed ACP client</a>. The capture uses local test clients. Real providers may charge for requests.'
  },
  transcript: {
    title: 'Tool calls', pr: 66, branch: 'agent-feed', args: ' examples/pulse.c',
    alt: 'A chat with an expanded file read, a collapsed check, highlighted C and a line attachment.',
    caption: 'In a conversation with tool activity, press <kbd>Space a o</kbd> in Normal mode. Filter by tool name and press <kbd>Enter</kbd> to expand or collapse its output. The heartbeat pauses when a decision is needed.',
    tip: 'To ask about code, press <kbd>Space a s</kbd> on a line or Visual selection. <kbd>Space a b</kbd> attaches the buffer. Check attachments with <kbd>Space a x</kbd> before sending.',
    needs: 'Connect an <a href="https://github.com/kbrock84/neoblood/tree/feat/agent-feed#opencode-and-acp">ACP client</a> that reports tool activity. On Ubuntu, install <kbd>python3-markdown-it</kbd> and <kbd>python3-pygments</kbd> for highlighted Markdown. This capture uses a local test agent.'
  },
  review: {
    title: 'Review a change', pr: 58, branch: 'line-review', args: ' examples/pulse.c',
    alt: 'Side-by-side Git diff with agent notes beside changed C code.',
    caption: 'Edit a line, press <kbd>Esc</kbd>, then <kbd>Space g d</kbd>. The diff compares Git HEAD with your unsaved buffer. Press <kbd>Tab</kbd> to switch between unified and side-by-side views.',
    tip: 'For line notes, close the diff and press <kbd>Space r v</kbd>. Choosing a provider sends the current buffer, including unsaved edits. <kbd>Space r n</kbd> jumps to the next note.',
    needs: 'The diff runs locally. Notes require an ACP client and stay out of your file. The example uses a local test agent.'
  },
  parallel: {
    title: 'Parallel Braki runs', pr: 44, branch: 'agent-workspace', args: ' --demo',
    alt: 'Ten Braki steps in five stages with four checks running in parallel.',
    caption: 'Press <kbd>Space a f</kbd>, then <kbd>r</kbd> to open the sample workflow. Review each request. Press <kbd>y</kbd> then <kbd>Enter</kbd> to approve once, or <kbd>d</kbd> to decline.',
    tip: 'Three inspections run together, then four checks exercise the change at different terminal widths. Press <kbd>t</kbd> for the timeline, <kbd>g</kbd> for the graph and <kbd>e</kbd> to inspect the edit.',
    needs: 'Use a <a href="https://github.com/kbrock84/braki/pull/76">Braki CLI with attached runs</a> on PATH. The demo works offline. Use at least 108 columns by 28 rows for the graph.'
  }
};

const stable = {
  panes:[select('#shot').alt,select('#inside figcaption').textContent],
  tutor:['First Cut in the main branch practice buffer','Press t on the welcome screen on main. Move to Hello, press A to append your name, press Esc and undo with u. First Cut lives in memory. For the dungeon and drills, use the preview above.'],
  project:['File viewer and source preview','Press Space then e to browse. Filter with / and open a split with v.'],
  find:['File picker with a preview of the highlighted match','Press Ctrl-P and type part of a filename. Preview matches with Ctrl-N and Ctrl-P, then press Ctrl-V to open a split.'],
  code:['Searchable extension commands and their key bindings','Type :extensions and press Enter. Search for code to see language commands and their shortcuts. Press Esc to return to your file. With a language server installed, try Space c h for hover help.'],
  agent:['ACP session in the editor','In Normal mode, Ctrl-G opens an OpenCode prompt. Type :chat codex to connect to Codex instead. A bare connection sends no prompt.'],
  workbench:['Braki verifying a patch','With Braki installed, press d at startup, then W. Read each request and type :yes or :no. Inspect the tests and use :accept or :reject to decide on the patch.']
};

function show(button) {
  const section = button.closest('section');
  section.querySelector('[aria-pressed="true"]').setAttribute('aria-pressed', 'false');
  button.setAttribute('aria-pressed', 'true');
  const key = button.dataset.id;
  const image = section.querySelector('figure img');
  const caption = section.querySelector('figcaption');
  const example = previews[key];
  image.src = image.parentElement.href = '/'+key+'.png';
  if (!example) {
    [image.alt, caption.textContent] = stable[key];
    return;
  }
  image.alt = example.alt;
  // All markup comes from the fixed tour above.
  caption.innerHTML = key === 'hunt' ? example.caption : '<strong>'+example.title+'</strong>'+example.caption;
  section.querySelector('.tip').innerHTML = example.tip;
  section.querySelector('.needs').innerHTML = example.needs;
  section.querySelector('summary span').textContent = example.title;
  const branch = example.branch;
  section.querySelector('code').textContent = [
    'git clone --depth 1 --branch feat/'+branch+' https://github.com/kbrock84/neoblood.git neoblood-'+branch,
    'cd neoblood-'+branch, 'make', './neoblood'+example.args
  ].join('\n');
  section.querySelector('.copy').textContent = 'Copy';
  const source = section.querySelector('.source');
  source.href = 'https://github.com/kbrock84/neoblood/pull/'+example.pr;
  source.textContent = 'View PR #'+example.pr+' on GitHub ↗';
}

for (const button of document.querySelectorAll('[data-id]')) {
  button.onclick = () => show(button);
}
const openTutor = () => show(select('[data-id="hunt"]'));
for (const link of document.querySelectorAll('a[href="#tutor"]')) link.onclick = openTutor;
window.addEventListener('hashchange', () => {
  if (location.hash === '#tutor') openTutor();
});

for (const copy of document.querySelectorAll('.snippet button')) {
  copy.hidden = false;
  copy.onclick = async () => {
    const code = copy.parentElement.querySelector('code');
    const text = code.textContent;
    try {
      await navigator.clipboard.writeText(text);
      if (text === code.textContent) copy.textContent = 'Copied';
    } catch {
      if (text !== code.textContent) return;
      window.getSelection().selectAllChildren(code);
      copy.textContent = 'Selected';
    }
    setTimeout(() => copy.textContent = 'Copy', 2000);
  };
}
