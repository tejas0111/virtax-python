import json, subprocess as sp, os, textwrap
from pathlib import Path
from capture import here,work,evidence

os.chdir(here)
data=json.loads(Path('scenes.json').read_text())
data.update(evidence())
Path('scenes.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def stamp(t):
    return '00:%02d:%02d.000'%divmod(int(t),60) if t==int(t) else stamp(int(t))[:-3]+'500'

urls=['https://github.com/tejas0111/virtax-python','https://tejas0111.github.io/virtax-python/','evidence/cluster-2026-12-28-0125/']
t=0;subs=[];lines=['VIRTAX FLOW  /  What survives a rollback?',
    'Motion reconstruction of saved real-cluster evidence. The animated order stream, counters and timing illustrate the results; they are not live telemetry.\n']
with open(work/'speech.raw','wb') as audio:
    for i,s in enumerate(data['scenes']):
        dur=s['seconds']; speed=max(1,s['duration']/(dur-.38))
        print(s['name'],round(speed,2))
        assert speed<1.26
        sp.run(['ffmpeg','-v','error','-i',str(work/s['clip']),'-af',f'atempo={speed},adelay=120,apad',
                '-ar','48000','-ac','1','-t',str(dur),'-f','s16le','-'],stdout=audio,check=True)
        lines.append(stamp(t)+'  '+s['caption'])
        cue=stamp(t)+' --> '+stamp(t+dur)+'\n'+textwrap.fill(s['caption'],width=max(44,len(s['caption'])//2+7),break_on_hyphens=False)
        subs.append(cue);t+=dur
Path('captions.srt').write_text(''.join(f'{i+1}\n'+cue[:29].replace('.',',')+cue[29:]+'\n\n' for i,cue in enumerate(subs)))
Path('captions.vtt').write_text('WEBVTT\n\n'+'\n\n'.join(subs)+'\n')
Path('transcript.txt').write_text('\n'.join(lines+['','On screen: python3 scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125',data['verify'],*urls,'','Sources:']+[name+'.json' for name in data['files']]+[data['scope']])+'\n')
assert (work/'speech.raw').stat().st_size==t*96000
sp.run(['ffmpeg','-v','error','-y','-f','s16le','-ar','48000','-ac','1','-i','work/speech.raw','-stream_loop','-1','-i','../film/score.wav',
    '-filter_complex',f'[0:a]highpass=f=70,loudnorm=I=-16:TP=-2:LRA=8,aresample=48000,pan=stereo|c0=c0|c1=c0[v];[1:a]aresample=48000,volume=1.35,afade=t=in:d=0.6,afade=t=out:st={t-3}:d=3[m];[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94:level=false:latency=1',
    '-t',str(t),'-ar','48000','-c:a','aac','-b:a','192k','work/mix.m4a'],check=True)
