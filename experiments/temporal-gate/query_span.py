"""Explicit experimental candidate-only multi-source query with strict source/time bounds."""
import argparse,pathlib,json,hashlib
import numpy as np
from scipy.special import expit
import clip_index as c
import temporal_gate as v1
import span_proposals as p
import presence_gate as g
from fit_span_checkpoint import MANIFEST_SHA,PROPOSAL_SHA,PRESENCE_SHA
class Head:
    def __init__(self,coef,bias):self.coef=np.asarray(coef);self.bias=float(bias)
    def predict_proba(self,x):
        prob=expit(x@self.coef+self.bias);return np.column_stack([1-prob,prob])
def head(obj,n):
    mu=np.asarray(obj['mean']);sd=np.asarray(obj['std']);w=np.asarray(obj['coef']);b=float(obj['intercept'])
    if mu.shape!=(n,) or sd.shape!=(n,) or w.shape!=(n,) or not np.isfinite([*mu,*sd,*w,b]).all() or np.any(sd<=0):raise ValueError("invalid experimental checkpoint")
    return mu,sd,Head(w,b)
def range_proposals(pts,vec,dur,bounds):
    lo,hi=bounds if bounds else (0.,dur)
    if not np.isfinite([lo,hi]).all() or not 0<=lo<hi<=dur:raise ValueError("invalid playback range")
    keep=(pts>=lo)&(pts<hi);pa=pts[keep];va=vec[keep]
    if not len(pa):return pa,va,np.empty((0,4))
    pr=p.proposals(pa,dur);pr=pr[(pr[:,2]>=lo)&(pr[:,3]<=hi)] if len(pr) else np.empty((0,4))
    return pa,va,pr
def one(video,index,text,model,bounds,explore):
    with np.load(index,allow_pickle=False) as z:
        pts=z['pts'];vec=c.normalize(z['vec']);dur=float(z['duration']);sha=str(z['video_sha256'])
        if c.sha(video)!=sha or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("source or encoder SHA")
    result=dict(source=video.name,source_sha256=sha,duration_s=dur,requested_range=list(bounds) if bounds else [0.,dur],status="insufficient_complete_evidence",candidates=[])
    pts,vec,props=range_proposals(pts,vec,dur,bounds)
    if not len(props):return result
    span=head(model['heads']['span'],12);gate=head(model['heads']['presence'],13)
    x=p.feature_rows(pts,vec,text,props,dur);r=dict(x=x);mu,sd,sm=span;score=sm.predict_proba((x-mu)/sd)[:,1]
    qfeat=g.query_features(r,span);gm,gs,gh=gate;presence=float(gh.predict_proba(((qfeat-gm)/gs)[None])[0,1])
    result.update(presence_score=presence,actual_source_samples=len(pts),proposal_count=len(props),status="insufficient_query_evidence")
    if presence<.8 and not explore:return result
    ix=p.nms(score,props[:,2:4],10,.5)
    for i in ix:
        a,b=map(int,props[i,:2]);result['candidates'].append(dict(start_s=float(props[i,2]),end_s=float(props[i,3]),source_pts=pts[a:b].tolist(),score=float(score[i]),status="candidate_requires_visual_verification"))
    if result['candidates']:result['status']="unverified_candidate_exploration" if explore else "unverified_candidate_retrieval"
    return result
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--experimental',action='store_true');p.add_argument('--explore-unverified',action='store_true');p.add_argument('--model',required=True,type=pathlib.Path);p.add_argument('--query',required=True);p.add_argument('--source',action='append',nargs=2,required=True,metavar=('VIDEO','INDEX'));p.add_argument('--range',type=float,nargs=2)
    a=p.parse_args()
    if not a.experimental:p.error("explicit experimental research flag required")
    if not 1<=len(a.source)<=8:p.error("select 1–8 sources")
    if not a.query.strip():p.error("query required")
    model=json.loads(a.model.read_text())
    expected={'status':'descriptive_train_all_not_production_verified','manifest_sha256':MANIFEST_SHA,'proposal_protocol_sha256':PROPOSAL_SHA,'presence_protocol_sha256':PRESENCE_SHA,'vision_sha256':c.VISION_SHA,'text_sha256':c.TEXT_SHA}
    if any(model.get(k)!=v for k,v in expected.items()) or model['thresholds']!={'span':.5,'presence':.8}:raise ValueError("checkpoint provenance")
    ids={c.sha(pathlib.Path(x[0])) for x in a.source}
    if len(ids)!=len(a.source):raise ValueError("duplicate source bytes")
    text=v1.TextEncoder()(a.query);res=[one(pathlib.Path(v),pathlib.Path(i),text,model,a.range,a.explore_unverified) for v,i in a.source]
    print(json.dumps(dict(status="experimental_never_verified_presence_or_absence",query=a.query,explore_unverified=a.explore_unverified,results=res),indent=2,allow_nan=False))
if __name__=="__main__":main()
