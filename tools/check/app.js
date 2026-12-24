// Quality check page. Every text from the data goes in as plain text, never as HTML.
const REASONS = [
  ['price', 'Price'], ['size', 'Size'], ['unit-price', 'Unit price'], ['name', 'Name'],
  ['date', 'Date'], ['condition', 'Condition'], ['category', 'Wrong category'],
];
const PAGE_SIZE = 200;
const $ = (id) => document.getElementById(id);
let state = null;
let hidden = null;
let shown = PAGE_SIZE;
let queue = Promise.resolve();
const pending = new Map(); // notes typed but not sent yet: offer id -> { timer, send, body }

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.includes('-') || key === 'for' || key === 'role') node.setAttribute(key, value);
    else node[key] = value;
  }
  node.append(...children.filter((c) => c !== null));
  return node;
}

const text = (value) => (value === null || value === undefined || value === '' ? 'none' : String(value));
const euro = (value) => (typeof value === 'number' ? `€${value.toFixed(2)}` : 'none');
const day = (value) => {
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isNaN(date.getTime()) ? text(value)
    : date.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
};
const moment = (value) => {
  const date = new Date(value);
  return !value || Number.isNaN(date.getTime()) ? 'unknown'
    : date.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' });
};
const foods = (list) => (Array.isArray(list) ? list.map((f) => state?.foods[f] ?? String(f)).join(', ') : 'none');
const shopName = (id) => state?.shops.find((s) => s.id === id)?.name ?? text(id);

function link(value, name) {
  if (!value) return document.createTextNode('No link');
  let url = null;
  try { url = new URL(value); } catch { /* not a link */ }
  if (url?.protocol !== 'https:') return document.createTextNode('Link not shown, because it is not https');
  return el('a', {
    href: url.href, target: '_blank', rel: 'noopener noreferrer', textContent: 'Open leaflet',
    'aria-label': `Open leaflet: ${text(name)} (new tab)`,
  });
}

function conditions(c) {
  if (!c) return 'unknown';
  const parts = [];
  if (c.card) parts.push('loyalty card needed');
  if (c.coupon) parts.push('coupon needed');
  if (c.minPieces) parts.push(`buy at least ${c.minPieces} pieces`);
  return parts.join(', ') || 'none';
}

function history(h) {
  if (!h) return 'none';
  const word = { lower: 'Now lower', higher: 'Now higher', same: 'Same price' }[h.direction] ?? text(h.direction);
  return `${word}. Before: ${euro(h.previousPrice)}, until ${day(h.previousValidTo)}`;
}

async function call(path, body, keepalive = false) {
  const options = body === undefined ? {}
    : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), keepalive };
  let response;
  try { response = await fetch(path, options); } catch {
    throw new Error('The check program does not answer. Is it still running? Your last change is not saved.');
  }
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(answer.error ?? 'Something went wrong. Your last change is not saved.');
  return answer;
}

function fail(error) {
  $('error').textContent = error.message;
  $('error').hidden = false;
  $('status').textContent = 'Not saved. See the message at the top.';
}

function saved(message) {
  $('error').hidden = true;
  $('status').textContent = message;
}

const markBody = (id, mark) => ({
  sampleId: state.sampleId, id, verdict: mark?.verdict ?? null, reasons: mark?.reasons ?? [], note: mark?.note ?? '',
});

// Saves go one after another, so an older answer never overwrites a newer one.
function save(id, mark) {
  const body = markBody(id, mark);
  if (mark) state.marks[id] = mark; else delete state.marks[id];
  drawStats();
  queue = queue.then(() => call('api/mark', body)).then(() => saved(mark ? 'Saved' : 'Answer removed'), fail);
  return queue;
}

function flushNotes() {
  for (const { send } of [...pending.values()]) send();
}

function drawStats() {
  const row = (name, offers, cell) => {
    const marks = offers.map((o) => state.marks[o.id]).filter(Boolean);
    const wrong = marks.filter((m) => m.verdict === 'wrong').length;
    const rate = marks.length ? `${Math.round((wrong / marks.length) * 100)} %` : 'nothing checked yet';
    return el('tr', {}, el('th', { scope: 'row' }, cell ?? name),
      ...[offers.length, marks.length, wrong, rate].map((v) => el('td', { textContent: v })));
  };
  $('stats').replaceChildren(...state.shops.map((s) => row(s.name, state.offers.filter((o) => o.shop === s.id),
    el('a', { href: `#shop-${s.id}`, textContent: s.name }))));
  $('total').replaceChildren(row('Total', state.offers));
}

// The offer as it is printed in the leaflet, made by the collector.
function picture(o) {
  const path = o.picture?.full;
  const none = (message) => el('p', { className: 'no-picture', textContent: message });
  if (!path) return none('No picture');
  if (typeof path !== 'string' || !/^data\/pictures\/[a-z0-9-]+\.webp$/.test(path)) return none('Picture path is wrong');
  const image = el('img', { src: path, alt: `Leaflet cut-out: ${text(o.name)}`, loading: 'lazy' });
  if (o.picture.w > 0 && o.picture.h > 0) { image.width = o.picture.w; image.height = o.picture.h; }
  image.onerror = () => image.replaceWith(none('Picture file is missing. It may belong to an older sample.'));
  return image;
}

function offerView(o) {
  const field = (name, value, className = '') => el('div', { className },
    el('dt', { textContent: name }), el('dd', { textContent: value }));
  const unit = o.unitPrice
    ? `${euro(o.unitPrice.price)} per ${{ ks: 'piece', l: 'litre' }[o.unitPrice.per] ?? text(o.unitPrice.per)} (${
      { source: 'given by the source', calculated: 'calculated by us' }[o.unitPriceSource] ?? 'origin unknown'})`
    : 'none';
  const old = o.originalPrice
    ? euro(o.originalPrice) + (typeof o.discountPct === 'number' ? ` (${o.discountPct} % off)` : '') : 'none';

  const correct = el('button', { type: 'button', textContent: 'Correct', 'aria-label': `Correct: ${text(o.name)}` });
  const wrong = el('button', { type: 'button', className: 'wrong', textContent: 'Wrong', 'aria-label': `Wrong: ${text(o.name)}` });
  const undo = el('button', { type: 'button', textContent: 'Undo', 'aria-label': `Undo answer: ${text(o.name)}` });
  const answer = el('strong');
  const boxes = REASONS.map(([value, label]) => {
    const input = el('input', { type: 'checkbox', value });
    return { input, view: el('label', {}, input, label) };
  });
  const note = el('textarea', { rows: 2, maxLength: 1000 });
  const details = el('fieldset', {}, el('legend', { textContent: 'What is wrong? (optional)' }),
    el('div', { className: 'reasons' }, ...boxes.map((b) => b.view)), el('label', {}, 'Note (optional)', note));

  const draw = () => {
    const mark = state.marks[o.id];
    correct.setAttribute('aria-pressed', mark?.verdict === 'correct');
    wrong.setAttribute('aria-pressed', mark?.verdict === 'wrong');
    answer.textContent = mark ? `Marked ${mark.verdict}` : 'Not checked';
    undo.hidden = !mark;
    details.hidden = mark?.verdict !== 'wrong';
  };
  const fill = () => {
    const mark = state.marks[o.id];
    for (const { input } of boxes) input.checked = Boolean(mark?.reasons.includes(input.value));
    note.value = mark?.note ?? '';
  };
  const forget = () => { clearTimeout(pending.get(o.id)?.timer); pending.delete(o.id); };
  const wrongMark = () => ({
    verdict: 'wrong', reasons: boxes.filter((b) => b.input.checked).map((b) => b.input.value), note: note.value,
  });
  const saveWrong = () => {
    forget();
    save(o.id, wrongMark());
    draw();
  };
  correct.onclick = () => { forget(); save(o.id, { verdict: 'correct', reasons: [], note: '' }); fill(); draw(); };
  wrong.onclick = () => { if (state.marks[o.id]?.verdict !== 'wrong') saveWrong(); };
  undo.onclick = () => { forget(); save(o.id, null); fill(); draw(); correct.focus(); };
  for (const { input } of boxes) input.onchange = saveWrong;
  note.oninput = () => { forget(); pending.set(o.id, { timer: setTimeout(saveWrong, 600), send: saveWrong, body: () => markBody(o.id, wrongMark()) }); };
  note.onchange = () => { if (pending.has(o.id)) saveWrong(); };
  fill();
  draw();

  return el('article', {}, el('div', { className: 'picture' }, picture(o)), el('div', { className: 'facts' },
    el('h4', { textContent: text(o.name) }),
    el('dl', {},
      field('Price', euro(o.price), 'price'), field('Old price', old), field('Unit price', unit),
      field('Size', text(o.size)), field('Brand', text(o.brand)),
      field('Valid', `${day(o.validFrom)} to ${day(o.validTo)}`),
      field('Conditions', conditions(o.conditions)), field('Foods', foods(o.foods)),
      field('Price history', history(o.history))),
    link(o.leafletUrl, o.name),
    el('div', { className: 'answers', role: 'group', 'aria-label': `Your answer: ${text(o.name)}` }, correct, wrong, undo, answer),
    details));
}

function drawCheck() {
  const notices = [state.warning, state.notice,
    state.newerData ? 'The offers have changed since this sample was made. Choose "New random sample" to check the present ones.' : null];
  $('notices').replaceChildren(...notices.filter(Boolean).map((t) => el('p', { className: 'notice', textContent: t })));
  $('about').textContent = `Offers updated: ${moment(state.lastUpdate)}. Sample made: ${moment(state.createdAt)}.`;
  drawStats();
  $('offers').replaceChildren(...state.shops.flatMap((s) => {
    const offers = state.offers.filter((o) => o.shop === s.id);
    return [el('h3', { id: `shop-${s.id}`, tabIndex: -1, textContent: `${s.name} (${offers.length} of ${s.available ?? offers.length})` }),
      ...(offers.length ? offers.map(offerView) : [el('p', { textContent: 'This shop has no offers now.' })])];
  }));
}

function drawHidden() {
  const reason = $('reason').value;
  const list = hidden.rejected.filter((r) => !reason || text(r.reason) === reason);
  $('rejected-rows').replaceChildren(...list.slice(0, shown).map((r) => el('tr', {},
    ...[shopName(r.shop), text(r.name), text(r.brand), text(r.size), typeof r.price === 'number' ? euro(r.price) : text(r.price),
      foods(r.foods), text(r.reason)].map((v) => el('td', { textContent: v })),
    el('td', {}, link(r.leafletUrl, r.name)))));
  $('more').hidden = list.length <= shown;
}

async function loadHidden() {
  hidden = await call('api/rejected');
  const count = hidden.rejected?.length ?? 0;
  $('rejected-about').textContent = !hidden.found ? 'There is no list yet. It appears after the collector has run.'
    : hidden.problem ?? `${count} hidden offers. List made: ${moment(hidden.generatedAt)}.`;
  $('rejected-box').hidden = $('rejected-filter').hidden = !count;
  $('more').hidden = true;
  if (!count) return;
  const counts = new Map();
  for (const r of hidden.rejected) counts.set(text(r.reason), (counts.get(text(r.reason)) ?? 0) + 1);
  $('reason').replaceChildren(el('option', { value: '', textContent: `All (${count})` }),
    ...[...counts].sort((a, b) => b[1] - a[1]).map(([r, n]) => el('option', { value: r, textContent: `${r} (${n})` })));
  shown = PAGE_SIZE;
  drawHidden();
}

async function route(event) {
  $('status').textContent = '';
  const rejected = location.hash === '#rejected';
  if (event && !rejected && location.hash !== '#check' && !$('view-check').hidden) return; // a jump inside the page
  $('view-check').hidden = rejected;
  $('view-rejected').hidden = !rejected;
  for (const [id, on] of [['nav-check', !rejected], ['nav-rejected', rejected]]) {
    if (on) $(id).setAttribute('aria-current', 'page'); else $(id).removeAttribute('aria-current');
  }
  if (event) $(rejected ? 'h-rejected' : 'h-check').focus();
  if (rejected) await loadHidden().catch(fail);
}

$('new').onclick = async () => {
  $('new').disabled = true;
  flushNotes();
  await queue;
  try {
    await call('api/new', { sampleId: state.sampleId });
    state = await call('api/state');
    drawCheck();
    saved('New sample ready');
    $('h-check').focus();
  } catch (error) { fail(error); }
  $('new').disabled = false;
};
$('reason').onchange = () => { shown = PAGE_SIZE; drawHidden(); };
$('more').onclick = () => {
  const first = shown;
  shown += PAGE_SIZE;
  drawHidden();
  const row = $('rejected-rows').rows[first];
  if (row) { row.tabIndex = -1; row.focus(); }
};
addEventListener('hashchange', route);
// Closing the page while a note is still waiting: send it now.
addEventListener('pagehide', () => {
  for (const { timer, body } of pending.values()) {
    clearTimeout(timer);
    call('api/mark', body(), true).catch(() => {});
  }
  pending.clear();
});

try {
  state = await call('api/state');
  drawCheck();
} catch (error) {
  $('error').textContent = error.message;
  $('error').hidden = false;
  $('new').disabled = true;
}
await route();
