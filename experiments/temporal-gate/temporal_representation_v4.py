"""Train a compact temporal video-text residual encoder, development-only.
Unlike V1–V3, input is ordered CLIP visual embeddings, not hand-scored similarity.
Frozen CLIP backbone; supervised low-rank temporal representation, not a new foundation model.
"""
from __future__ import annotations
import argparse,json,pathlib,time
import numpy as np
import temporal_gate as v1
import temporal_gate_v2 as v2

RANK=24
SEED=20261231
EPOCHS=70
WEIGHT_DECAY=.006
LEARNING_RATE=.018

def projection(d=512,rank=RANK):
    # Keep projection fixed and reproducible across source folds.
    rng=np.random.default_rng(SEED)
    q,_=np.linalg.qr(rng.normal(size=(d,rank)))
    return q.astype(np.float32)

def temporal_windows(pts,vec,proj):
    """Past/center/future embeddings keep temporal order at 1-second sampled PTS.
    No context beyond +/-3s; don't fill timestamp gaps with apparent evidence.
    """
    p=vec@proj;out=[]
    for i,t in enumerate(pts):
        left=p[(pts<t)&(pts>=t-3)];right=p[(pts>t)&(pts<=t+3)]
        before=left.mean(axis=0) if len(left) else p[i]
        after=right.mean(axis=0) if len(right) else p[i]
        out.append(np.concatenate([before,p[i],after,after-before]))
    return np.asarray(out,dtype=np.float32)

def unit_p(q):
    n=np.linalg.norm(q)
    if not np.isfinite(n) or n<1e-8:raise ValueError("invalid projected text")
    return q/n

def sigmoid(x):return 1/(1+np.exp(-np.clip(x,-40,40)))

def loss_gradient(x,q,base,y,weight,W,b,decay):
    hidden=np.tanh(x@W+b)
    logits=base+2.0*np.sum(hidden*q,axis=1)
    p=sigmoid(logits)
    loss=float(np.sum(weight*(np.logaddexp(0,logits)-y*logits)))+.5*decay*float(np.sum(W*W))
    err=weight*(p-y)
    dh=2.*err[:,None]*q*(1-hidden*hidden)
    return loss,x.T@dh+decay*W,dh.sum(axis=0)

def fit(rows,proj):
    """Equalize query contribution and classes, supervised frame windows.
    All hyperparameters fixed in advance; no independent holdout in starter run.
    """
    pos=[r for r in rows if np.any(r["y"]) and np.any(r["y"]==0)]
    if len(pos)<2:raise ValueError("need multiple positive locally annotated queries")
    # Keep true within-video hard negatives for each positive query; no
    # synthetic labels, no automatic 'all other videos are negative'.
    x=np.concatenate([r["windows"] for r in pos]);q=np.concatenate([np.tile(r["q_projected"],(len(r["y"]),1)) for r in pos])
    y=np.concatenate([r["y"] for r in pos]).astype(np.float32);raw=np.concatenate([r["scores"] for r in pos])
    w=np.concatenate([np.full(len(r["y"]),1/len(r["y"]),np.float32) for r in pos])
    w[y==1]*=.5/max(1e-9,w[y==1].sum());w[y==0]*=.5/max(1e-9,w[y==0].sum())
    mean=np.average(x,axis=0,weights=w);std=np.maximum(np.sqrt(np.average((x-mean)**2,axis=0,weights=w)),.003)
    x=(x-mean)/std
    # Presence gate and visual baseline calibrated on source-disjoint development/train only.
    baseline=v1.fit(rows)["baseline_threshold"]
    base=(raw-baseline)*30
    prior=np.stack([v2.query_features(r) for r in rows]);presence=v2.pack(prior,np.array([bool(r["query"]["intervals"]) for r in rows]),np.ones(len(rows)),.5)
    rng=np.random.default_rng(SEED);W=rng.normal(0,.012,(x.shape[1],q.shape[1])).astype(np.float32);b=np.zeros(q.shape[1],np.float32)
    mw=np.zeros_like(W);vw=np.zeros_like(W);mb=np.zeros_like(b);vb=np.zeros_like(b);history=[]
    for epoch in range(1,EPOCHS+1):
        loss,gW,gb=loss_gradient(x,q,base,y,w,W,b,WEIGHT_DECAY)
        mw=.9*mw+.1*gW;vw=.999*vw+.001*gW*gW
        mb=.9*mb+.1*gb;vb=.999*vb+.001*gb*gb
        W-=LEARNING_RATE*(mw/(1-.9**epoch))/(np.sqrt(vw/(1-.999**epoch))+1e-8)
        b-=LEARNING_RATE*(mb/(1-.9**epoch))/(np.sqrt(vb/(1-.999**epoch))+1e-8)
        if epoch==1 or epoch%EPOCHS==0:history.append(dict(epoch=epoch,objective=loss))
    return dict(mean=mean.tolist(),std=std.tolist(),W=W.tolist(),b=b.tolist(),baseline=baseline,
                presence=presence,loss_history=history,parameter_count=W.size+b.size+len(presence["coef"])+1,
                training_query_windows=len(y),trainable_window_parameters=W.size+b.size,
                rank=RANK,seed=SEED,epochs=EPOCHS)

def logits(row,m):
    x=(row["windows"]-np.asarray(m["mean"]))/np.asarray(m["std"])
    h=np.tanh(x@np.asarray(m["W"])+np.asarray(m["b"]))
    return 30*(row["scores"]-m["baseline"])+2*(h@row["q_projected"])
def predict(row,m):
    if v2.logits(v2.query_features(row),m["presence"])<0:return np.zeros(len(row["pts"]),bool)
    return logits(row,m)>=0

def build_rows(sources,indices,encoder,proj):
    rows=[]
    for src in sources:
        with np.load(indices/(src["file"]+".npz"),allow_pickle=False) as z:
            pts=z["pts"];vec=v1.clip.normalize(z["vec"]);duration=float(z["duration"]);sha=str(z["video_sha256"])
            if sha!=src["indexed_sha256"] or str(z["encoder_sha256"])!=v1.clip.VISION_SHA:raise ValueError("index provenance mismatch")
        windows=temporal_windows(pts,vec,proj)
        for query in src["queries"]:
            q=encoder(query["text"]);scores=vec@q
            rows.append(dict(file=src["file"],sha=sha,query=query,pts=pts,duration=duration,scores=scores,
                             x=v1.temporal_features(pts,scores),y=v1.labels_at(pts,query["intervals"]),
                             windows=windows,q_projected=unit_p(q@proj)))
    return rows

def aggregate(folds,method):
    r=[q for fold in folds for q in fold[method]["queries"]]
    pos=[q for q in r if q["expected"]];neg=[q for q in r if not q["expected"]]
    return dict(positive_queries=len(pos),positive_hits=sum(q["positive_query_hit"] for q in pos),
                negative_queries=len(neg),negative_candidates=sum(q["negative_false_positive"] for q in neg),
                mean_best_iou=float(np.mean([x for q in pos for x in q["best_iou"]])))

def main():
    p=argparse.ArgumentParser();p.add_argument("labels",type=pathlib.Path);p.add_argument("indices",type=pathlib.Path);p.add_argument("result",type=pathlib.Path);p.add_argument("model",type=pathlib.Path);a=p.parse_args()
    ann=json.loads(a.labels.read_text())
    # No untouched holdout in starter. All prior evaluated sources are now
    # explicitly development. Source-level CV diagnoses generalization only.
    sources=ann["development"]
    if len({s["source_sha256"] for s in sources})!=len(sources):raise ValueError("duplicate original source")
    proj=projection();encoder=v1.TextEncoder();rows=build_rows(sources,a.indices,encoder,proj)
    if len({r["sha"] for r in rows})!=len(sources):raise ValueError("duplicate actual video source")
    folds=[];start=time.monotonic()
    for held in sorted({r["file"] for r in rows}):
        train=[r for r in rows if r["file"]!=held];valid=[r for r in rows if r["file"]==held]
        if {r["sha"] for r in train}&{r["sha"] for r in valid}:raise ValueError("fold contamination")
        m=fit(train,proj);base=v1.fit(train)["baseline_threshold"];old=v2.fit(train)
        folds.append(dict(held_source=held,train_source_count=len(sources)-1,training_objective=m["loss_history"],
                          v4=v1.evaluation(valid,lambda r:predict(r,m)),
                          v2=v1.evaluation(valid,lambda r:v2.predict(r,old)),
                          cosine=v1.evaluation(valid,lambda r:r["scores"]>=base)))
    # Fit final starter on the full development set; no evaluation of the
    # final checkpoint on these same sources is a credible holdout test.
    model=fit(rows,proj);model.update(status="development_starter_not_validated",annotation_sha256=v1.clip.sha(a.labels),
                                      development_source_hashes=sorted(s["source_sha256"] for s in sources),projection_sha256=__import__("hashlib").sha256(proj.tobytes()).hexdigest())
    a.model.write_text(json.dumps(model,indent=2,allow_nan=False)+"\n")
    result=dict(status="development_cv_only_no_independent_test",elapsed_train_cv_s=time.monotonic()-start,
                folds=folds,summary={method:aggregate(folds,method) for method in ("v4","v2","cosine")},
                trained_parameters=model["parameter_count"],final_training_windows=model["training_query_windows"],final_objective=model["loss_history"])
    a.result.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="folds"},indent=2))
if __name__=="__main__":main()
