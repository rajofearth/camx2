"""Original tiny negative-aware temporal network; group CV, candidate-only output.
Inspired by Moment of Untruth's joint objectives; no upstream code or weights.
"""
import argparse,json,pathlib,time,resource,math
from collections import Counter
import numpy as np
from scipy.special import expit
import clip_index as c
import temporal_gate as v1
import span_proposals as p
from movinet_retrieval import summary
MANIFEST_SHA='fcc8c069ed0c9da29e03fe5a7ccf8a6f59c3d867eca3f0745fe7ec5b3699401b'
SEED=11;WIDTH=32;EPOCHS=100;LR=.004
THRESHOLDS=(.5,.8,.95)
def features(pts,vec,q,dur):
    sim=vec@q
    proj=np.random.default_rng(SEED).normal(0,1/np.sqrt(16),(vec.shape[1],16)).astype(np.float32)
    prod=(vec*q[None])@proj
    i=np.arange(len(pts));l=np.maximum(i-2,0);r=np.minimum(i+2,len(pts)-1)
    # Ordered two-sided context from true frames, normalized actual positions.
    local=np.array([[sim[max(0,j-4):min(len(i),j+5)].mean(),sim[max(0,j-4):min(len(i),j+5)].max(),sim[max(0,j-4):min(len(i),j+5)].min()] for j in i])
    adj_left=1-(vec*vec[l]).sum(1);adj_right=1-(vec*vec[r]).sum(1)
    return np.column_stack([prod,prod[l],prod[r],sim,sim[l],sim[r],sim[l]-sim,sim[r]-sim,local,adj_left,adj_right,pts/dur,np.log1p(dur)*np.ones(len(i))]).astype(np.float32)
def targets(pts,gt):
    fg=v1.labels_at(pts,gt).astype(np.float32)
    # Annotation-derived occupancy saliency proxy: no independent highlight label.
    sal=np.array([fg[max(0,j-2):min(len(fg),j+3)].mean() for j in range(len(fg))],np.float32)
    begin=np.zeros(len(pts),np.float32);end=begin.copy()
    for lo,hi in gt:
        begin[np.argmin(abs(pts-lo))]=1
        end[np.argmin(abs(pts-hi))]=1
    return np.column_stack([fg,sal,begin,end])
def build(src,old,new):
    rows=[];enc=v1.TextEncoder();cache={}
    for s in src:
        if s['publisher_split']!='train':raise ValueError('not development')
        f=s['file']+'.npz';path=new/f if (new/f).exists() else old/f
        with np.load(path,allow_pickle=False) as z:
            pts=z['pts'];vec=c.normalize(z['vec']);dur=float(z['duration'])
            if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('provenance')
        props=p.proposals(pts,dur)
        for q in s['queries']:
            t=q['text']
            if t not in cache:cache[t]=enc(t)
            rows.append(dict(file=s['file'],group=s['group'],query=q,pts=pts,dur=dur,props=props,x=features(pts,vec,cache[t],dur),y=targets(pts,q['intervals'])))
    return rows
def pack(rows,mean=None,std=None):
    lengths=np.array([len(r['x']) for r in rows]);starts=np.r_[0,np.cumsum(lengths)[:-1]];ids=np.repeat(np.arange(len(rows)),lengths)
    x=np.concatenate([r['x'] for r in rows]);y=np.concatenate([r['y'] for r in rows])
    presence=np.array([bool(r['query']['intervals']) for r in rows],np.float32)
    counts=Counter(r['group'] for r in rows);qw=np.array([1/counts[r['group']] for r in rows],np.float32);qw/=qw.sum()
    fw=np.repeat(qw/lengths,lengths).astype(np.float32);pw=qw
    # Equalize positive/negative query composition by group-balanced weights.
    pw=pw.copy()
    for label in (0,1):
        mask=presence==label
        if mask.any():pw[mask]*=.5/pw[mask].sum()
    # Class-balance each foreground/saliency/boundary column per labeled query.
    # No positive-only boundary supervision on absent examples.
    loss_w=np.broadcast_to(fw[:,None],y.shape).copy()
    loss_w[:,2:4]*=presence[ids,None]
    for j in range(4):
        for cls in [False,True]:
            mask=(y[:,j]>=.5)==cls
            s=loss_w[mask,j].sum()
            if s>0:loss_w[mask,j]*=.5/s
    loss_w*=np.array([1.,.5,.25,.25],np.float32)
    if mean is None:
        mean=np.average(x,axis=0,weights=fw);std=np.maximum(np.sqrt(np.average((x-mean)**2,axis=0,weights=fw)),1e-5)
    return dict(x=(x-mean)/std,y=y,ids=ids,starts=starts,lengths=lengths,presence=presence,pw=pw,lw=loss_w,mean=mean,std=std)
def init(d):
    rng=np.random.default_rng(SEED);return dict(w=rng.normal(0,np.sqrt(1/d),(d,WIDTH)).astype(np.float32),b=np.zeros(WIDTH,np.float32),f=rng.normal(0,.1,(WIDTH,4)).astype(np.float32),fb=np.zeros(4,np.float32),a=rng.normal(0,.1,(2*WIDTH,)).astype(np.float32),ab=np.zeros(1,np.float32))
def forward(z,m):
    h=np.tanh(z['x']@m['w']+m['b']);logits=h@m['f']+m['fb']
    poolmean=np.add.reduceat(h,z['starts'],axis=0)/z['lengths'][:,None]
    poolmax=np.maximum.reduceat(h,z['starts'],axis=0);pool=np.concatenate([poolmean,poolmax],axis=1).astype(np.float32)
    return h,logits,pool,poolmax,pool@m['a']+m['ab']
def grad(z,m):
    h,l,pool,pmax,a=forward(z,m);prob=expit(l);ap=expit(a)
    dl=(prob-z['y'])*z['lw'];da=(ap-z['presence'])*z['pw']
    # Gradient through shared mean/max context, joint BCE including explicit reject.
    dp=da[:,None]*m['a'][None,:]
    dh=dl@m['f'].T+dp[z['ids'],:WIDTH]/z['lengths'][z['ids'],None]
    tied=h==pmax[z['ids']]
    tie_count=np.add.reduceat(tied,z['starts'],axis=0)
    dh+=tied*dp[z['ids'],WIDTH:]/tie_count[z['ids']]
    q=(dh*(1-h*h)).astype(np.float32)
    gr=dict(w=z['x'].T@q,b=q.sum(0),f=h.T@dl,fb=dl.sum(0),a=pool.T@da,ab=np.array([da.sum()]))
    loss=float((z['lw']*(np.logaddexp(0,l)-z['y']*l)).sum()+(z['pw']*(np.logaddexp(0,a)-z['presence']*a)).sum())
    return gr,loss
def fit(rows):
    z=pack(rows);m=init(z['x'].shape[1]);m1={k:np.zeros_like(v) for k,v in m.items()};m2={k:np.zeros_like(v) for k,v in m.items()};trace=[]
    for epoch in range(1,EPOCHS+1):
        g,loss=grad(z,m)
        if epoch in [1,25,50,75,100]:trace.append(loss)
        for k in m:
            v=np.asarray(g[k],np.float32)+(1e-4*m[k] if k in ('w','f','a') else 0)
            m1[k]=.9*m1[k]+.1*v;m2[k]=.999*m2[k]+.001*v*v
            m[k]-=LR*(m1[k]/(1-.9**epoch))/(np.sqrt(m2[k]/(1-.999**epoch))+1e-8)
    return z['mean'],z['std'],m,trace
def evaluate(rows,head):
    mean,std,m,_=head;z=pack(rows,mean,std);_,l,_,_,a=forward(z,m);fg=expit(l);ap=expit(a);out=[]
    for i,r in enumerate(rows):
        s=z['starts'][i];q=fg[s:s+z['lengths'][i]];props=r['props'];ij=props[:,:2].astype(int);spans=props[:,2:]
        prefix=np.r_[0,np.cumsum(.5*q[:,0]+.25*q[:,1])]
        k,j=ij[:,0],ij[:,1]
        score=(prefix[j]-prefix[k])/(j-k)+.125*(q[k,2]+q[j-1,3])
        rank=p.nms(score,spans,3);candidate=p.nms(score,spans,10,.5);gt=r['query']['intervals']
        g=dict(file=r['file'],group=r['group'],query=r['query']['text'],expected=gt,ranked_windows=spans[rank].tolist(),ranked_scores=score[rank].tolist(),candidates=spans[candidate].tolist(),candidate_scores=score[candidate].tolist(),best_iou=[max((v1.iou(e,k) for k in spans[candidate]),default=0.) for e in gt],top1_hit=any(v1.iou(e,k)>=.3 for e in gt for k in spans[rank[:1]]),top3_hit=any(v1.iou(e,k)>=.3 for e in gt for k in spans[rank]),presence_score=float(ap[i]))
        g.update(positive_query_hit=bool(gt) and any(v>=.3 for v in g['best_iou']),negative_candidate=not gt and bool(candidate));out.append(g)
    return out
def main():
    a=argparse.ArgumentParser()
    for k in ('manifest','old','new','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.manifest)!=MANIFEST_SHA:raise ValueError('sealed manifest')
    t=time.monotonic();rows=build(json.load(a.manifest.open())['sources'],a.old,a.new);prep=time.monotonic()-t;t=time.monotonic()
    out=[];folds=[]
    for g in sorted({r['group'] for r in rows}):
        tr=[r for r in rows if r['group']!=g];va=[r for r in rows if r['group']==g]
        if {r['file'] for r in tr}&{r['file'] for r in va}:raise ValueError('leak')
        start=time.monotonic();head=fit(tr);rr=evaluate(va,head);out.extend(rr);folds.append(dict(group=g,train_queries=len(tr),held_queries=len(va),train_loss_trace=head[-1],wall_s=time.monotonic()-start));print(folds[-1],flush=True)
    result={'ungated':out}
    for th in THRESHOLDS:
        arows=[]
        for rr in out:
            d=dict(rr);d['gate_pass']=d['presence_score']>=th
            if not d['gate_pass']:d.update(candidates=[],candidate_scores=[],best_iou=[0.]*len(d['expected']),positive_query_hit=False,negative_candidate=False)
            arows.append(d)
        result[f'gate_{th}']=arows
    report=dict(status='development_only_original_negative_aware_joint_network',manifest_sha256=MANIFEST_SHA,seed=SEED,width=WIDTH,epochs=EPOCHS,lr=LR,features=rows[0]['x'].shape[1],params=sum(v.size for v in head[2].values()),summary={k:summary(v) for k,v in result.items()},gate_passes={k:dict(positive_queries_pass=sum(bool(r['expected']) and r.get('gate_pass',True) for r in v),negative_queries_pass=sum(not r['expected'] and r.get('gate_pass',True) for r in v)) for k,v in result.items()},preparation_s=prep,cv_wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,folds=folds,per_query=result)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query')},indent=2),flush=True)
if __name__=='__main__':main()
