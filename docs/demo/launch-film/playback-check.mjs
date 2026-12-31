import {createServer} from 'node:http';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {once} from 'node:events';
const require=createRequire(resolve(process.env.FILM_DEPS||'/data/tmp/Codex/editorial-film-deps','node_modules/index.cjs'));
const puppeteer=require('puppeteer-core'),data=readFileSync(resolve('../../../site/assets/launch-film.mp4'));
const server=createServer((req,res)=>{
 if(req.url==='/captions.vtt'){res.setHeader('Content-Type','text/vtt');return res.end(readFileSync(resolve('../../../site/assets/launch-film.vtt')));}
 if(req.url==='/film.mp4'){
  const range=req.headers.range;
  if(range){const [,a,b]=/bytes=(\d+)-(\d*)/.exec(range),start=+a,end=b?+b:data.length-1;res.writeHead(206,{'Content-Type':'video/mp4','Accept-Ranges':'bytes','Content-Range':`bytes ${start}-${end}/${data.length}`,'Content-Length':end-start+1});return res.end(data.subarray(start,end+1));}
  res.writeHead(200,{'Content-Type':'video/mp4','Content-Length':data.length});return res.end(data);
 }
 res.setHeader('Content-Type','text/html; charset=utf-8');
 res.end('<video muted playsinline src="/film.mp4"><track kind="captions" srclang="en" label="English" src="/captions.vtt" default></video>');
}).listen(0,'127.0.0.1');
await once(server,'listening');
const browser=await puppeteer.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox','--autoplay-policy=no-user-gesture-required']});
try{
 const page=await browser.newPage();
 await page.goto(`http://127.0.0.1:${server.address().port}/`);
 await page.waitForFunction('document.querySelector("video").readyState>=2 && document.querySelector("video").textTracks[0]?.cues?.length===11');
 await page.evaluate(()=>document.querySelector('video').play());
 // Wait on decoded media progress, not an overloaded VM's wall-clock sleep.
 await page.waitForFunction('document.querySelector("video").currentTime>=1',{timeout:30000});
 const result=await page.evaluate(async()=>{
  const v=document.querySelector('video'),played=v.currentTime;v.pause();const seeks=[];
  for(const t of [7,31,65]){const done=new Promise(r=>v.addEventListener('seeked',r,{once:true}));v.currentTime=t;await done;seeks.push(v.currentTime);}
  return {videoWidth:v.videoWidth,videoHeight:v.videoHeight,duration:v.duration,playedTo:played,seeks,error:v.error?.message||null,muted:v.muted,captionCues:v.textTracks[0].cues.length,activeEndCue:v.textTracks[0].activeCues[0]?.text||null};
 });
 if(result.playedTo<1||result.error||result.videoWidth!==1920||result.videoHeight!==1080||result.duration!==68||result.captionCues!==11||!result.activeEndCue?.includes('virtax-flow'))throw Error(JSON.stringify(result));
 writeFileSync('playback.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result));
}finally{await browser.close();server.close();}
