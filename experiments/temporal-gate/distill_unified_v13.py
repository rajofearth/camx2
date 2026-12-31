"""Cross-fitted teacher geometry + negative-awareness into original causal V12.
Teachers trained on opposite inner groups, never outer or target group.
"""
import argparse,pathlib,json,time,resource,hashlib
import numpy as np
from scipy.special import expit
import clip_index as c
import negative_saliency_v11 as b
import unified_causal_v12 as u
import span_proposals as p
from movinet_retrieval import summary
def key(r):return r['file'],r['group'],r['query']['text']
def split_groups(gs):
    order=sorted(gs,key=lambda x:hashlib.sha256(('camx2-v13-inner-split-1|'+x).encode()).hexdigest())
    return [set(order[::2]),set(order[1::2])]
def student_features(r):
    # Learnable first projection sees intra-pair contrast, absolute change and
    # interaction; no extra content, no future frames or synthetic repeats.
    x=r['x'];mu=x[:,:16];delta=x[:,16:32]
    return dict(r,x=np.column_stack([x,np.abs(delta),mu*delta]).astype(np.float32))
def teacher_targets(student,fr,pr,ph,bh):
    if key(student)!=key(fr) or key(student)!=key(pr):raise ValueError('matched query')
    if student['query']['intervals']!=fr['query']['intervals'] or student['query']['intervals']!=pr['query']['intervals']:raise ValueError('labels')
    mean,std,m,_=bh;z=b.pack([fr],mean,std);_,log,_,_,a=b.forward(z,m);f=expit(log);pres=float(expit(a)[0])
    # Frame teacher matches exact paired source PTS; no fabricated features.
    flat=[t for group in student['native_pts'] for t in group]
    if not np.array_equal(np.asarray(flat),fr['pts']):raise ValueError('teacher PTS parity')
    f0=np.array([f[i:min(i+2,len(f)),0].max() for i in range(0,len(f),2)])
    fs=np.array([f[i:min(i+2,len(f)),1].mean() for i in range(0,len(f),2)])
    mean,std,model=ph;scores=model.predict_proba((pr['x']-mean)/std)[:,1]
    rank=p.nms(scores,pr['spans'],3)
    start=np.array([q[0] for q in student['native_pts']]);end=np.array([q[-1] for q in student['native_pts']]);shape=np.zeros((len(start),4),np.float32)
    if student['query']['intervals']:
        geom=np.zeros(len(start),np.float32);lo_b=geom.copy();hi_b=geom.copy()
        for i in rank:
            lo,hi=pr['spans'][i];score=float(scores[i])
            covered=(end>=lo)&(start<hi);geom[covered]=np.maximum(geom[covered],score)
            l=int(np.argmin(abs(start-lo)));h=int(np.argmin(abs(end-hi)));lo_b[l]=max(lo_b[l],score);hi_b[h]=max(hi_b[h],score)
        shape=np.column_stack([.5*f0+.5*geom,.5*fs+.5*geom,lo_b,hi_b])
    # Hard negative foreground/saliency remains 0; boundary loss still masked.
    if not np.isfinite(shape).all() or not 0<=pres<=1:return None
    return dict(shape=shape,presence=pres)
def crossfit(tr,fr,pr):
    groups={r['group'] for r in tr};sets=split_groups(groups);targets={};audit=[]
    for train in sets:
        test=groups-train
        trf=[fr[key(r)] for r in tr if r['group'] in train];trp=[pr[key(r)] for r in tr if r['group'] in train]
        if {r['group'] for r in trf}!=train or train&test:raise ValueError('teacher leakage')
        bh=b.fit(trf);ph=p.fit(trp,list(range(12)))
        for r in tr:
            if r['group'] in test:targets[key(r)]=teacher_targets(r,fr[key(r)],pr[key(r)],ph,bh)
        audit.append(dict(teacher_groups=sorted(train),student_target_groups=sorted(test),teacher_queries=len(trf),target_queries=sum(r['group'] in test for r in tr)))
    if len(targets)!=len(tr) or any(v is None for v in targets.values()):raise ValueError('crossfit incomplete')
    return targets,audit
def fit(rows,teacher):
    z=b.pack(rows);m=u.init(z['x'].shape[1]);m1={k:np.zeros_like(v) for k,v in m.items()};m2={k:np.zeros_like(v) for k,v in m.items()};trace=[]
    yhard=z['y'].copy();phard=z['presence'].copy()
    for i,r in enumerate(rows):
        t=teacher[key(r)];s=z['starts'][i];j=s+z['lengths'][i]
        if phard[i]:z['y'][s:j]=.75*yhard[s:j]+.25*t['shape']
        else:
            if np.any(t['shape']):raise ValueError('negative span target')
        z['presence'][i]=.8*phard[i]+.2*t['presence']
    if np.any(z['y'][phard[z['ids']]==0]):raise ValueError('negative hard target changed')
    for epoch in range(1,u.EPOCHS+1):
        g,loss=u.grad(z,m)
        if epoch in [1,25,50,75,100]:trace.append(loss)
        for k in m:
            v=np.asarray(g[k],np.float32)+(1e-4*m[k] if m[k].ndim==2 else 0)
            m1[k]=.9*m1[k]+.1*v;m2[k]=.999*m2[k]+.001*v*v
            m[k]-=u.LR*(m1[k]/(1-.9**epoch))/(np.sqrt(m2[k]/(1-.999**epoch))+1e-8)
    return z['mean'],z['std'],m,trace
def main():
    a=argparse.ArgumentParser()
    for k in ('manifest','old','new','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.manifest)!=b.MANIFEST_SHA:raise ValueError('sealed manifest')
    t=time.monotonic();src=json.load(a.manifest.open())['sources']
    student=[student_features(r) for r in u.build(src,a.old,a.new)]
    fr={key(r):r for r in b.build(src,a.old,a.new)}
    prrows,_=p.build(src,a.old,a.new);pr={key(r):r for r in prrows}
    if len(student)!=len(fr) or set(fr)!=set(pr) or set(fr)!={key(r) for r in student}:raise ValueError('matched dataset')
    prep=time.monotonic()-t;t=time.monotonic()
    out=[];folds=[]
    for g in sorted({r['group'] for r in student}):
        tr=[r for r in student if r['group']!=g];va=[r for r in student if r['group']==g]
        if {r['file'] for r in tr}&{r['file'] for r in va}:raise ValueError('outer leak')
        start=time.monotonic();targets,audit=crossfit(tr,fr,pr);teacher_wall=time.monotonic()-start
        if any(g in z['teacher_groups'] or g in z['student_target_groups'] for z in audit):raise ValueError('outer teacher leak')
        fit_start=time.monotonic();head=fit(tr,targets);rr=u.evaluate(va,head);out.extend(rr)
        folds.append(dict(group=g,train_queries=len(tr),held_queries=len(va),teacher_wall_s=teacher_wall,student_wall_s=time.monotonic()-fit_start,train_loss_trace=head[-1],inner=audit));print(folds[-1],flush=True)
    result={'ungated':out}
    for th in b.THRESHOLDS:
        arows=[]
        for rr in out:
            d=dict(rr);d['gate_pass']=d['presence_score']>=th
            if not d['gate_pass']:d.update(candidates=[],candidate_scores=[],candidate_source_pts=[],best_iou=[0.]*len(d['expected']),positive_query_hit=False,negative_candidate=False)
            arows.append(d)
        result[f'gate_{th}']=arows
    report=dict(status='development_only_crossfit_teacher_distilled_unified_encoder',manifest_sha256=b.MANIFEST_SHA,features=student[0]['x'].shape[1],width=u.W,params=sum(v.size for v in head[2].values()),epochs=u.EPOCHS,teacher_pair_models=30,teacher_geometry_model='V9b quality span rank',teacher_negative_model='V11 joint foreground saliency presence',hard_label_weight_frame=.75,hard_label_weight_presence=.8,negative_fg_saliency_zero=True,negative_boundary_mask=True,preparation_s=prep,cv_wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary={k:summary(v) for k,v in result.items()},gate_passes={k:dict(positive_queries_pass=sum(bool(r['expected']) and r.get('gate_pass',True) for r in v),negative_queries_pass=sum(not r['expected'] and r.get('gate_pass',True) for r in v)) for k,v in result.items()},folds=folds,per_query=result)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query')},indent=2),flush=True)
if __name__=='__main__':main()
