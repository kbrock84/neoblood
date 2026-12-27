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
let timer;

function inspect(node) {
  for (const step of nodes) step.setAttribute('aria-pressed',String(step === node));
  for (const stage of stages) stage.classList.toggle('active',stage.contains(node));
  const provider = node.querySelector('small').textContent;
  const command = provider === 'Python' || provider === 'Git';
  select('.prompt b').textContent = provider + (command ? ' command' : ' prompt');
  select('.prompt code').textContent = node.dataset.prompt.replace(/\$\{(\w+)\}/g,(_,id)=>results.get(id));
  select('.prompt div:last-child code').textContent = node.dataset.result;
}

function stopReplay() {
  clearTimeout(timer);
  graph.classList.remove('playing');
  replay.textContent = '▶ Play example';
}

for (const node of nodes) node.onclick = () => {
  stopReplay();
  inspect(node);
};
inspect(select('.flow-stage [aria-pressed=true]'));
replay.hidden = false;
replay.onclick = () => {
  if (graph.classList.contains('playing')) return stopReplay();
  graph.classList.add('playing');
  replay.textContent = '■ Stop example';
  let index = 0;
  function advance() {
    inspect(stages[index++].querySelector('button'));
    timer = setTimeout(index < stages.length ? advance : stopReplay,2400);
  }
  advance();
};
