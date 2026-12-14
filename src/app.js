// UI controller: keeps the file list, mirrors it as a 3D paper stack, and talks to the server.
'use strict';

const $ = id => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const inks = ['#ffd23f', '#ff9ac4', '#8ff0cd', '#b9c6ff', '#fdfdf8'];
const views = new Map(); // File -> { row, sheet, ink }
let files = [];
let dragFrom = null;
let busy = false;
let made = 0;

const size = n => n < 1e6 ? `${Math.ceil(n / 1e3)} KB` : `${(n / 1e6).toFixed(1)} MB`;

let letter = 0;
document.querySelectorAll('h1 .line').forEach(line => {
  line.replaceChildren(...[...line.textContent].map(c => {
    const i = document.createElement('i');
    i.textContent = c;
    i.style.setProperty('--n', letter++);
    return i;
  }));
});

function add(picked) {
  const pdfs = [...picked].filter(f => /\.pdf$/i.test(f.name));
  $('status').textContent = pdfs.length < picked.length ? 'Skipped files that are not PDFs.' : '';
  files.push(...pdfs);
  render();
}

function move(from, to) {
  files.splice(to, 0, ...files.splice(from, 1));
  render();
}

function button(label, name, onClick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = label;
  b.setAttribute('aria-label', name);
  b.onclick = onClick;
  return b;
}

// Built once per file and reused, so rows can glide and sheets can restack.
function view(file) {
  if (views.has(file)) return views.get(file);
  const ink = inks[made++ % inks.length];
  const at = () => files.indexOf(file);
  const row = document.createElement('li');
  row.draggable = true;
  row.style.setProperty('--c', ink);
  row.ondragstart = e => { dragFrom = at(); row.classList.add('dragging'); e.dataTransfer.setData('text/plain', ''); };
  row.ondragend = () => { dragFrom = null; document.querySelectorAll('li').forEach(li => li.classList.remove('dragging', 'target')); };
  row.ondragover = e => { if (dragFrom !== null) { e.preventDefault(); row.classList.add('target'); } };
  row.ondragleave = () => row.classList.remove('target');
  row.ondrop = e => { e.preventDefault(); row.classList.remove('target'); if (dragFrom !== null) move(dragFrom, at()); };
  const text = document.createElement('span');
  const title = document.createElement('b');
  const weight = document.createElement('em');
  weight.textContent = size(file.size);
  text.append(title, weight);
  const up = button('↑', `Move ${file.name} up`, () => move(at(), at() - 1));
  const down = button('↓', `Move ${file.name} down`, () => move(at(), at() + 1));
  row.append(text, up, down, button('✕', `Remove ${file.name}`, () => { files.splice(at(), 1); views.delete(file); render(); }));

  const sheet = document.createElement('div');
  sheet.className = 'sheet in';
  sheet.style.setProperty('--c', ink);
  sheet.append(document.createElement('b'), document.createElement('small'));
  sheet.lastChild.textContent = file.name;
  sheet.onanimationend = () => sheet.classList.remove('in');

  const v = { row, title, up, down, sheet };
  views.set(file, v);
  return v;
}

function ghosts() {
  return [0, 1, 2].map(n => {
    const sheet = document.createElement('div');
    sheet.className = 'sheet ghost';
    sheet.style.cssText = `--n:${n};--z:${n * 34}px;--c:${inks[2 - n]}`;
    return sheet;
  });
}

function render() {
  const before = new Map(files.filter(f => views.has(f)).map(f => [f, views.get(f).row.getBoundingClientRect().top]));
  const focused = document.activeElement;
  const compress = $('compress').checked;
  const hard = compress && $('strong').checked;
  const gap = Math.min(hard ? 7 : compress ? 13 : 28, 190 / Math.max(files.length, 1));

  $('list').replaceChildren(...files.map((file, i) => {
    const v = view(file);
    v.title.textContent = `${i + 1}. ${file.name}`;
    v.up.disabled = i === 0;
    v.down.disabled = i === files.length - 1;
    v.sheet.firstChild.textContent = i + 1;
    v.sheet.style.setProperty('--z', `${(files.length - 1 - i) * gap}px`);
    return v.row;
  }));
  // Keep keyboard users on the button they pressed.
  if ($('list').contains(focused) && !focused.disabled) focused.focus();

  // Sheets stay attached once added, otherwise their transitions restart from nothing.
  const wanted = files.map(f => views.get(f).sheet).reverse();
  [...$('stack').children].forEach(el => { if (!wanted.includes(el)) el.remove(); });
  wanted.forEach(el => { if (!el.isConnected) $('stack').append(el); });
  if (!files.length) $('stack').append(...ghosts());

  if (!calm.matches) before.forEach((top, file) => {
    const row = views.get(file)?.row;
    const delta = row ? top - row.getBoundingClientRect().top : 0;
    if (delta) row.animate([{ transform: `translateY(${delta}px)` }, { transform: 'none' }], { duration: 420, easing: 'cubic-bezier(.2,1.4,.35,1)' });
  });

  document.body.classList.toggle('squash', compress);
  document.body.classList.toggle('hard', hard);
  $('strong').disabled = !compress;
  $('merge').disabled = busy || files.length < (compress ? 1 : 2);
  $('merge').textContent = !compress ? 'Merge and download'
    : files.length === 1 ? 'Compress and download' : 'Merge, compress and download';
}

function celebrate(label) {
  if (calm.matches) return;
  document.body.classList.add('slammed');
  setTimeout(() => document.body.classList.remove('slammed'), 750);
  const box = $('drop').getBoundingClientRect();
  const x = box.left + box.width / 2, y = box.top + box.height * .62;
  for (let i = 0; i < 70; i++) {
    const s = document.createElement('div');
    s.className = 'scrap';
    s.style.cssText = `left:${x}px;top:${y}px;background:${inks[i % inks.length]}`;
    document.body.append(s);
    const dx = (Math.random() - .5) * 800, dy = -120 - Math.random() * 380;
    s.animate([
      { transform: 'none', opacity: 1 },
      { transform: `translate(${dx * .7}px, ${dy}px) rotate(${dx}deg)`, opacity: 1, offset: .45 },
      { transform: `translate(${dx}px, ${dy + 600}px) rotate(${dx * 3}deg)`, opacity: 0 },
    ], { duration: 1300 + Math.random() * 600, delay: 220, easing: 'cubic-bezier(.2,.6,.5,1)', fill: 'both' }).onfinish = () => s.remove();
  }
  const stamp = document.createElement('div');
  stamp.className = 'stamp';
  stamp.setAttribute('aria-hidden', 'true');
  stamp.textContent = label;
  document.body.append(stamp);
  stamp.animate([
    { transform: 'scale(4) rotate(25deg)', opacity: 0 },
    { transform: 'scale(1) rotate(-9deg)', opacity: 1, offset: .2 },
    { transform: 'scale(1.04) rotate(-9deg)', opacity: 1, offset: .85 },
    { transform: 'scale(.6) rotate(-9deg)', opacity: 0 },
  ], { duration: 2200, delay: 150, fill: 'both' }).onfinish = () => stamp.remove();
}

$('drop').onpointermove = e => {
  if (calm.matches) return;
  const box = $('drop').getBoundingClientRect();
  $('stack').style.setProperty('--tx', `${((e.clientX - box.left) / box.width - .5) * 26}deg`);
  $('stack').style.setProperty('--ty', `${((e.clientY - box.top) / box.height - .5) * -14}deg`);
};
$('drop').onpointerleave = () => { $('stack').style.removeProperty('--tx'); $('stack').style.removeProperty('--ty'); };

$('compress').onchange = render;
$('strong').onchange = render;
$('quit').onclick = async () => {
  try {
    await fetch('/quit', { method: 'POST', headers: { 'Content-Type': 'application/pdf' } });
  } catch (err) { /* already stopped */ }
  const bye = document.createElement('p');
  bye.className = 'bye';
  bye.textContent = 'PDF Tools has stopped. You can close this tab.';
  document.body.replaceChildren(bye);
};

$('picker').onchange = e => { add(e.target.files); e.target.value = ''; };

// Handled on the whole window so a missed drop never navigates away and loses the list.
window.ondragover = e => {
  e.preventDefault();
  $('drop').classList.toggle('over', dragFrom === null);
};
window.ondragleave = e => { if (!e.relatedTarget) $('drop').classList.remove('over'); };
window.ondrop = e => {
  e.preventDefault();
  $('drop').classList.remove('over');
  if (dragFrom === null) add(e.dataTransfer.files);
};

$('merge').onclick = async () => {
  const batch = [...files];
  const compress = $('compress').checked;
  const level = $('strong').checked ? 2 : 1;
  busy = true;
  render();
  document.body.classList.add('working');
  $('status').textContent = 'Working…';
  try {
    const res = await fetch('/merge?sizes=' + batch.map(f => f.size).join(',') + (compress ? `&compress=${level}` : ''), {
      method: 'POST',
      headers: { 'Content-Type': 'application/pdf' },
      body: new Blob(batch),
    });
    if (!res.ok) {
      const text = await res.text();
      const bad = res.status === 422 && batch[Number(text.split(' ')[1])];
      throw new Error(bad ? `Cannot read "${bad.name}". It is damaged or password-protected.` : text);
    }
    const result = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(result);
    // Characters that file names cannot hold become "-"; ".pdf" is added once.
    const typed = $('name').value.trim().replace(/\.pdf$/i, '').replace(/[\\/:*?"<>|]/g, '-');
    const name = typed ? `${typed}.pdf` : !compress ? 'merged.pdf'
      : batch.length === 1 ? batch[0].name.replace(/\.pdf$/i, '-compressed.pdf') : 'merged-compressed.pdf';
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    const before = batch.reduce((sum, f) => sum + f.size, 0);
    $('status').textContent = `Done. Saved ${name} to your downloads.` + (!compress ? ''
      : result.size < before ? ` Size: ${size(before)} to ${size(result.size)}.`
      : ' It could not be made smaller.');
    const saved = Math.round((1 - result.size / before) * 100);
    document.body.classList.remove('working');
    celebrate(compress && saved > 0 ? `${saved}% smaller` : 'Done!');
  } catch (err) {
    // fetch throws TypeError when nothing answers.
    $('status').textContent = err instanceof TypeError
      ? 'Error: cannot reach PDF Tools. Open the PDF Tools app, then try again.'
      : 'Error: ' + err.message;
  }
  document.body.classList.remove('working');
  busy = false;
  render();
};

render();
