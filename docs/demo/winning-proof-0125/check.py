import json, os, subprocess as sp
from pathlib import Path
from capture import here, evidence

os.chdir(here)

data = json.loads(Path('scenes.json').read_text())
assert evidence() == {k: v for k, v in data.items() if k != 'scenes'}
assert len(data['scenes']) == 18
assert abs(sum(s['seconds'] for s in data['scenes']) - 87.0) < 0.001

movie = here.parent / 'winning-proof-0125.mp4'
assert movie.is_file() and movie.stat().st_size > 1_000_000

probe = sp.check_output(['ffprobe', '-v', 'error', '-show_entries',
    'format=duration:stream=codec_type,codec_name,width,height,r_frame_rate',
    '-of', 'json', str(movie)], text=True)
info = json.loads(probe)
duration = float(info['format']['duration'])
assert 75 <= duration <= 105, duration
streams = info['streams']
v = next(s for s in streams if s.get('codec_type') == 'video')
a = next(s for s in streams if s.get('codec_type') == 'audio')
assert v['codec_name'] == 'h264' and v['width'] == 1920 and v['height'] == 1080
assert a['codec_name'] == 'aac'
print('metadata ok:', round(duration, 3), v['codec_name'], v['width'], 'x', v['height'], a['codec_name'])

sp.run(['ffmpeg', '-v', 'error', '-i', str(movie), '-f', 'null', '-'], check=True)
print('full decode ok')

frame = here / 'work' / 'check.jpg'
sp.run(['ffmpeg', '-v', 'error', '-y', '-ss', '12', '-i', str(movie),
        '-frames:v', '1', str(frame)], check=True)
assert frame.is_file() and frame.stat().st_size > 1000
print('review frame:', frame)
print('PASS: film checks passed')