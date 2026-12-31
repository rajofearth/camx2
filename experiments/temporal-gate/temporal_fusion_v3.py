"""Source-disjoint V3: query-conditioned temporal feature fusion, CPU only.
No claim of verified event presence. Train-only leave-one-source-out tuning.
"""
import argparse,json,pathlib,time
import numpy as np
import temporal_gate as v1
import temporal_gate_v2 as v2

ACTION_ANCHORS = [
    "a stationary object remains still", "an object is moving or travelling",
    "two objects or people approach and interact", "an object is raised or lowered",
    "a rotating or spinning machine", "liquid flows or is poured",
    "a hand manipulates an object", "a close-up of an object in a scene",
]
MOTION_NAMES = ["raw_mean","raw_p90","raw_fraction","shift_magnitude","aligned_mean","aligned_p90","aligned_fraction","central_mean","edge_mean","peak_strength"]

def motion_pair(previous, current):
    """Low-resolution grayscale phase correlation + residual motion.
    Rotation/zoom/cuts are not certified camera-motion estimates.
    """
    a=np.asarray(previous,np.float32);b=np.asarray(current,np.float32)
    raw=np.abs(a-b); h,w=a.shape
    cross=np.fft.rfft2(a-a.mean())*np.conj(np.fft.rfft2(b-b.mean()))
    corr=np.fft.irfft2(cross/np.maximum(1e-7,np.abs(cross)),s=a.shape,axes=(-2,-1))
    dy,dx=np.unravel_index(np.argmax(corr),corr.shape)
    dy=int(dy if dy<=h//2 else dy-h);dx=int(dx if dx<=w//2 else dx-w)
    peak=float(corr.max())
    if abs(dx)>w//5 or abs(dy)>h//5 or peak<.08:dx=dy=0
    shifted=np.roll(b,(dy,dx),axis=(0,1)); residual=np.abs(a-shifted)
    # A roll's wrapped border is invalid; exclude a conservative margin.
    margin=max(abs(dx),abs(dy),2)
    valid=residual[margin:-margin,margin:-margin] if min(h,w)>2*margin else residual
    center=valid[valid.shape[0]//4:3*valid.shape[0]//4,valid.shape[1]//4:3*valid.shape[1]//4]
    center_mask=np.ones(valid.shape,dtype=bool);center_mask[valid.shape[0]//4:3*valid.shape[0]//4,valid.shape[1]//4:3*valid.shape[1]//4]=False
    return [raw.mean(),np.quantile(raw,.9),(raw>.06).mean(),np.hypot(dx,dy)/max(h,w),
            valid.mean(),np.quantile(valid,.9),(valid>.06).mean(),center.mean(),valid[center_mask].mean(),peak]

def motion_index(video,index,out):
    start=time.monotonic()
    with np.load(index,allow_pickle=False) as z:
        pts=z["pts"];sha=str(z["video_sha256"]);vec=v1.clip.normalize(z["vec"])
    if sha!=v1.clip.sha(video):raise ValueError("video/index digest mismatch")
    rows=[];marks=[];prev=None
    for ts,frame in v1.clip.frames(video):
        gray=frame[::3,::3].astype(np.float32).mean(axis=2)/255
        marks.append(ts)
        rows.append(np.zeros(len(MOTION_NAMES)) if prev is None else motion_pair(prev,gray))
        prev=gray
    if not np.array_equal(pts,np.array(marks)):raise ValueError("motion frames and visual index PTS do not match")
    motion=np.asarray(rows)
    delta=np.zeros(len(vec));delta[1:]=1-np.sum(vec[1:]*vec[:-1],axis=1)
    motion=np.column_stack([motion,delta])
    # Do not claim absent motion at the first sample: nearest observed transition,
    # with explicit first-point reliability flag available to the model.
    first=np.zeros(len(pts));first[0]=1.
    if len(pts)>1:motion[0]=motion[1]
    motion=np.column_stack([motion,first])
    np.savez_compressed(out,pts=pts,motion=motion,video_sha256=sha,encoder_sha256=v1.clip.VISION_SHA)
    return dict(seconds=time.monotonic()-start,samples=len(pts),bytes=out.stat().st_size,video_sha256=sha)

def context_mean(pts,x,radius):
    return np.stack([x[np.abs(pts-t)<=radius].mean(axis=0) for t in pts])

def make_features(r,variant):
    # Multi-scale semantic similarity; motion is query-conditioned through
    # affinities to generic natural-language action anchors, without labels.
    pts=r["pts"];scores=r["scores"];m=r["motion"];a=r["action_affinity"]
    semantic=v2.expanded_features(pts,scores)
    multi=np.column_stack([semantic,context_mean(pts,scores[:,None],4),context_mean(pts,scores[:,None],8)])
    if variant=="semantic":return multi
    movement=np.column_stack([m,context_mean(pts,m,2),context_mean(pts,m,5)])
    # Z-score residual magnitude across clip; this makes relative transitions
    # informative despite differences in camera/global scene velocity.
    movement=np.column_stack([movement,(m-np.median(m,axis=0))/np.maximum(np.std(m,axis=0),1e-3)])
    if variant=="motion":return np.column_stack([multi,movement])
    # Factorized query-motion interaction, regularized supervised linear head.
    action=m[:,[0,3,4,6,7,10]]
    interactions=(action[:,:,None]*a[None,None,:]).reshape(len(pts),-1)
    return np.column_stack([multi,movement,interactions])

def rows_from(annotations,indices,motion_dir,encoder,anchors):
    rows=[]
    for source in annotations:
        name=source["file"]
        with np.load(indices/(name+".npz"),allow_pickle=False) as z:
            pts=z["pts"]; vec=v1.clip.normalize(z["vec"]);duration=float(z["duration"]);sha=str(z["video_sha256"])
            if sha!=source["indexed_sha256"] or str(z["encoder_sha256"])!=v1.clip.VISION_SHA:raise ValueError("index provenance mismatch")
        with np.load(motion_dir/(name+".npz"),allow_pickle=False) as z:
            if str(z["video_sha256"])!=sha or not np.array_equal(z["pts"],pts):raise ValueError("motion provenance mismatch")
            motion=z["motion"]
        for query in source["queries"]:
            start=time.monotonic();q=encoder(query["text"]);scores=vec@q
            r=dict(file=name,sha=sha,query=query,pts=pts,duration=duration,scores=scores,x=v1.temporal_features(pts,scores),
                   y=v1.labels_at(pts,query["intervals"]),motion=motion,action_affinity=anchors@q)
            r["feature_wall_ms"]=1000*(time.monotonic()-start)
            rows.append(r)
    return rows

def fit(rows,variant,c):
    q=np.stack([v2.query_features(r) for r in rows]);has=np.array([bool(r["query"]["intervals"]) for r in rows])
    presence=v2.pack(q,has,np.ones(len(has)),.5)
    pos=[r for r in rows if r["query"]["intervals"]]
    x=np.concatenate([make_features(r,variant) for r in pos])
    y=np.concatenate([r["y"] for r in pos]);w=np.concatenate([np.full(len(r["y"]),1/len(r["y"])) for r in pos]);w*=len(w)/w.sum()
    return dict(variant=variant,C=c,presence=presence,segment=v2.pack(x,y,w,c),parameter_count=x.shape[1]+len(presence["coef"])+2)

def predict(r,m):
    if v2.logits(v2.query_features(r),m["presence"])<0:return np.zeros(len(r["pts"]),bool)
    return v2.logits(make_features(r,m["variant"]),m["segment"])>=0

def tune(rows):
    sources=sorted({r["file"] for r in rows});rank=[]
    # ALL choices specified before reading new holdout features. Optimize only
    # source-disjoint training folds; false-positive candidates cost 0.7.
    for variant in ("semantic","motion","fusion"):
        for c in (.03,.1,.3):
            folds=[]
            for held in sources:
                train=[r for r in rows if r["file"]!=held];valid=[r for r in rows if r["file"]==held]
                m=fit(train,variant,c);v=v1.evaluation(valid,lambda r:predict(r,m))
                fpr=v["negative_queries_with_candidates"]/max(1,v["negative_queries"])
                score=(v["mean_best_event_iou"] or 0)-.7*fpr
                folds.append(dict(source=held,score=score,mean_iou=v["mean_best_event_iou"],negative_candidates=v["negative_queries_with_candidates"]))
            rank.append(dict(variant=variant,C=c,cv_score=float(np.mean([v["score"] for v in folds])),folds=folds))
    return sorted(rank,key=lambda o:(-o["cv_score"],o["variant"],o["C"]))

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    a=sub.add_parser("motion");a.add_argument("video",type=pathlib.Path);a.add_argument("index",type=pathlib.Path);a.add_argument("out",type=pathlib.Path)
    a=sub.add_parser("train");a.add_argument("labels",type=pathlib.Path);a.add_argument("indices",type=pathlib.Path);a.add_argument("motion",type=pathlib.Path);a.add_argument("result",type=pathlib.Path);a.add_argument("model",type=pathlib.Path)
    args=p.parse_args()
    if args.mode=="motion":print(json.dumps(motion_index(args.video,args.index,args.out)));return
    ann=json.loads(args.labels.read_text())
    sources={s["source_sha256"] for s in ann["train"]};holdout={s["source_sha256"] for s in ann["holdout"]}
    if sources&holdout:raise ValueError("source train/test leakage")
    encoder=v1.TextEncoder();anchors=np.stack([encoder(q) for q in ACTION_ANCHORS])
    train=rows_from(ann["train"],args.indices,args.motion,encoder,anchors)
    t=time.monotonic();rank=tune(train);best=rank[0];model=fit(train,best["variant"],best["C"]);fit_s=time.monotonic()-t
    old=v2.fit(train);threshold=v1.fit(train)["baseline_threshold"]
    model.update(status="research_candidate_not_verified",annotation_sha256=v1.clip.sha(args.labels),train_source_hashes=sorted(sources),action_anchors=ACTION_ANCHORS)
    args.model.write_text(json.dumps(model,indent=2,allow_nan=False)+"\n")
    # No held-out feature extraction or scores before final model parameters are written.
    test=rows_from(ann["holdout"],args.indices,args.motion,encoder,anchors)
    if {r["sha"] for r in train}&{r["sha"] for r in test}:raise ValueError("actual indexed-video leakage")
    result=dict(status="candidate_only",fit_and_cv_s=fit_s,cv=rank,
                holdout_v3=v1.evaluation(test,lambda r:predict(r,model)),
                holdout_v2=v1.evaluation(test,lambda r:v2.predict(r,old)),
                holdout_cosine=v1.evaluation(test,lambda r:r["scores"]>=threshold),
                median_text_semantic_ms=float(np.median([r["feature_wall_ms"] for r in test])),
                selected_variant=best["variant"],selected_C=best["C"],parameter_count=model["parameter_count"])
    args.result.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:({x:y for x,y in val.items() if x!="queries"} if isinstance(val,dict) else val) for k,val in result.items() if k!="cv"},indent=2))
if __name__=="__main__":main()
