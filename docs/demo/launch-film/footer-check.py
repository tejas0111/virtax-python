"""Inspect scene numbers from decoded delivery pixels, not just source code."""
from pathlib import Path
import json,os,subprocess
import cv2
from PIL import Image,ImageDraw

here=Path(__file__).resolve().parent
video=here.parents[2]/'site/assets/launch-film.mp4'
os.environ['OMP_THREAD_LIMIT']='1'
cap=cv2.VideoCapture(str(video));results=[]
sheet=Image.new('RGB',(900,360),'#f4f1ea')
for j,(t,expected) in enumerate([(52,'09'),(57,'10'),(63,'11'),(67,'11')]):
 cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,bgr=cap.read();assert ok
 im=Image.fromarray(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB))
 im.save(here/f'footer-frame-{t}.jpg',quality=94)
 crop=im.crop((70,975,520,1025));path=here/f'footer-crop-{t}.png';crop.save(path)
 number_path=here/f'footer-number-{t}.png'
 im.crop((84,982,124,1015)).resize((320,264)).save(number_path)
 text=subprocess.check_output(['tesseract',str(path),'stdout','--psm','11'],text=True,stderr=subprocess.DEVNULL,timeout=30).strip()
 if not text.startswith(expected):
  text=subprocess.check_output(['tesseract',str(number_path),'stdout','--psm','8','-c','tessedit_char_whitelist=0123456789'],text=True,stderr=subprocess.DEVNULL,timeout=30).strip()
 assert text.startswith(expected),{'t':t,'expected':expected,'ocr':text}
 ImageDraw.Draw(sheet).text((20,j*90+5),f'{t}s: expected scene {expected}',fill='#1e1b16')
 sheet.paste(crop,(20,j*90+25))
 results.append({'seconds':t,'expected_scene':expected,'decoded_footer_ocr':text})
cap.release();sheet.save(here/'footer-review.png')
(here/'footer-check.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results))
