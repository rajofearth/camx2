"""Evaluate frozen adaptive halting on new source groups once; no challenge fit."""
import argparse,pathlib,json,time,resource,collections
import numpy as np
import clip_index as c
import temporal_gate as v1
import span_proposals as p
import negative_saliency_v11 as b
import unified_causal_v12 as u
import looping_latent_v14 as l
import adaptive_halting_v15 as h
from distill_unified_v13 import student_features
from movinet_retrieval import summary
CHALLENGE_SHA='e768e7686c17e03f719d45551fd4714cb5b1f379464725568dbbd70cbc4d6ea2'
def build_challenge(src,index):
    rows=[];enc=v1.TextEncoder()
    for s in src:
        if s['publisher_split']!='challenge_heldout' or s['split']!='new_challenge_heldout_never_train':raise ValueError('challenge training leak')
        with np.load(index/(s['file']+'.npz'),allow_pickle=False) as z:
            pts=z['pts'];vec=c.normalize(z['vec']);dur=float(z['duration'])
            if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA or abs(dur-s['duration_s'])>.001:raise ValueError('source provenance')
        for q in s['queries']:
            feat,native=u.slice_features(pts,vec,enc(q['text']));slice_pts=np.asarray([pair[0] for pair in native])
            rows.append(student_features(dict(file=s['file'],group=s['group'],query=q,pts=slice_pts,native_pts=native,dur=dur,props=p.proposals(slice_pts,dur),x=feat,y=u.target_slices(native,q['intervals']))))
    return rows
def main():
    a=argparse.ArgumentParser()
    for k in ('development','old','new','challenge','index','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.development)!=b.MANIFEST_SHA or c.sha(a.challenge)!=CHALLENGE_SHA:raise ValueError('sealed input mismatch')
    start=time.monotonic();devsrc=json.load(a.development.open())['sources'];chsrc=json.load(a.challenge.open())['sources']
    if {r['group'] for r in devsrc}&{r['group'] for r in chsrc} or {r['indexed_sha256'] for r in devsrc}&{r['indexed_sha256'] for r in chsrc}:raise ValueError('source group leak')
    dev=[student_features(r) for r in u.build(devsrc,a.old,a.new)];prep=time.monotonic()-start
    # Fit all components solely on the development group partition. New challenge
    # labels and indexed windows are not read until after both models fitted.
    t=time.monotonic();policy,meta,audit=h.fit_inner(dev);inner_s=time.monotonic()-t
    t=time.monotonic();head=l.fit(dev,4,True);fit_s=time.monotonic()-t
    t=time.monotonic();challenge=build_challenge(chsrc,a.index);chprep=time.monotonic()-t
    out,times=h.evaluate(challenge,head,policy)
    report=dict(status='fresh_small_challenge_no_training_or_threshold_change',development_sha256=b.MANIFEST_SHA,challenge_sha256=CHALLENGE_SHA,development_groups=len({r['group'] for r in dev}),challenge_groups=len({r['group'] for r in challenge}),development_queries=len(dev),challenge_queries=len(challenge),dev_prep_s=prep,inner_s=inner_s,fit_s=fit_s,challenge_feature_prep_s=chprep,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,policy=meta,inner=audit,summary={k:dict(**summary(v),presence_positive_pass=sum(bool(r['expected']) and r['gate_pass'] for r in v),presence_negative_pass=sum(not r['expected'] and r['gate_pass'] for r in v),loops=dict(collections.Counter(r['loops'] for r in v)),mean_loops=float(np.mean([r['loops'] for r in v])),mean_utility=float(np.mean([h.utility(r,r['loops']) for r in v]))) for k,v in out.items()},timing_summary={k:dict(total_s=sum(r['wall_s'] for r in v),median_s=float(np.median([r['wall_s'] for r in v])),p95_s=float(np.quantile([r['wall_s'] for r in v],.95))) for k,v in times.items()},per_query=out,timings=times)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('per_query','timings','policy','inner')},indent=2),flush=True)
if __name__=='__main__':main()
