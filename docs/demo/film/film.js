/* Deterministic 1920×1080 motion deck. Every visual is a pure function of t. */
(function () {
  "use strict";

  const SCENES = [
    { id: "open", theme: "dark", min: 6.0, narration:
      "Fork one running machine into many futures, and keep the winner. Every line you see comes from a real run." },
    { id: "position", theme: "paper", min: 8.5, narration:
      "The official Python SDK now exists. This entry installs as virtax flow beside it, adapts that client, and adds the workflow layer on memory points: speculation, checkpointed bisect, canary rollbacks, and warm-VM tests." },
    { id: "terminal", theme: "dark", min: 10.5, narration:
      "Real gRPC calls over the control API: a network, a boot disk, a machine, streaming exec, files without SSH, a point, and a fork." },
    { id: "fork", theme: "paper", min: 8.0, narration:
      "In virtax, a fork is four steps you own: capture running memory, copy on write the boot disk, start from the point, and route a port." },
    { id: "speculate", theme: "paper", min: 9.0, narration:
      "Speculative execution runs three plans from one memory point. One fails, the fastest success wins, and the losers and the point are cleaned up." },
    { id: "bisect", theme: "dark", min: 12.5, narration:
      "And virtax dot bisect finds the exact step that broke a migration. Eight steps run once, nine memory points, six health checks including a confirmation, and step six is the culprit. That pays off when the check is expensive or unsafe mid workflow; for a cheap check, linear in place is simpler." },
    { id: "canary", theme: "paper", min: 8.0, narration:
      "Compare diffs the branches. Canary routes a public port to the winner and flips it back when the probe fails." },
    { id: "tests", theme: "dark", min: 8.5, narration:
      "The pytest kit gives every test a warm fork of one golden machine. The full suite passes hermetically without KVM. Those capture medians are virtax's published numbers, not ours." },
    { id: "oracle", theme: "paper", min: 8.5, narration:
      "Independent proof: this SDK and the official virtax zero point one point nineteen agree on twenty seven of twenty seven semantic checks against the same fake. That caught a real wire defect." },
    { id: "close", theme: "dark", min: 8.0, narration:
      "No KVM here, so no real-cluster run is claimed. One command on a KVM host produces the conformance report. Explore the recorded replay and the repo." },
  ];

  const TERMINAL = [
    ["$ python examples/demo.py", "prompt"],
    ["network   net_b5545f…  checkout", ""],
    ["boot disk dsk_29444b…  ready=True", ""],
    ["machine   mch_656c54…  checkout-1  running", "ok"],
    ["exec      hostname -> checkout-1", ""],
    ["file      /srv/index.html -> 'checkout v1'", ""],
    ["point     pnt_eda868…  ready=True", "signal"],
    ["          (memory, devices and disks at one instant)", "dim"],
    ["fork      mch_854299…  checkout-canary  running", "ok"],
    ["          capture -> copy boot disk -> start", "dim"],
    ["compare   original='checkout v1'  fork='checkout v2'", ""],
    ["port      198.51.100.0:2000 -> fork:eth0:8080", "signal"],
    ["typed     missing: no-such-machine", "dim"],
  ];

  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const ease = (x) => 1 - Math.pow(1 - clamp(x), 3);

  function show(el, s, at, dur = 0.45, rise = 20) {
    const p = ease((s - at) / dur);
    el.style.opacity = String(p);
    el.style.transform = `translateY(${(1 - p) * rise}px)`;
  }

  function populate() {
    const body = $("#term-lines");
    body.innerHTML = TERMINAL.map(([text, style]) =>
      `<div class="tline ${style}">${text.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</div>`
    ).join("");

    const chain = $("#bisect-chain");
    chain.innerHTML = Array.from({ length: 9 }, (_, i) =>
      `<div class="bcell${i === 6 ? " bad" : ""}" data-cell="${i}">
        <div class="dot"></div><div class="lbl">${i === 0 ? "start" : "step " + i}</div></div>`
    ).join("");

    const ruler = $("#bisect-ruler");
    // The exact probe order recorded by scripts/record_trace.py.
    const probes = { 8: [1, "FAIL"], 0: [2, "PASS"], 4: [3, "PASS"], 6: [4, "FAIL"], 5: [5, "PASS"] };
    // probe #6 re-runs the culprit step and check for confirmation
    document.querySelector('[data-rcell="6"] .rank').textContent = "#4,#6";
    ruler.innerHTML = Array.from({ length: 9 }, (_, i) => {
      const p = probes[i];
      return `<div class="rcell${p ? (p[1] === "PASS" ? " pass" : " fail") : ""}${i === 6 ? " culprit" : ""}"
        data-rcell="${i}" data-rank="${p ? p[0] : 0}">
        <span class="rank">${p ? "#" + p[0] : "&middot;"}</span>${i}<span class="verdict">${p ? p[1] : ""}</span></div>`;
    }).join("");
  }

  let durations = SCENES.map((s) => s.min);
  let cumulative = [];
  let total = 0;

  function recalc() {
    cumulative = [];
    total = 0;
    for (const d of durations) { cumulative.push(total); total += d; }
  }
  recalc();

  function sceneFromTime(t) {
    for (let i = cumulative.length - 1; i >= 0; i--) {
      if (t >= cumulative[i]) return i;
    }
    return 0;
  }

  function renderScene(scene, s, d, t, index) {
    const fade = 0.45;
    let alpha = clamp(s / fade) * clamp((d - s) / fade);
    alpha = ease(alpha * 2);
    scene.style.opacity = String(alpha);
    scene.style.visibility = alpha > 0.005 ? "visible" : "hidden";
    scene.style.transform = `translateY(${(1 - ease(s / 0.6)) * 14}px)`;

    const id = scene.dataset.scene;
    if (id === "open") {
      $$(".code-line", scene).forEach((el, i) => show(el, s, 0.3 + i * 0.55));
      const rows = $$(".race-row", scene);
      rows.forEach((row, i) => {
        const at = 2.0 + i * 0.3;
        const w = ease((s - at) / (i === 1 ? 1.1 : 1.9)) * (i === 1 ? 34 : (i === 0 ? 96 : 72));
        $(".track i", row).style.width = w + "%";
        if (s > at + 1.1) {
          $(".verdict", row).style.opacity = String(ease((s - at - 1.1) / 0.35));
        }
      });
      if (s > 4.2) rows[0].classList.add("win"); else rows[0].classList.remove("win");
    }
    if (id === "position") {
      show($("h1", scene), s, 0.2, 0.6);
      show($$(".col-card", scene)[0], s, 1.1, 0.6);
      show($$(".col-card", scene)[1], s, 2.0, 0.6, 28);
    }
    if (id === "terminal") {
      const lines = $$(".tline", scene);
      const step = (d - 1.6) / lines.length;
      lines.forEach((el, i) => {
        const p = ease((s - 0.5 - i * step) / 0.3);
        el.style.opacity = String(p);
        el.classList.toggle("active", s >= 0.5 + i * step && s < 0.5 + (i + 1) * step);
      });
    }
    if (id === "fork") {
      show($("h2", scene), s, 0.2, 0.6);
      $$(".fs-step", scene).forEach((el, i) => show(el, s, 0.9 + i * 1.0, 0.6));
    }
    if (id === "speculate") {
      show($("h2", scene), s, 0.2, 0.6);
      show($(".spec-origin", scene), s, 0.8, 0.6);
      const branches = $$(".spec-branch", scene);
      branches.forEach((row, i) => {
        const at = 1.6 + i * 0.25;
        const pct = ease((s - at) / (i === 1 ? 1.2 : 2.5)) * (i === 1 ? 42 : (i === 0 ? 100 : 78));
        $(".bar i", row).style.width = pct + "%";
        if (s > at + 1.3) $(".res", row).style.opacity = String(ease((s - at - 1.3) / 0.3));
        row.classList.toggle("failed", i === 1 && s > at + 1.3);
      });
      show($(".spec-winner", scene), s, 5.0, 0.6);
    }
    if (id === "bisect") {
      show($("h2", scene), s, 0.2, 0.6);
      $$(".bcell", scene).forEach((el, i) => show(el, s, 0.7 + i * 0.22, 0.3, 8));
      $$(".rcell", scene).forEach((el) => {
        const rank = Number(el.dataset.rank);
        const at = 3.0 + (rank ? rank * 1.05 : 0);
        show(el, s, at, 0.35, 8);
      });
      $$(".bisect-stats > div", scene).forEach((el, i) => show(el, s, 3.4 + i * 0.55, 0.5));
    }
    if (id === "canary") {
      show($("h2", scene), s, 0.2, 0.6);
      $$(".diff-line", scene).forEach((el, i) => show(el, s, 0.9 + i * 0.55, 0.35, 8));
      const prod = $('[data-route="prod"]', scene);
      const fork = $('[data-route="fork"]', scene);
      show(prod, s, 2.4, 0.4);
      show(fork, s, 3.4, 0.4);
      prod.classList.toggle("live", s > 2.8 && s < 4.4);
      fork.classList.toggle("live", s >= 4.4 && s < 6.2);
      if (s >= 6.2) prod.classList.add("live");
      else prod.classList.remove("live");
      show($(".probe-note", scene), s, 4.0, 0.4);
    }
    if (id === "tests") {
      show($("h2", scene), s, 0.2, 0.6);
      show($(".golden", scene), s, 1.0, 0.5);
      $$(".wf", scene).forEach((el, i) => show(el, s, 1.8 + i * 0.45, 0.4));
      show($(".test-stats", scene), s, 4.0, 0.5);
    }
    if (id === "oracle") {
      show($("h2", scene), s, 0.2, 0.6);
      $$(".of-box, .of-arrow", scene).forEach((el, i) => show(el, s, 0.9 + i * 0.35, 0.4, 10));
      show($(".oracle-result", scene), s, 3.0, 0.6);
      show($(".foot-note", scene), s, 4.6, 0.5);
    }
    if (id === "close") {
      show($("h2", scene), s, 0.2, 0.6);
      show($(".close-cmd", scene), s, 1.6, 0.5);
      show($$(".close-links > div", scene)[0], s, 2.8, 0.5);
      show($$(".close-links > div", scene)[1], s, 3.4, 0.5);
    }
  }

  function renderAt(t) {
    const index = sceneFromTime(t);
    const s = t - cumulative[index];
    const d = durations[index];
    document.getElementById("stage").dataset.theme = SCENES[index].theme;
    $$(".scene").forEach((scene, i) => {
      if (i === index) renderScene(scene, s, d, t, i);
      else {
        scene.style.opacity = "0";
        scene.style.visibility = "hidden";
      }
    });
    $("#progress-fill").style.width = (100 * clamp(t / total)) + "%";
    $("#chrome-meta").textContent = `0${index + 1} / 0${SCENES.length}  ·  virtax holiday hackathon`;
    const cap = SCENES[index].narration;
    const capEl = $("#captions");
    capEl.innerHTML = `<span>${cap.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</span>`;
    const inAlpha = clamp(s / 0.25) * clamp((d - s) / 0.35);
    capEl.style.opacity = String(ease(inAlpha * 2) * 0.98);
  }

  populate();
  window.FILM = {
    scenes: SCENES,
    setDurations(list) { durations = list.slice(); recalc(); },
    get total() { return total; },
    renderAt,
  };
  renderAt(0);
  // scenes.json is the single source of truth for timings and voiceover text.
  fetch("scenes.json")
    .then((r) => r.json())
    .then((spec) => {
      for (const item of spec) {
        const scene = SCENES.find((s) => s.id === item.id);
        if (scene) { scene.min = item.min; scene.narration = item.narration; }
      }
      durations = SCENES.map((s) => s.min);
      recalc();
      const query = new URLSearchParams(location.search).get("t");
      if (query !== null) {
        const t = Number(query);
        if (Number.isFinite(t)) renderAt(t);
      }
      window.__ready = true;
    })
    .catch(() => { window.__ready = true; });
})();
