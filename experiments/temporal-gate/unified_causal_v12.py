"""Original lightweight paired-slice causal temporal network, no LFM weights/code.
Short gated convolution + local causal mean + global prefix mean, joint heads.
"""
import argparse,pathlib,json,time,resource
import numpy as np
from scipy.special import expit
import negative_saliency_v11 as base
import clip_index as c
import temporal_gate as v1
import span_proposals as p
from movinet_retrieval import summary
W=24;SEED=12;EPOCHS=100;LR=.004
def slice_features(pts,vec,q):
    proj=np.random.default_rng(SEED).normal(0,1/np.sqrt(16),(vec.shape[1],16)).astype(np.float32)
    uv=(vec*q[None])@proj;score=vec@q
    features=[];native=[]
    for i in range(0,len(pts),2):
        j=min(i+2,len(pts));rows=uv[i:j];ss=score[i:j];t=pts[i:j]
        # Adjacent native frames pooled only after second frame is observed.
        # Singleton tail uses zero difference, no fake repeated frame.
        diff=rows[-1]-rows[0];dt=t[-1]-t[0]
        features.append(np.r_[rows.mean(0),diff,ss.mean(),ss.min(),ss.max(),ss[-1]-ss[0],np.log1p(t[-1]),dt,len(t)])
        native.append(t.tolist())
    return np.asarray(features,np.float32),native
def target_slices(native,events):
    y=[]
    start=np.array([v[0] for v in native]);last=np.array([v[-1] for v in native])
    for x in native:
        fg=v1.labels_at(np.asarray(x),events)
        y.append([float(fg.max()),float(fg.mean()),0.,0.])
    y=np.asarray(y,np.float32)
    for lo,hi in events:
        y[np.argmin(abs(start-lo)),2]=1;y[np.argmin(abs(last-hi)),3]=1
    return y
def build(src,old,new):
    rows=[];enc=v1.TextEncoder();cache={}
    for s in src:
        if s['publisher_split']!='train':raise ValueError('not development')
        f=s['file']+'.npz';path=new/f if (new/f).exists() else old/f
        with np.load(path,allow_pickle=False) as z:
            pts=z['pts'];vec=c.normalize(z['vec']);dur=float(z['duration'])
            if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('provenance')
        for q in s['queries']:
            t=q['text']
            if t not in cache:cache[t]=enc(t)
            feat,native=slice_features(pts,vec,cache[t]);slice_pts=np.array([p[0] for p in native]);props=p.proposals(slice_pts,dur)
            rows.append(dict(file=s['file'],group=s['group'],query=q,pts=slice_pts,native_pts=native,dur=dur,props=props,x=feat,y=target_slices(native,q['intervals'])))
    return rows
def init(d):
    rng=np.random.default_rng(SEED)
    def m(a,b):return rng.normal(0,np.sqrt(1/a),(a,b)).astype(np.float32)
    return dict(w=m(d,W),b=np.zeros(W,np.float32),c0=m(W,W),c1=m(W,W)*.5,c2=m(W,W)*.25,cb=np.zeros(W,np.float32),local=m(W,W),glob=m(W,W),lb=np.zeros(W,np.float32),gate=m(W,W),gb=np.zeros(W,np.float32),f=m(W,4)*.3,fb=np.zeros(4,np.float32),a=m(2*W,1)[:,0]*.3,ab=np.zeros(1,np.float32))
def context(z,h):
    n=len(h);i=np.arange(n);start=z['starts'][z['ids']]
    prev=[np.maximum(i-k,start) for k in range(4)];valid=[(i-k>=start).astype(np.float32)[:,None] for k in range(4)];count=np.maximum(1,np.sum(valid,axis=0))
    loc=sum(h[j]*v for j,v in zip(prev,valid))/count
    glob=np.empty_like(h)
    for a,l in zip(z['starts'],z['lengths']):
        glob[a:a+l]=np.cumsum(h[a:a+l],axis=0)/np.arange(1,l+1)[:,None]
    return prev,valid,count,loc,glob
def forward(z,m):
    h0=np.tanh(z['x']@m['w']+m['b'])
    prev,valid,count,loc,glob=context(z,h0)
    h1=h0[prev[1]]*valid[1];h2=h0[prev[2]]*valid[2]
    conv=np.tanh(h0@m['c0']+h1@m['c1']+h2@m['c2']+m['cb'])
    long=np.tanh(loc@m['local']+glob@m['glob']+m['lb'])
    gate=expit(h0@m['gate']+m['gb']);h=gate*conv+(1-gate)*long
    l=h@m['f']+m['fb'];poolmean=np.add.reduceat(h,z['starts'],axis=0)/z['lengths'][:,None];poolmax=np.maximum.reduceat(h,z['starts'],axis=0);pool=np.column_stack([poolmean,poolmax]).astype(np.float32)
    return h,l,pool,poolmax,pool@m['a']+m['ab'],(h0,prev,valid,count,loc,glob,h1,h2,conv,long,gate)
def grad(z,m):
    h,l,pool,pmax,a,cx=forward(z,m);h0,prev,valid,count,loc,glob,h1,h2,conv,long,gate=cx
    prob=expit(l);ap=expit(a);dl=(prob-z['y'])*z['lw'];da=(ap-z['presence'])*z['pw']
    dp=da[:,None]*m['a'][None,:];dh=dl@m['f'].T+dp[z['ids'],:W]/z['lengths'][z['ids'],None]
    tied=h==pmax[z['ids']];dh+=tied*dp[z['ids'],W:]/np.add.reduceat(tied,z['starts'],axis=0)[z['ids']]
    dc=dh*gate*(1-conv*conv);dlon=dh*(1-gate)*(1-long*long);dg=dh*(conv-long)*gate*(1-gate)
    dh0=dc@m['c0'].T+dg@m['gate'].T
    np.add.at(dh0,prev[1],(dc@m['c1'].T)*valid[1]);np.add.at(dh0,prev[2],(dc@m['c2'].T)*valid[2])
    dloc=(dlon@m['local'].T)/count
    for j,v in zip(prev,valid):np.add.at(dh0,j,dloc*v)
    dglob=dlon@m['glob'].T
    for start,length in zip(z['starts'],z['lengths']):
        rr=dglob[start:start+length]/np.arange(1,length+1)[:,None]
        dh0[start:start+length]+=np.cumsum(rr[::-1],axis=0)[::-1]
    q=(dh0*(1-h0*h0)).astype(np.float32)
    g=dict(w=z['x'].T@q,b=q.sum(0),c0=h0.T@dc,c1=h1.T@dc,c2=h2.T@dc,cb=dc.sum(0),local=loc.T@dlon,glob=glob.T@dlon,lb=dlon.sum(0),gate=h0.T@dg,gb=dg.sum(0),f=h.T@dl,fb=dl.sum(0),a=pool.T@da,ab=np.array([da.sum()]))
    loss=float((z['lw']*(np.logaddexp(0,l)-z['y']*l)).sum()+(z['pw']*(np.logaddexp(0,a)-z['presence']*a)).sum())
    return g,loss
def fit(rows):
    z=base.pack(rows);m=init(z['x'].shape[1]);m1={k:np.zeros_like(v) for k,v in m.items()};m2={k:np.zeros_like(v) for k,v in m.items()};trace=[]
    for epoch in range(1,EPOCHS+1):
        g,loss=grad(z,m)
        if epoch in [1,25,50,75,100]:trace.append(loss)
        for k in m:
            v=np.asarray(g[k],np.float32)+(1e-4*m[k] if m[k].ndim==2 else 0)
            m1[k]=.9*m1[k]+.1*v;m2[k]=.999*m2[k]+.001*v*v
            m[k]-=LR*(m1[k]/(1-.9**epoch))/(np.sqrt(m2[k]/(1-.999**epoch))+1e-8)
    return z['mean'],z['std'],m,trace
def evaluate(rows,head):
    mean,std,m,_=head;z=base.pack(rows,mean,std);_,l,_,_,a,_=forward(z,m);fg=expit(l);ap=expit(a);out=[]
    for i,r in enumerate(rows):
        s=z['starts'][i];q=fg[s:s+z['lengths'][i]];props=r['props'];ij=props[:,:2].astype(int);spans=props[:,2:]
        prefix=np.r_[0,np.cumsum(.5*q[:,0]+.25*q[:,1])];k,j=ij[:,0],ij[:,1]
        score=(prefix[j]-prefix[k])/(j-k)+.125*(q[k,2]+q[j-1,3]);rank=p.nms(score,spans,3);cand=p.nms(score,spans,10,.5);gt=r['query']['intervals']
        g=dict(file=r['file'],group=r['group'],query=r['query']['text'],expected=gt,ranked_windows=spans[rank].tolist(),ranked_scores=score[rank].tolist(),candidates=spans[cand].tolist(),candidate_scores=score[cand].tolist(),best_iou=[max((v1.iou(e,k) for k in spans[cand]),default=0.) for e in gt],top1_hit=any(v1.iou(e,k)>=.3 for e in gt for k in spans[rank[:1]]),top3_hit=any(v1.iou(e,k)>=.3 for e in gt for k in spans[rank]),presence_score=float(ap[i]),candidate_source_pts=[[t for pair in r['native_pts'][k[idx]:j[idx]] for t in pair] for idx in cand],oracle_best_iou=[float(p.ious(spans,[e]).max()) for e in gt],source_slice_count=len(q),source_frame_count=sum(len(v) for v in r['native_pts']))
        g.update(positive_query_hit=bool(gt) and any(v>=.3 for v in g['best_iou']),negative_candidate=not gt and bool(cand));out.append(g)
    return out
def main():
    a=argparse.ArgumentParser()
    for k in ('manifest','old','new','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.manifest)!=base.MANIFEST_SHA:raise ValueError('sealed manifest')
    t=time.monotonic();rows=build(json.load(a.manifest.open())['sources'],a.old,a.new);prep=time.monotonic()-t;t=time.monotonic()
    out=[];folds=[]
    for g in sorted({r['group'] for r in rows}):
        tr=[r for r in rows if r['group']!=g];va=[r for r in rows if r['group']==g]
        if {r['file'] for r in tr}&{r['file'] for r in va}:raise ValueError('leak')
        start=time.monotonic();head=fit(tr);rr=evaluate(va,head);out.extend(rr);folds.append(dict(group=g,train_queries=len(tr),held_queries=len(va),train_loss_trace=head[-1],wall_s=time.monotonic()-start));print(folds[-1],flush=True)
    result={'ungated':out}
    for th in base.THRESHOLDS:
        arows=[]
        for rr in out:
            d=dict(rr);d['gate_pass']=d['presence_score']>=th
            if not d['gate_pass']:d.update(candidates=[],candidate_scores=[],candidate_source_pts=[],best_iou=[0.]*len(d['expected']),positive_query_hit=False,negative_candidate=False)
            arows.append(d)
        result[f'gate_{th}']=arows
    oracle=[v for r in out for v in r['oracle_best_iou']]
    sstats={r['file']:(r['source_frame_count'],r['source_slice_count']) for r in out}
    report=dict(status='development_only_original_unified_causal_prototype_not_LFM',manifest_sha256=base.MANIFEST_SHA,seed=SEED,width=W,epochs=EPOCHS,lr=LR,features=rows[0]['x'].shape[1],params=sum(v.size for v in head[2].values()),source_frames=sum(x[0] for x in sstats.values()),source_slices=sum(x[1] for x in sstats.values()),oracle_events_ge_0_5=sum(x>=.5 for x in oracle),oracle_events=len(oracle),oracle_mean=float(np.mean(oracle)),summary={k:summary(v) for k,v in result.items()},gate_passes={k:dict(positive_queries_pass=sum(bool(r['expected']) and r.get('gate_pass',True) for r in v),negative_queries_pass=sum(not r['expected'] and r.get('gate_pass',True) for r in v)) for k,v in result.items()},preparation_s=prep,cv_wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,folds=folds,per_query=result)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query')},indent=2),flush=True)
if __name__=='__main__':main()
