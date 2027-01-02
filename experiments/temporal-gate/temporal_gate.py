"""Train a small query-conditioned temporal gate over frozen CLIP. Research only."""
from __future__ import annotations
import argparse, hashlib, json, pathlib, sys, time
import numpy as np
import clip_index as clip
from tokenizers import Tokenizer
from sklearn.linear_model import LogisticRegression

FEATURES = ("cosine", "local_mean", "local_min", "local_max", "clip_centered", "clip_p90", "clip_max", "neighbor_consistency")
TOK_SHA = "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd"

def ingest(video, outfile):
    t = time.monotonic()
    encoder = clip.model("vision_model_quantized.onnx", clip.VISION_SHA)
    rows, batch, output = [], [], []
    def flush():
        if batch:
            output.extend(clip.get_embedding(encoder, "image", {"pixel_values":np.stack(batch)}))
            batch.clear()
    for pts, frame in clip.frames(video):
        rows.append(float(pts));batch.append(clip.pixels(frame))
        if len(batch) >= 8: flush()
    flush()
    if not rows or len(rows) != len(output): raise ValueError("invalid frame pairing")
    np.savez_compressed(outfile, pts=np.array(rows), vec=np.asarray(output,dtype=np.float16),
        duration=clip.duration(video), video_sha256=clip.sha(video), encoder_sha256=clip.VISION_SHA)
    return {"seconds":time.monotonic()-t, "samples":len(rows), "source_duration":clip.duration(video),
            "bytes":outfile.stat().st_size, "video_sha256":clip.sha(video)}

class TextEncoder:
    def __init__(self):
        self.model = clip.model("text_model_quantized.onnx",clip.TEXT_SHA)
        p=clip.ROOT/"models"/"tokenizer.json"
        if clip.sha(p)!=TOK_SHA: raise ValueError("tokenizer digest mismatch")
        self.tokenizer=Tokenizer.from_file(str(p))
        self.tokenizer.enable_truncation(max_length=77)
        self.tokenizer.enable_padding(length=77,pad_id=49407,pad_token="<|endoftext|>")
    def __call__(self,query):
        enc=self.tokenizer.encode(query)
        feeds={"input_ids":np.array([enc.ids],dtype=np.int64),"attention_mask":np.array([enc.attention_mask],dtype=np.int64)}
        return clip.get_embedding(self.model,"text",{x.name:feeds[x.name] for x in self.model.get_inputs()})[0]

def temporal_features(pts,scores):
    pts=np.asarray(pts);scores=np.asarray(scores)
    if not len(scores) or len(scores)!=len(pts) or not np.isfinite(scores).all() or not np.isfinite(pts).all() or np.any(np.diff(pts)<=0):raise ValueError("invalid samples")
    local=[]
    left=right=0
    for i,t in enumerate(pts):
        while pts[left] < t-2: left+=1
        while right<len(pts) and pts[right]<=t+2:right+=1
        near=scores[left:right]
        local.append([near.mean(),near.min(),near.max(),np.mean(np.abs(near-scores[i]))])
    local=np.array(local);median=np.median(scores)
    return np.column_stack([scores,local[:,:3],scores-median,np.full(len(scores),np.quantile(scores,.9)),np.full(len(scores),scores.max()),local[:,3]])

def labels_at(pts, intervals):
    y=np.zeros(len(pts),dtype=np.int8)
    for a,b in intervals:
        y |= ((pts>=a)&(pts<=b)).astype(np.int8)
    return y

def group_intervals(pts, mask, duration, min_samples=2):
    """Return approximate sample-cell spans; not precise event times and never cross a sampling gap."""
    pts=np.asarray(pts); mask=np.asarray(mask,dtype=bool)
    if len(pts)!=len(mask):raise ValueError("mask and PTS must align")
    intervals=[];start=None
    for i in range(len(pts)+1):
        on=i<len(pts) and mask[i]
        broken=i>0 and i<len(pts) and pts[i]-pts[i-1]>1.6
        if start is not None and (not on or broken):
            last=i-1
            if last-start+1>=min_samples:
                # midpoint to neighbors only when nearby, otherwise bound to observed timestamps
                lo=(pts[start-1]+pts[start])/2 if start>0 and pts[start]-pts[start-1]<=1.6 else pts[start]
                hi=(pts[last]+pts[last+1])/2 if last+1<len(pts) and pts[last+1]-pts[last]<=1.6 else pts[last]
                intervals.append([max(0.,float(lo)),min(float(duration),float(hi))])
            start=None
        if on and start is None:start=i
    return intervals

def iou(a,b):
    inter=max(0,min(a[1],b[1])-max(a[0],b[0]))
    union=(a[1]-a[0])+(b[1]-b[0])-inter
    return inter/union if union>0 else 0.

def evaluation(rows,predict):
    results=[]
    for row in rows:
        t=time.monotonic();pred=predict(row)
        intervals=group_intervals(row["pts"],pred,row["duration"])
        gt=row["query"]["intervals"]
        best=[max([iou(g,p) for p in intervals], default=0.) for g in gt]
        results.append({"file":row["file"],"query":row["query"]["text"],"expected":gt,"candidates":intervals,
                        "best_iou":best,"negative_false_positive":not gt and bool(intervals),
                        "positive_query_hit":bool(gt) and any(x>=.3 for x in best),
                        "head_wall_ms":1000*(time.monotonic()-t)})
    pos=[r for r in results if r["expected"]];neg=[r for r in results if not r["expected"]]
    values=[v for r in pos for v in r["best_iou"]]
    return {"positive_queries":len(pos),"negative_queries":len(neg),"positive_queries_iou_ge_0_3":sum(r["positive_query_hit"] for r in pos),
            "mean_best_event_iou":float(np.mean(values)) if values else None,
            "negative_queries_with_candidates":sum(r["negative_false_positive"] for r in neg),
            "median_head_wall_ms":float(np.median([r["head_wall_ms"] for r in results])),"queries":results}

def make_rows(annotations, directory, encoder):
    rows=[]
    for source in annotations:
        name=source["file"]; index=directory/(name+".npz")
        with np.load(index,allow_pickle=False) as z:
            if str(z["encoder_sha256"])!=clip.VISION_SHA:raise ValueError("encoder digest mismatch")
            pts=z["pts"]; vec=clip.normalize(z["vec"]); duration=float(z["duration"]);sha=str(z["video_sha256"])
        for query in source["queries"]:
            start=time.monotonic()
            scores=vec@encoder(query["text"])
            x=temporal_features(pts,scores)
            rows.append({"file":name,"query":query,"sha":sha,"pts":pts,"duration":duration,"x":x,"scores":scores,
                         "y":labels_at(pts,query["intervals"]),"embedding_and_features_ms":1000*(time.monotonic()-start)})
    return rows

def fit(train):
    # Each query contributes equal mass regardless of video length.
    x=np.concatenate([r["x"] for r in train]); y=np.concatenate([r["y"] for r in train])
    w=np.concatenate([np.full(len(r["y"]),1/len(r["y"])) for r in train]); w*=len(w)/w.sum()
    mean=np.average(x,axis=0,weights=w); std=np.sqrt(np.average((x-mean)**2,axis=0,weights=w));std=np.maximum(std,1e-6)
    model=LogisticRegression(solver="lbfgs",class_weight="balanced",C=.1,max_iter=1000,random_state=0)
    model.fit((x-mean)/std,y,sample_weight=w)
    # Baseline threshold selected using only training subset, weighted F1.
    candidates=np.arange(.15,.401,.005)
    def f1(t):
        p=x[:,0]>=t; tp=w[(p)&(y==1)].sum();fp=w[(p)&(y==0)].sum();fn=w[(~p)&(y==1)].sum()
        return 2*tp/max(1e-12,2*tp+fp+fn)
    threshold=float(max(candidates,key=f1))
    return {"features":FEATURES,"mean":mean.tolist(),"std":std.tolist(),"coef":model.coef_[0].tolist(),
            "intercept":float(model.intercept_[0]),"threshold":.5,"baseline_threshold":threshold,
            "train_samples":len(y),"train_positive_samples":int(y.sum())}

def predict_gate(row,model):
    x=(row["x"]-np.array(model["mean"]))/np.array(model["std"])
    logits=x@np.array(model["coef"])+model["intercept"]
    return logits>=np.log(model["threshold"]/(1-model["threshold"]))

def main():
    cli=argparse.ArgumentParser(); sub=cli.add_subparsers(dest="command",required=True)
    x=sub.add_parser("ingest");x.add_argument("video",type=pathlib.Path);x.add_argument("index",type=pathlib.Path)
    x=sub.add_parser("train");x.add_argument("labels",type=pathlib.Path);x.add_argument("indices",type=pathlib.Path);x.add_argument("result",type=pathlib.Path);x.add_argument("model",type=pathlib.Path)
    args=cli.parse_args()
    if args.command=="ingest": print(json.dumps(ingest(args.video,args.index),allow_nan=False));return
    annotations=json.loads(args.labels.read_text())
    train_sources={x["source_sha256"] for x in annotations["train"]};test_sources={x["source_sha256"] for x in annotations["holdout"]}
    if not train_sources or not test_sources or train_sources & test_sources:raise ValueError("source-level train/holdout leakage")
    encoder=TextEncoder();train=make_rows(annotations["train"],args.indices,encoder)
    t=time.monotonic();model=fit(train);fit_s=time.monotonic()-t
    # Persist trained parameters before loading any holdout features.
    model.update({"label_sha256":clip.sha(args.labels),"train_source_hashes":sorted(train_sources),"status":"research_candidate_not_verified"})
    args.model.write_text(json.dumps(model,indent=2,allow_nan=False)+"\n")
    test=make_rows(annotations["holdout"],args.indices,encoder)
    if {r["sha"] for r in train}&{r["sha"] for r in test}:raise ValueError("actual indexed-video train/holdout leakage")
    predict=lambda r:predict_gate(r,model)
    baseline=lambda r:r["scores"]>=model["baseline_threshold"]
    result={"model_status":"candidate_only","fit_seconds":fit_s,"parameter_count":len(model["coef"])+1,
            "train":evaluation(train,predict),"holdout_gate":evaluation(test,predict),"holdout_baseline":evaluation(test,baseline),
            "median_query_embedding_feature_ms":float(np.median([r["embedding_and_features_ms"] for r in test])),
            "note":"No threshold tuning on held-out videos; no claims of verified presence or absence."}
    args.result.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:({x:y for x,y in v.items() if x!="queries"} if isinstance(v,dict) else v) for k,v in result.items()},indent=2))
if __name__=="__main__":main()
