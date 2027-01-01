"""One bounded, resumable fit-only batch. Atomic progress after each source.
No held data access. On interruption, recompute remaining from verified cache reports.
"""
from __future__ import annotations
import argparse, datetime, json, pathlib, signal, subprocess, sys, time, os
from cache_encoder import digest, EXPECTED
R=pathlib.Path(__file__).resolve().parent
WORK=pathlib.Path('/tmp/camx2-v27-work'); MANIFEST='b5ce6f62b9aafe3ba422cc39b697b3a3a2aba2e7457cdc230f0c7b9db2cb098e'

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def verify_report(s):
    folder=WORK/'fit-cache'/s['clip'];p=folder/'cache-report.json'
    if not p.exists():return None
    m=json.loads(p.read_text());a=folder/'anonymous-spatial-cache.npz'
    assert m['clip']==s['clip'] and m['role']=='fit' and m['manifest_sha256']==MANIFEST and m['encoder_sha256']==EXPECTED
    assert m['source_bytes']==s['size'] and m['group']==s['date']+'/'+s['camera']
    assert digest(a)==m['cache_sha256'] and a.stat().st_size==m['cache_bytes']
    return {k:m[k] for k in ('clip','group','source_bytes','decoded_native_frames','actual_sample_pts','valid_anchors','cache_bytes','source_sha256','cache_sha256')}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--weights',required=True,type=pathlib.Path);ap.add_argument('--limit',type=int,default=5);ap.add_argument('--max-batch-mib',type=int,default=900);ap.add_argument('--progress',required=True,type=pathlib.Path);ap.add_argument('--diversity',action='store_true');ap.add_argument('--review-empty',action='store_true',help='Stage one new fit-only provider-empty for separate manual review; not certified absence');args=ap.parse_args()
    assert 1<=args.limit<=8 and 0<args.max_batch_mib<=1000 and digest(args.weights)==EXPECTED
    assert digest(R/'manifest.json')==MANIFEST
    m=json.loads((R/'manifest.json').read_text());fit=[s for s in m['sources'] if s['role']=='fit']
    fit.sort(key=lambda s:(not bool(s['good_counts']),-sum(c in s['good_counts'] for c in m['classes'] if c!='person_talks_to_person'),s['size']))
    existing=[r for s in fit if (r:=verify_report(s)) is not None]
    completed=set(r['clip'] for r in existing);selected=[];budget=0
    seen_cameras={s['camera'] for s in fit if s['clip'] in completed}
    seen_groups={r['group'] for r in existing}
    supported=('person_enters_scene_through_structure','person_talks_to_person','vehicle_turns_right')
    def eligible(s):return s['clip'] not in completed and s not in selected and s['size']<=250*1024**2 and budget+s['size']<=args.max_batch_mib*1024**2
    if args.review_empty:
        choices=[s for s in fit if eligible(s) and s['explicit_empty'] and s['date']+'/'+s['camera'] not in seen_groups]
        if choices:
            e=min(choices,key=lambda s:(s['camera'] in seen_cameras,s['size'],s['clip']));selected.append(e);budget+=e['size'];seen_cameras.add(e['camera']);seen_groups.add(e['date']+'/'+e['camera'])
    while len(selected)<args.limit:
        choices=[s for s in fit if eligible(s) and (not args.diversity or any(s['good_counts'].get(c,0)>0 for c in supported))]
        if not choices:break
        if args.diversity:
            # New cameras and camera/day groups first; metadata-positive right-turn (currently rare),
            # multi-class support, then capped event richness to avoid one very busy clip dominating.
            def key(s):
                g=s['good_counts'];return (s['camera'] in seen_cameras,s['date']+'/'+s['camera'] in seen_groups,not bool(g.get('vehicle_turns_right')), -sum(bool(g.get(c)) for c in supported), -sum(min(g.get(c,0),5) for c in supported),s['size'],s['clip'])
            best=min(choices,key=key)
        else:best=choices[0]
        selected.append(best);budget+=best['size'];seen_cameras.add(best['camera']);seen_groups.add(best['date']+'/'+best['camera'])
    state=dict(status='running',pid=os.getpid(),started_at=now(),manifest_sha256=MANIFEST,encoder_sha256=EXPECTED,prior_verified=existing,selection_strategy='diversity-and-supported-classes' if args.diversity else 'rare-actions',planned=[dict(clip=s['clip'],source_bytes=s['size'],group=s['date']+'/'+s['camera'],provider_empty=s['explicit_empty']) for s in selected],planned_bytes=budget,completed=[],failures=[],active=None)
    def persist():
        state['updated_at']=now();tmp=args.progress.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=2)+'\n');tmp.replace(args.progress)
    p=None
    def stop(signum,frame):
        if p is not None and p.poll() is None:
            p.terminate()
            try:p.wait(timeout=20)
            except subprocess.TimeoutExpired:p.kill();p.wait()
        state['status']='interrupted';persist();raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop);persist()
    for s in selected:
        state['active']=s['clip'];persist()
        cmd=[sys.executable,str(R/'acquire_fit_batch.py'),'--weights',str(args.weights),'--limit','1','--max-source-mib','250','--max-batch-mib','250','--clip',s['clip']]
        if args.review_empty and s['explicit_empty']:cmd.append('--review-empty')
        print('START',s['clip'],flush=True);p=subprocess.Popen(cmd,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
        rc=p.wait();p=None
        if rc==0 and (r:=verify_report(s)) is not None:state['completed'].append(r)
        else:state['failures'].append(dict(clip=s['clip'],exit=rc))
        state['active']=None;persist()
    state['status']='complete' if not state['failures'] else 'partial';persist();print(state['status'],len(state['completed']),len(state['failures']),flush=True)

if __name__=='__main__':main()
