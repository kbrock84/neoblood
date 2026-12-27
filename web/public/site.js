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
  review:[select('#next img').alt,select('#next figcaption').textContent,58],
  chat:['Codex and Claude chats with a saved draft in the session picker','Move into chat with Ctrl-L and return with Ctrl-H. Drafts stay with each conversation. In Normal mode, Enter sends your message.',63],
  transcript:["A chat with an expanded file read, a collapsed check and highlighted C code","Expand a tool call to inspect the result. Fold it away to read the answer, including syntax-highlighted code. This example uses a local test agent.",61],
  parallel:['Ten Braki steps in five stages with four checks running in parallel','Follow a Braki run from the full-screen graph. Inspect individual branches, switch to the timeline and approve the final check.',44],
  hunt:['A pixel dungeon with a hooded hunter and a floor map','Learn Vim motions while hunting monsters. Movement and attacks take turns. Explore generated floors, unlock commands and start again when you fall.',41],
  panes:[select('#shot').alt,select('figcaption').textContent],
  tutor:['First Cut practice buffer','Press t at startup. Add your name, undo the edit and try a split. The lesson lives in memory.'],
  project:['File viewer and source preview','Press Space then e to browse. Filter with / and open a split with v.'],
  find:['File picker with a preview of the highlighted match','Press Ctrl-P and type part of a filename. Preview matches with Ctrl-N and Ctrl-P, then press Ctrl-V to open a split.'],
  code:['Searchable extension commands and their key bindings','Type :extensions and press Enter. Search for code to see language commands and their shortcuts. Press Esc to return to your file. With a language server installed, try Space c h for hover help.'],
  agent:['ACP session in the editor','Connect OpenCode or Codex over ACP. Ask a question, watch the reply stream and decide when to share your buffer.'],
  workbench:['Braki verifying a patch','With Braki installed, press d at startup, then W. Approve each step in a temporary project. Inspect the tests and accept or reject the patch.']
};
for (const button of document.querySelectorAll('[data-id]')) {
  button.onclick = () => {
    const section = button.closest("section");
    section.querySelector('[aria-pressed="true"]').setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-pressed', 'true');
    const key = button.dataset.id;
    const [alt, caption, pr] = previews[key];
    const image = section.querySelector('figure img');
    image.src = image.parentElement.href = '/'+key+'.png';
    image.alt = alt;
    section.querySelector('figcaption').textContent = caption;
    if (pr) section.querySelector('.source').href = 'https://github.com/kbrock84/neoblood/'+(pr===61?"issues/":"pull/")+pr;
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
