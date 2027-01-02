"""Nested source-group query-level presence/abstention experiment."""
from __future__ import annotations
import argparse,pathlib,json,time,resource,numpy as np
from sklearn.linear_model import LogisticRegression
import clip_index as c
import span_proposals as p
from movinet_retrieval import summary
from collections import defaultdict
PROTOCOL_SHA='27b0b3b35bbefccecba0a72fc0fd955c4213919bfa6d35ac8e1ba71ca18c6a08'
COLS=list(range(12));TH=(.5,.8,.95)
def query_features(r,head):
    mean,std,m=head
    prob=m.predict_proba((r['x']-mean)/std)[:,1];raw=r['x'][:,0];best=int(np.argmax(prob));x=r['x'][best]
    return np.array([prob.max(),np.quantile(prob,.95),np.median(prob),prob.max()-np.median(prob),np.mean(prob>=.5),raw.max(),raw.mean(),raw.std(),x[0],x[6],x[7],x[9],x[10]],np.float32)
def key(r): return r['file'],r['query']['text']
def headfit(rows,features):
    x=np.stack([features[key(r)] for r in rows]);y=np.asarray([bool(r['query']['intervals']) for r in rows],int)
    mean=x.mean(axis=0);std=np.maximum(x.std(axis=0),1e-6)
    m=LogisticRegression(solver='lbfgs',C=.1,class_weight='balanced',max_iter=500,random_state=0).fit((x-mean)/std,y)
    return mean,std,m
def main(expected_protocol_sha=PROTOCOL_SHA):
    a=argparse.ArgumentParser()
    for k in ("manifest","protocol","proposal_protocol","old","new","out"):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args();cfg=json.loads(a.protocol.read_text())
    if c.sha(a.protocol)!=expected_protocol_sha or c.sha(a.manifest)!=cfg['manifest_sha256'] or c.sha(a.proposal_protocol)!=cfg['proposal_protocol_sha256']:raise ValueError("sealed protocol")
    start=time.monotonic();rows,_=p.build(json.loads(a.manifest.read_text())['sources'],a.old,a.new);prep=time.monotonic()-start
    gs=sorted({r['group'] for r in rows});res={f'gate_{t}':[] for t in TH};res['ungated']=[];folds=[];start=time.monotonic()
    # Cache only heads trained with both groups excluded; symmetric inner/outer exclusion.
    pair_heads={}
    for outer in gs:
        tr=[r for r in rows if r['group']!=outer];va=[r for r in rows if r['group']==outer]
        if {r['file'] for r in tr}&{r['file'] for r in va}:raise ValueError("source leak")
        xf={};inner_count=0
        for inner in gs:
            if inner==outer:continue
            pair=tuple(sorted((outer,inner)))
            if pair not in pair_heads:
                subset=[r for r in rows if r['group'] not in pair]
                if {r['group'] for r in subset}&set(pair):raise ValueError("inner leakage")
                pair_heads[pair]=p.fit(subset,COLS)
            inner_rows=[r for r in tr if r['group']==inner]
            for r in inner_rows:xf[key(r)]=query_features(r,pair_heads[pair]);inner_count+=1
        if len(xf)!=len(tr):raise ValueError("OOF query mismatch")
        mean,std,gate=headfit(tr,xf);ph=p.fit(tr,COLS)
        _,preds=[],p.evaluate_rows(va,COLS,ph)
        out=[]
        for r,pred in zip(va,preds):
            score=float(gate.predict_proba(((query_features(r,ph)-mean)/std)[None])[0,1])
            item={**pred,'presence_score':score};res['ungated'].append(item)
            for th in TH:
                v=dict(item);v['gate_pass']=bool(score>=th)
                if score<th:
                    v.update(candidates=[],candidate_scores=[],best_iou=[0.]*len(v['expected']),positive_query_hit=False,negative_candidate=False,status="insufficient_query_evidence")
                else:v.update(status="candidate_requires_visual_verification")
                res[f'gate_{th}'].append(v)
        folds.append(dict(group=outer,outer_train_queries=len(tr),inner_oof_queries=inner_count,held_queries=len(va)))
    report=dict(status="development_only_nested_query_gate",manifest_sha256=c.sha(a.manifest),protocol_sha256=c.sha(a.protocol),proposal_protocol_sha256=c.sha(a.proposal_protocol),source_group_count=len(gs),query_count=len(rows),nested_pair_heads=len(pair_heads),preparation_s=prep,cv_wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary={k:summary(v) for k,v in res.items()},gate_passes={k:dict(positive_queries_pass=sum(bool(r['expected']) and r.get('gate_pass',True) for r in v),negative_queries_pass=sum(not r['expected'] and r.get('gate_pass',True) for r in v)) for k,v in res.items()},folds=folds,per_query=res)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query')},indent=2))
if __name__=="__main__":main()
