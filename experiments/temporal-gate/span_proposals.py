"""Actual source-PTS multi-scale proposal localization, candidate-only, bounded features."""
from __future__ import annotations
import argparse,pathlib,json,time,resource
import numpy as np
from sklearn.linear_model import LogisticRegression
import clip_index as c
import temporal_gate as v1
from movinet_retrieval import summary
PROTOCOL_SHA="beede491f340da9215c531c87034aaadff4de4f94fb82fc3038e71e181104e65"
DURS=(.5,1,2,4,8,16,32)
def proposals(pts,duration):
    if not len(pts) or not np.isfinite(pts).all() or np.any(np.diff(pts)<=0) or not 0<=pts[0]<=pts[-1]<duration:raise ValueError("invalid PTS")
    out=[];seen=set()
    for i,a in enumerate(pts):
        for d in DURS:
            j=int(np.searchsorted(pts,a+d,'left'));b=float(pts[j]) if j<len(pts) else duration
            if b-a<.75*d or j<=i:continue
            key=(i,j)
            if key in seen:continue
            seen.add(key);out.append((i,j,float(a),b))
    return np.array(out,dtype=float)
def feature_rows(pts,vec,query,props,duration):
    sim=vec@query
    adj=np.maximum(0,1-np.sum(vec[1:]*vec[:-1],axis=1))
    out=[]
    for ii,jj,a,b in props:
        i,j=int(ii),int(jj);x=sim[i:j];m=float(x.mean())
        li=int(np.searchsorted(pts,a-1,'left'));rr=int(np.searchsorted(pts,b+1,'left'))
        l=float(sim[li:i].mean()) if li<i else m;r=float(sim[j:rr].mean()) if rr>j else m
        change=float(adj[i:j-1].mean()) if j>i+1 else 0.
        out.append([m,float(x.max()),float(x.min()),float(x.std()),float(x[0]),float(x[-1]),m-l,m-r,change,np.log1p(b-a),(b-a)/duration,float(np.mean(x*x))])
    return np.asarray(out,np.float32)
def ious(spans,gt):
    if not gt:return np.zeros(len(spans),np.float32)
    g=np.asarray(gt);inter=np.maximum(0,np.minimum(spans[:,None,1],g[None,:,1])-np.maximum(spans[:,None,0],g[None,:,0]))
    union=np.maximum(spans[:,None,1],g[None,:,1])-np.minimum(spans[:,None,0],g[None,:,0])
    return (inter/union).max(axis=1)
def nms(scores,spans,max_count,threshold=None):
    out=[]
    for i in np.argsort(-scores,kind='stable'):
        if threshold is not None and scores[i]<threshold:break
        if out and np.any(ious(spans[[i]],spans[out].tolist())>.5):continue
        out.append(int(i))
        if len(out)>=max_count:break
    return out
def fit(rows,cols):
    xs=[];ys=[];ws=[]
    for r in rows:
        valid=(r['overlap']>=.5)|(r['overlap']<=.1)
        xs.append(r['x'][valid][:,cols]);ys.append((r['overlap'][valid]>=.5).astype(int));ws.append(np.full(np.sum(valid),1/max(1,np.sum(valid))))
    x=np.concatenate(xs);y=np.concatenate(ys);w=np.concatenate(ws);w*=len(w)/w.sum()
    mean=np.average(x,axis=0,weights=w);std=np.maximum(np.sqrt(np.average((x-mean)**2,axis=0,weights=w)),1e-6)
    model=LogisticRegression(solver='lbfgs',C=.1,class_weight='balanced',max_iter=500,random_state=0).fit((x-mean)/std,y,sample_weight=w)
    return mean,std,model
def evaluate_rows(rows,cols,model,raw=False):
    mean,std,m=model;out=[]
    for r in rows:
        gt=r['query']['intervals'];spans=r['spans'];probs=m.predict_proba((r['x'][:,cols]-mean)/std)[:,1]
        rank_scores=r['x'][:,0] if raw else probs
        rank=nms(rank_scores,spans,3);cands=nms(probs,spans,10,.5)
        best=[max((v1.iou(g,p) for p in spans[cands]),default=0.) for g in gt]
        top1=any(v1.iou(g,p)>=.3 for g in gt for p in spans[rank[:1]])
        top3=any(v1.iou(g,p)>=.3 for g in gt for p in spans[rank])
        out.append(dict(file=r['file'],group=r['group'],query=r['query']['text'],expected=gt,ranked_windows=spans[rank].tolist(),ranked_scores=rank_scores[rank].tolist(),candidates=spans[cands].tolist(),candidate_scores=probs[cands].tolist(),best_iou=best,positive_query_hit=bool(gt) and any(x>=.3 for x in best),top1_hit=bool(top1),top3_hit=bool(top3),negative_candidate=not gt and bool(cands),oracle_best_iou=[float(ious(spans,[g]).max()) for g in gt],proposal_count=len(spans)))
    return out
def build(src,old,new):
    rows=[];n=0;enc=v1.TextEncoder();cache={};stats={}
    for s in src:
        if s['publisher_split']!='train':raise ValueError("source outside development")
        f=s['file']+'.npz';p=new/f if (new/f).exists() else old/f
        with np.load(p,allow_pickle=False) as z:
            pts=z['pts'];vec=c.normalize(z['vec']);dur=float(z['duration'])
            if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("clip provenance")
        props=proposals(pts,dur);spans=props[:,2:];stats[s['file']]=dict(proposals=len(props),samples=len(pts),duration_s=dur)
        for q in s['queries']:
            t=q['text']
            if t not in cache:cache[t]=enc(t)
            x=feature_rows(pts,vec,cache[t],props,dur)
            rows.append(dict(file=s['file'],group=s['group'],query=q,spans=spans,x=x,overlap=ious(spans,q['intervals'])))
    return rows,stats
def main(expected_protocol_sha=PROTOCOL_SHA):
    p=argparse.ArgumentParser()
    for k in ("manifest","protocol","old","new","out"):p.add_argument(k,type=pathlib.Path)
    a=p.parse_args();protocol=json.loads(a.protocol.read_text())
    if c.sha(a.protocol)!=expected_protocol_sha or c.sha(a.manifest)!=protocol['manifest_sha256']:raise ValueError("sealed manifest changed")
    src=json.loads(a.manifest.read_text())['sources']
    if len({s['source_sha256'] for s in src})!=len(src):raise ValueError("duplicate source")
    t=time.monotonic();rows,stats=build(src,a.old,a.new);prep=time.monotonic()-t;res={'raw_mean':[],'learned_quality':[]};folds=[];t=time.monotonic()
    for g in sorted({r['group'] for r in rows}):
        train=[r for r in rows if r['group']!=g];valid=[r for r in rows if r['group']==g]
        if {r['file'] for r in train}&{r['file'] for r in valid}:raise ValueError("source leakage")
        for name,cols in {"raw_mean":[0],"learned_quality":list(range(12))}.items():
            head=fit(train,cols);res[name].extend(evaluate_rows(valid,cols,head,name=='raw_mean'))
        folds.append(dict(group=g,train_queries=len(train),held_queries=len(valid)))
    oracle=[i for r in res['raw_mean'] for i in r['oracle_best_iou']]
    report=dict(status="development_only_multiscale_proposal_diagnostic",manifest_sha256=c.sha(a.manifest),protocol_sha256=c.sha(a.protocol),source_stats=stats,source_count=len(src),group_count=len(folds),query_count=len(rows),query_proposal_pairs=sum(len(r['spans']) for r in rows),preparation_s=prep,cv_s=time.monotonic()-t,oracle_mean_event_iou=float(np.mean(oracle)),oracle_events_ge_0_5=sum(x>=.5 for x in oracle),oracle_event_count=len(oracle),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary={k:summary(v) for k,v in res.items()},folds=folds,per_query=res)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('per_query','folds','source_stats')},indent=2))
if __name__=='__main__':main()
