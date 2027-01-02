"""Two-stage, CPU-only query presence gate + relative event segmenter.
Development set includes V1's revealed heldout; V2's holdout is fresh.
"""
import argparse, json, pathlib, time
import numpy as np
from sklearn.linear_model import LogisticRegression
import temporal_gate as v1

def expanded_features(pts,scores):
    x=v1.temporal_features(pts,scores)
    # Per-query normalisation should reduce the entire-clip bias of V1.
    scale=max(float(np.std(scores)),.005)
    rank=np.argsort(np.argsort(scores,kind="stable"),kind="stable")/max(1,len(scores)-1)
    reverse=np.argsort(np.argsort(-scores,kind="stable"),kind="stable")/max(1,len(scores)-1)
    rank=(rank+1-reverse)/2 # deterministic average for exact ties
    return np.column_stack([x,(scores-np.mean(scores))/scale,(x[:,1]-np.mean(scores))/scale,rank,
                             scores-float(np.max(scores)),scores-float(np.quantile(scores,.75))])
def query_features(r):
    s=r["scores"]
    return np.array([s.max(),np.quantile(s,.9),s.mean(),s.std(),s.max()-np.median(s)])
def pack(x,y,weight,c=.2):
    x=np.asarray(x);y=np.asarray(y);weight=np.asarray(weight)
    mean=np.average(x,axis=0,weights=weight)
    std=np.maximum(np.sqrt(np.average((x-mean)**2,axis=0,weights=weight)),1e-6)
    model=LogisticRegression(class_weight="balanced",C=c,max_iter=1000,random_state=0).fit((x-mean)/std,y,sample_weight=weight)
    return dict(mean=mean.tolist(),std=std.tolist(),coef=model.coef_[0].tolist(),intercept=float(model.intercept_[0]),threshold=.5)
def logits(x,m):
    return (x-np.asarray(m["mean"]))/np.asarray(m["std"])@np.asarray(m["coef"])+m["intercept"]
def fit(rows):
    query=np.stack([query_features(r) for r in rows]);has=np.array([bool(r["query"]["intervals"]) for r in rows])
    presence=pack(query,has,np.ones(len(has)),.5)
    positives=[r for r in rows if r["query"]["intervals"]]
    x=np.concatenate([expanded_features(r["pts"],r["scores"]) for r in positives])
    y=np.concatenate([r["y"] for r in positives])
    w=np.concatenate([np.full(len(r["y"]),1/len(r["y"])) for r in positives]);w*=len(w)/w.sum()
    segment=pack(x,y,w,.2)
    return dict(presence=presence,segment=segment,baseline=v1.fit(rows)["baseline_threshold"],
                positive_queries=int(has.sum()),negative_queries=int((~has).sum()),frame_count=len(y),parameter_count=len(presence["coef"])+len(segment["coef"])+2)
def predict(row,m):
    if logits(query_features(row),m["presence"])<0:return np.zeros(len(row["pts"]),dtype=bool)
    return logits(expanded_features(row["pts"],row["scores"]),m["segment"])>=0
def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("labels",type=pathlib.Path);cli.add_argument("indices",type=pathlib.Path);cli.add_argument("result",type=pathlib.Path);cli.add_argument("model",type=pathlib.Path)
    args=cli.parse_args();ann=json.loads(args.labels.read_text())
    train={x["source_sha256"] for x in ann["train"]};heldout={x["source_sha256"] for x in ann["holdout"]}
    if train&heldout:raise ValueError("source leakage")
    for a in ann["train"]+ann["holdout"]:
        with np.load(args.indices/(a["file"]+".npz"),allow_pickle=False) as z:
            if str(z["video_sha256"])!=a["indexed_sha256"]:raise ValueError("label/index mismatch")
    encoder=v1.TextEncoder()
    rows=v1.make_rows(ann["train"],args.indices,encoder);t=time.monotonic();model=fit(rows);fit_s=time.monotonic()-t
    model.update(status="research_candidate_not_verified",dataset_sha256=v1.clip.sha(args.labels),train_source_hashes=sorted(train))
    # Fix coefficients and thresholds before any held-out similarity scoring.
    args.model.write_text(json.dumps(model,indent=2,allow_nan=False)+"\n")
    test=v1.make_rows(ann["holdout"],args.indices,encoder)
    if {r["sha"] for r in rows}&{r["sha"] for r in test}:raise ValueError("index leakage")
    result=dict(status="candidate_only",fit_seconds=fit_s,train=v1.evaluation(rows,lambda r:predict(r,model)),
                holdout_gate=v1.evaluation(test,lambda r:predict(r,model)),
                holdout_baseline=v1.evaluation(test,lambda r:r["scores"]>=model["baseline"]),
                median_query_embedding_features_ms=float(np.median([r["embedding_and_features_ms"] for r in test])))
    args.result.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:({x:y for x,y in val.items() if x!="queries"} if isinstance(val,dict) else val) for k,val in result.items()},indent=2))
if __name__=="__main__":main()
