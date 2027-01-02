"""CPU source-group held-out supervised + reference-free preference experiment."""
from __future__ import annotations
import argparse, pathlib, json,time
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
import clip_index as c
import temporal_gate as v1
from pooled_alignment import projection,outer_features
from movinet_windows import groups,MODEL_SHA
from movinet_retrieval import overlap_target,evaluate,summary
PROTOCOL_SHA="c6806fd80bd0a2a935cb1130287fb37cca7c9b819fc643a306d8343bfbd8b98f"
COLS={"clip":[0],"forward_pointwise":list(range(1025)), "forward_preference":list(range(1025)), "reverse_pointwise":[0]+list(range(1025,2049)), "reverse_preference":[0]+list(range(1025,2049))}
def overlap_any(w,gt):
    return any(max(0,min(w[1],g[1])-max(w[0],g[0]))>0 for g in gt)
def mining(row):
    gt=row["query"]["intervals"]
    if not gt:return []
    pos=np.flatnonzero(row["target"])
    neg=np.array([i for i,w in enumerate(row["spans"]) if not overlap_any(w,gt)],dtype=int)
    if not len(pos) or not len(neg):return []
    hard=neg[np.argsort(-row['x'][neg,0],kind="stable")[:3]]
    return [(int(p),int(n)) for p in pos for n in hard]
class Head:
    def __init__(self,b):self.coef_=b[:-1][None,:];self.intercept_=b[-1:]
    def predict_proba(self,x):
        p=expit(x@self.coef_[0]+self.intercept_[0]);return np.column_stack([1-p,p])
def fit(rows,cols,preference):
    x=np.concatenate([r['x'][:,cols] for r in rows]);y=np.concatenate([r['target'] for r in rows]).astype(float)
    w=np.concatenate([np.full(len(r['target']),1/len(r['target'])) for r in rows]);w/=w.sum()
    mean=np.average(x,axis=0,weights=w);std=np.maximum(np.sqrt(np.average((x-mean)**2,axis=0,weights=w)),1e-6)
    x=(x-mean)/std;w=w*np.where(y>0,.5/np.sum(w*y),.5/np.sum(w*(1-y)));x=np.column_stack([x,np.ones(len(x))])
    d=[];pw=[]
    for r in rows:
        pairs=mining(r)
        if pairs:
            arr=(r['x'][:,cols]-mean)/std;d.extend(arr[a]-arr[b] for a,b in pairs);pw.extend([1/len(pairs)]*len(pairs))
    d=np.column_stack([np.asarray(d),np.zeros(len(d))]) if d else np.zeros((0,x.shape[1]))
    pw=np.asarray(pw);pw=pw/pw.sum() if len(pw) else pw
    strength=.5 if preference else 0.
    def objective(b):
        z=x@b;value=np.dot(w,np.logaddexp(0,z)-y*z)+.005*np.dot(b[:-1],b[:-1])
        grad=x.T@(w*(expit(z)-y));grad[:-1]+=.01*b[:-1]
        if strength and len(d):
            l=.25-d@b
            value+=strength*np.dot(pw,np.logaddexp(0,l));grad-=strength*(d.T@(pw*expit(l)))
        return value,grad
    z=minimize(objective,np.zeros(x.shape[1]),jac=True,method="L-BFGS-B",options={"maxiter":500,"ftol":1e-10})
    if not z.success:raise ValueError(str(z.message))
    return (mean,std,Head(z.x)),dict(pairs=len(d),objective=float(z.fun),iterations=int(z.nit))
def build_rows(sources,clip_dir,pooled_dir,old_clip,old_pooled):
    enc=v1.TextEncoder();cache={};rows=[];vp=projection(480,20261231);tp=projection(512,20261232)
    seen=set()
    for src in sources:
        if src['publisher_split']!='train' or src['source_sha256'] in seen:raise ValueError("source overlap or test leak")
        seen.add(src['source_sha256']);f=src['file']+'.npz'
        cp=clip_dir/f if (clip_dir/f).exists() else old_clip/f
        pp=pooled_dir/f if (pooled_dir/f).exists() else old_pooled/f
        with np.load(cp,allow_pickle=False) as z:
            pts=z['pts'];vec=c.normalize(z['vec']);dur=float(z['duration'])
            if str(z['video_sha256'])!=src['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("clip provenance")
        with np.load(pp,allow_pickle=False) as z:
            if str(z['video_sha256'])!=src['indexed_sha256'] or str(z['model_sha256'])!=MODEL_SHA or not np.array_equal(pts,z['pts']):raise ValueError("pooled provenance")
            spans=z['spans'];fwd=c.normalize(z['forward']);rev=c.normalize(z['reverse'])
        frames=groups(pts,dur)
        if not np.array_equal(spans,np.array([s for _,s in frames])):raise ValueError("window mismatch")
        v=np.stack([vec[i].mean(axis=0) for i,_ in frames])
        for q in src['queries']:
            if any(not 0<=lo<hi<=dur+.05 for lo,hi in q['intervals']):raise ValueError("invalid event bounds")
            t=q['text']
            if t not in cache:cache[t]=enc(t)
            text=cache[t]
            x=np.column_stack([v@text,outer_features(fwd,text,vp,tp),outer_features(rev,text,vp,tp)])
            rows.append(dict(file=src['file'],group=src['group'],query=q,spans=spans,x=x,target=np.array([overlap_target(w,q['intervals']) for w in spans])))
    return rows
def run(rows):
    output={k:[] for k in COLS};folds=[]
    for g in sorted({r['group'] for r in rows}):
        tr=[r for r in rows if r['group']!=g];va=[r for r in rows if r['group']==g]
        if {r['file'] for r in tr}&{r['file'] for r in va}:raise ValueError("source leakage")
        fold={}
        for name,cols in COLS.items():
            head,stats=fit(tr,cols,name.endswith('preference'));rr=evaluate(va,cols,head);output[name].extend(rr)
            fold[name]=stats
        folds.append(dict(group=g,train_query_count=len(tr),held_query_count=len(va),fits=fold))
    return dict(summary={k:summary(v) for k,v in output.items()},folds=folds,per_query=output)
def main():
    p=argparse.ArgumentParser()
    for key in ("manifest","protocol","clip_dir","pooled_dir","old_clip","old_pooled","out"):p.add_argument(key,type=pathlib.Path)
    a=p.parse_args()
    if c.sha(a.protocol)!=PROTOCOL_SHA:raise ValueError("frozen protocol changed")
    src=json.loads(a.manifest.read_text());start=time.monotonic();rows=build_rows(src['sources'],a.clip_dir,a.pooled_dir,a.old_clip,a.old_pooled);prep=time.monotonic()-start
    start=time.monotonic();res=run(rows);res.update(status="development_only_not_independent_gate",manifest_sha256=c.sha(a.manifest),protocol_sha256=PROTOCOL_SHA,source_count=len(src["sources"]),group_count=len({r["group"] for r in rows}),query_count=len(rows),pair_count=sum(len(mining(r)) for r in rows),label_window_count=sum(len(r['target']) for r in rows),preparation_s=prep,cv_s=time.monotonic()-start)
    a.out.write_text(json.dumps(res,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in res.items() if k not in ('folds','per_query')},indent=2))
if __name__=='__main__':main()
