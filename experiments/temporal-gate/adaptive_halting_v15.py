"""Train-only crossfitted adaptive halting, actual incremental inference.
No oracle outer stopping, no threshold tuning or full-future state read.
"""
import argparse,pathlib,json,time,resource,collections
import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
import clip_index as c
import temporal_gate as v1
import span_proposals as p
import negative_saliency_v11 as b
import unified_causal_v12 as u
import looping_latent_v14 as l
from distill_unified_v13 import student_features,split_groups
from movinet_retrieval import summary
DEPTHS=(1,2,4);GATE=.8;COST=.03
def features(pred,raw,fg,previous=None):
    probability=pred['presence_score'];top=pred['ranked_scores'];cnt=len(raw)
    return np.array([probability,probability*(1-probability),float(top[0] if top else 0),float(np.mean(top) if top else 0),float(top[0]-top[-1] if top else 0),np.log1p(cnt),float(fg[:,0].mean()),float(fg[:,0].max()),float(fg[:,1].mean()),float(fg[:,1].max()),np.log1p(len(fg)),probability-(previous['presence_score'] if previous else probability),float(top[0]-(previous['ranked_scores'][0] if previous and previous['ranked_scores'] else top[0]) if top else 0.)],np.float32)
def score(r,ro,prev=None):
    _,log,_,_,a,_=ro;fg=expit(log);presence=float(expit(a)[0]);pr=r['props'];ij=pr[:,:2].astype(int);spans=pr[:,2:];prefix=np.r_[0,np.cumsum(.5*fg[:,0]+.25*fg[:,1])]
    k,j=ij[:,0],ij[:,1];scores=(prefix[j]-prefix[k])/(j-k)+.125*(fg[k,2]+fg[j-1,3]);rank=p.nms(scores,spans,3);raw=p.nms(scores,spans,10,.5);cand=raw if presence>=GATE else [];gt=r['query']['intervals']
    row=dict(file=r['file'],group=r['group'],query=r['query']['text'],expected=gt,ranked_windows=spans[rank].tolist(),ranked_scores=scores[rank].tolist(),candidates=spans[cand].tolist(),candidate_scores=scores[cand].tolist(),best_iou=[max((v1.iou(g,k) for k in spans[cand]),default=0.) for g in gt],top1_hit=any(v1.iou(g,k)>=.3 for g in gt for k in spans[rank[:1]]),top3_hit=any(v1.iou(g,k)>=.3 for g in gt for k in spans[rank]),presence_score=presence,gate_pass=presence>=GATE)
    row.update(positive_query_hit=bool(gt) and any(v>=.3 for v in row['best_iou']),negative_candidate=not gt and bool(cand))
    return row,features(row,raw,fg,prev)
def increment(z,m,k,mem):
    _,ctx=l.attend(z,k,mem)
    return np.tanh(mem@m['tm0']+ctx@m['tv0']+m['mb0'])
def trace_row(r,head,fixed=None,stop=None):
    mean,std,m,_=head;t=time.monotonic();z=b.pack([r],mean,std);k,mem=l.encode(z,m);enc_s=time.monotonic()-t;rows={};feat={};decisions=[];prev=None;actual=0;start=time.monotonic()
    for d in range(1,5):
        mem=increment(z,m,k,mem);actual=d
        if d not in DEPTHS:continue
        if fixed is not None and d!=fixed:continue
        row,f=score(r,l.readout(z,m,k,mem),prev);rows[d]=row;feat[d]=f;prev=row
        if fixed is not None:break
        if stop is not None and d<4:
            do,prob=stop[d](f);decisions.append(dict(depth=d,continue_probability=prob,continued=do))
            if not do:break
    return dict(rows=rows,features=feat,loops=actual,encoder_s=enc_s,incremental_s=time.monotonic()-start,wall_s=time.monotonic()-t,decisions=decisions)
def utility(row,d):
    # Presence rejection is not a verified absence. No candidate for sampled
    # absent text avoids false match; false candidate has double error cost.
    reward=(1. if row['positive_query_hit'] else 0.) if row['expected'] else (1. if not row['negative_candidate'] else -1.)
    return reward-COST*d
def target(rows,depth):
    now=utility(rows[depth],depth);future=max(utility(rows[d],d) for d in DEPTHS if d>depth)
    return int(future>now+1e-8)
def fit_stop(examples):
    x=np.stack([v[0] for v in examples]);y=np.array([v[1] for v in examples]);mean=x.mean(0);std=np.maximum(x.std(0),1e-6)
    if len(set(y))<2:
        val=float(y[0]);return lambda f:(bool(val),val),dict(constant=val,examples=len(y),continue_count=int(y.sum()))
    m=LogisticRegression(C=.1,class_weight='balanced',max_iter=500,random_state=0).fit((x-mean)/std,y)
    def decide(f):
        s=float(m.predict_proba(((f-mean)/std)[None])[0,1]);return s>=.5,s
    return decide,dict(examples=len(y),continue_count=int(y.sum()),mean=mean.tolist(),std=std.tolist(),coef=m.coef_[0].tolist(),intercept=float(m.intercept_[0]))
def fit_inner(tr,outer=None):
    gs={r['group'] for r in tr};splits=split_groups(gs);ts={1:[],2:[]};audit=[]
    for train in splits:
        test=gs-train
        if outer in train or outer in test or train&test:raise ValueError('inner group leak')
        rr=[r for r in tr if r['group'] in train];held=[r for r in tr if r['group'] in test]
        head=l.fit(rr,4,True)
        for r in held:
            trc=trace_row(r,head)
            if set(trc['rows'])!=set(DEPTHS):raise ValueError('OOF exit missing')
            for d in (1,2):ts[d].append((trc['features'][d],target(trc['rows'],d)))
        audit.append(dict(teacher_groups=sorted(train),target_groups=sorted(test),train_queries=len(rr),target_queries=len(held)))
    if any(len(ts[d])!=len(tr) for d in ts):raise ValueError('crossfit coverage')
    models={};meta={}
    for d in ts:models[d],meta[d]=fit_stop(ts[d])
    return models,meta,audit
def evaluate(va,head,policy):
    output={k:[] for k in ['fixed1','fixed2','fixed4','adaptive']};timing={k:[] for k in output}
    for r in va:
        for mode in output:
            t=trace_row(r,head,stop=policy) if mode=='adaptive' else trace_row(r,head,fixed=int(mode[-1]))
            d=t['loops'];q=t['rows'][d];q.update(loops=d,decisions=t['decisions']);output[mode].append(q);timing[mode].append(dict(file=r['file'],query=r['query']['text'],group=r['group'],loops=d,encoder_s=t['encoder_s'],incremental_s=t['incremental_s'],wall_s=t['wall_s']))
    return output,timing
def main():
    a=argparse.ArgumentParser()
    for k in ('manifest','old','new','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.manifest)!=b.MANIFEST_SHA:raise ValueError('manifest')
    t=time.monotonic();rows=[student_features(r) for r in u.build(json.load(a.manifest.open())['sources'],a.old,a.new)];prep=time.monotonic()-t;t=time.monotonic()
    results={};timings={};folds=[]
    for g in sorted({r['group'] for r in rows}):
        tr=[r for r in rows if r['group']!=g];va=[r for r in rows if r['group']==g]
        if {r['file'] for r in tr}&{r['file'] for r in va}:raise ValueError('outer group leak')
        st=time.monotonic();policy,meta,audit=fit_inner(tr,g);inner_s=time.monotonic()-st
        st=time.monotonic();head=l.fit(tr,4,True);outer_s=time.monotonic()-st
        rr,tt=evaluate(va,head,policy)
        for k,v in rr.items():results.setdefault(k,[]).extend(v)
        for k,v in tt.items():timings.setdefault(k,[]).extend(v)
        fold=dict(group=g,inner_s=inner_s,outer_s=outer_s,train_queries=len(tr),held_queries=len(va),policy=meta,inner=audit);folds.append(fold)
        print(g,inner_s,outer_s,collections.Counter(r['loops'] for r in rr['adaptive']),flush=True)
        a.out.write_text(json.dumps(dict(status='partial_halting_trial',folds=folds),indent=2)+'\n')
    report=dict(status='development_only_train_only_adaptive_halting',manifest_sha256=b.MANIFEST_SHA,depths=DEPTHS,presence_gate=GATE,stop_threshold=.5,loop_cost=COST,prep_s=prep,cv_wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary={k:dict(**summary(v),presence_positive_pass=sum(bool(r['expected']) and r['gate_pass'] for r in v),presence_negative_pass=sum(not r['expected'] and r['gate_pass'] for r in v),loops=dict(collections.Counter(r['loops'] for r in v)),mean_loops=float(np.mean([r['loops'] for r in v])),mean_utility=float(np.mean([utility(r,r['loops']) for r in v]))) for k,v in results.items()},timing_summary={k:dict(total_s=sum(r['wall_s'] for r in v),median_s=float(np.median([r['wall_s'] for r in v])),p95_s=float(np.quantile([r['wall_s'] for r in v],.95)),total_incremental_s=sum(r['incremental_s'] for r in v),total_encode_s=sum(r['encoder_s'] for r in v)) for k,v in timings.items()},folds=folds,per_query=results,timings=timings)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query','timings')},indent=2),flush=True)
if __name__=='__main__':main()
