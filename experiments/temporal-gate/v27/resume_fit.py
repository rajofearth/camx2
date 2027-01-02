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

def select_fit_batch(fit, classes, existing, reviewed, limit, max_bytes, diversity, review_empty_count=0, priority_class=None):
    """Select from the frozen fit role only, prioritizing new reviewed groups.

    Reserve a bounded number of provider-empty clips for later visual review;
    previously seen positive groups are still candidates for a first absence review.
    If supported-positive clips run out, finish the remaining frozen fit corpus.
    """
    assert all(s['role']=='fit' for s in fit)
    assert priority_class is None or priority_class in classes
    fit=sorted(fit,key=lambda s:(not bool(s['good_counts']),-sum(c in s['good_counts'] for c in classes if c!='person_talks_to_person'),s['size'],s['clip']))
    completed={r['clip'] for r in existing};selected=[];budget=0;selected_for_review=set()
    by_name={s['clip']:s for s in fit};group=lambda s:s['date']+'/'+s['camera']
    seen_cameras={s['camera'] for s in fit if s['clip'] in completed};seen_groups={r['group'] for r in existing}
    reviewed_groups={group(by_name[name]) for name,intervals in reviewed.items() if name in completed and name in by_name and intervals}
    supported=('person_enters_scene_through_structure','person_talks_to_person','vehicle_turns_right')
    def eligible(s):return s['clip'] not in completed and s not in selected and s['size']<=250*1024**2 and budget+s['size']<=max_bytes
    def add(s):
        nonlocal budget
        selected.append(s);budget+=s['size'];seen_cameras.add(s['camera']);seen_groups.add(group(s))
    for _ in range(min(review_empty_count,limit)):
        choices=[s for s in fit if eligible(s) and s['explicit_empty'] and group(s) not in reviewed_groups]
        if not choices:break
        e=min(choices,key=lambda s:(s['camera'] in seen_cameras,group(s) in seen_groups,s['size'],s['clip']))
        add(e);reviewed_groups.add(group(e));selected_for_review.add(e['clip'])
    while len(selected)<limit:
        choices=[s for s in fit if eligible(s)]
        if not choices:break
        if diversity:
            # Prefer action-rich clips; don't strand required sources after they run out.
            def key(s):
                g=s['good_counts'];return (not any(g.get(c) for c in supported),s['camera'] in seen_cameras,group(s) in seen_groups,not bool(g.get('vehicle_turns_right')), -sum(bool(g.get(c)) for c in supported), -sum(min(g.get(c,0),5) for c in supported),s['size'],s['clip'])
            best=min(choices,key=lambda s:(not bool(s['good_counts'].get(priority_class)), -s['good_counts'].get(priority_class,0),key(s)) if priority_class is not None else key(s))
        elif priority_class is not None:
            best=min(choices,key=lambda s:(not bool(s['good_counts'].get(priority_class)),-s['good_counts'].get(priority_class,0),s['size'],s['clip']))
        else:best=choices[0]
        add(best)
    return selected,budget,selected_for_review

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--weights',required=True,type=pathlib.Path);ap.add_argument('--limit',type=int,default=5);ap.add_argument('--max-batch-mib',type=int,default=900);ap.add_argument('--progress',required=True,type=pathlib.Path);ap.add_argument('--diversity',action='store_true');ap.add_argument('--review-empty',action='store_true',help='Stage one new fit-only provider-empty for separate manual review; not certified absence');ap.add_argument('--review-empty-count',type=int,default=0,help='Reserve up to this many fit-only provider-empty clips in distinct not-yet-reviewed groups, for immediate manual review');ap.add_argument('--priority-class',choices=['person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right'],help='Prefer the greatest remaining provider interval count for a rare class; actual decoded support still measured separately');args=ap.parse_args()
    assert 1<=args.limit<=8 and 0<args.max_batch_mib<=1000 and 0<=args.review_empty_count<=args.limit and digest(args.weights)==EXPECTED
    assert digest(R/'manifest.json')==MANIFEST
    m=json.loads((R/'manifest.json').read_text());fit=[s for s in m['sources'] if s['role']=='fit']
    existing=[r for s in fit if (r:=verify_report(s)) is not None]
    rp=WORK/'reviewed-absence.json';reviewed=json.loads(rp.read_text()) if rp.exists() else {}
    selected,budget,review_names=select_fit_batch(fit,m['classes'],existing,reviewed,args.limit,args.max_batch_mib*1024**2,args.diversity,max(int(args.review_empty),args.review_empty_count),args.priority_class)
    state=dict(status='running',pid=os.getpid(),started_at=now(),manifest_sha256=MANIFEST,encoder_sha256=EXPECTED,prior_verified=existing,selection_strategy='diversity-and-supported-classes' if args.diversity else 'rare-actions',priority_class=args.priority_class,planned=[dict(clip=s['clip'],source_bytes=s['size'],group=s['date']+'/'+s['camera'],provider_empty=s['explicit_empty'],review_requested=s['clip'] in review_names) for s in selected],planned_bytes=budget,completed=[],failures=[],active=None)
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
        if s['clip'] in review_names:cmd.append('--review-empty')
        print('START',s['clip'],flush=True);p=subprocess.Popen(cmd,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
        rc=p.wait();p=None
        if rc==0 and (r:=verify_report(s)) is not None:state['completed'].append(r)
        else:state['failures'].append(dict(clip=s['clip'],exit=rc))
        state['active']=None;persist()
    state['status']='complete' if not state['failures'] else 'partial';persist();print(state['status'],len(state['completed']),len(state['failures']),flush=True)

if __name__=='__main__':main()
