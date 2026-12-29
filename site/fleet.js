const byId = id => document.getElementById(id);
const modes = document.querySelectorAll('[data-mode]');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const scrub = byId('scrub');
const play = byId('play');
const messages = {
  quiesce: 'Quiesce RPC sent.',
  'quiesce-ack': 'Quiesce acknowledged. Writer fenced.',
  'reply-lost': 'Quiesce reply dropped after fencing. Abort the cut.',
  'capture-error': 'Capture rejected. Roll back.',
  capture: 'Capture requested',
  'write-refused': 'Forced write refused during quiesce.',
  ready: 'Point ready',
  resume: 'Resume RPC sent.',
  'resume-ack': 'Resume acknowledged. Writer released.',
};

function start(data) {
  let mode, run, step, timer;
  let speed = 1;

  function render(position) {
    position = Math.max(0, Math.min(run.events.length, position));
    step = position;
    scrub.value = step;
    const done = step === run.events.length;
    if (done) pause();
    byId('back').disabled = step === 0;
    byId('forward').disabled = done;
    byId('count').textContent = `Step ${step} / ${run.events.length}`;
    const events = run.events.slice(0, step);
    const last = events.at(-1);
    const live = events.filter(e => e.kind === 'advance').at(-1)?.epochs ?? run.initial;
    const count = kind => events.filter(e => e.kind === kind).length;
    const prepared = count('quiesce-ack');
    const released = count('resume-ack');
    const independent = mode === 'independent';
    const fenced = prepared === data.tiers.length && !count('resume');
    byId('lanes').classList.toggle('fenced', fenced);
    byId('barrier').textContent = independent ? 'No barrier' : count('resume') ?
      `Resumed ${released}/${run.resumed.length}` : `Barrier ${prepared}/${data.tiers.length}`;
    byId('writes').textContent = independent ? 'Writes open' : `Writes refused: ${count('write-refused')}`;
    byId('result').textContent = done ? run.status : fenced ? 'Writers fenced' :
      count('reply-lost') ? 'Rolling back' : run.cut_id ? `Cut ${run.cut_id.slice(0, 8)}` : 'Independent';

    // Rebuild from the prefix so backward steps and arbitrary seeks agree.
    byId('lanes').replaceChildren(...data.tiers.map((tier, index) => {
      const mid = run.machines[index];
      const lane = events.filter(e => e.machine === mid);
      const find = kind => lane.find(e => e.kind === kind);
      const phase = name => independent ? 'n/a' : find(name + '-ack') ? 'acked' :
        name === 'quiesce' && find('reply-lost') ? 'lost' : find(name) ? 'RPC' : null;
      const point = find('ready')?.point;
      const values = [tier, live[index], phase('quiesce'), find('capture') && 'sent',
        point && 'ready', phase('resume'), point && (run.restored && done ? run.restored[index] : find('capture').epoch)];
      const row = document.createElement('tr');
      row.classList.toggle('active', last?.machine === mid);
      values.forEach((value, i) => {
        const cell = document.createElement(i ? 'td' : 'th');
        if (!i) cell.scope = 'row';
        cell.textContent = value ?? '·';
        if (value == null || value === 'n/a') cell.className = 'pending';
        if (value === 'lost' || (i === 6 && independent)) cell.className = 'warn';
        if (i === 6 && point) cell.title = point;
        row.append(cell);
      });
      return row;
    }));

    let text = independent ? 'Writers start together. Each capture follows a new write.' :
      `All three writers start at epoch ${live[0]}.`;
    if (done && mode === 'failure') text = 'No points. Web and db resumed; cache was never contacted.';
    else if (done && mode === 'rollback') text = 'Capture failed after one point. All three writers resumed; the owned point was removed.';
    else if (last?.kind === 'restore') text = `Restored ${last.epochs.join(', ')} · Live ${live.join(', ')}.`;
    else if (last?.kind === 'advance') text = `Write accepted on every tier → ${live.join(', ')}.`;
    else if (last) {
      const tier = data.tiers[run.machines.indexOf(last.machine)];
      text = `${tier} → ${messages[last.kind]}`;
      if (last.point) text += ` · ${last.point}`;
      if (last.kind === 'capture') text += ` at epoch ${last.epoch}.`;
    }
    byId('status').textContent = text;
  }

  function pause() {
    clearInterval(timer);
    timer = null;
    play.textContent = 'Play';
  }

  function resume() {
    if (step === run.events.length) render(0);
    play.textContent = 'Pause';
    timer = setInterval(() => render(step + 1), 1100 / speed);
  }

  function seek(position) {
    pause();
    render(position);
  }

  function select(name) {
    mode = name;
    run = data[name];
    modes.forEach(button => button.setAttribute('aria-pressed', button.dataset.mode === name));
    scrub.max = run.events.length;
    seek(run.events.length);
  }

  modes.forEach(button => button.onclick = () => select(button.dataset.mode));
  play.onclick = () => timer ? pause() : resume();
  byId('restart').onclick = () => seek(0);
  byId('back').onclick = () => seek(step - 1);
  byId('forward').onclick = () => seek(step + 1);
  scrub.oninput = () => seek(scrub.valueAsNumber);
  byId('speed').onclick = () => {
    speed = speed === 4 ? 1 : speed * 2;
    byId('speed').textContent = `Speed ${speed}×`;
    if (timer) { pause(); resume(); }
  };
  motion.onchange = () => { if (motion.matches) seek(run.events.length); };
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("input, select, textarea, button, a")) return;
    if (e.key === "ArrowRight") { seek(step + 1); }
    else if (e.key === "ArrowLeft") { seek(step - 1); }
    else if (e.key === " ") { e.preventDefault(); if (timer) pause(); else resume(); }
  });
  select('fleet');
  if (!motion.matches) resume();
}

fetch(byId('trace').href).then(response => {
  if (!response.ok) throw Error(response.status);
  return response.json();
}).then(start).catch(() => {
  byId('status').textContent = 'Recording unavailable. Serve this page over HTTP or see the captured runs below.';
  document.querySelectorAll('#player button, #scrub').forEach(control => control.disabled = true);
});
