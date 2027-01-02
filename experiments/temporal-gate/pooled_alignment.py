"""Train compact video-to-text bilinear projection (development candidate only)."""
from __future__ import annotations
import argparse,json,pathlib,time,hashlib
import numpy as np
from sklearn.linear_model import LogisticRegression
import clip_index as c
import temporal_gate as v1
from movinet_windows import MODEL_SHA
from movinet_retrieval import evaluate,summary,overlap_target,MANIFEST_SHA
PROTOCOL_SHA="4bfd8306bbd595b9cee1b73f26c7d323c48f01330fb1df9f133b87ce1a5f5398"
RANK=32
DIM=RANK*RANK
COLS={"pooled_forward":list(range(DIM)),"pooled_reverse":list(range(DIM,2*DIM)),"pooled_fusion":list(range(DIM))+[2*DIM,2*DIM+1]}
def projection(d,seed):
    q,_=np.linalg.qr(np.random.default_rng(seed).normal(size=(d,RANK)))
    return q.astype(np.float32)
def outer_features(visual,text,vproj,tproj):
    a=c.normalize(visual@vproj);b=c.normalize(text@tproj)
    return (a[:,:,None]*b[None,None,:]).reshape(len(a),DIM)
def fit(rows,cols):
    x=np.concatenate([r["x"][:,cols] for r in rows]);y=np.concatenate([r["target"] for r in rows]).astype(np.int8)
    w=np.concatenate([np.full(len(r["target"]),1/len(r["target"])) for r in rows]);w*=len(w)/w.sum()
    mean=np.average(x,axis=0,weights=w);std=np.maximum(np.sqrt(np.average((x-mean)**2,axis=0,weights=w)),1e-6)
    m=LogisticRegression(solver='lbfgs',C=.1,class_weight='balanced',max_iter=1000,random_state=0).fit((x-mean)/std,y,sample_weight=w)
    return mean,std,m
def get_prior(path):
    raw=json.loads(path.read_text())
    out={}
    for q in raw:
        key=(q['file'],q['query'])
        if key in out:raise ValueError("duplicate prior case")
        out[key]=q
    return out
def build_rows(manifest,pooled,prior_summary,prior_clip,prior_bridge):
    expected=json.loads(prior_summary.read_text())
    if expected['manifest_sha256']!=MANIFEST_SHA or expected['model_sha256']!=MODEL_SHA:raise ValueError("prior score manifest")
    oldclip=get_prior(prior_clip);oldbridge=get_prior(prior_bridge);vproj=projection(480,20261231);tproj=projection(512,20261232)
    enc=v1.TextEncoder();cache={};rows=[]
    for src in manifest['sources']:
        if src['publisher_split']!='train':raise ValueError("no test access")
        with np.load(pooled/(src['file']+'.npz'),allow_pickle=False) as z:
            if str(z['video_sha256'])!=src['indexed_sha256'] or str(z['model_sha256'])!=MODEL_SHA:raise ValueError("pooled provenance")
            f=c.normalize(z['forward']);r=c.normalize(z['reverse']);spans=z['spans']
        for q in src['queries']:
            t=q['text']
            if t not in cache:cache[t]=enc(t)
            k=(src['file'],t)
            clip=oldclip[k];bridge=oldbridge[k]
            if q['intervals']!=clip['expected'] or q['intervals']!=bridge['expected']:raise ValueError("prior label mismatch")
            if len(clip['window_scores'])!=len(spans) or len(bridge['window_scores'])!=len(spans):raise ValueError("prior windows mismatch")
            x=np.column_stack([outer_features(f,cache[t],vproj,tproj),outer_features(r,cache[t],vproj,tproj),np.array(clip['window_scores']),np.array(bridge['window_scores'])])
            y=np.array([overlap_target(w,q['intervals']) for w in spans])
            rows.append(dict(file=src['file'],group=src['group'],query=q,spans=spans,x=x,target=y))
    return rows,vproj,tproj
def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=pathlib.Path);p.add_argument("protocol",type=pathlib.Path);p.add_argument("pooled",type=pathlib.Path);p.add_argument("prior_summary",type=pathlib.Path);p.add_argument("prior_clip",type=pathlib.Path);p.add_argument("prior_bridge",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);p.add_argument("checkpoint",type=pathlib.Path);a=p.parse_args()
    if c.sha(a.manifest)!=MANIFEST_SHA or c.sha(a.protocol)!=PROTOCOL_SHA:raise ValueError("sealed protocol mismatch")
    s=json.loads(a.manifest.read_text());start=time.monotonic();rows,vp,tp=build_rows(s,a.pooled,a.prior_summary,a.prior_clip,a.prior_bridge);embed_s=time.monotonic()-start
    groups=set(r['group'] for r in rows);out={k:[] for k in COLS};folds=[];start=time.monotonic()
    for group in sorted(groups):
        train=[r for r in rows if r['group']!=group];valid=[r for r in rows if r['group']==group]
        if {r['file'] for r in train}&{r['file'] for r in valid}:raise ValueError("source leak")
        fold={}
        for name,cols in COLS.items():
            m=fit(train,cols);q=evaluate(valid,cols,m);out[name].extend(q);fold[name]=summary(q)
        folds.append(dict(group=group,summary=fold))
    cv_s=time.monotonic()-start;models={};start=time.monotonic()
    for name in ('pooled_forward','pooled_fusion'):
        mean,std,m=fit(rows,COLS[name])
        models[name]=dict(mean=mean.tolist(),std=std.tolist(),coef=m.coef_[0].tolist(),intercept=float(m.intercept_[0]),parameters=len(mean)+1,threshold=.5)
    checkpoint=dict(status="development_only_not_production_verified",model_sha256=MODEL_SHA,manifest_sha256=MANIFEST_SHA,protocol_sha256=PROTOCOL_SHA,rank=RANK,vision_proj_sha256=hashlib.sha256(vp.tobytes()).hexdigest(),text_proj_sha256=hashlib.sha256(tp.tobytes()).hexdigest(),heads=models,numpy_version=np.__version__)
    a.checkpoint.write_text(json.dumps(checkpoint,separators=(',',':'),allow_nan=False)+'\n')
    report=dict(status="development_source_group_cv_only",model_sha256=MODEL_SHA,manifest_sha256=MANIFEST_SHA,protocol_sha256=PROTOCOL_SHA,group_count=len(groups),query_cases=len(rows),
        label_window_count=int(sum(len(r['target']) for r in rows)),preparation_s=embed_s,cv_s=cv_s,final_fit_s=time.monotonic()-start,
        parameters={k:len(cols)+1 for k,cols in COLS.items()},summary={k:summary(v) for k,v in out.items()},folds=folds,per_query=out,
        comparisons=json.loads(a.prior_summary.read_text())['summary'],note="All prior scores are exactly matched frozen development windows. Final heads are train-all descriptive checkpoint, not independent test and not used by app.")
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query')},indent=2))
if __name__=="__main__":main()
