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

const captions = {
  parallel: select('#shot').alt,
  timeline: 'The same nine steps on a timeline. The two groups of overlapping bars show where the simulated agents worked in parallel.',
  chat: 'Switch chats or start a new one without losing a draft. This conversation uses a local demo agent.',
  transcript: 'Expand a tool call to inspect what the local demo agent read and returned.',
  review: 'Compare the buffer with Git and read inline notes from the local demo agent.',
  panes: 'Keep a C buffer open while tracing pane layout in Blood.',
  project: 'Browse project files and preview code before opening it.',
  find: 'Filter by filename and preview the selected match.',
  code: 'Find an extension command and its key binding.',
  hunt: 'Jump between words and engraved letters to hunt monsters in Blood Hunt.',
  practice: 'Learn Vim motions by breaking the Vesper Bat out of its cage.'
};

const screenshots = select('#inside .switch');
screenshots.onclick = event => {
  const button = event.target.closest('button');
  if (!button) return;
  screenshots.querySelector('[aria-pressed=true]').setAttribute('aria-pressed','false');
  button.setAttribute('aria-pressed','true');
  const key = button.dataset.id;
  select('#shot').src = select('#enlarge').href = '/'+key+'.png';
  select('#shot').alt = select('#inside figcaption').textContent = captions[key];
};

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

const graph = select('.flow-graph');
const stages = [...graph.querySelectorAll('.flow-stage')];
const nodes = [...graph.querySelectorAll('button')];
const results = new Map(nodes.map(node => [node.dataset.step, node.dataset.result]));
const replay = select('#replay');
const output = select('.prompt div:last-child');
let timer, current = 0;

function inspect(node) {
  for (const step of nodes) step.setAttribute('aria-pressed',String(step === node));
  for (const stage of stages) stage.classList.toggle('active',stage.contains(node));
  const provider = node.dataset.tool || node.querySelector('small').textContent;
  const command = provider === 'Python' || provider === 'Git';
  select('.prompt b').textContent = provider + (command ? ' command' : ' prompt');
  select('.prompt code').textContent = node.dataset.prompt.replace(/\$\{(\w+)\}/g,(_,id)=>results.get(id));
  const running = graph.classList.contains('playing');
  output.querySelector('b').textContent = running ? 'Run log / all branches' : 'Sample result';
  output.querySelector('code').textContent = running
    ? [...stages[current].querySelectorAll('b')].map(title => '> '+title.textContent).join('\n')
    : node.dataset.result;
}

// Replay one fork or join at a time. Durations are from the sample run,
// independent of the slower playback pace used to make local steps readable.
function showRun(state, selection = graph.querySelector('[aria-pressed=true]')) {
  clearTimeout(timer);
  const running = state === 'running';
  graph.classList.toggle('playing',running);
  replay.textContent = running ? '■ Stop example' : '▶ Play example';
  let done = 0, live = 0, delay = 1200;
  stages.forEach((stage,index) => {
    const status = index < current ? 'done' : index === current ? state : 'queued';
    stage.dataset.state = status;
    for (const node of stage.querySelectorAll('button')) {
      if (status === 'done') done++;
      if (status === 'running') {
        live++;
        delay = Math.max(delay, Number(node.dataset.ms));
      }
      node.querySelector('samp').textContent = status === 'done' ? node.dataset.ms+' ms' : status;
    }
  });
  select('#run-state').textContent = state;
  select('#run-counts').textContent = `${done}/${nodes.length} done   ${live} running`;
  if (running) {
    const node = stages[current].querySelector('button');
    inspect(node);
    timer = setTimeout(() => {
      current++;
      showRun(current === stages.length ? 'done' : 'running');
    }, delay);
  } else {
    inspect(selection);
  }
}

for (const node of nodes) node.onclick = () => {
  if (graph.classList.contains('playing')) showRun('stopped',node);
  else inspect(node);
};
inspect(graph.querySelector('[aria-pressed=true]'));
replay.hidden = false;
replay.onclick = () => {
  if (graph.classList.contains('playing')) return showRun('stopped');
  current = 0;
  showRun('running');
};
