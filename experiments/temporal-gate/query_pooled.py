"""Explicit experimental candidate-only query path for trained pooled state head."""
from __future__ import annotations
import argparse,json,pathlib,hashlib
import numpy as np
import clip_index as c
import temporal_gate as v1
from pooled_alignment import projection,outer_features,PROTOCOL_SHA,MANIFEST_SHA
from movinet_windows import MODEL_SHA,groups
def eligible(spans,duration,bounds):
    lo,hi=bounds if bounds else (0.,duration)
    if not np.isfinite([lo,hi]).all() or not 0<=lo<hi<=duration:raise ValueError("invalid source playback range")
    return np.flatnonzero((spans[:,0]>=lo)&(spans[:,1]<=hi))
def query_index(path,model,q,vp,tp,bounds):
    with np.load(path,allow_pickle=False) as z:
        if str(z['model_sha256'])!=MODEL_SHA:raise ValueError("index model SHA mismatch")
        pts=z['pts'];spans=z['spans'];duration=float(z['duration']);sha=str(z['video_sha256']);f=c.normalize(z['forward'])
    expected=np.asarray([s for _,s in groups(pts,duration)])
    if not np.array_equal(expected,spans):raise ValueError("source PTS/window mismatch")
    ix=eligible(spans,duration,bounds)
    if not len(ix):return dict(index=path.name,source_sha256=sha,status="insufficient_complete_window_evidence",candidates=[])
    h=model['heads']['pooled_forward'];x=outer_features(f[ix],q,vp,tp)
    logit=(x-np.asarray(h['mean']))/np.asarray(h['std'])@np.asarray(h['coef'])+h['intercept'];prob=1/(1+np.exp(-np.clip(logit,-40,40)))
    order=np.argsort(-prob,kind='stable');candidates=[]
    for j in order:
        if prob[j]<h['threshold'] or len(candidates)>=5:break
        i=ix[j];ids,_=groups(pts,duration)[i];candidates.append(dict(window=spans[i].tolist(),sample_pts=pts[ids].tolist(),uncalibrated_development_score=float(prob[j]),status="candidate_requires_visual_verification"))
    return dict(index=path.name,source_sha256=sha,complete_windows_considered=len(ix),status="unverified_candidates" if candidates else "insufficient_candidate_evidence",candidates=candidates,note="Do not infer verified event identity or absence.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--experimental",action="store_true");p.add_argument("--model",type=pathlib.Path,required=True);p.add_argument("--query",required=True);p.add_argument("--range",type=float,nargs=2);p.add_argument("index",type=pathlib.Path,nargs='+');a=p.parse_args()
    if not a.experimental:p.error("explicit experimental research flag required")
    if not 1<=len(a.index)<=8 or len({str(x.resolve()) for x in a.index})!=len(a.index):p.error("select 1–8 distinct indices")
    m=json.loads(a.model.read_text())
    if m.get('status')!="development_only_not_production_verified" or m.get('model_sha256')!=MODEL_SHA or m.get('manifest_sha256')!=MANIFEST_SHA or m.get('protocol_sha256')!=PROTOCOL_SHA:raise ValueError("checkpoint provenance mismatch")
    vp=projection(480,20261231);tp=projection(512,20261232)
    if hashlib.sha256(vp.tobytes()).hexdigest()!=m['vision_proj_sha256'] or hashlib.sha256(tp.tobytes()).hexdigest()!=m['text_proj_sha256']:raise ValueError("projection reproducibility mismatch")
    q=v1.TextEncoder()(a.query)
    # A time range applies to each selected source's playback time.
    result=[query_index(p,m,q,vp,tp,a.range) for p in a.index]
    print(json.dumps(dict(status="experimental_development_head_not_production_verified",query=a.query,results=result),indent=2,allow_nan=False))
if __name__=="__main__":main()
