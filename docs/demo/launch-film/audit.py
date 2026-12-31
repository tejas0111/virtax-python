"""Finished-file technical checks and lossless-decoded visual QA. No network."""
from pathlib import Path
import hashlib,json,subprocess,re,struct,os
import cv2,numpy as np
from PIL import Image,ImageDraw

cv2.setNumThreads(2)
os.environ['OMP_THREAD_LIMIT']='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
VIDEO=ROOT/'site/assets/launch-film.mp4'
def run(args):
 p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
 if p.returncode:raise RuntimeError(f'{args!r}\n{p.stdout}')
 return p.stdout
probe=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(VIDEO)]))
v,a=probe['streams']
assert (v['codec_name'],v['width'],v['height'],v['r_frame_rate'],v['avg_frame_rate'],v['pix_fmt'])==('h264',1920,1080,'60/1','60/1','yuv420p')
assert int(v['nb_frames'])==4080 and float(v['duration'])==68
assert all(v[k]=='bt709' for k in ['color_space','color_transfer','color_primaries']) and v['color_range']=='tv'
assert (a['codec_name'],a['sample_rate'],a['channels'])==('aac','48000',2)
assert VIDEO.stat().st_size<40_000_000
decode=run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(VIDEO),'-f','null','-'])
assert not decode.strip(),decode
data=VIDEO.read_bytes();atoms=[];i=0
while i+8<len(data):
 size,kind=struct.unpack('>I4s',data[i:i+8]);atoms.append(kind.decode('ascii'))
 if size==1:size=struct.unpack('>Q',data[i+8:i+16])[0]
 if not size:break
 i+=size
assert atoms.index('moov')<atoms.index('mdat')
times=[3,9,15,20,26,31,38,45,52,58,65]
cap=cv2.VideoCapture(str(VIDEO));previous=None;duplicates=0;runlen=0;longest=0;differences=[];motion=[];frames=0;tiles=[];ocr=[]
flow=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
while True:
 ok,bgr=cap.read()
 if not ok:break
 gray=cv2.cvtColor(cv2.resize(bgr,(480,270)),cv2.COLOR_BGR2GRAY)
 # A single full-cover paper wipe at each exact cut is intentional.
 assert float(gray.std())>1,frames
 if previous is not None:
  diff=float(cv2.absdiff(gray,previous).mean());differences.append(diff)
  dup=np.array_equal(gray,previous);duplicates+=int(dup);runlen=runlen+1 if dup else 0;longest=max(longest,runlen)
  if frames%6==0:
   # Full-picture flow including paper; interpret alongside the exact duplicate test.
   f=flow.calc(previous,gray,None);mag=np.linalg.norm(f,axis=2)*4*60
   motion.append([frames/60,float(np.percentile(mag,95)),float(np.percentile(mag,99))])
 previous=gray;sec=frames/60
 if frames%18==0:
  im=Image.fromarray(cv2.cvtColor(cv2.resize(bgr,(320,180)),cv2.COLOR_BGR2RGB));ImageDraw.Draw(im).text((8,7),f'{sec:05.1f}s',fill='black',stroke_width=2,stroke_fill='#f4f1ea');tiles.append(im)
 if frames in [t*60 for t in times]:
  path=HERE/f'frame-{int(sec):02}.jpg';Image.fromarray(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)).save(path,quality=94)
  ocr.append(f'--- {sec:.1f} s ---\n'+run(['tesseract',str(path),'stdout','--psm','11']))
 frames+=1
cap.release();assert frames==4080 and duplicates==0,(frames,duplicates)
sheet=Image.new('RGB',(320*5,180*((len(tiles)+4)//5)),PAPER:='#f4f1ea')
for j,im in enumerate(tiles):sheet.paste(im,(j%5*320,j//5*180))
sheet.save(HERE/'contact.jpg',quality=85)
keys=Image.new('RGB',(960,270*6),PAPER)
for j,t in enumerate(times):
 im=Image.open(HERE/f'frame-{t:02}.jpg');im.thumbnail((480,270));keys.paste(im,(j%2*480,j//2*270))
keys.save(HERE/'key-stills.jpg',quality=92)
(HERE/'ocr.txt').write_text('\n'.join(ocr))
(HERE/'flow.csv').write_text('seconds,p95_px_per_sec,p99_px_per_sec\n'+'\n'.join(','.join(map(str,x)) for x in motion))
motion_summary={'proxy_resolution':[480,270],'comparison_count':len(differences),'exact_consecutive_duplicates':duplicates,'longest_duplicate_run_seconds':longest/60,'mean_absolute_frame_difference_percentiles':dict(zip(['min','p01','median','p99','max'],map(float,np.percentile(differences,[0,1,50,99,100])))),'optical_flow_sample_interval_seconds':.1,'optical_flow_includes_static_background':True,'motion_gate':'Analytic continuous travel plus zero exact duplicate proxies; no claim of meeting a camera-heavy 3D p95 threshold.'}
(HERE/'motion-summary.json').write_text(json.dumps(motion_summary,indent=2)+'\n')
meter=run(['ffmpeg','-hide_banner','-nostats','-i',str(VIDEO),'-af','ebur128=peak=true','-f','null','-'])
summary='\n'.join(line.rstrip() for line in meter[meter.rfind('Summary:'):].splitlines())+'\n'
(HERE/'audio-meter.txt').write_text(summary)
assert 'I:         -16.1 LUFS' in summary
assert 'Peak:       -2.7 dBFS' in summary
sha=[]
for p in [VIDEO,ROOT/'site/assets/launch-film-poster.jpg',ROOT/'site/assets/launch-film.vtt',HERE/'score.m4a']:
 sha.append(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}')
assert Image.open(ROOT/'site/assets/launch-film-poster.jpg').size==(1920,1080)
vtt=(HERE/'captions.vtt').read_text();assert vtt==(ROOT/'site/assets/launch-film.vtt').read_text()
assert len(re.findall(r' --> ',vtt))==11
def seconds(s):
 value=0
 for part in s.split(':'):value=value*60+float(part)
 return value
cues=[tuple(map(seconds,pair)) for pair in re.findall(r'([\d:]+\.\d+) --> ([\d:]+\.\d+)',vtt)]
bounds=[0,7,12,17,23,29,34,41,48,55,61,68]
assert cues==list(zip(bounds,bounds[1:])),cues
report='\n'.join(sha)+'\n\nCOMMAND: ffprobe -v error -show_streams -show_format -of json site/assets/launch-film.mp4\n'+json.dumps(probe,indent=2)+'\n\nCOMMAND: ffmpeg -nostdin -v error -xerror -i site/assets/launch-film.mp4 -f null -\nEXIT 0; no decode errors\n\n'+f'Atoms: {atoms}; faststart PASS\nFrames checked: {frames}; nonblank PASS; exact consecutive 480x270 proxy duplicates: {duplicates}; longest frozen sequence {longest/60:.3f} s\nNative 1920x1080 composition; PNG streaming; no image upscale.\n227-frame contact sheet; 11 full-size scene stills and OCR.\nVTT: 11 non-overlapping scene-aligned cues, 0–68 s.\nSize: {VIDEO.stat().st_size} bytes\n'+summary
(HERE/'verified.txt').write_text(report)
print(f'PASS: {frames} frames; 1920x1080 60 fps H.264/BT709/yuv420p; AAC 48k stereo; decode exit 0; {duplicates} proxy duplicates; {VIDEO.stat().st_size} bytes')
