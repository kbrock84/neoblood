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
  project:['File viewer and source preview',select('figcaption').textContent],
  agent:['ACP session in the editor','Connect OpenCode or Codex over ACP. Ask a question, watch the reply stream and decide when to share your buffer.'],
  workbench:['Braki verifying a patch','Press W to run the sample Braki workflow in a temporary project. Inspect the test results. Accept the patch or walk away.']
};
for (const button of document.querySelectorAll('[data-id]')) {
  button.onclick = () => {
    select('[aria-pressed="true"]').setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-pressed', 'true');
    const key = button.dataset.id;
    select('#shot').src = select('#enlarge').href = '/'+key+'.png';
    select('#shot').alt = previews[key][0];
    select('figcaption').textContent = previews[key][1];
  };
}
const copy = select('#copy');
copy.hidden = false;
copy.onclick = async () => {
  try {
    await navigator.clipboard.writeText(select('code').textContent);
    copy.textContent = 'Copied';
  } catch {
    const selection = window.getSelection();
    selection.selectAllChildren(select('code'));
    copy.textContent = 'Selected';
  }
  setTimeout(() => copy.textContent = 'Copy', 2000);
};
