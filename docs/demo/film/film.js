// One display list for Canvas and Pillow. Times are absolute, never wall-clock deltas.
const ink = '#141918', paper = '#f7f3e9', amber = '#ff995d', mint = '#94e7bd';
const slate = '#23302d', white = '#fffdf6', soft = '#b2c0ba', line = '#43514c';
const clamp = v => Math.min(1, Math.max(0, v));
function frame(t, timings) {
  const scene = timings.filter(s => s.start <= t).pop() || timings[0];
  const {id, start, duration, title} = scene;
  const p = (t - start) / duration;
  const ramp = (at, span = .08) => 1 - (1 - clamp((p - at) / span)) ** 3;
  const last = timings[timings.length - 1];
  const dark = !['product', 'horizon', 'proof'].includes(id);
  const bg = dark ? ink : paper, fg = dark ? paper : ink;
  const faint = dark ? soft : '#505e56', rule = dark ? line : '#cdcfc4';
  const red = dark ? amber : '#b33915', green = dark ? mint : '#116747';
  const ops = [];
  const box = (x,y,w,h,c,r=0) => ops.push(['box',x,y,w,h,c,r]);
  const text = (x,y,str,size,c=fg,font='Inter',align='left') =>
    ops.push(['text',x,y,String(str),size,c,font,align]);
  const code = (x,y,str,size=34,c=fg,a='left') => text(x,y,str,size,c,'Plex',a);
  const headline = str => text(104,243,str,96,fg,'Newsreader');
  const note = (str,c=faint) => code(106,824,str,35,c);
  const center = (x,y,str,size,c) => text(x,y,str,size,c,'Inter','center');
  box(0,0,1920,1080,bg);
  for(let i=0;i<3;i++) box(106+i*14,53-i*6,9,19+i*6,red);
  text(162,76,'virtax-flow',39);
  code(418,75,'/  '+title.toUpperCase(),29,faint);
  code(1814,75,id==='capacity'?'PLACEMENT TEST':id==='proof'?'LOCAL TESTS':'FAKE CONTROL PLANE',29,red,'right');
  box(106,110,1708,2,rule);
  box(106,109,1708*t/(last.start+last.duration),4,red);

  if (['open','barrier','restore'].includes(id)) {
    const torn=id==='open', fence=id==='barrier';
    headline(torn?'The checkpoint is torn.':fence?'Fleet Cut pauses every writer.':'Fleet Cut restores one epoch.');
    code(106,327,torn?'Independent captures  /  restored epochs':fence?'/virtax.flow.State/Quiesce':'Capture all   →   strict ready   →   /virtax.flow.State/Resume',36,faint);
    const ready = p>.34;
    ['web','db','cache'].forEach((tier,i)=>{
      const x=106+i*580, a=ramp(.04+i*.085), y=375+32*(1-a);
      const c=torn?amber:mint;
      box(x,y,548,340,slate,24);
      box(x+26,y,496*a,6,c);
      code(x+38,y+67,tier,42);
      if (a>.15) {
        if(fence) {
          center(x+274,y+198,'Quiesced',62,mint);
          code(x+274,y+290,ready?'capture':'writes paused',35,soft,'center');
        } else {
          center(x+274,y+227,torn?i+1:3,166,c);
          code(x+274,y+300,!torn && ready?'resumed → 4':'restored',35,soft,'center');
        }
      }
    });
    if(torn) note('web=1,db=2,cache=3 (inconsistent)',amber);
    else if(fence) {
      box(106,761,1708*ramp(.37,.18),4,amber);
      note(p<.48?'Barrier: wait for every guest':'Forced write during capture  →  “writer fenced”',p<.48?soft:amber);
    } else note(p<.69?'fleet cut: web=3,db=3,cache=3 (consistent)':'Partial capture failure  →  roll back points and resume writers',p<.69?mint:amber);
  } else if(id==='product') {
    headline('virtax-flow');
    text(106,332,'Checkpoint-native correctness and operations',49);
    const layers=[['Official Python SDK','virtax 0.1.21'],['Installed alongside','virtax-flow']];
    layers.forEach(([label,name],i)=>{
      const x=106+i*875, y=420+50*(1-ramp(i*.18,.2));
      box(x,y,833,243,i?ink:white,24);
      code(x+44,y+69,label,34,i?mint:faint);
      text(x+44,y+174,name,74,i?paper:ink);
    });
    code(106,759,'Guest service  /  Fleet Cut  /  Schedule Explorer',36,green);
    code(106,823,'Rollback Horizon  /  N-1 capacity gate',36,green);
  } else if(id==='schedules') {
    headline('Which checkout loses an update?');
    code(106,329,'6 legal orders on forks',37,soft);
    for (let i=0;i<6;i++) {
      const color=i<2?mint:amber;
      box(106+i*289,378,263,76,slate,14);
      if(p>i*.043) code(237+i*289,429,i<2?'PASS':'FAIL',36,color,'center');
    }
    code(106,552,'PASS',36,mint);
    const swap=ramp(.63,.16);
    code(106,695,swap<1?'SWAP':'FAIL',36,amber);
    ['A.read','A.commit','B.read','B.commit'].forEach((label,i)=>{
      const x=435+i*342;
      const moving=i===1||i===2;
      code(x,551,label,40,moving?mint:paper,'center');
      const k=i===1?1:i===2?-1:0;
      code(x+k*342*swap,695+k*49*Math.sin(Math.PI*swap),label,40,moving?amber:paper,'center');
    });
    if(swap<1) box(628,574,645,4,mint);
    else box(628,717,645,4,amber);
    note(swap<1?'2 pass, 4 fail   /   adjacent swap at index 1':"Lost update   /   /count='1' expected '2'",swap<1?soft:amber);
  } else if(id==='horizon') {
    headline('Can we roll back checkout?');
    code(106,325,'Check cumulative acknowledged IDs at every boundary',36,faint);
    ['Boundary','New reader','Old reader','Old: seen / ack'].forEach((s,i)=>code(106,452+i*96,s,32,faint));
    ['baseline','expand','write-v2','backfill-v1'].forEach((name,i)=>{
      const x=606+i*342;
      const active=p>[0,.13,.29,.63][i];
      if(active) box(x-159,380,318,405,i===2?'#f7d8c7':'#deebdd',20);
      code(x,452,i+' '+name,32,ink,'center');
      if(active) {
        center(x,548,'pass',46,green);
        center(x,644,i===2?'FAIL':'pass',46,i===2?red:green);
        code(x,742,['0 / 0','0 / 0','0 / 1','1 / 1'][i],35,ink,'center');
      }
    });
    note(p<.29?'Rollback guaranteed through boundary 1':p<.63?'Old reader  /  missing 1/1: order-42':'order-42 visible again  /  compatibility returns at [3]',p<.29?faint:p<.63?red:green);
  } else if(id==='capacity') {
    headline('Can the warm fleet lose a worker?');
    code(106,326,'Read-only max-flow / min-cut   ·   checked against an exhaustive oracle',34,soft);
    const lost=p>.23;
    ['x','y','z'].forEach((w,i)=>{
      const x=106+i*580, c=i===2?soft:i===0&&lost?amber:mint;
      box(x,388,548,188,slate,21);
      code(x+274,454,'worker '+w,38,paper,'center');
      center(x+274,532,i===2?'Not pinned':i===0&&lost?'Lost':'Eligible',46,c);
    });
    for(let i=0;i<6;i++) box(106+i*288,632,266,53,i>=4&&lost?amber:mint,9);
    text(106,801,lost?'4 available   /   6 required':'6 warm forks fit',58);
    code(1814,799,lost?'DEFICIT  2':'FIT',50,lost?amber:mint,'right');
  } else if(id==='proof') {
    headline('What we verified locally');
    const rows=[['964 passed','2 cluster tests skipped'],['30/30','Shared proto descriptors match virtax 0.1.21'],['27/27','Dual-SDK differential checks on the fake'],['204 events','Recorded control-plane replay'],['Guest service','Real gRPC over a local Unix socket']];
    rows.forEach(([value,label],i)=>{
      const y=352+i*86;
      box(106,y+24,1708*ramp(i*.05,.14),2,rule);
      code(106,y,value,39,green);
      text(591,y,label,41);
    });
    code(106,792,'Live proof workflow  →  schedules.json  /  horizon.json',33,faint);
    code(106,850,'No /dev/kvm here. No real-cluster run claimed.',35,red);
  } else if(id==='close') {
    headline('Try Fleet Cut.');
    box(106,327,1708,166,slate,24);
    code(160,431,'python examples/fleet_cut.py',65,mint);
    box(160,467,1092*ramp(0,.27),4,mint);
    code(106,610,'REPO',34,soft);
    code(368,610,'github.com/tejas0111/virtax-python',43);
    code(106,696,'FLEET CUT',34,soft);
    code(368,696,'tejas0111.github.io/virtax-python/fleet.html',43);
    note('Apache-2.0   /   Not an official virtax release',amber);
  }
  box(0,890,1920,190,'#0c100f');
  const cue=scene.cues.find(c=>t>=c.start && t<c.end);
  if(cue) cue.lines.forEach((s,i)=>center(960,(cue.lines.length===1?1000:969)+i*57,s,43,white));
  return ops;
}

if (typeof window === 'undefined') {
  // Stream one display list at a time so both cuts have bounded memory use.
  const timings=JSON.parse(require('fs').readFileSync(0,'utf8'));
  const frames=Math.round(timings.reduce((sum,s)=>sum+s.duration,0)*24);
  for(let i=0;i<frames;i++) console.log(JSON.stringify(frame(i/24,timings)));
} else {
  const canvas=document.querySelector('canvas'), ctx=canvas.getContext('2d');
  let timings;
  window.FILM={
    setTimings(data) { timings=data; },
    renderAt(t) {
      for(const [kind,x,y,a,b,color,font,align] of frame(t,timings)) {
        ctx.fillStyle=color;
        if(kind==='box') {
          ctx.beginPath(); ctx.roundRect(x,y,a,b,font); ctx.fill();
        } else {
          ctx.textAlign=align;
          ctx.font=`${font==='Inter'?600:400} ${b}px ${font}`;
          ctx.fillText(a,x,y);
        }
      }
    }
  };
  Promise.all([fetch('timings.json').then(r=>r.json()),document.fonts.load('600 43px Inter'),
    document.fonts.load('96px Newsreader'),document.fonts.load('36px Plex')]).then(([data])=>{
    timings=data; window.FILM.renderAt(0); window.__ready=true;
  });
}
