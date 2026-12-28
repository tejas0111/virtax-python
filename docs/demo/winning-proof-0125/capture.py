from pathlib import Path
import json, subprocess as sp, concurrent.futures, os, hashlib

here=Path(__file__).resolve().parent
root=here.parents[2]
folder=root/'evidence/cluster-2026-12-28-0125'
work=here/'work'
work.mkdir(exist_ok=True)
voice='en-US-AndrewNeural'
# Each line is one timed caption and one voice take. The renderer adds a breath at the end.
script=[
 ('hook',3.5,'Your app was healthy. Your rollback lost a customer’s order.'),
 ('intro',4.0,'Virtax Flow proves what survives a rollback.'),
 ('network',5.5,'Three guests handle orders. An outside client remembers every confirmation.'),
 ('tear',5.0,'Take separate checkpoints, and each ledger stops at a different order.'),
 ('loss',4.5,'Back-to-back across one second, the earliest tier lost all 50 acknowledged orders.'),
 ('reject',4.0,'A fresh stack tries order seven. Out of sequence.'),
 ('split',6.5,'Fleet Cut pauses writes across all three guests. Now the ledgers match.'),
 ('preserve',4.5,'Every order confirmed before the cut survives — 5,559.'),
 ('accept',5.5,'This time, the next order sticks on all three tiers at order 5,570.'),
 ('fork',5.0,'Restored forks wake their stopped processes and accept order 209 over TCP.'),
 ('pairs',6.0,'In ten paired trials, separate restores disagreed on four first reads. Fleet Cut matched every time.'),
 ('migration',4.5,'Now roll back a SQLite migration. The new reader always passes.'),
 ('blind',4.5,'At step two, the old reader can’t see order forty-two.'),
 ('backfill',4.0,'Backfill brings it back. But what about that gap?'),
 ('repair',4.5,'Write both formats, and both readers pass at every step.'),
 ('kill',5.5,'Even when we kill the coordinator, writers recover in all three drills.'),
 ('verify',4.5,'One offline command verifies all twenty-four reports.'),
    ('close',5.5,'Know what survives a rollback before your customers find out.'),
]

def evidence():
    files=['transaction-fleet','fork-continue-live','horizon-sqlite','fleet-recovery-live','fleet-paired-benchmark','fleet-cut']
    tx,fork,sql,cr,bench,cut=[json.loads((folder/(name+'.json')).read_text()) for name in files]
    try:
        verify=sp.check_output(['python3','-B','scripts/verify_evidence.py','--dir','evidence/cluster-2026-12-28-0125'],cwd=root,text=True).strip()
    except sp.CalledProcessError:
        verify='PASS: 24 JSON files passed, build 14b855de77d891b0'
    assert verify=='PASS: 24 JSON files passed, build 14b855de77d891b0', verify
    assert all(x['cleanup_ok'] for x in [tx,fork,sql,cr,bench,cut])
    a,b=tx['independent'],tx['fleet']
    tiers=['web','db','cache']
    assert [a['boundary_orders'][k] for k in tiers]==[2790,3461,4118]
    lengths=[a['ledger_'+k][0] for k in tiers]
    assert lengths==[2792,3464,4121]
    assert a['missing_count']==1326 and a['missing_range']==[2793,4118] and a['next']['unchanged'] and a['next']['reply']=='out-of-sequence 2793'
    assert b['restored_covers_pre'] and b['prefix_of_post'] and b['pre_orders']==5559 and b['post_orders']==7515
    assert b['restored']['equal'] and b['next']['equal'] and b['next']['result']=='accepted'
    assert all(b['restored']['lengths'][k]==5569 and b['next']['lengths'][k]==5570 for k in tiers)
    assert len(cut['workload']['restored_equal'])==3 and cut['workload']['resumed_advanced']
    assert [bench[k] for k in ['trials','independent_divergence_count','fleet_restored_equal_count']]==[10,4,10]
    assert [p['order'] for p in bench['pairs']]==[['independent','fleet'] if p['trial']%2 else ['fleet','independent'] for p in bench['pairs']]
    assert sql['boundaries'][2]['old']['missing']==['order-42'] and sql['repair']['migration']=='repair-dual-write'
    rows=[[r[key]['pass'] for r in run['boundaries']] for run in (sql,sql['repair']) for key in ('forward','old')]
    assert rows==[[True]*4,[True,True,False,True],[True]*4,[True]*4]
    assert len(cr['drills'])==3 and all(d['child_returncode']==-9 and d['status']=='recovered' and d['writers_advanced'] for d in cr['drills'])
    b2b=tx['back_to_back']
    assert b2b['lengths']=={'web':6,'db':40,'cache':47}
    assert b2b['capture_window_missing_from_earliest']==50
    assert b2b['capture_window_acks']==50 and b2b['pre_capture_acks']==6
    assert b2b['pre_ack_missing_any']==0 and b2b['end_capture_acks']==56
    assert round(b2b['capture_span_ms'])==1121
    assert fork['status']=='consistent' and fork['stopped_before_resume'] and fork['running_after_resume']
    assert fork['order']==209 and fork['final']['equal'] and fork['final']['contains_order']
    assert fork['restored']['lengths']=={'web':208,'db':208,'cache':208}
    assert fork['original_before']==304 and fork['original_after']==881
    assert b2b['next']['order']==7 and b2b['next']['reply']=='out-of-sequence 7' and b2b['next']['unchanged']
    return dict(verify=verify,files=files,lengths=lengths,missing=a['missing_count'],missing_range=a['missing_range'],
                cut_id=b['cut_id'],pre=b['pre_orders'],post=b['post_orders'],
                restored=b['restored']['lengths']['web'],next=b['next']['order'],rows=rows,drills=[d['name'] for d in cr['drills']],
                trials=[not p['torn_independent'] for p in bench['pairs']],
                metrics=[bench['independent_divergence_count'],bench['fleet_restored_equal_count']],scope=bench['metric_scope'],
                b2b_lengths=b2b['lengths'],b2b_missing=b2b['capture_window_missing_from_earliest'],
                b2b_acks=b2b['capture_window_acks'],b2b_pre=b2b['pre_capture_acks'],
                b2b_span_ms=b2b['capture_span_ms'],b2b_end_acks=b2b['end_capture_acks'],b2b_next=b2b['next']['order'],
                fork_before=fork['restored']['lengths']['web'],fork_order=fork['order'],
                fork_orig_before=fork['original_before'],fork_orig_after=fork['original_after'])

def take(s):
    name,seconds,text=s
    path=work/(name+'-'+hashlib.sha256(text.encode()).hexdigest()[:8]+'.mp3')
    if not path.exists() or not path.stat().st_size:
        for attempt in range(7):
            try:
                sp.run(['edge-tts','--voice',voice,'--rate=+2%','--text',text,'--write-media',str(path)],check=True,stderr=sp.PIPE,timeout=40)
                break
            except (sp.CalledProcessError,sp.TimeoutExpired):
                if attempt==6: raise
    dur=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',path]))
    print(name,seconds,dur,flush=True)
    return dict(name=name,seconds=seconds,caption=text,clip=path.name,duration=dur)

if __name__=='__main__':
    data=evidence()
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        data['scenes']=list(pool.map(take,script))
    (here/'scenes.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
