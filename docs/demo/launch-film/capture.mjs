import {createRequire} from 'node:module';
import {createServer} from 'node:http';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve,extname} from 'node:path';
import {execFileSync} from 'node:child_process';
const require=createRequire(resolve(process.env.FILM_DEPS||'/data/tmp/Codex/editorial-film-deps','node_modules/index.cjs'));
const puppeteer=require('puppeteer-core');
const root=resolve('../../..');
const server=createServer((req,res)=>{try{const p=resolve(root,'site','.'+decodeURIComponent(req.url.split('?')[0]));if(!p.startsWith(root+'/site/'))throw Error();res.setHeader('Content-Type',({'.css':'text/css','.js':'text/javascript','.html':'text/html','.svg':'image/svg+xml','.json':'application/json'})[extname(p)]||'application/octet-stream');res.end(readFileSync(p));}catch{res.writeHead(404).end();}}).listen(0,'127.0.0.1');
await new Promise(r=>server.once('listening',r));
const browser=await puppeteer.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
try{const page=await browser.newPage();await page.setViewport({width:1920,height:1080,deviceScaleFactor:1});await page.goto(`http://127.0.0.1:${server.address().port}/proof-lab.html`,{waitUntil:'networkidle0'});await page.evaluate(()=>document.fonts.ready);for(const [name,step] of [['spaced',0],['fleet',7],['fresh',8]]){await page.evaluate(n=>{const e=document.querySelector('#scrub');e.value=n;e.dispatchEvent(new Event('input',{bubbles:true}));},step);await new Promise(r=>setTimeout(r,400));await page.screenshot({path:`proof-lab-${name}.png`});}writeFileSync('capture-meta.json',JSON.stringify({capturedAt:new Date().toISOString(),viewport:[1920,1080],source:'site/proof-lab.html',commit:execFileSync('git',['rev-parse','HEAD'],{cwd:root}).toString().trim()},null,2));}finally{await browser.close();server.close();}
writeFileSync('verifier-output.txt',execFileSync('python3',['-B','scripts/verify_evidence.py','--concurrent','--explain'],{cwd:root}));
