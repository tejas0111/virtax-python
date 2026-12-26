import json,subprocess,functools,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
os.chdir(Path(__file__).parent)
sc=json.load(open('transcript.json')); total=sum(s['seconds'] for s in sc)+10
ink='#112d2a'; paper='#f4f2e9'; green='#126954'; mint='#93f1c3'; white='#f7faf6'; muted='#a3bcb6'; mono='IBMPlexMono-Medium'
@functools.cache
def face(n,s):
 f=ImageFont.truetype(n+'.ttf',s)
 if n=='Inter': f.set_variation_by_axes([14,600])
 if n=='Newsreader': f.set_variation_by_axes([400,48])
 return f
def txt(x,y,v,z,c=ink,n=mono,anchor='ls',w=1710):
 while face(n,z).getlength(v)>w:z-=1
 assert z>=22,(v,z)
 d.text((x,y),v,font=face(n,z),anchor=anchor,fill=c)
def clock(t):return '%02d:%02d'%divmod(t,60)
def base(i):
 global im,d
 im=Image.new('RGB',(1920,1080),paper);d=ImageDraw.Draw(im)
 for j in range(3):d.polygon([(91+j*15,53),(102+j*15,53),(115+j*15,84),(104+j*15,84)],green)
 txt(159,83,'virtax',45,ink,'Inter');txt(320,81,'0.1.21   /   REAL CLUSTER PROOF',26,green)
 txt(1826,81,'BUILD  8c7846ee18fee6db     /     26 DEC 2026',26,green,anchor='rs')
 d.line((92,113,1828,113),'#b5c6bb',2)
def frame(t):
 f=im.copy();g=ImageDraw.Draw(f); g.rectangle((92,1030,1828,1036),'#d5dbd0');g.rectangle((92,1030,92+1736*(t+.25)/total,1036),green)
 g.text((1828,1005),clock(int(t))+'  /  '+clock(total),font=face(mono,26),fill=ink,anchor='rs')
 return f
p=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','image2pipe','-vcodec','png','-framerate','4','-i','-','-vf','fps=24,format=yuv420p','-c:v','libx264','-threads','5','-preset','veryfast','-crf','15','-movflags','+faststart','real-cluster-proof.mp4'],stdin=subprocess.PIPE)
t=0
for i,s in enumerate(sc):
 base(i);txt(94,209,s['title'],78,ink,'Newsreader',w=1340);txt(1825,200,f'{i+1:02}  /  '+s['chapter'].upper(),27,green,anchor='rs')
 d.rounded_rectangle((92,254,1828,870),22,'#102322');txt(137,310,'~/virtax-proof',26,muted)
 txt(1780,310,'DIRECT API CHECK' if not i else 'SAVED RUN   /   WAIT OMITTED',25,muted,anchor='rs');d.line((138,337,1780,337),'#38514e',2)
 txt(138,397,'$ '+s['command'],33,mint,w=1635)
 rows=s['stdout'].splitlines();gap=min(60,408//len(rows));z=min(38,int(gap*.78),int(1620/(.601*max(map(len,rows)))))
 txt(94,943,s['caption'],35,ink,'Inter');txt(94,1005,'COMMAND REPLAY   /   OUTPUT VERBATIM   /   EDITED FOR TIME',23,green)
 last=0
 for q in range(s['seconds']*4):
  count=min(len(rows),max(0,(q-2)*max(1,len(rows)//5)))
  for j in range(last,count):
   y=410+gap*(j+1);hit=j in s['highlight'];txt(139,y,rows[j],z,white if not hit else mint,w=1635)
   if hit:d.rectangle((111,y-z+4,116,y+3),mint)
  last=count
  f=frame(t);f.save(p.stdin,'PNG',compress_level=1);t+=.25
base(14);txt(94,302,'Reproduce the checks.',110,ink,'Newsreader');txt(97,445,'REPOSITORY',27,green);txt(94,536,'https://github.com/tejas0111/virtax-python',60);txt(97,674,'CLUSTER EVIDENCE',27,green);txt(94,765,'evidence/cluster-2026-12-26/',60);txt(96,1005,'10 JSON REPORTS   /   proof2.log',26,green)
for q in range(40):frame(t).save(p.stdin,'PNG',compress_level=1);t+=.25
p.stdin.close();assert p.wait()==0 and t==total
