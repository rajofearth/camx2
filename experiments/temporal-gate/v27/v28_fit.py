"""Fixed V28 comparison of frozen representations; no held or March9 data path."""
import argparse,collections,json,pathlib,random,resource,time
import numpy as np,torch
from torch import nn
from torch.nn import functional as F
from v28_extract import cohort,WORK,R,ARTIFACT,MANIFEST
from cache_encoder import digest,EXPECTED
from targets import make_targets
from model import masked_window_mean
from eval_primitives import SUPPORTED,covered_truth,summarize_queries,paired_group_bootstrap
from nested_decoder import proposals

class Head(nn.Module):
    def __init__(self,dim):
        super().__init__()
        # Identical common parameter initialization before input projection.
        self.depth=nn.ModuleList(nn.Conv1d(64,64,3,padding=d,dilation=d,groups=64) for d in (1,2,4,8))
        self.fuse=nn.Sequential(nn.Linear(64*9,64),nn.LayerNorm(64),nn.SiLU())
        self.out=nn.Linear(64,2*5)
        self.clip=nn.Linear(64,2)
        self.project=nn.Linear(dim,64)
    def forward(self,x,valid):
        m=valid[:,:,None];z=self.project(x)*m
        seq=z[:,None,:,:];parts=[z]
        for n,conv in zip((1,2,4,8),self.depth):
            left=n//2;right=n-1-left
            mx=F.max_pool1d(F.pad(z.masked_fill(~m,-1e4).transpose(1,2),(left,right),value=-1e4),n,stride=1).transpose(1,2)
            mx=mx.masked_fill(mx==-1e4,0)
            avg=masked_window_mean(seq,valid,n).squeeze(1)
            parts.extend([mx*m,(avg+conv(z.transpose(1,2)).transpose(1,2))*m])
        f=self.fuse(torch.cat(parts,-1))*m
        o=self.out(f).reshape(x.shape[0],x.shape[1],2,5).permute(0,2,1,3)
        return dict(presence=o[...,0].masked_fill(~valid[:,None,:],-1e4),onset=o[...,1],offset=o[...,2],span=F.softplus(o[...,3:]),clip=self.clip(f.sum(1)/m.sum(1).clamp_min(1)))

def objective(o,t,valid):
    m=valid[:,None,:];y=t['y'];w=t['weights']*m;ew=t['endpoint_weights']*m
    p=(F.binary_cross_entropy_with_logits(o['presence'],y,reduction='none')*w).sum()/w.sum().clamp_min(1)
    ep=((F.binary_cross_entropy_with_logits(o['onset'],t['on'],reduction='none')+F.binary_cross_entropy_with_logits(o['offset'],t['off'],reduction='none'))*ew).sum()/ew.sum().clamp_min(1)
    pos=y*w;b=t['span_target'];d=(F.smooth_l1_loss(o['span'],b,reduction='none').sum(-1)*pos).sum()/pos.sum().clamp_min(1)
    a=o['span'].clamp(0,12).expm1();b=b.clamp(0,12).expm1()
    overlap=((1-torch.minimum(a,b).sum(-1)/torch.maximum(a,b).sum(-1).clamp_min(1e-6))*pos).sum()/pos.sum().clamp_min(1)
    cw=t['clip_weights'];cl=(F.binary_cross_entropy_with_logits(o['clip'],t['clip_target'],reduction='none')*cw).sum()/cw.sum().clamp_min(1)
    return p+.5*ep+.4*d+.3*overlap+.3*cl

def load_sources(caches,registered=None):
    tr,ca=cohort() if registered is None else ([x["clip"] for x in registered["train"]],[x["clip"] for x in registered["calibration"]]);manifest=R/'manifest.json';assert digest(manifest)==MANIFEST
    eligible={s['clip']:s for s in json.loads(manifest.read_text())['sources'] if s['role']=='fit' and s['date']!='2018-03-09'}
    review=json.loads((WORK/'reviewed-absence.json').read_text())
    new=json.loads((R/'V27B_NEW_REVIEW.json').read_text());review[new['clip']]=[r['span'] for r in new['accepted']]
    rows=[]
    for clip in tr+ca:
        s=eligible[clip];f=WORK/'fit-cache'/clip;g=caches/clip
        m=json.loads((f/'cache-report.json').read_text());r=json.loads((g/'report.json').read_text())
        assert m['role']==r['role']=='fit' and m['clip']==r['clip']==clip and m['group']==r['group']==s['date']+'/'+s['camera']
        assert m['manifest_sha256']==MANIFEST and m['encoder_sha256']==EXPECTED and r['model_sha256']==ARTIFACT and r['gate']
        assert m['source_sha256']==r['source_sha256'] and m['cache_sha256']==r['old_cache_sha256']
        if registered is not None:
            expected=next(x for x in registered['train']+registered['calibration'] if x['clip']==clip)
            assert all(m[k]==expected[k] for k in ('source_sha256','cache_sha256','group'))
        assert digest(f/'anonymous-spatial-cache.npz')==m['cache_sha256'] and digest(g/'vectors.npz')==r['cache_sha256']
        with np.load(f/'anonymous-spatial-cache.npz',allow_pickle=False) as a,np.load(g/'vectors.npz',allow_pickle=False) as b:
            valid=a['valid'];pts=a['anchor_pts'];assert np.array_equal(valid,b['valid']) and np.array_equal(pts,b['anchor_pts'],equal_nan=True)
            maps=a['maps'].astype(np.float32);old=np.concatenate([maps.mean((2,3)),maps.max((2,3))],1)
            fresh=b['features'].astype(np.float32)
        t=make_targets(pts,valid,m['events'],review.get(clip,[]),class_names=list(SUPPORTED))
        rows.append(dict(clip=clip,group=m['group'],events=m['events'],old=old,fresh=fresh,valid=valid,pts=pts,targets=t,review=review.get(clip,[]),source_sha256=m['source_sha256'],old_cache_sha256=m['cache_sha256'],new_cache_sha256=r['cache_sha256']))
    return rows[:len(tr)],rows[len(tr):]
def norm(train,arm):
    x=np.concatenate([s[arm][s['valid']] for s in train]);return x.mean(0),x.std(0).clip(1e-4)
def x_input(row,arm,stats):
    mu,sd=stats;x=np.clip((row[arm]-mu)/sd,-10,10);x[~row['valid']]=0
    return torch.from_numpy(x)[None],torch.from_numpy(row['valid'])[None]
def train(arm,tr,output,freeze):
    torch.manual_seed(2702);rng=random.Random(2702);stats=norm(tr,arm)
    model=Head(tr[0][arm].shape[1]);common={k:v.detach().clone() for k,v in model.state_dict().items() if not k.startswith('project.')}
    opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01);hist=[];start=time.monotonic()
    for epoch in range(8):
        order=list(range(len(tr)));rng.shuffle(order);vals=[]
        for i in order:
            r=tr[i];x,v=x_input(r,arm,stats);t={k:torch.from_numpy(b)[None] for k,b in r['targets'].items()}
            opt.zero_grad(set_to_none=True);loss=objective(model(x,v),t,v);loss.backward()
            assert np.isfinite(float(loss.detach())) and all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())
            torch.nn.utils.clip_grad_norm_(model.parameters(),1);opt.step();vals.append(float(loss.detach()))
        hist.append(dict(epoch=epoch+1,loss=float(np.mean(vals)),steps=len(vals)))
        print(arm,hist[-1],flush=True)
    path=output/f'{arm}.pt';torch.save(dict(state=model.state_dict(),norm_mean=torch.from_numpy(stats[0]),norm_std=torch.from_numpy(stats[1]),freeze_sha256=freeze),path)
    return dict(arm=arm,parameters=sum(p.numel() for p in model.parameters()),wall_s=time.monotonic()-start,weight_sha256=digest(path),epochs=hist),common
def score(arm,ca,output,freeze):
    o=torch.load(output/f'{arm}.pt',weights_only=True,map_location='cpu');assert o['freeze_sha256']==freeze
    model=Head(ca[0][arm].shape[1]);model.load_state_dict(o['state']);model.eval();stats=(o['norm_mean'].numpy(),o['norm_std'].numpy())
    rows=[];forward=decode=0.
    for r in ca:
        x,v=x_input(r,arm,stats);t=time.monotonic()
        with torch.inference_mode():o=model(x,v)
        forward+=time.monotonic()-t;t=time.monotonic()
        p=o['presence'].sigmoid().numpy()[0];sp=o['span'].numpy()[0]
        for j,c in enumerate(SUPPORTED):
            gt,unknown=covered_truth([e['span'] for e in r['events'] if e['label']==c],r['pts'],r['valid'])
            pred=proposals(p[j],sp[j],r['pts'],r['valid'],.65)[:25]
            rows.append(dict(clip=r['clip'],group=r['group'],label=c,truth=gt,censored_truth=unknown,reviewed=r['review'],predictions=pred))
        decode+=time.monotonic()-t
    dur={}
    for c in SUPPORTED:
        def summary(x):
            return dict(n=len(x),median=float(np.median(x)),p90=float(np.quantile(x,.9))) if x else dict(n=0)
        q=[r for r in rows if r['label']==c]
        dur[c]=dict(truth=summary([b-a for r in q for a,b in r['truth']]),pred=summary([p['span'][1]-p['span'][0] for r in q for p in r['predictions']]))
    return dict(arm=arm,metrics=summarize_queries(rows),duration_s=dur,forward_s=forward,decode_s=decode,groups={g:summarize_queries([r for r in rows if r['group']==g])['micro'] for g in sorted({r['group'] for r in rows})})
def main():
    p=argparse.ArgumentParser();p.add_argument('--cache',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--expanded',action='store_true');a=p.parse_args()
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    if a.out.exists():raise ValueError('refuse overwrite')
    registered=None
    if a.expanded:
        from v28_expand import registered_freeze
        registered=registered_freeze()
    tr,ca=load_sources(a.cache,registered);a.out.mkdir()
    f=dict(protocol=digest(R/('V28_EXPANDED_PROTOCOL.md' if a.expanded else 'V28_FEASIBILITY_PROTOCOL.md')),model=ARTIFACT,registered_freeze=digest(R/'V28_EXPANDED_FREEZE.json') if a.expanded else None,train=[{k:r[k] for k in ('clip','group','source_sha256','old_cache_sha256','new_cache_sha256')} for r in tr],calibration=[{k:r[k] for k in ('clip','group','source_sha256','old_cache_sha256','new_cache_sha256')} for r in ca],epochs=8,seed=2702)
    path=a.out/'freeze.json';path.write_text(json.dumps(f,indent=2)+'\n');sha=digest(path)
    a1,c1=train('old',tr,a.out,sha);a2,c2=train('fresh',tr,a.out,sha)
    assert c1.keys()==c2.keys() and all(torch.equal(c1[k],c2[k]) for k in c1)
    ev=[score(k,ca,a.out,sha) for k in ('old','fresh')]
    def ap(e):return {g:v['provider_label_metrics']['0.5']['ap'] for g,v in e['groups'].items() if v['provider_label_metrics']['0.5']['ap'] is not None}
    report=dict(status='studied fit-only matched representation ablation; not independent or releasable',freeze_sha256=sha,held_opened=0,march9_scored=0,train_count=len(tr),calibration_count=len(ca),training=[a1,a2],evaluation=ev,paired_group_AP50=paired_group_bootstrap(ap(ev[1]),ap(ev[0])),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (a.out/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps(report,allow_nan=False),flush=True)
if __name__=='__main__':main()
