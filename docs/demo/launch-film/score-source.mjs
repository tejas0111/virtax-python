// 'Contact pair' — original synthetic stereo score, in seconds (quarter = .5).
// Writes interleaved f32le to stdout. No packages or samples.
const sr=48000, length=68*sr, tau=Math.PI*2;
const channels=[new Float64Array(length),new Float64Array(length)];
let seed=0x59a7;
const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
const hz=n=>440*2**((n-69)/12), {sin,cos,exp,min,max,tanh}=Math;
function place(sec,dur,pan,amp,source) {
  const start=Math.round(sr*sec),end=min(length,start+Math.round(sr*dur));
  const left=cos((pan+1)*tau/8)*amp,right=sin((pan+1)*tau/8)*amp;
  for(let i=max(0,start);i<end;i++){
    const t=(i-start)/sr;
    const x=source(t)*min(1,(end-i)/720);
    channels[0][i]+=x*left; channels[1][i]+=x*right;
  }
}
function tine(sec,n,pan,amp,ring=.62) {
  const f=hz(n)*tau*(1+.0009*(rand()-.5));
  const hit=.8+.35*rand();
  place(sec,ring*5,pan,amp*hit,t=>{
    const u=t*f+.46*exp(-33*t)*sin(t*f*2.01);
    return (1-exp(-980*t))*exp(-t/ring)*(sin(u)+.31*sin(2.005*u)*exp(-5*t)+.12*sin(4.26*u)*exp(-13*t));
  });
}
function ribbon(sec,dur,ns,amp){
  ns.forEach((n,i)=>{
    const f=hz(n)*tau;
    for (const p of [-1,1]){
      const w=rand()*Math.PI;
      place(sec+rand()*.043,dur,p*(.2+.14*i),amp*(1-i*.08),t=>{
        const u=t*f*(1+.0018*p)+.16*sin(t*3.1+w);
        return (sin(u)+.27*sin(2*u+w)+.14*sin(3*u))*(1-exp(-4*t))*min(1,(dur-t)/.74);
      });
    }
  });
}
function bass(sec,n,dur,amp){
  const f=hz(n)*tau;
  place(sec,dur,0,amp,t=>{
    const u=t*f+.21*(1-exp(-80*t));
    return tanh(.98*sin(u)+.43*sin(2*u)*exp(-2*t)+.2*sin(3*u)*exp(-5*t))*(1-exp(-120*t))*exp(-t*1.47)*min(1,(dur-t)/.13);
  });
}
function brush(sec,dur,pan,amp,reverse=false){
  let prev=0,smooth=0;
  place(sec,dur,pan,amp,t=>{
    const r=rand()-.5; const high=r-prev; prev=r;
    smooth+=.56*(high-smooth);
    return smooth*(reverse?(t/dur)**3:(1-exp(-900*t))*exp(-6*t/dur));
  });
}
function thud(sec,amp){
  place(sec,.46,0,amp,t=>sin(tau*(53*t+2.7*(1-exp(-43*t))))*(1-exp(-750*t))*exp(-12*t));
}
function pair(sec,spread=0,amp=1){
  for (const p of [-1,1]){
    const f=tau*(595+5*rand()+p*spread*165),start=sec+(p+1)*(.006+spread*.063);
    brush(start,.119,p*.54,.34*amp);
    place(start,.17,p*.4,.15*amp,t=>(1-exp(-2600*t))*(sin(t*f)+.36*sin(t*f*1.62))*exp(-53*t));
    place(start,.23,p*.25,.22*amp,t=>sin(t*f*.273+.3*sin(6*t))*exp(-28*t));
  }
}
// Voices move independently; the upper F# / C# answer comes into unison at the cut.
const cells=[
  [35,50,57,61,66],[31,50,54,59,64],[38,52,57,61,66],[33,52,55,59,64],
  [28,47,54,57,62],[30,49,52,57,61],[31,50,57,59,66],[38,54,57,61,64]
];
const form=[0,0,1,1,4,5,5, 2,6,7,1,3, 4,4,0,0,6,3, 2,2,6,7,1,3, 4,6,7,2, 1,1,3,7,2,2];
const rhythm=[[0,3,5,6],[0,1,4,6],[1,2,5,7],[0,3,4,7]];
const shape=[[0,3,1,2],[2,1,3,0],[2,3,0,1],[1,0,2,3]];
for(let bar=0;bar<34;bar++){
  const t=bar*2, [root,...notes]=cells[form[bar]];
  const hush=bar>=12&&bar<16,proof=bar>=28&&bar<=30;
  const force=hush?.52:proof?.64:bar<7?.81:bar>=31?.86:1;
  ribbon(t-.055,bar===33?1.99:2.65,notes,.033*force);
  bass(t,root,bar>=31?1.88:1.26,.235*force);
  if(!hush&&!proof&&bar<31)bass(t+1.26,root+(bar%3===2?7:12),.52,.129*force);
  const taps=rhythm[(bar+1)%4];
  for(let j=0;j<taps.length;j++){
    if((hush||proof)&&j%2||bar===33||bar===6&&j>1)continue;
    const v=shape[bar%4][j],n=notes[v]+((bar>6&&bar<12||bar>17&&bar<28)&&v<3?12:0);
    const sec=t+taps[j]*.25+(taps[j]%2?.013:0)+rand()*.007;
    tine(sec,n,(-.46+.29*v),force*(j===0?.138:.098),hush?.97:.47);
    if(j===0&&bar%3===1)tine(sec+.371,n+12,.55,.037,.49);
  }
  if(hush||proof||bar===33||bar===6)continue;
  if(bar>=2){
    thud(t,.27*force);
    if(bar<31)thud(t+(bar%3===1?1.25:1),.23*force);
    for(const offset of [.5,1.5]){
      pair(t+offset,0,.29*force);
      brush(t+offset+.012,.16,-.14,.21*force);
    }
  }
  if(bar>=31)continue;
  for(let j=0;j<8;j++){
    if(j%2===0&&bar<7)continue;
    brush(t+.25*j+(j%2?.014:0)+rand()*.008,j%4===3?.14:.08,j%2?.38:-.23,force*(.09+rand()*.065));
  }
}
// Edits and mechanical events: separate contacts resolve to one central pair.
for(const t of [4,9,14,19,24,28,32,36,42,47,52,56,62]){
  brush(t-.44,.45,-.39,.13,true);brush(t-.25,.26,.39,.125,true);
}
pair(4.48,1);for(let j=0;j<5;j++)pair(9.17+j*.16,.51,.52);
for(const [t,n] of [[14,74],[14.37,81],[15,78],[20.75,76],[28,71],[30,78],[32,74],[36,78],[36.25,81],[36.75,85],[42,78],[42.375,76],[42.75,74],[47,71],[52,76],[52.25,78],[52.75,81],[62,81],[62.75,78],[63.5,76],[64,74]])tine(t,n,.25*sin(t*3),.132,1.06);
for (const s of [15.5,20.89,25.65,28.48,30.48,32.52,36,42.8,47.8,52,56.5,63.58])pair(s,0,.77);
// Short asymmetric recirculating room; then stereo-linked soft bus compression.
for(let ch=0;ch<2;ch++){
  const src=channels[ch].slice();
  for (const ms of [27,41,66,92,143]){
    const d=Math.round((ms+ch*4.1)*48),tail=new Float32Array(d);
    let lp=0;
    for(let i=0;i<length;i++){
      const j=i%d; lp+=.33*(tail[j]-lp);
      channels[ch][i]+=.067*lp;tail[j]=src[i]+lp*.43;
    }
  }
}
const pcm=new Float32Array(length*2);let env=0;
for(let i=0;i<length;i++){
  const x=max(Math.abs(channels[0][i]),Math.abs(channels[1][i]));
  env+=(x-env)*(x>env?.01:.00022);
  const a=min(1,(length-i)/sr/1.46,i/240)*max(1,env/.32)**(-.64);
  for(let c=0;c<2;c++)pcm[2*i+c]=tanh(channels[c][i]*a*1.75)*.7;
}
process.stdout.write(Buffer.from(pcm.buffer));
