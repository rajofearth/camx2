"""Frozen video-classifier text bridge and same-window CLIP comparator.
Development-only, no independent test, no open-vocabulary presence assertion.
"""
from __future__ import annotations
import argparse,json,pathlib,time
import numpy as np
from sklearn.linear_model import LogisticRegression
import temporal_gate as v1
import clip_index as c
from movinet_windows import groups,MODEL_SHA
LABEL_SHA="8dfca4202520ea8291ce0242ef33b006d0a0772b409663c090a2876bc1978dcf"
PROTOCOL_SHA="ade374c7a41dfef69b266cc42b6c6485631658d4d301ba14b112c117aaac4ceb"
MANIFEST_SHA="75c2727bd77da56b62843a85c62c5ed90ee667979e24c4bd063f6cd57d2c8068"
METHODS={"clip":[0],"movinet":[1],"reverse":[2],"fusion":[0,1]}
def softmax(logits):
    y=logits-np.max(logits,axis=-1,keepdims=True);z=np.exp(y);return z/np.sum(z,axis=-1,keepdims=True)
def overlap_target(span,gt):
    a,b=span
    return any(max(0,min(b,d)-max(a,c_))>=.5*min(b-a,d-c_) for c_,d in gt)
def merge(spans,mask):
    out=[]
    for (a,b),m in zip(spans,mask):
        if not m:continue
        a,b=float(a),float(b)
        if out and a-out[-1][1]<=.3:out[-1][1]=b
        else:out.append([a,b])
    return out
def fit(train,cols):
    x=np.concatenate([r['x'][:,cols] for r in train]);y=np.concatenate([r['target'] for r in train]).astype(np.int8)
    w=np.concatenate([np.full(len(r['target']),1/len(r['target'])) for r in train]);w*=len(w)/w.sum()
    mean=np.average(x,axis=0,weights=w);std=np.maximum(np.sqrt(np.average((x-mean)**2,axis=0,weights=w)),1e-6)
    m=LogisticRegression(solver='lbfgs',C=1.,class_weight='balanced',max_iter=1000,random_state=0).fit((x-mean)/std,y,sample_weight=w)
    return mean,std,m
def evaluate(rows,cols,head):
    mean,std,m=head;results=[]
    for r in rows:
        scores=r['x'][:,cols];prob=m.predict_proba((scores-mean)/std)[:,1]
        candidates=merge(r['spans'],prob>=.5);gt=r['query']['intervals']
        raw=scores[:,0] if len(cols)==1 else prob
        rank=np.argsort(-raw,kind='stable')
        ranked=[r['spans'][i].tolist() for i in rank[:3]]
        best=[max((v1.iou(g,p) for p in candidates),default=0.) for g in gt]
        top1=any(v1.iou(g,p)>=.3 for g in gt for p in ranked[:1])
        top3=any(v1.iou(g,p)>=.3 for g in gt for p in ranked[:3])
        results.append(dict(file=r['file'],group=r['group'],query=r['query']['text'],expected=gt,candidates=candidates,
            ranked_windows=ranked,window_scores=raw.tolist(),calibrated_probabilities=prob.tolist(),
            best_iou=best,positive_query_hit=bool(gt) and any(x>=.3 for x in best),top1_hit=bool(top1),top3_hit=bool(top3),negative_candidate=not gt and bool(candidates)))
    return results
def summary(rows):
    pos=[r for r in rows if r['expected']];neg=[r for r in rows if not r['expected']]
    groups_=set(r['group'] for r in pos)
    macro=np.mean([np.mean([i for r in pos if r['group']==g for i in r['best_iou']]) for g in groups_])
    return dict(positive_queries=len(pos),top1_hits=sum(r['top1_hit'] for r in pos),top3_hits=sum(r['top3_hit'] for r in pos),
        merged_positive_hits=sum(r['positive_query_hit'] for r in pos),mean_best_event_iou=float(np.mean([x for r in pos for x in r['best_iou']])),macro_group_mean_iou=float(macro),
        negative_queries=len(neg),negative_candidates=sum(r['negative_candidate'] for r in neg))
def build_rows(manifest,labels_path,clip_dir,video_dir):
    if c.sha(labels_path)!=LABEL_SHA:raise ValueError("label mapping digest mismatch")
    labels=labels_path.read_text().splitlines()
    if len(labels)!=600 or len(set(labels))!=600:raise ValueError("invalid class taxonomy")
    started=time.monotonic();enc=v1.TextEncoder();text_cache={}
    def encode(q):
        if q not in text_cache:text_cache[q]=enc(q)
        return text_cache[q]
    labelvec=np.stack([encode(q) for q in labels])
    label_s=time.monotonic()-started;rows=[]
    for src in manifest['sources']:
        if src['publisher_split']!='train':raise ValueError("no independent test access")
        with np.load(clip_dir/(src['file']+'.npz'),allow_pickle=False) as z:
            pts=z['pts'];vec=c.normalize(z['vec']);d=float(z['duration'])
            if str(z['video_sha256'])!=src['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("CLIP provenance")
        with np.load(video_dir/(src['file']+'.npz'),allow_pickle=False) as z:
            if str(z['video_sha256'])!=src['indexed_sha256'] or str(z['model_sha256'])!=MODEL_SHA or not np.array_equal(pts,z['pts']):raise ValueError("video provenance")
            fwd=softmax(z['forward']);rev=softmax(z['reverse']);spans=z['spans']
        windows=groups(pts,d)
        if not np.array_equal(np.array([s for _,s in windows]),spans) or len(fwd)!=len(spans) or len(rev)!=len(spans):raise ValueError("window mismatch")
        pooled=np.stack([vec[i].mean(axis=0) for i,_ in windows])
        for query in src['queries']:
            q=encode(query['text']);affinity=labelvec@q
            x=np.column_stack([pooled@q,fwd@affinity,rev@affinity]);target=np.array([overlap_target(w,query['intervals']) for w in spans])
            rows.append(dict(file=src['file'],group=src['group'],query=query,spans=spans,x=x,target=target))
    return rows,label_s,time.monotonic()-started
def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=pathlib.Path);p.add_argument("protocol",type=pathlib.Path);p.add_argument("labels",type=pathlib.Path);p.add_argument("clip_dir",type=pathlib.Path);p.add_argument("video_dir",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    if c.sha(a.manifest)!=MANIFEST_SHA or c.sha(a.protocol)!=PROTOCOL_SHA:raise ValueError("sealed inputs changed")
    manifest=json.loads(a.manifest.read_text());rows,label_s,all_s=build_rows(manifest,a.labels,a.clip_dir,a.video_dir)
    results={m:[] for m in METHODS};folds=[];start=time.monotonic()
    for group in sorted(set(r['group'] for r in rows)):
        train=[r for r in rows if r['group']!=group];valid=[r for r in rows if r['group']==group]
        if {r['file'] for r in train}&{r['file'] for r in valid}:raise ValueError("source leakage")
        local={}
        for name,cols in METHODS.items():
            head=fit(train,cols);r=evaluate(valid,cols,head);results[name].extend(r);local[name]=summary(r)
        folds.append(dict(group=group,summary=local))
    report=dict(status="development_only_candidate_scores",model_sha256=MODEL_SHA,protocol_sha256=PROTOCOL_SHA,manifest_sha256=MANIFEST_SHA,
        label_sha256=LABEL_SHA,labels_text_model_s=label_s,rows_text_features_s=all_s,calibration_eval_s=time.monotonic()-start,
        summary={m:summary(r) for m,r in results.items()},folds=folds,per_query=results,
        note="Closed human-action class taxonomy via text-label bridge; no verified presence/absence. No independent test or production claim.")
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query')},indent=2))
if __name__=='__main__':main()
