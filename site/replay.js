/* Interactive replay of a recorded virtax-python run (site/assets/trace.json). */
(function () {
  "use strict";

  const KIND_COLOR = {
    machine: "#161513",
    point: "#c04014",
    disk: "#5e6f5b",
    network: "#6e675c",
    port: "#c04014",
  };
  const LANE = { machine: 110, network: 620, point: 290, disk: 470, port: 470 };

  // Correct the recording's illustrative captions without changing raw output.
  const captions = {
    "02-explore": {
      narration: "Choose the winning plan before the context manager removes all three forks.",
    },
    "03-compare": {
      title: "Compare two fresh forks",
      narration: "Compare two new forks of the original machine. This recording reports no changed paths.",
      code: "seen = virtax_flow.compare(client, left.id, right.id)\nfor path in seen.changed:\n    print('changed  ', path)",
    },
    "04-bisect": {
      title: "Find the broken step by binary search",
      narration: "Check both endpoints, then narrow the range with midpoint checks. The final ‘point’ in the output names the step rerun for confirmation, not the checkpoint restored.",
    },
    "05-canary": {
      narration: "Route a public port to a new fork of prod, then switch it back. The rollback is scripted, not triggered by a measured probe failure.",
      code: "client.port.point(port.id, to=(fork.id, 'eth0', 8080))\n# scripted rollback\nclient.port.point(port.id, to=(source.id, 'eth0', 8080))",
    },
  };

  let trace = null;
  let state = { index: 0, playing: false, timer: null, selected: null };

  const $ = (id) => document.getElementById(id);

  function esc(text) {
    return String(text).replace(/[&<>"]/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;",
    })[c]);
  }

  function idKind(id) {
    if (typeof id !== "string") return "";
    const prefix = id.split("_")[0];
    return ({ mch: "machine", pnt: "point", dsk: "disk", net: "network", prt: "port" })[prefix] || "";
  }

  function shortId(id) {
    if (typeof id !== "string") return "";
    const parts = id.split("_");
    return parts.length > 1 ? parts[0] + "_" + parts[1].slice(0, 6) : id;
  }

  // Probe.at names the state tested, not necessarily the point restored.
  // bisect.py confirms by rerunning the culprit from points[hi - 1]. The
  // recording has no confirmation flag, but only that final check repeats.
  function bisectChecks(detail) {
    const seen = new Set();
    return (detail.probes || []).map((probe, i) => {
      const confirm = i === detail.probes.length - 1 && probe.at > 0 && seen.has(probe.at);
      seen.add(probe.at);
      const from = confirm ? probe.at - 1 : probe.at;
      const label = `#${i + 1} ${confirm ? `confirm step ${probe.at} from` : "at"} checkpoint ${from}`;
      return { ...probe, confirm, from, label, rank: i + 1 };
    });
  }

  /* PointCaptured.of is explicit. Dashed links are inferred from the bisect
     result or from event order within a workflow step. */
  function buildGraph(index) {
    const nodes = new Map();
    const events = [];
    let lastPoint = null;
    let lastDisk = null;
    for (let s = 0; s <= index; s++) {
      // Infer parents only within a workflow step: a disk from an earlier step
      // (often removed) is not the parent of this step's first machine.
      lastPoint = null;
      lastDisk = null;
      const detail = trace.steps[s].detail || {};
      const checks = new Map(bisectChecks(detail).map((p) => [p.branch, p]));
      for (const ev of trace.steps[s].events) {
        const d = ev.data || {};
        const entry = { ...ev, step: s + 1 };
        events.push(entry);
        const id = d.point || d.machine || d.disk || d.network || null;
        const kind = idKind(id);
        if (ev.kind.endsWith("_removed")) {
          if (nodes.has(id)) nodes.get(id).removed = s + 1;
          continue;
        }
        if (!id || !kind) continue;
        let node = nodes.get(id);
        if (!node) {
          node = { id, kind, created: s + 1, removed: null, parent: null,
                   inferred: false, events: [], of: d.of || null };
          nodes.set(id, node);
        }
        node.events.push(entry);
        if (ev.kind === "point_captured") {
          node.parent = d.of || null;
          lastPoint = id;
        } else if (ev.kind === "disk_created") {
          node.parent = lastPoint;
          node.inferred = true;
          lastDisk = id;
        } else if (ev.kind === "machine_created") {
          const check = checks.get(id);
          if (check) {
            // Each serial probe creates its own disk before its machine.
            // The last captured point is still N throughout the search.
            for (const target of [node, nodes.get(lastDisk)]) {
              if (!target) continue;
              target.parent = detail.checkpoints[check.from];
              target.inferred = true;
              target.check = check.label;
            }
          } else {
            node.parent = lastDisk || lastPoint;
            node.inferred = Boolean(node.parent);
          }
        } else if (ev.kind === "network_created") {
          node.parent = null;
        }
      }
    }
    return { nodes, events };
  }

  function renderTabs() {
    const active = document.activeElement;
    const restoreFocus = Boolean(active && active.classList && active.classList.contains("step-tab"));
    $("step-tabs").innerHTML = trace.steps.map((step, i) => `
      <button type="button" role="tab" class="step-tab${i === state.index ? " active" : ""}"
        aria-selected="${i === state.index}" tabindex="${i === state.index ? 0 : -1}"
        aria-controls="replay-grid" data-step="${i}">
        <span class="num">${String(i + 1).padStart(2, "0")}</span>
        <span>${esc(step.title)}</span>
      </button>`).join("");
    const tabs = [...$("step-tabs").querySelectorAll("button")];
    tabs.forEach((btn, i) => {
      btn.addEventListener("click", () => { stop(); go(Number(btn.dataset.step)); });
      btn.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
        e.preventDefault();
        e.stopPropagation();
        const next = Math.max(0, Math.min(tabs.length - 1, i + (e.key === "ArrowRight" ? 1 : -1)));
        stop();
        go(next);
      });
    });
    // Scroll only the strip: autoplay must not move the document or steal focus.
    const strip = $("step-tabs");
    const current = tabs[state.index];
    const tab = current.getBoundingClientRect();
    const bounds = strip.getBoundingClientRect();
    if (tab.left < bounds.left) strip.scrollLeft += Math.floor(tab.left - bounds.left);
    else if (tab.right > bounds.right) strip.scrollLeft += Math.ceil(tab.right - bounds.right);
    if (restoreFocus) current.focus({ preventScroll: true });
  }

  function renderBisect(step) {
    const panel = $("bisect-panel");
    const detail = step.detail || {};
    if (!detail.probe_order) { panel.hidden = true; return; }
    panel.hidden = false;
    const checks = bisectChecks(detail);
    // The ruler reports direct checks only: a rerun does not test the saved point.
    const probes = new Map(checks.filter((p) => !p.confirm).map((p) => [p.at, p]));
    const n = detail.steps;
    let ruler = "";
    for (let i = 0; i <= n; i++) {
      const probe = probes.get(i);
      const rank = probe ? "#" + probe.rank : "";
      const cls = probe ? (probe.ok ? "pass" : "fail") : "unprobed";
      ruler += `<div class="ruler-cell ${cls}${i === detail.first_bad ? " culprit" : ""}"
        title="checkpoint ${i}${probe ? ": " + (probe.ok ? "PASS" : "FAIL") : ": not probed"}">
        <span class="ruler-at">${i}</span>
        <span class="ruler-mark">${rank || "&middot;"}</span>
        <span class="ruler-state">${probe ? (probe.ok ? "PASS" : "FAIL") : ""}</span>
      </div>`;
    }
    $("bisect-ruler").innerHTML = ruler;
    const sequence = checks
      .map((p) => `${esc(p.label)} ${p.ok ? "PASS" : "FAIL"}`)
      .join(" &rarr; ");
    const confirmation = checks.some((p) => p.confirm) ? " + 1 confirmation" : "";
    $("bisect-probes").innerHTML =
      `<strong>First bad step: ${detail.first_bad} of ${n}</strong> &mdash; ` +
      `culprit <code>${esc((detail.culprit || []).join(" "))}</code>. ` +
      `${detail.steps} initial step executions${confirmation}, ${detail.checks_run} health checks ` +
      `vs ${detail.naive_replay_steps} step executions replaying prefixes from cold. ` +
      `Checks: ${sequence}.`;
  }

  function renderDag(graph, stepNo) {
    const svg = $("dag");
    const visible = [...graph.nodes.values()].filter((n) => state.showRemoved || !n.removed);
    const byId = new Map(visible.map((n) => [n.id, n]));
    const lanes = {};
    for (const node of visible) {
      (lanes[node.kind] = lanes[node.kind] || []).push(node);
    }
    const positions = new Map();
    const rowHeight = 54;
    let maxRows = 1;
    for (const kind of Object.keys(lanes)) {
      lanes[kind].forEach((node, i) => positions.set(node.id, { x: LANE[kind], y: 56 + i * rowHeight }));
      maxRows = Math.max(maxRows, lanes[kind].length);
    }
    const height = Math.max(320, 56 + maxRows * rowHeight + 40);
    svg.setAttribute("viewBox", `0 0 780 ${height}`);

    let out = `<defs><marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4"
      markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M0 0 L8 4 L0 8 z" fill="#a39b8f"/></marker></defs>`;
    for (const node of visible) {
      const parent = node.parent && byId.get(node.parent);
      if (!parent) continue;
      const a = positions.get(parent.id), b = positions.get(node.id);
      const midX = (a.x + b.x) / 2;
      out += `<path d="M${a.x + 12} ${a.y} C ${midX} ${a.y}, ${midX} ${b.y}, ${b.x - 12} ${b.y}"
        fill="none" stroke="${node.inferred ? "#a39b8f" : KIND_COLOR[node.kind]}"
        stroke-width="1.4" ${node.inferred ? 'stroke-dasharray="4 4"' : ""}
        marker-end="url(#arrow)" opacity="0.8"/>`;
    }
    for (const node of visible) {
      const pos = positions.get(node.id);
      const color = KIND_COLOR[node.kind] || "#161513";
      const dead = Boolean(node.removed);
      const sel = state.selected === node.id;
      const current = node.created === stepNo ? " current" : "";
      const label = `${node.kind} ${node.id}${node.check ? `, check ${node.check}, parent ${node.parent}` : ""}`;
      out += `<g class="dag-node${dead ? " dead" : ""}${sel ? " selected" : ""}${current}" data-id="${esc(node.id)}" tabindex="0" role="button" aria-label="${esc(label)}">
        <rect x="${pos.x - 12}" y="${pos.y - 12}" width="24" height="24" rx="5"
          fill="${dead ? "#f4f1ea" : color}" stroke="${sel ? "#161513" : color}" stroke-width="${sel ? 2.5 : 1.5}"/>
        <text x="${pos.x + 20}" y="${pos.y - 2}" class="dag-id">${esc(shortId(node.id))}</text>
        <text x="${pos.x + 20}" y="${pos.y + 13}" class="dag-sub">${esc(node.kind)}${dead ? " · removed @" + node.removed : ""}</text>
      </g>`;
    }
    if (!visible.length) {
      out += `<text x="40" y="60" class="dag-sub">No control-plane objects created in this step.</text>`;
    }
    svg.innerHTML = out;
    svg.querySelectorAll(".dag-node").forEach((g) => {
      const show = () => {
        state.selected = g.dataset.id;
        renderDag(graph, stepNo);
        renderDetail(graph.nodes.get(state.selected));
        const again = [...svg.querySelectorAll(".dag-node")]
          .find((node) => node.dataset.id === state.selected);
        if (again) again.focus();
      };
      g.addEventListener("click", show);
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          e.stopPropagation();
          show();
        }
      });
    });
    if (state.selected && !byId.has(state.selected)) {
      state.selected = null;
      $("node-detail").hidden = true;
    }
  }

  function renderDetail(node) {
    const box = $("node-detail");
    if (!node) { box.hidden = true; return; }
    box.hidden = false;
    box.innerHTML = `<span class="kicker">${esc(node.kind)}</span>
      <code>${esc(node.id)}</code>
      <p>Created in workflow step ${node.created}${node.removed ? ", removed in workflow step " + node.removed : ", still present"}.
        ${node.check ? `Check ${esc(node.check)}. Inferred parent: <code>${esc(node.parent)}</code>.` :
          node.parent ? "Derived from <code>" + esc(shortId(node.parent)) + "</code>" +
          (node.inferred ? " (parent inferred from event order)" : " (<code>PointCaptured.of</code>)") + "." : ""}
        ${node.events.length} events observed.</p>`;
  }

  function renderEventStream(events, stepNo) {
    const upto = events.filter((e) => e.step <= stepNo);
    $("event-counter").textContent = `${upto.length} of ${trace.counts.events}`;
    $("event-stream").innerHTML = upto.slice(-60).reverse().map((e) => {
      const d = e.data || {};
      const target = d.point || d.machine || d.disk || d.network || "";
      return `<div class="ev"><span class="ev-step">${String(e.step).padStart(2, "0")}</span>
        <span class="ev-kind">${esc(e.kind)}</span>
        <code>${esc(shortId(target))}</code></div>`;
    }).join("");
  }

  function render() {
    const step = trace.steps[state.index];
    const stepNo = state.index + 1;
    $("step-index").textContent = `${String(stepNo).padStart(2, "0")} / ${String(trace.steps.length).padStart(2, "0")}`;
    $("step-title").textContent = step.title;
    $("step-narration").textContent = step.narration;
    $("step-call").textContent = step.call || "";
    $("step-code").textContent = step.code;
    $("step-output").textContent = step.output.length ? step.output.join("\n") : "(no output)";
    $("scrub").value = String(stepNo);
    $("scrub-out").textContent = `${stepNo} / ${trace.steps.length}`;
    $("play").textContent = state.playing ? "Pause" : "Play";
    renderTabs();
    renderBisect(step);
    const graph = buildGraph(state.index);
    renderDag(graph, stepNo);
    renderEventStream(graph.events, stepNo);
    if (state.selected) renderDetail(graph.nodes.get(state.selected));
  }

  function go(index) {
    if (!trace) return;
    state.index = Math.max(0, Math.min(trace.steps.length - 1, index));
    state.selected = null;
    $("node-detail").hidden = true;
    render();
  }

  function stop() {
    state.playing = false;
    if (state.timer) clearInterval(state.timer);
    state.timer = null;
    $("play").textContent = "Play";
  }

  function start() {
    if (!trace) return;
    if (state.index === trace.steps.length - 1) go(0);
    state.playing = true;
    $("play").textContent = "Pause";
    state.timer = setInterval(() => {
      if (state.index >= trace.steps.length - 1) { stop(); return; }
      go(state.index + 1);
      if (state.index >= trace.steps.length - 1) stop();
    }, Number($("speed").value));
  }

  function setPlaybackEnabled(enabled) {
    for (const id of ["prev", "play", "next", "scrub", "speed", "show-removed"]) {
      $(id).disabled = !enabled;
      $(id).setAttribute("aria-disabled", String(!enabled));
    }
  }

  async function loadTrace() {
    stop();
    trace = null;
    setPlaybackEnabled(false);
    $("retry").disabled = true;
    $("load-status").textContent = "Loading recording… Playback is unavailable until it loads.";
    $("step-title").textContent = "Loading the recording…";
    $("step-narration").textContent = "";
    try {
      const response = await fetch("assets/trace.json", { cache: "no-cache" });
      if (!response.ok) throw new Error(response.status);
      trace = await response.json();
      if (!Array.isArray(trace.steps) || !trace.steps.length) throw new Error("Empty recording");
      trace.steps = trace.steps.map((step) => ({ ...step, ...captions[step.id] }));
      $("event-count").textContent = String(trace.counts.events);
      $("scrub").max = String(trace.steps.length);
      state.index = 0;
      render();
    } catch (error) {
      trace = null;
      $("step-title").textContent = "Could not load the recording";
      const guidance = location.protocol === "file:"
        ? "Serve this page over HTTP: python3 -m http.server -d site, then open http://localhost:8000/replay.html."
        : "Check your connection and retry. If this persists, the recording may be temporarily unavailable; try again later.";
      $("step-narration").textContent = guidance;
      $("load-status").textContent = `Recording unavailable. Playback is disabled. ${guidance}`;
      $("retry").hidden = false;
      $("retry").disabled = false;
      return;
    }
    setPlaybackEnabled(true);
    $("load-status").textContent = "Recording loaded. Playback is ready.";
    if (document.activeElement === $("retry")) $("play").focus({ preventScroll: true });
    $("retry").hidden = true;
  }

  function init() {
    // Tab titles and transport controls can wrap at narrow widths or high zoom.
    const controls = document.querySelector(".replay-controls");
    new ResizeObserver(() => {
      $("main").style.setProperty("--controls-height", `${controls.offsetHeight}px`);
    }).observe(controls);
    $("retry").addEventListener("click", loadTrace);
    $("prev").addEventListener("click", () => { stop(); go(state.index - 1); });
    $("next").addEventListener("click", () => { stop(); go(state.index + 1); });
    $("play").addEventListener("click", () => (state.playing ? stop() : start()));
    $("scrub").addEventListener("input", (e) => { stop(); go(Number(e.target.value) - 1); });
    $("speed").addEventListener("change", () => { if (state.playing) { stop(); start(); } });
    $("show-removed").addEventListener("change", (e) => {
      if (!trace) return;
      state.showRemoved = e.target.checked;
      render();
    });
    document.addEventListener("keydown", (e) => {
      if (!trace) return;
      if (e.target.closest("input, select, textarea, button, a, [role=region], [role=button]")) return;
      if (e.key === "ArrowRight") { stop(); go(state.index + 1); }
      if (e.key === "ArrowLeft") { stop(); go(state.index - 1); }
      if (e.key === " ") { e.preventDefault(); state.playing ? stop() : start(); }
    });
    loadTrace();
  }

  init();
})();
