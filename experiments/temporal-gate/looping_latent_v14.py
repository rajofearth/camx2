"""Original tied 2-slot latent refiner on fixed cached CLIP PTS features.
Inspired by VLoop/Recursive CLIP; no upstream implementation or weights.
"""
import argparse,pathlib,json,time,resource
import numpy as np
from scipy.special import expit
import clip_index as c
import temporal_gate as v1
import span_proposals as p
import negative_saliency_v11 as b
import unified_causal_v12 as u
from distill_unified_v13 import student_features
from movinet_retrieval import summary
WIDTH=16;SLOTS=2;SEED=14;EPOCHS=40;LR=.004
VARIANTS={'single':(1,True),'tied4':(4,True),'untied4':(4,False)}
def init(d,depth,tied):
    rng=np.random.default_rng(SEED)
    def w(a,b):return rng.normal(0,np.sqrt(1/a),(a,b)).astype(np.float32)
    m=dict(w=w(d,WIDTH),wb=np.zeros(WIDTH,np.float32),m0=rng.normal(0,.05,(SLOTS,WIDTH)).astype(np.float32),r=w(WIDTH,WIDTH),ctx=w(WIDTH,WIDTH),rb=np.zeros(WIDTH,np.float32),f=w(WIDTH,4)*.3,fb=np.zeros(4,np.float32),a=w(2*WIDTH,1)[:,0]*.3,ab=np.zeros(1,np.float32))
    core={k:v for k,v in [('tm',w(WIDTH,WIDTH)),('tv',w(WIDTH,WIDTH)),('mb',np.zeros(WIDTH,np.float32))]}
    for i in range(1 if tied else depth):
        # Identical initial core in both variants, independently updated only when untied.
        for k,v in core.items():m[f'{k}{i}']=v.copy()
    return m
def encode(z,m):
    k=np.tanh(z['x']@m['w']+m['wb'])
    mean=np.add.reduceat(k,z['starts'],axis=0)/z['lengths'][:,None]
    memory=m['m0'][None]+mean[:,None,:]
    return k,memory.astype(np.float32)
def attend(z,k,mem):
    ids=z['ids'];log=np.einsum('nsh,nh->ns',mem[ids],k)/np.sqrt(WIDTH)
    mx=np.maximum.reduceat(log,z['starts'],axis=0)
    e=np.exp(log-mx[ids]);weights=e/np.add.reduceat(e,z['starts'],axis=0)[ids]
    context=np.add.reduceat(weights[:,:,None]*k[:,None,:],z['starts'],axis=0)
    return weights,context
def readout(z,m,k,mem):
    memmean=mem.mean(1);h=np.tanh(k@m['r']+memmean[z['ids']]@m['ctx']+m['rb'])
    l=h@m['f']+m['fb'];pm=np.add.reduceat(h,z['starts'],axis=0)/z['lengths'][:,None];px=np.maximum.reduceat(h,z['starts'],axis=0);pool=np.column_stack([pm,px]).astype(np.float32)
    a=pool@m['a']+m['ab'];return h,l,pool,px,a,memmean
def forward(z,m,depth,tied):
    t=time.monotonic();k,mem=encode(z,m);encode_s=time.monotonic()-t;states=[];times=[]
    for step in range(depth):
        t=time.monotonic();i=0 if tied else step;old=mem
        att,ctx=attend(z,k,old)
        mem=np.tanh(old@m[f'tm{i}']+ctx@m[f'tv{i}']+m[f'mb{i}'])
        ro=readout(z,m,k,mem);states.append((i,old,att,ctx,mem,ro));times.append(time.monotonic()-t)
    return k,states,encode_s,times
def grad(z,m,depth,tied):
    k,states,_,_=forward(z,m,depth,tied)
    g={q:np.zeros_like(v) for q,v in m.items()};dk=np.zeros_like(k);dm=np.zeros_like(states[-1][4]);loss=0.
    ids=z['ids'];starts=z['starts'];lengths=z['lengths']
    for i,old,att,ctx,mem,ro in reversed(states):
        h,l,pool,px,a,memmean=ro;prob=expit(l);ap=expit(a);dl=(prob-z['y'])*z['lw']/depth;da=(ap-z['presence'])*z['pw']/depth
        loss+=float((z['lw']*(np.logaddexp(0,l)-z['y']*l)).sum()+(z['pw']*(np.logaddexp(0,a)-z['presence']*a)).sum())/depth
        dp=da[:,None]*m['a'][None,:];dh=dl@m['f'].T+dp[ids,:WIDTH]/lengths[ids,None]
        ties=h==px[ids];dh+=ties*dp[ids,WIDTH:]/np.add.reduceat(ties,starts,axis=0)[ids]
        g['f']+=h.T@dl;g['fb']+=dl.sum(0);g['a']+=pool.T@da;g['ab']+=np.array([da.sum()])
        dr=(dh*(1-h*h)).astype(np.float32)
        g['r']+=k.T@dr;g['ctx']+=memmean[ids].T@dr;g['rb']+=dr.sum(0)
        dk+=dr@m['r'].T
        dm+=np.add.reduceat(dr@m['ctx'].T,starts,axis=0)[:,None,:]/SLOTS
        dmp=dm*(1-mem*mem)
        g[f'tm{i}']+=old.reshape(-1,WIDTH).T@dmp.reshape(-1,WIDTH)
        g[f'tv{i}']+=ctx.reshape(-1,WIDTH).T@dmp.reshape(-1,WIDTH)
        g[f'mb{i}']+=dmp.sum((0,1))
        dctx=dmp@m[f'tv{i}'].T;dm=dmp@m[f'tm{i}'].T
        # Exact derivative through latent-slot cross-attention against fixed cache.
        dk+=np.einsum('ns,nsh->nh',att,dctx[ids])
        dw=np.einsum('nh,nsh->ns',k,dctx[ids])
        dot=np.add.reduceat(att*dw,starts,axis=0)
        dlog=att*(dw-dot[ids])/np.sqrt(WIDTH)
        dk+=np.einsum('ns,nsh->nh',dlog,old[ids])
        dm+=np.add.reduceat(dlog[:,:,None]*k[:,None,:],starts,axis=0)
    g['m0']+=dm.sum(0)
    dk+=dm.sum(1)[ids]/lengths[ids,None]
    dx=(dk*(1-k*k)).astype(np.float32)
    g['w']+=z['x'].T@dx;g['wb']+=dx.sum(0)
    return g,loss
def fit(rows,depth,tied):
    z=b.pack(rows);m=init(z['x'].shape[1],depth,tied);a={k:np.zeros_like(v) for k,v in m.items()};v={k:np.zeros_like(x) for k,x in m.items()};trace=[]
    for ep in range(1,EPOCHS+1):
        g,loss=grad(z,m,depth,tied)
        if ep in [1,10,20,30,40]:trace.append(loss)
        for k in m:
            q=g[k]+(1e-4*m[k] if m[k].ndim==2 else 0)
            a[k]=.9*a[k]+.1*q;v[k]=.999*v[k]+.001*q*q
            m[k]-=LR*(a[k]/(1-.9**ep))/(np.sqrt(v[k]/(1-.999**ep))+1e-8)
    return z['mean'],z['std'],m,trace
def evaluate(rows,head,depth,tied):
    mean,std,m,_=head;z=b.pack(rows,mean,std);_,states,enc_s,loop_s=forward(z,m,depth,tied);res={}
    for d in [1,2,4]:
        if d>depth:continue
        _,l,_,_,a,_=states[d-1][-1];fg=expit(l);ap=expit(a);out=[]
        for i,r in enumerate(rows):
            s=z['starts'][i];q=fg[s:s+z['lengths'][i]];pr=r['props'];ij=pr[:,:2].astype(int);spans=pr[:,2:];prefix=np.r_[0,np.cumsum(.5*q[:,0]+.25*q[:,1])]
            k,j=ij[:,0],ij[:,1];score=(prefix[j]-prefix[k])/(j-k)+.125*(q[k,2]+q[j-1,3]);rank=p.nms(score,spans,3);cand=p.nms(score,spans,10,.5);gt=r['query']['intervals']
            g=dict(file=r['file'],group=r['group'],query=r['query']['text'],expected=gt,ranked_windows=spans[rank].tolist(),ranked_scores=score[rank].tolist(),candidates=spans[cand].tolist(),candidate_scores=score[cand].tolist(),best_iou=[max((v1.iou(e,k) for k in spans[cand]),default=0.) for e in gt],top1_hit=any(v1.iou(e,k)>=.3 for e in gt for k in spans[rank[:1]]),top3_hit=any(v1.iou(e,k)>=.3 for e in gt for k in spans[rank]),presence_score=float(ap[i]))
            g.update(positive_query_hit=bool(gt) and any(v>=.3 for v in g['best_iou']),negative_candidate=not gt and bool(cand));out.append(g)
        res[str(d)]=out
    return res,dict(encode_s=enc_s,loop_s=loop_s,query_count=len(rows),pts_slices=len(z['x']))
def apply_gate(rows,th):
    rr=[]
    for row in rows:
        d=dict(row);d['gate_pass']=d['presence_score']>=th
        if not d['gate_pass']:d.update(candidates=[],candidate_scores=[],best_iou=[0.]*len(d['expected']),positive_query_hit=False,negative_candidate=False)
        rr.append(d)
    return rr
def main():
    a=argparse.ArgumentParser()
    for k in ('manifest','old','new','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.manifest)!=b.MANIFEST_SHA:raise ValueError('sealed manifest')
    t=time.monotonic();rows=[student_features(r) for r in u.build(json.load(a.manifest.open())['sources'],a.old,a.new)];prep=time.monotonic()-t;t=time.monotonic()
    result={};folds=[];params={}
    for group in sorted({r['group'] for r in rows}):
        tr=[r for r in rows if r['group']!=group];va=[r for r in rows if r['group']==group]
        if {r['file'] for r in tr}&{r['file'] for r in va}:raise ValueError('group leak')
        fold=dict(group=group,train_queries=len(tr),held_queries=len(va),variants={})
        for variant,(depth,tied) in VARIANTS.items():
            start=time.monotonic();head=fit(tr,depth,tied);fit_s=time.monotonic()-start;rr,tim=evaluate(va,head,depth,tied)
            params[variant]=sum(x.size for x in head[2].values())
            for k,vv in rr.items():result.setdefault(variant+'_'+k,[]).extend(vv)
            fold['variants'][variant]=dict(fit_s=fit_s,trace=head[-1],inference=tim)
            print(group,variant,fit_s,tim,flush=True)
        folds.append(fold)
        # Save actual progress with no incomplete aggregate claims.
        a.out.write_text(json.dumps(dict(status='partial_loop_trial',folds=folds),indent=2)+'\n')
    gated={k:{'ungated':r,**{str(th):apply_gate(r,th) for th in b.THRESHOLDS}} for k,r in result.items()}
    report=dict(status='development_only_looped_latent_trial',manifest_sha256=b.MANIFEST_SHA,seed=SEED,width=WIDTH,slots=SLOTS,epochs=EPOCHS,lr=LR,parameters=params,preparation_s=prep,cv_wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary={k:{t:summary(v) for t,v in rr.items()} for k,rr in gated.items()},gate_passes={k:{t:dict(positive_queries_pass=sum(bool(r['expected']) and r.get('gate_pass',True) for r in vv),negative_queries_pass=sum(not r['expected'] and r.get('gate_pass',True) for r in vv)) for t,vv in rr.items()} for k,rr in gated.items()},folds=folds,per_query=result)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('folds','per_query')},indent=2),flush=True)
if __name__=='__main__':main()
