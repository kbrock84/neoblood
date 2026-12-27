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
  chat: 'Switch between conversations or open a new agent without losing a draft.',
  transcript: 'Expand a tool call to see the file an agent read and the output it returned.',
  review: 'Read the proposed change beside the original before accepting it.',
  panes: 'Edit C and Blood files side by side.',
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

const reviewers = document.querySelectorAll('.reviewers button');
for (const reviewer of reviewers) {
  reviewer.onclick = () => {
    for (const item of reviewers) item.setAttribute('aria-pressed',String(item === reviewer));
    select('.prompt b').textContent = reviewer.dataset.label ?? reviewer.querySelector('b').textContent+' prompt';
    select('.prompt code').textContent = reviewer.dataset.prompt;
  };
}
