// Deterministic timestamp-driven PNG sequence. Intermediates stay outside the repo.
import { createServer } from "node:http";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { once } from "node:events";
import { resolve } from "node:path";
const deps = resolve(process.env.FILM_DEPS || "/data/tmp/Codex/launch-film-deps", "node_modules");
const puppeteer = createRequire(deps + "/index.cjs")("puppeteer-core");
const work = resolve(process.env.FILM_WORK || "/data/tmp/virtax-film-fixed");
mkdirSync(work, {recursive: true});
const files = {
  "/film.js": "film.js", "/logo.svg": "../../../site/assets/logo.svg",
  "/box.js": deps + "/three/examples/jsm/geometries/RoundedBoxGeometry.js",
  "/three.js": deps + "/three/build/three.module.js",
  "/three.core.js": deps + "/three/build/three.core.js",
};
const server = createServer(async (req, res) => {
  if (req.url.startsWith("/frame/") && req.method === "POST") {
    const chunks = []; for await (const chunk of req) chunks.push(chunk);
    const index = Number(req.url.slice(7));
    if (!Number.isInteger(index) || index < 0 || index > 4079) {res.writeHead(400); return res.end();}
    writeFileSync(`${work}/${String(index).padStart(4,"0")}.png`, Buffer.concat(chunks));
    return res.end();
  }
  if (req.url === "/") return res.end('<!doctype html><meta charset="utf-8"><script type="importmap">{"imports":{"three":"/three.js"}}</script><script type="module" src="/film.js"></script>');
  const file = files[req.url] || (/^\/[a-z0-9-]+\.woff2$/.test(req.url) ? "../../../site/assets/fonts" + req.url : null);
  if (!file) {res.writeHead(404); return res.end();}
  res.setHeader("Content-Type",req.url.endsWith("js") ? "text/javascript" : req.url.endsWith("svg") ? "image/svg+xml" : "font/woff2");
  res.end(readFileSync(file));
}).listen(0,"127.0.0.1");
await once(server,"listening");
const browser = await puppeteer.launch({executablePath: process.env.CHROMIUM || "/usr/bin/chromium", headless:true, protocolTimeout:0, args:["--no-sandbox","--enable-unsafe-swiftshader","--use-angle=swiftshader","--disable-background-timer-throttling"]});
try {
  const page = await browser.newPage(); page.on("pageerror", console.error);
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.waitForFunction("window.paint!==undefined");
  const times = process.argv.slice(2).map(Number);
  const start = Number(process.env.FRAME_START || 0), end = Number(process.env.FRAME_END || 4080);
  await page.evaluate(async ({times,start,end}) => {
    const frames = times.length ? times.map(t=>Math.round(t*60)) : Array.from({length:end-start},(_,i)=>i+start);
    for (const i of frames) {
      const canvas = window.paint(i/60);
      const body = await new Promise(done=>canvas.toBlob(done));
      if (!body || !(await fetch(`/frame/${i}`,{method:"POST",body})).ok) throw Error(`Frame ${i} transfer failed`);
    }
  },{times,start,end});
  console.log(`Rendered ${times.length || end-start} frames into ${work}`);
} finally {await browser.close(); server.close();}
