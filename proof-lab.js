'use strict';
// Selected observations in raw-run.log.gz order. Times are UTC, truncated to seconds.
const byId = id => document.getElementById(id);
const fmt = n => n.toLocaleString('en-US');
const trials = [
  // time, web/cache each, db, window acks, missing web, missing db
  ['17:22:32', 921, 1091, 260, 230, 60],
  ['17:22:58', 8938, 9138, 273, 245, 45],
  ['17:23:23', 17151, 17296, 228, 201, 56],
  ['17:23:49', 25152, 25315, 296, 264, 102],
  ['17:24:16', 33537, 33774, 337, 303, 66],
];
const missing = (acks, web, db) => [
  ['Window acknowledgments', acks], ['Missing from web', web], ['Missing from db', db],
];
const stages = [
  {
    time: '17:22:29', web: 135, db: 276, chapter: 'Spaced checkpoints',
    title: 'One restore, two totals.',
    detail: 'Clients kept writing between captures. Web and cache shared the earlier checkpoint. The restored db held 141 more rows.',
    facts: missing(154, 145, 4),
  },
  {
    time: '17:22:30', web: 276, db: 276, chapter: 'Db-log repair',
    title: 'Equal, but incomplete.',
    detail: 'Replaying the restored db log brought web and cache from 135 to 276 rows each. Four acknowledged orders were absent from db too, beyond repair.',
    facts: [['Added to web and cache', '+141 each'], ['Conflicts', 0], ['Window orders unrecovered', '4 / 154']],
  },
  ...trials.map(([time, web, db, acks, w, d], i) => ({
    time, web, db, chapter: `Immediate pair ${i + 1} of 5`,
    title: `A ${db - web}-row gap.`,
    detail: 'The driver requested db capture as soon as web capture returned. All five pairs diverged on the same stream, even without a deliberate delay.',
    facts: missing(acks, w, d),
  })),
  {
    time: '17:24:43', web: 42112, db: 42112, chapter: 'Fleet Cut',
    title: 'One shared boundary.',
    detail: 'Web refused new work and drained active requests before capture. Every pre-cut order and every order acknowledged in this window survived on all three tiers.',
    facts: [['Pre-cut orders restored', '41,984'], ['Window orders restored', '128 / 128'], ['Busy refusals', 27]],
  },
  {
    time: '17:24:45', web: 42176, db: 42176, chapter: 'Fresh writes',
    title: '64 new orders saved.',
    detail: 'Fresh servers opened the restored SQLite files and accepted new orders. IDs and payloads still matched across all three files. This tested new processes, not an existing connection.',
    facts: [['New acknowledgments', '+64'], ['Errors / busy', '0 / 0'], ['Rows on each tier', '42,176']],
  },
];

// Half an SVG unit per row. Project the same top slice of the db scale onto all tiers.
const tiers = ['web', 'cache', 'db'];
const lines = Array.from({length: 13}, (_, i) => {
  const y = (i + 1) * 10;
  return `M-76 ${y}l76 34 76 -34`;
}).join('');
byId('towers').innerHTML = tiers.map((name, i) => `
  <g transform="translate(${120 + i * 210} 237)" text-anchor="middle">
    <text y="-216" font-size="21" fill="#c5d6cf">${name}</text>
    <text y="-184" font-size="31" font-weight="600" class="count"></text>
    <use href="#cap" fill="#142722" color="#89c5b3" transform="scale(1.15)"/>
    <clipPath id="base${i}"><path d="M-76 0V-150H76V0L0 34Z"/></clipPath>
    <g clip-path="url(#base${i})"><g class="body">
      <path d="M-76 0V-138L0 -104V34Z" fill="url(#left)"/>
      <path d="M76 0V-138L0 -104V34Z" fill="url(#right)"/>
      <path d="${lines}" transform="translate(0 -138)" stroke="#132a25" stroke-width="2" fill="none"/>
      <path class="added" d="M-76 -138l76 34 76 -34v32l-76 34 -76 -34Z" fill="#ffcc58" fill-opacity=".65"/>
    </g></g>
    <g class="lid">
      <use href="#cap" fill="#92f6ce" color="#defeee"/>
      <path d="M-18 0 0 -8 18 0 0 8Z" fill="#24594e"/>
    </g>
    <g class="gap" color="#ff966a">
      <use href="#cap" y="-138" fill="#ff95661a" stroke-dasharray="6 4" stroke-width="2"/>
      <path class="edges" fill="none" stroke="currentColor" stroke-dasharray="5 4" stroke-width="2"/>
    </g>
  </g>`).join('');

const scrub = byId('scrub');
const play = byId('play');
const chapters = document.querySelectorAll('[data-step]');
let index = 0;
let timer;
function render(step) {
  index = step;
  const s = stages[index];
  const delta = s.db - s.web;
  const end = index === stages.length - 1;
  if (end) pause();
  byId('prev').disabled = !index;
  byId('next').disabled = end;
  byId('position').textContent = `${index + 1} / ${stages.length}`;
  byId('time').textContent = s.time + ' UTC';
  scrub.value = index;
  scrub.setAttribute('aria-valuetext', `${index + 1} of ${stages.length}: ${s.chapter}`);
  chapters.forEach(button => button.setAttribute('aria-pressed', Number(button.dataset.step) === (index >= 2 && index <= 6 ? 2 : index)));
  byId('scene').classList.toggle('split', !!delta);
  byId('scene').classList.toggle('fresh', end);
  byId('status').textContent = delta ? `Unequal · ${delta} rows apart` : 'Equal IDs + payloads';
  byId('scale').textContent = `${end ? 'Gold: +64 · ' : 'Height scale: '}${fmt(s.db - 276)}–${fmt(s.db)} rows`;
  document.querySelectorAll('#towers > g').forEach((tower, i) => {
    const gap = i === 2 ? 0 : delta;
    const h = (276 - gap) / 2;
    tower.querySelector('.count').textContent = fmt(s.db - gap);
    tower.querySelector('.body').style.transform = `translateY(${138 - h}px)`;
    tower.querySelector('.lid').style.transform = `translateY(${-h}px)`;
    tower.querySelector('.gap').style.opacity = gap ? 1 : 0;
    tower.querySelector('.edges').setAttribute('d', `M-76 -138V${-h} M0 -104V${34 - h} M76 -138V${-h}`);
  });
  for (const field of ['chapter', 'title', 'detail']) byId(field).textContent = s[field];
  byId('facts').innerHTML = [['Web / cache / db', [s.web, s.web, s.db].map(fmt).join(' / ')], ...s.facts]
    .map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`).join('');
}
function pause() {
  clearInterval(timer);
  timer = null;
  play.textContent = '▶ Play';
}
function seek(step) {
  pause();
  render(step);
}
play.onclick = () => {
  if (timer) return pause();
  if (index === stages.length - 1) render(0);
  play.textContent = 'Ⅱ Pause';
  timer = setInterval(() => render(index + 1), 5000);
};
byId('prev').onclick = () => seek(index - 1);
byId('next').onclick = () => seek(index + 1);
chapters.forEach(button => button.onclick = () => seek(Number(button.dataset.step)));
scrub.oninput = () => seek(Number(scrub.value));
document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
render(0);

// Generated from the same source as the downloadable JSON; also works on file://.
const {orders} = JSON.parse(byId('order-sample').textContent);
const outcomes = {
  pre: ['Before capture', 'Acknowledged before the spaced captures. All three files kept the order at every observation.'],
  retained: ['Window kept', 'Acknowledged during the spaced window. Web, cache and db already had this row before repair.'],
  replayed: ['Db replay', 'Acknowledged during the spaced window. Only db had the row. Replaying its log added this order to both web and cache.'],
  lost: ['Unrecovered', 'Of 154 orders acknowledged in the spaced window, 4 were missing even from db. Replay couldn’t recover this one. Later forks of the original stream still had it.'],
  immediate: ['Immediate gap', 'Acknowledged in the window for Immediate PAIR. Only db held the row in that pair. The five pairs used separate forks, without repair.'],
  fleetPre: ['Before cut', 'Acknowledged before Fleet Cut, after the earlier captures. All three restored files kept this order.'],
  fleetWindow: ['Cut window', 'One of 128 orders acknowledged during the Fleet Cut window. All three restored files held it before fresh writes began.'],
  fresh: ['Fresh write', 'One of 64 new orders written to the restored files by fresh servers. The fresh prefix distinguishes it from earlier run orders.'],
};
const observations = [
  ['independent', 'Spaced'], ['repaired', 'After repair'],
  ...trials.map((_, i) => [`immediate${i + 1}`, `Immediate ${i + 1}`]),
  ['fleet', 'Fleet Cut'], ['fresh', 'Fresh writes'],
];
const orderInput = byId('order-id');
const examples = byId('examples');
const membership = byId('membership');
// Clear only result rows: replacing the table itself removes its header and tbody.
const membershipBody = () => membership.tBodies[0] || membership.createTBody();
function clearMembership() {
  membership.hidden = true;
  membershipBody().replaceChildren();
  for (const button of examples.children) button.setAttribute('aria-pressed', false);
}
function trace(value) {
  pause();
  // Hardened: trim, length cap, simple bounded parse — no backtracking.
  const raw = value.trim().toLowerCase();
  const maxIdLen = 64;
  if (raw.length > maxIdLen) {
    byId('identity').textContent = 'Outside this sample';
    byId('explanation').textContent = 'ID exceeds length cap';
    clearMembership();
    return;
  }
  const id = raw.replace(/^(?:(run|fresh)-)?(\d{1,8})$/, (_, prefix, n) =>
    `${prefix || 'run'}-${n.padStart(8, '0')}`);
  const order = orders.find(item => item.id === id);
  for (const button of examples.children) {
    button.setAttribute('aria-pressed', button.dataset.id === id);
  }
  if (!order) {
    byId('identity').textContent = 'Outside this sample';
    byId('explanation').textContent = 'Choose an example or enter a sampled ID. An unlisted ID tells us nothing about whether an order survived.';
    clearMembership();
    return;
  }
  membership.hidden = false;
  orderInput.value = id;
  byId('identity').textContent = `${id} · ${order.payload}`;
  const pair = trials.findIndex((_, i) => order.stages[`immediate${i + 1}`].db) + 1;
  byId('explanation').textContent = outcomes[order.category][1].replace('PAIR', pair);
  membershipBody().innerHTML = observations.map(([key, name], i) => {
    const snapshot = order.stages[key];
    const missing = snapshot.db || (order.category === 'lost' && i < 2);
    const cells = tiers.map(tier => snapshot[tier] ? '<td><span class="yes">Yes</span></td>' :
      `<td><span class="${missing ? 'miss' : ''}">No</span></td>`).join('');
    return `<tr><th scope="row">${name}</th>${cells}</tr>`;
  }).join('');
}
for (const order of orders) {
  byId('order-ids').append(new Option(outcomes[order.category][0], order.id));
}
for (const [key, [label]] of Object.entries(outcomes)) {
  const {id} = orders.find(order => order.category === key);
  const button = document.createElement('button');
  button.type = 'button';
  button.dataset.id = id;
  button.textContent = label;
  const sample = document.createElement('span');
  sample.textContent = id;
  button.append(sample);
  button.onclick = () => trace(id);
  examples.append(button);
}
byId('lookup').onsubmit = event => {
  event.preventDefault();
  trace(orderInput.value);
};
trace(orders.find(order => order.category === 'lost').id);

// Proof certificate hash + offline verification command.
// The certificate hash is SHA-256 over sorted-key JSON without the hash field;
// when served over http(s) we recompute it with WebCrypto and compare. On
// file:// fetch may fail, so the generator-verified hash in the HTML stays.
const canonicalJSON = value => {
  if (Array.isArray(value)) return '[' + value.map(canonicalJSON).join(',') + ']';
  if (value && typeof value === 'object') {
    return '{' + Object.keys(value).sort()
      .map(key => JSON.stringify(key) + ':' + canonicalJSON(value[key])).join(',') + '}';
  }
  return JSON.stringify(value);
};
const hex = buffer => Array.from(new Uint8Array(buffer), b => b.toString(16).padStart(2, '0')).join('');
const certHash = byId('cert-sha256');
const certStatus = byId('cert-status');
const expectedHash = certHash.dataset.expected || '';
const setCertStatus = (text, state) => {
  certStatus.textContent = text;
  certStatus.classList.toggle('ok', state === 'ok');
  certStatus.classList.toggle('bad', state === 'bad');
};
(async () => {
  if (!('fetch' in window) || !('crypto' in window) || !crypto.subtle || typeof TextEncoder === 'undefined') {
    setCertStatus('Generator-provided evidence hash (browser integrity re-check unavailable).', '');
    return;
  }
  try {
    const response = await fetch('assets/v11-proof-certificate.json', {cache: 'no-store'});
    if (!response.ok) throw new Error('HTTP ' + response.status);
    const cert = await response.json();
    const embedded = typeof cert.certificate_hash_sha256 === 'string' ? cert.certificate_hash_sha256 : '';
    const withoutHash = Object.assign({}, cert);
    delete withoutHash.certificate_hash_sha256;
    const digest = hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(canonicalJSON(withoutHash))));
    certHash.textContent = digest;
    if (digest === embedded && (!expectedHash || digest === expectedHash)) {
      setCertStatus('Integrity verified: recomputed SHA-256 matches the evidence summary JSON. Not independent certification.', 'ok');
    } else {
      setCertStatus('Mismatch: recomputed hash, embedded hash and expected hash differ.', 'bad');
    }
  } catch {
    if (expectedHash) certHash.textContent = expectedHash;
    setCertStatus('Showing the generator-verified hash. Serve over http(s) to recompute it from the JSON.', '');
  }
})();

const verifyButton = byId('verify-offline');
const verifyCommand = byId('verify-command');
const verifyFeedback = byId('verify-feedback');
const commandText = verifyCommand.textContent.trim();
let verifyReset;
verifyButton.addEventListener('click', async () => {
  let copied = false;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(commandText);
      copied = true;
    }
  } catch { /* fall through to selection */ }
  if (!copied) {
    try {
      const range = document.createRange();
      range.selectNodeContents(verifyCommand);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      copied = document.execCommand('copy');
    } catch { /* leave the command selected */ }
  }
  verifyFeedback.textContent = copied
    ? `Copied: ${commandText} — run it from the repository root.`
    : `Command selected above: ${commandText} — press Ctrl/Cmd+C to copy.`;
  verifyFeedback.classList.toggle('ok', copied);
  verifyButton.textContent = copied ? 'Copied ✓' : 'Command selected';
  clearTimeout(verifyReset);
  verifyReset = setTimeout(() => { verifyButton.textContent = 'Copy verification command'; }, 2400);
});
