import {createServer} from 'node:http';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve,extname} from 'node:path';
import {createRequire} from 'node:module';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
const require=createRequire(resolve(process.env.FILM_DEPS||'/data/tmp/Codex/editorial-film-deps','node_modules/index.cjs')),puppeteer=require('puppeteer-core');
const root=resolve('../../..'),out=resolve(process.env.FILM_OUT||'/data/tmp/Codex/launch-film-picture.mp4');
const stills=process.argv.slice(2).map(Number);
const encode=stills.length?null:spawn('ffmpeg',['-nostdin','-v','warning','-threads','1','-f','image2pipe','-framerate','60','-i','pipe:0','-an','-filter_threads','1','-vf','scale=1920:1080:out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','fast','-crf','20','-threads','2','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0','-movflags','+faststart','-y',out],{stdio:['pipe','inherit','inherit']});
const server=createServer(async(req,res)=>{if(req.url==='/frame'){try{for await(const chunk of req){if(!encode.stdin.write(chunk))await once(encode.stdin,'drain');}res.end('ok');}catch(e){res.writeHead(500).end(String(e));}return;}try{let p=resolve(root,'.'+decodeURIComponent(req.url));if(!p.startsWith(root+'/'))throw Error();res.setHeader('Content-Type',({'.html':'text/html','.js':'text/javascript','.css':'text/css','.png':'image/png'})[extname(p)]||'application/octet-stream');res.end(readFileSync(p));}catch{res.writeHead(404).end();}}).listen(0,'127.0.0.1');await once(server,'listening');
const browser=await puppeteer.launch({executablePath:'/usr/bin/chromium',headless:true,protocolTimeout:0,args:['--no-sandbox','--disable-gpu','--disable-background-timer-throttling']});
try{const page=await browser.newPage();await page.setViewport({width:1920,height:1080,deviceScaleFactor:1});page.on('console',m=>console.log(m.text()));page.on('pageerror',e=>console.error(e));await page.goto(`http://127.0.0.1:${server.address().port}/docs/demo/launch-film/film.html`);await page.evaluate(()=>window.ready);
if(stills.length){for(const t of stills){await page.evaluate(t=>paint(t),t);writeFileSync(`still-${t}.png`,await page.$eval('canvas',e=>e.toDataURL()).then(s=>Buffer.from(s.split(',')[1],'base64')));}}
else{await page.evaluate(async({start,end})=>{for(let i=start;i<end;i++){window.renderFrame=i;const c=paintFinal(i/60);const body=await new Promise(r=>c.toBlob(r,'image/png'));const r=await fetch('/frame',{method:'POST',body});if(!r.ok)throw Error('Frame transfer failed');await r.text();if(i%60===0)console.log('frame '+i);}}, {start:Number(process.env.FRAME_START||0),end:Number(process.env.FRAME_END||4080)});encode.stdin.end();await once(encode,'close').then(([code])=>{if(code)throw Error('ffmpeg exit '+code);});}
}finally{await browser.close();server.close();}
