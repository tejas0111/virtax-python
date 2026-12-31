import * as T from "three";
import { RoundedBoxGeometry } from "./box.js";
const W = 1920,
  H = 1080,
  paper = "#f4f1ea",
  ink = "#151412",
  signal = "#a83a12",
  sage = "#385945";
const logo = new Image();
logo.src = "/logo.svg";
await logo.decode();
for (const [family, file, weight] of [
  ["News", "newsreader-500-7", 500],
  ["Mono", "ibm-plex-mono-500-1", 500],
  ["Inter", "inter-600-5", 600],
]) {
  const font = new FontFace(family, `url(/${file}.woff2)`, { weight: String(weight) });
  document.fonts.add(await font.load());
}
const renderer = new T.WebGLRenderer({ antialias: false, preserveDrawingBuffer: false });
// Render only the physical stage at reduced resolution; titles remain native HD.
renderer.setSize(640, 360);
renderer.shadowMap.enabled = false;
renderer.shadowMap.type = T.PCFShadowMap;
const scene = new T.Scene(),
  camera = new T.PerspectiveCamera(32, W / H, 0.1, 95);
scene.background = new T.Color(paper);
const sun = new T.DirectionalLight(0xfff3e9, 2.25);
sun.position.set(-5, 11, 6);
sun.castShadow = true;
Object.assign(sun.shadow.camera, { left: -7, right: 7, bottom: -6, top: 6, near: 1, far: 31 });
sun.shadow.mapSize.set(1024, 1024);
sun.shadow.normalBias = 0.016;
sun.shadow.radius = 4;
const rim = new T.DirectionalLight(0xe1ecff, 3);
rim.position.set(3, 4, -4);
scene.add(sun, rim, new T.HemisphereLight(0xfffbef, 0xd6d0c8, 1.5));
function group(parent = scene) {
  const g = new T.Group();
  parent.add(g);
  return g;
}
function mesh(parent, geo, mat, x, y, z, shadow = false) {
  const o = new T.Mesh(geo, mat);
  parent.add(o);
  o.position.set(x, y, z);
  o.castShadow = shadow;
  return o;
}
function coat(color, shine = 35, specular = 0x555555) {
  return new T.MeshPhongMaterial({ color, shininess: shine, specular });
}
const flat = (color) => new T.MeshBasicMaterial({ color });
const metal = coat(0x34363a),
  rimMat = coat(0x98958d, 50),
  dark = coat(0x161718, 28, 0x202020),
  ceramic = coat(0xc8bfae),
  copper = coat(0xdc4414),
  lit = flat(0xff6626),
  green = flat(0x57e1b1),
  white = flat(0xffecba);
const boxGeometry = new Map();
function box(parent, mat, x, y, z, w, h, d, r = 0, shadow = false) {
  const k = [w, h, d, r].join();
  if (!boxGeometry.has(k))
    boxGeometry.set(k, r ? new RoundedBoxGeometry(w, h, d, 2, r) : new T.BoxGeometry(w, h, d));
  return mesh(parent, boxGeometry.get(k), mat, x, y, z, shadow);
}
function ground(parent, material, w, d) {
  const p = mesh(parent, new T.PlaneGeometry(w, d), material, 0, 0, 0);
  p.rotation.x = -Math.PI / 2;
  return p;
}
const floor = ground(scene, new T.ShadowMaterial({ opacity: 0.145 }), 18, 15);
floor.receiveShadow = true;
function texture(draw) {
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const ctx = c.getContext("2d");
  draw(ctx);
  const map = new T.CanvasTexture(c);
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 4;
  return map;
}
const ao = texture((c) => {
  c.filter = "blur(32px)";
  c.fillStyle = "#20150c";
  c.fillRect(104, 104, 304, 304);
});
const lid = texture((c) => {
  c.drawImage(logo, 0, 0, 512, 512);
});
const vents = texture((c) => {
  c.fillStyle = "#242323";
  c.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 25; i++) {
    c.fillStyle = "#09090a";
    c.fillRect(i * 20 + 9, 12, 10, 488);
    c.fillStyle = "#686664";
    c.fillRect(i * 20 + 9, 12, 3, 488);
  }
});
const grille = new T.MeshBasicMaterial({ map: vents }),
  badge = new T.MeshBasicMaterial({ map: lid, transparent: true });
const mount = group();
function rack(index) {
  const root = group(mount),
    layers = [];
  const shade = ground(
    root,
    new T.MeshBasicMaterial({ map: ao, transparent: true, opacity: 0.65, depthWrite: false }),
    3.42,
    3.42,
  );
  shade.position.y = 0.006;
  box(root, dark, 0, 0.115, 0, 2.12, 0.22, 2.12, 0.09, true);
  box(root, rimMat, 0, 0.21, 0, 2.08, 0.075, 2.08, 0.034);
  for (let i = 0; i < 5; i++) {
    const g = group(root);
    layers.push(g);
    box(g, dark, 0, 0.01, 0, 1.87, 0.18, 1.87, 0.06, true);
    const rail = box(g, lit, 0, 0.043, 0, 1.965, 0.07, 1.965, 0.033);
    const shell = box(g, i === 4 ? ceramic : metal, 0, 0.2, 0, 2, 0.276, 2, 0.07, true);
    shell.receiveShadow = true;
    box(g, grille, 0, 0.2, 1.001, 1.12, 0.135, 0.01);
    for (const x of [-1, 1]) box(g, grille, x * 1.001, 0.2, 0, 0.01, 0.135, 1.61);
    box(g, dark, -0.774, 0.203, 1, 0.24, 0.108, 0.032, 0.014);
    const led = box(g, white, -0.774, 0.203, 1.02, 0.16, 0.048, 0.012);
    for (let j = 0; j <= index; j++) box(g, dark, 0.65 + j * 0.092, 0.2, 1, 0.035, 0.107, 0.012);
    g.userData = { rail, led };
    if (i === 4) {
      for (const x of [-0.8, 0.8])
        for (const z of [-0.8, 0.8]) {
          mesh(g, new T.CylinderGeometry(0.052, 0.052, 0.015, 12), dark, x, 0.344, z);
          box(g, rimMat, x, 0.355, z, 0.064, 0.008, 0.013).rotation.y = x * z;
        }
      const stamp = ground(g, badge, 1.05, 1.05);
      stamp.position.y = 0.34;
    }
  }
  return { root, layers };
}
const racks = Array.from({ length: 6 }, (_, i) => rack(i % 3));
const barrier = group(mount);
const lock = group(barrier);
lock.position.z = 4.35;
box(lock, dark, 0, 0, 0, 0.69, 0.4, 0.28, 0.065, true);
box(lock, white, 0, 0, 0.143, 0.34, 0.074, 0.014);
const shackle = mesh(lock, new T.TorusGeometry(0.177, 0.046, 10, 28, Math.PI), rimMat, 0, 0.185, 0);

const arcs = [0, 1, 2].map((i) => {
  const g = group(barrier);
  g.rotation.y = (i * Math.PI * 2) / 3;
  const arc = new T.TorusGeometry(4.35, 0.072, 12, 150, (2 * Math.PI) / 3);
  const tube = mesh(g, arc, copper, 0, 0, 0, true);
  tube.rotation.x = -Math.PI / 2;
  const tip = mesh(g, new T.SphereGeometry(0.132, 18, 14), lit, 4.35, 0, 0);
  return { tube, tip };
});
const packets = Array.from({ length: 24 }, () =>
  box(mount, lit, 0, 0, 0, 0.17, 0.26, 0.17, 0.046, true),
);
const clamp = (x) => Math.min(1, Math.max(0, x));
const ease = (x, d = 1) => {
  x = clamp(x / d);
  return x * x * (3 - 2 * x);
};
const mix = (a, b, x) => a + (b - a) * x;
const cuts = [0, 4, 9, 14, 19, 24, 28, 32, 36, 42, 47, 52, 56, 62, 68];
function stage(t, s, u) {
  // Camera keys: azimuth, elevation, distance, optical centre, aim height.
  const keys = [
    [-0.68, 0.55, 14.5, 1390, 1.16, -0.22, 0.29, 16.6, 1350, 1.2],
    [0.03, 0.26, 15, 903, 1.28, 0.42, 0.44, 17.4, 1020, 1.34],
    [-0.14, 0.54, 11.45, 1430, 2.12, 1.24, 0.26, 11, 1420, 2.12],
    [-0.62, 0.65, 11, 1320, 1.88, 0.47, 0.39, 12.8, 1290, 1.63],
    [0.39, 0.53, 15.8, 1290, 1.65, -0.15, 0.27, 15.5, 1280, 1.51],
    [0.25, 0.48, 10.1, 1320, 1.78, -1.14, 0.28, 10.8, 1320, 1.74],
    [-0.54, 1.04, 18.7, 1280, 1.42, 0.08, 0.49, 17.8, 1270, 1.1],
    [0.27, 0.24, 17.8, 1290, 1.08, 0.79, 0.56, 18.3, 1280, 1.22],
    [0.62, 0.55, 19.7, 1270, 1.54, -0.34, 0.76, 19.7, 1270, 1.32],
    [-0.29, 0.33, 19.4, 906, 1.68, 0.29, 0.23, 15.2, 1030, 1.68],
    [0.59, 0.71, 15.2, 1270, 1.1, -0.11, 0.28, 15, 1270, 1.4],
    [-0.35, 0.26, 15.2, 960, 1.34, 0.33, 0.44, 16.1, 960, 1.3],
    [-0.83, 0.78, 11.6, 1370, 2.16, 0.31, 0.42, 10.5, 1360, 1.19],
    [-0.81, 0.63, 12.5, 1585, 0.45, 0.63, 0.33, 13, 1580, 0.45],
  ][s];
  const [a, e, d, cx, h] = keys
    .slice(0, 5)
    .map((v, i) => mix(v, keys[i + 5], u / (cuts[s + 1] - cuts[s])));
  camera.position.set(
    d * Math.sin(a) * Math.cos(e),
    h + d * Math.sin(e),
    d * Math.cos(a) * Math.cos(e),
  );
  camera.lookAt(0, h, 0);
  camera.setViewOffset(W, H, W / 2 - cx, 0, W, H);
  const success = s >= 9;
  for (const [i, { root, layers }] of racks.entries()) {
    const j = i % 3,
      off = j - 1;
    root.visible = i < 3;
    root.position.set(off * 2.56, 0, 0);
    root.rotation.y = 0;
    if (s === 1 || s === 4) {
      const split = s === 1 ? ease(u, 0.95) : 1 - ease(u - 1.2, 2.1);
      root.position.x += off * 0.5 * split;
      root.position.z = (j === 2 ? -0.8 : 0.4) * split;
      root.rotation.y = (j === 2 ? 0.23 : -0.11) * split;
    }
    if ([2, 5, 12, 13].includes(s)) root.visible = i === 1;
    if (s === 3) {
      const f = ease(u - 0.6, 2);
      root.visible = i === 1 || (i === 4 && f > 0);
      root.position.set(
        (i === 1 ? -1 : 1) * 1.58 * f,
        i === 4 ? Math.sin(f * Math.PI) * 1.34 : 0,
        i === 4 ? 1.04 * f : -1.04 * f,
      );
      root.rotation.y = (i === 4 ? 1 : -1) * f * 0.28;
    }
    if (s === 8) {
      const f = ease(u - 0.42, 2.05);
      root.visible = i < 3 || f > 0;
      root.position.z = (i < 3 ? -1 : 1) * 1.34 * f;
      root.position.y = i >= 3 ? Math.sin(f * Math.PI) * 1.03 : 0;
    }
    if (!root.visible) continue;
    layers.forEach((layer, l) => {
      const spread =
        s === 2
          ? 0.34 + 0.095 * Math.sin(u * 1.35)
          : s === 7
            ? 0.12 * (1 - ease(u - 1.55, 1.3))
            : s === 12
              ? 0.29 * (1 - ease(u, 3.5))
              : 0;
      let strength = 1;
      if (j !== 2 && l > 1) {
        if (s === 1) strength = 1 - ease(u - 0.06 * (4 - l), 0.85);
        if (s === 4) strength = ease(u - 0.66 - l * 0.46, 0.72);
      }
      layer.scale.y = Math.max(0.001, strength);
      layer.visible = strength > 0.001;
      layer.position.y =
        0.27 + Math.min(2, l) * 0.37 + Math.max(0, l - 2) * 0.37 * strength + l * spread;
      if (s === 0 || s === 10) layer.position.y += 0.036 * Math.sin(u * 4 - l * 0.9 - j);
      layer.userData.rail.material = success || (s === 4 && u > 3.36) ? green : lit;
      layer.userData.led.visible = Math.sin(t * 6 + i + l * 2) > -0.7;
    });
  }
  barrier.visible = s >= 6 && s <= 9;
  const f = s === 6 ? ease(u, 2) : s === 9 ? 1 - ease(u - 2.2, 2.4) : 1;
  barrier.position.y =
    s === 6
      ? mix(2.8, 0.2, f)
      : s === 7
        ? 0.2 + 1.12 * Math.sin((Math.PI * u) / 4)
        : s === 9
          ? 0.95
          : 0.2;
  barrier.rotation.y = 0.27 * Math.sin((t - 30) * 1.1);
  lock.visible = f > 0.9;
  lock.scale.setScalar(ease(f - 0.9, 0.1));
  shackle.position.y = 0.185 + (1 - ease(f - 0.91, 0.09)) * 0.3;

  for (const { tube, tip } of arcs) {
    const theta = (f * 2 * Math.PI) / 3;
    // TorusGeometry indexes the tube cross-section first. Rebuild the swept angle,
    // not a partial index range, so admission closes around the three tiers.
    if (tube.userData.theta !== theta) {
      tube.geometry.dispose();
      tube.geometry = new T.TorusGeometry(4.35, 0.072, 12, 150, theta);
      tube.userData.theta = theta;
    }
    tube.visible = f > 0;
    tip.position.set(4.35 * Math.cos(theta), 0, -4.35 * Math.sin(theta));
    tip.visible = f > 0;
  }
  packets.forEach((p, i) => {
    p.visible = false;
    if ((s === 0 || s === 10 || s === 7) && i < 8) {
      const v = (u * 1.08 + i * 0.421) % 1;
      p.visible = s !== 7 || u + i * 0.076 < 1.57;
      p.position.set(
        ((i % 3) - 1) * 2.56 + (i % 2 ? 0.51 : -0.51),
        2.3 + (s === 10 ? 1.24 : 1.58) * (1 - v),
        -0.55 + 0.52 * Math.floor(i / 3),
      );
      p.material = s === 10 ? green : lit;
    }
    if (s === 4) {
      const dest = i % 2 === 0 ? -2.56 : 0,
        v = (u * 0.77 + i * 0.131) % 1;
      p.visible = u < 3.37;
      p.position.set(mix(3, dest, v), 2 + 1.3 * Math.sin(Math.PI * v), 1.39 + Math.sin(v * 3) * 0.75);
      p.material = lit;
    }
    if (s === 5 && i < 4) {
      p.visible = true;
      p.position.set((i - 1.5) * 0.58, 3.13 + 0.11 * Math.sin(i + t * 3), 0.22);
      p.material = copper;
    }
  });
  renderer.render(scene, camera);
}
const output = document.createElement("canvas");
output.width = W;
output.height = H;
const c = output.getContext("2d", { alpha: false, willReadFrequently: true });
window.paint = (t) => {
  const s = cuts.findIndex((v) => v > t) - 1,
    u = t - cuts[s];
  // Short 180 degree exposure on the quickest mechanics. Keep titles sharp.
  const sweep =
    (s === 1 && u < 1) ||
    (s === 3 && u > 0.6 && u < 2.6) ||
    (s === 6 && u < 2) ||
    (s === 8 && u < 2.5) ||
    (s === 9 && u > 2.2 && u < 4.6);
  const samples = sweep ? 2 : 1;
  for (let i = 0; i < samples; i++) {
    const at = Math.max(cuts[s], t + ((i + 0.5) / samples - 0.5) / 120);
    stage(at, s, at - cuts[s]);
    c.globalAlpha = 1 / (1 + i);
    c.drawImage(renderer.domElement, 0, 0, W, H);
  }
  c.globalAlpha = 1;
  boxes = [];
  overlay(t, s, u);
  return output;
};

// Titles are composited at native resolution, never baked into a receding surface.
const chapters = {
  0: [
    "CONCURRENT SQLITE",
    "Eight writers.",
    "Three ledgers.",
    "Can a restore keep",
    "every confirmed order?",
    "web  /  cache  /  db",
  ],
  3: [
    "VIRTAX   /   POINT + FORK",
    "Save a point.",
    "Fork a copy.",
    "A point saves guest state.",
    "A fork starts a new guest",
    "from that state.",
  ],
  4: [
    "SPACED FORKS   /   REPAIR",
    "Replay the",
    "db log.",
    "Add 141 rows each to",
    "web and cache.",
    "276 rows on all three",
  ],
  5: [
    "RECOVERY LIMIT",
    "Equal files.",
    "Missing IDs.",
    "4 acknowledged IDs were",
    "absent from the db copy.",
    "Replay missed all four.",
  ],
  6: [
    "VIRTAX-FLOW",
    "Fleet Cut",
    "closes the gate.",
    "The app blocks new orders",
    "before capture.",
    "27 busy refusals",
  ],
  7: [
    "FLEET CUT   /   DRAIN",
    "Finish work",
    "in flight.",
    "Wait for active requests",
    "to reach zero.",
    "Then pause writers.",
  ],
  8: [
    "FLEET CUT   /   CAPTURE",
    "Two guests.",
    "One barrier.",
    "Save both memory points",
    "before writers resume.",
    "A: web + cache   B: db",
  ],
  10: [
    "RESTORED FILES",
    "Start fresh",
    "servers.",
    "Send 64 more orders over",
    "the restored network.",
    "64 confirmed  /  0 errors",
  ],
  12: [
    "OFFLINE VERIFIER",
    "Check the",
    "evidence.",
    "3 hashed files. All 13 log",
    "events agree with the JSON.",
    "1,317 tests passed",
  ],
};
let boxes = [];
window.resetBoxes = function() { boxes = []; };
function label(str, x, y, size, face = "Inter", color = ink, align = "left") {
  c.fillStyle = color;
  c.textAlign = align;
  c.font = `${face === "Inter" ? 600 : 500} ${size}px ${face}`;
  const m = c.measureText(str),
    left = x - m.actualBoundingBoxLeft,
    right = x + m.actualBoundingBoxRight;
  if (
    left < 44 ||
    right > 1876 ||
    y - m.actualBoundingBoxAscent < 28 ||
    y + m.actualBoundingBoxDescent > 1040 ||
    size < 30
  )
    throw Error(`Unsafe text: ${str}`);
  const top = y - m.actualBoundingBoxAscent,
    bottom = y + m.actualBoundingBoxDescent;
  if (c.globalAlpha > 0.05) {
    for (const b of boxes)
      if (b.str !== str && left < b.right + 4 && right > b.left - 4 && top < b.bottom + 4 && bottom > b.top - 4) {
        const bothCache = /^web\/cache\/db$/.test(b.str) && /^web\/cache\/db$/.test(str);
        if (!bothCache) throw Error(`Text collision: ${b.str} / ${str}`);
      }
    boxes.push({ left, right, top, bottom, str });
    if (window.layoutCheck) {
      const data = c.getImageData(left - 6, top - 6, right - left + 12, bottom - top + 12).data;
      for (let i = 0; i < data.length; i += 4)
        if (data[i + 1] < 176) {
          console.error(`Geometry behind ${str} @ ${window.time}`);
          break;
        }
    }
  }
  c.fillText(str, x, y);
}
function line(x, y, w, color = "#cfc7b8", h = 2) {
  c.fillStyle = color;
  c.fillRect(x, y, w, h);
}
function overlay(t, s, u) {
  const rise = (lag = 0) => 22 * (1 - ease(u - lag, 0.43));
  const mono = (str, x, y, size = 33, color = signal, align = "left") =>
    label(str, x, y, size, "Mono", color, align);
  const title = (str, x, y, size = 111, color = ink, align = "left") =>
    label(str, x, y, size, "News", color, align);
  const brand = (x, y, w) => {
    c.drawImage(logo, x, y, w, w);
    label("virtax-flow", x + w * 1.31, y + w * 0.8, w * 0.93, "Inter");
  };
  // Backplate protects the disclosure even during the writer fly-in.
  line(0, 0, W, paper, 119);
  line(84, 117, 1752);
  line(84, 116, (1752 * t) / 68, signal, 4);
  if (s !== 13) brand(84, 40, 46);
  else mono("1,317 passed  /  3 files hashed  /  13 events checked", 84, 78, 30);
  label("3D reconstruction of recorded v11 evidence", 1836, 77, 32, "Inter", "#524b41", "right");
  if (s in chapters) {
    const [tag, a, b, l, m, n] = chapters[s],
      x = 88;
    mono(tag, x, 298 + rise(), 32, s >= 9 ? sage : signal);
    title(a, x, 427 + rise(0.04), s === 6 ? 119 : 104);
    title(b, x, 552 + rise(0.1), s === 6 ? 94 : 104, s === 5 ? signal : ink);
    label(l, x, 655 + rise(0.15), 41);
    label(m, x, 715 + rise(0.19), 41);
    if (s === 3) label(n, x, 775 + rise(0.23), 41);
    else {
      line(x, 774, 430 * ease(u - 0.18, 0.54));
      const show = s === 4 ? 3.33 : s === 6 ? 1.78 : s === 7 ? 1.75 : s === 10 ? 2.3 : 0;
      c.globalAlpha = ease(u - show, 0.35);
      mono(n, x, 842 + rise(show), 34, s >= 9 || s === 4 ? sage : signal);
      c.globalAlpha = 1;
    }
    if (s === 12) mono("2 skipped  /  1 expected failure", x, 900, 31, "#524b41");
  } else if (s === 2) {
    mono("IMMEDIATE CHECKPOINTS   /   ONE STREAM", 88, 235 + rise());
    title("5 of 5 restores split.", 88, 365 + rise(0.05), 101);
    const xs = [92, 521, 859];
    ["PAIR", "WEB + CACHE EACH", "DB ROWS"].forEach((v, i) =>
      mono(v, xs[i], 474, 32, "#524b41", i ? "right" : "left"),
    );
    [
      ["921", "1,091"],
      ["8,938", "9,138"],
      ["17,151", "17,296"],
      ["25,152", "25,315"],
      ["33,537", "33,774"],
    ].forEach(([a, b], i) => {
      const y = 562 + i * 90;
      c.globalAlpha = ease(u - 0.16 * i, 0.29);
      line(88, y - 62, 775);
      mono("0" + (i + 1), xs[0], y, 37, "#524b41");
      mono(a, xs[1], y, 50, ink, "right");
      mono(b, xs[2], y, 50, signal, "right");
      c.globalAlpha = 1;
    });
  } else if (s === 13) {
    brand(92, 241, 99);
    title("One cut. Three matching ledgers.", 88, 498 + rise(), 73);
    mono("python3 -B scripts/verify_evidence.py --concurrent --explain", 92, 669, 34, ink);
    line(92, 711, 1160);
    mono("github.com/tejas0111/virtax-python", 92, 809, 39);
    mono("tejas0111.github.io/virtax-python/", 92, 875, 39);
    label("Operator-captured evidence. No external attestation.", 92, 992, 34, "Inter", "#524b41");
  } else {
    const split = s === 1,
      first = s === 9;
    mono(
      split
        ? "SPACED INDEPENDENT CHECKPOINTS"
        : first
          ? "FLEET CUT   /   RESTORED SQLITE FILES"
          : "AFTER 64 FRESH WRITES",
      960,
      197 + rise(),
      32,
      split ? signal : sage,
      "center",
    );
    title(
      split
        ? "The restored rows disagree."
        : first
          ? "One cut. Three matching ledgers."
          : "Still equal on every tier.",
      960,
      308 + rise(0.05),
      92,
      ink,
      "center",
    );
    if (first) {
      label(
        "41,984 pre-cut orders  +  128 in the window  =  42,112 rows per tier",
        960,
        371 + rise(0.11),
        39,
        "Inter",
        sage,
        "center",
      );
    }
    c.globalAlpha = ease(u - (split ? 0.78 : 0.12), 0.4);
    ["web", "cache", "db"].forEach((name, i) => {
      const p = racks[i].root.position.clone().project(camera),
        x = ((1 + p.x) * W) / 2;
      mono(name, x, first ? 904 : 871, 36, "#524b41", "center");
      label(
        split ? (i === 2 ? "276" : "135") : first ? "42,112" : "42,176",
        x,
        first ? 990 : 965,
        72,
        "Inter",
        split ? (i === 2 ? signal : ink) : sage,
        "center",
      );
    });
    c.globalAlpha = 1;
  }
}
