import subprocess as sp, shlex, json, hashlib, pathlib
root=pathlib.Path('/data/home/virtax-hackathon/evidence/cluster-2026-12-26')
scenes=[
(10,'Cluster check','Which build is answering?', 'python -m virtax_flow doctor','The API, build and leader all respond.',[2,3]),
(10,'Conformance','Start with the cluster and storage.',"sed -n '6,14p' proof3.log",'The run records the build, UTC timestamp and resource IDs.',[1,4,8]),
(12,'Conformance','Stop, restart, fork and test failure.',"sed -n '15,21p' proof3.log",'All 13 checks passed, including the expected error for a missing machine.',[1,2,6]),
(10,'Benchmark','How long did each operation take?',"sed -n '22,27p' proof3.log",'These are medians from this cluster run.',[2,3,5]),
(9,'Two clients','Compare the Python clients.',"sed -n '28,32p' proof3.log",'Both clients report the same build, rules, node count and ranges.',[1,3]),
(10,'Guest hooks','Trace the fork back to its source.',"jq '{status,source,fork,backend}' guest-hooks.json",'The report ties both machine IDs to the real backend.',[1,5,6]),
(11,'Guest hooks','Check each hook as it ran.',"jq -c '.audit[] | {moment,ok,commands}' guest-hooks-commands.json",'The audit records two captures, a start from a point and a wake, each running a real command.',[1,3]),
(8,'Guest hooks','Did cleanup succeed?',"jq '{errors,cleanup_errors,cleanup_ok}' guest-hooks.json",'The guest-hook run reports no execution or cleanup errors.',[3]),
(12,'Fleet cut','Three machines, three recovery points.',"jq '{status,cut_id,points}' fleet-cut.json",'Each machine ID on the left maps to its own point on the right.',[1,4,5,6]),
(10,'Fleet cut','Pause writes, then resume.',"jq -c '.hooks[] | {machine,quiesce_ok,resume_ok}' fleet-cut.json",'All three machines acknowledged both hooks.',[0,1,2]),
(16,'Fleet cut','Did every restore land at its fence and advance?',"jq -c '.workload.machines[] | del(.writer_pid)' fleet-cut.json",'Read across each row: the live writer moved ahead, but the restore matched the fence.',[0,1,2]),
(11,'Fleet cut','Verify the matches by machine ID.',"jq '.workload | {restored_equal,resumed_advanced}' fleet-cut.json",'All three IDs appear in the match list. The resumed writers advanced.',[2,3,4,6]),
(9,'Fleet cut','Check the final cleanup report.',"jq '{errors,cleanup_errors,cleanup_ok,seconds}' fleet-cut.json",'The fleet run took 83.79 seconds. Its execution wait is omitted here.',[3,4]),
(10,'Evidence','Inspect the ten JSON reports.',"LC_ALL=C ls -1 $(LC_ALL=C ls *.json | grep -vE 'commands|capacity|replay')",'Every JSON report and proof3.log matches the repository copies byte for byte.',[2,4,5]),
]
pre='''set -e
cd "$HOME/virtax-proof"
. .venv/bin/activate
export VIRTAX_API=10.40.14.123
export VIRTAX_API_KEY="$(cat "$HOME/virtax-live/.virtax-state/api-key")"
'''
cmds=['sha256sum *.json proof3.log']+[s[3] for s in scenes]
script=pre+'\n'.join('echo __CUT__\n'+c for c in cmds)
raw=sp.check_output(['/data/tmp/opencode/boxssh',script],text=True)
_,hashes,*outs=raw.split('__CUT__\n');assert len(outs)==len(scenes)
for l in hashes.splitlines():
 h,n=l.split();assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h
assert '8c7846ee18fee6db' in outs[0]
for i,(s,o) in enumerate(zip(scenes[1:],outs[1:])):
 local=sp.check_output(s[3],shell=True,cwd=root,text=True)
 if local!=o: print('MISMATCH',i+1,s[3]); print('BOX',repr(o)); print('LOC',repr(local)); raise SystemExit(1)
pathlib.Path('hashes.txt').write_text(hashes)
data=[dict(seconds=t,chapter=k,title=h,command=c,caption=b,highlight=a,stdout=o) for (t,k,h,c,b,a),o in zip(scenes,outs)]
pathlib.Path('transcript.json').write_text(json.dumps(data,indent=2))
lines=[]; t0=0
for x in data:
 m,ss=divmod(t0,60); lines += [f"[{m:02d}:{ss:02d} | {x['seconds']}s] {x['chapter']}", '$ '+x['command'], x['stdout'].rstrip('\n'), '']; t0+=x['seconds']
pathlib.Path('transcript.txt').write_text('\n'.join(lines))
print(outs[0],sum(s[0] for s in scenes),[len(o.splitlines()) for o in outs])
