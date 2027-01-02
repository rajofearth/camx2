"""Fixed V27A fit-only development ablation. No held acquisition path."""
import argparse,collections,hashlib,json,pathlib,random,resource,time,platform
import numpy as np
import torch
from cache_encoder import digest
from train_fit import verified_sources,compute,CLASSES,WORK
from freeze_dev_split import freeze,split
from model import CachedMultiScale
from dev_objective import event_balance,balanced_loss
from eval_primitives import SUPPORTED,candidates,covered_truth,summarize_queries,paired_group_bootstrap
from dev_decoders import quality_candidates,contiguous

def tensor_input(source):
    m,a,t=source
    return torch.from_numpy(a['maps'].astype(np.float32))[None],torch.from_numpy(a['valid'])[None],torch.from_numpy(a['anchor_pts'])[None],{k:torch.from_numpy(b)[None] for k,b in t.items()},torch.from_numpy(a['spatial_targets'].transpose(1,0,2,3).astype(np.float32))[None]

def train(arm,train_sources,balance,output,freeze_sha):
    torch.manual_seed(2702);rng=random.Random(2702)
    model=CachedMultiScale(quality=arm=='C');opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01)
    start=time.monotonic();records=[]
    for epoch in range(1,9):
        order=list(range(len(train_sources)));rng.shuffle(order);values=[];part=collections.defaultdict(list)
        model.train()
        for i in order:
            opt.zero_grad(set_to_none=True)
            if arm=='A':value,components=compute(model,train_sources[i])
            else:
                x,v,p,t,heat=tensor_input(train_sources[i]);out=model(x,v,p)
                value,components=balanced_loss(out,**t,valid=v,event_weights=torch.from_numpy(balance[i])[None],spatial_targets=heat)
            value.backward()
            if not np.isfinite(float(value.detach())) or not all(q.grad is not None and torch.isfinite(q.grad).all() for q in model.parameters()):raise ValueError('nonfinite step')
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
            values.append(float(value.detach()))
            for k,v in components.items():part[k].append(float(v.detach()))
        rec=dict(epoch=epoch,steps=len(order),mean_loss=sum(values)/len(values),components={k:sum(v)/len(v) for k,v in part.items()});records.append(rec)
        print(arm,json.dumps(rec),flush=True)
    path=output/f'{arm}.pt'
    torch.save(dict(state=model.state_dict(),arm=arm,freeze_sha256=freeze_sha,seed=2702,epochs=8),path)
    report=dict(arm=arm,training_wall_s=time.monotonic()-start,parameter_count=sum(p.numel() for p in model.parameters()),weight_sha256=digest(path),weight_bytes=path.stat().st_size,epochs=records,peak_rss_kib_process=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (output/f'{arm}-train.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def evaluate(arm,dev,output,freeze_sha,review):
    weight_arm='A' if arm=='D' else arm
    w=torch.load(output/f'{weight_arm}.pt',map_location='cpu',weights_only=True)
    assert w['freeze_sha256']==freeze_sha and w['arm']==weight_arm
    model=CachedMultiScale(quality=weight_arm=='C');model.load_state_dict(w['state'],strict=True);model.eval()
    queries=[];forward=0.;decode=0.
    for m,a,_ in dev:
        pts=a['anchor_pts'];valid=a['valid'];good=pts[valid]
        if not len(good):raise ValueError('no observed anchors')
        t=time.monotonic()
        with torch.inference_mode():
            out=model(torch.from_numpy(a['maps'].astype(np.float32))[None],torch.from_numpy(valid)[None],torch.from_numpy(pts)[None])
            if any(not torch.isfinite(v).all() for v in out.values()):raise ValueError('nonfinite output')
        forward+=time.monotonic()-t
        p=out['presence'].sigmoid().numpy()[0];s=out['span'].numpy()[0];q=out['quality'].sigmoid().numpy()[0] if 'quality' in out else None
        t=time.monotonic()
        for cls in SUPPORTED:
            k=CLASSES.index(cls)
            if arm=='C':pred=quality_candidates(p[k],q[k],s[k],pts,valid,float(good[0]),float(good[-1]))
            elif arm=='D':pred=contiguous(p[k],pts,valid,float(good[0]),float(good[-1]))
            else:pred=candidates(p[k],s[k],pts,valid,float(good[0]),float(good[-1]))
            gt,unknown=covered_truth([e['span'] for e in m['events'] if e['label']==cls],pts,valid)
            queries.append(dict(clip=m['clip'],group=m['group'],label=cls,truth=gt,censored_truth=unknown,predictions=pred,reviewed=review.get(m['clip'],[])))
        decode+=time.monotonic()-t
    return dict(arm=arm,forward_wall_s=forward,decode_wall_s=decode,queries=len(queries),metrics=summarize_queries(queries),groups={g:summarize_queries([q for q in queries if q['group']==g])['micro'] for g in sorted({q['group'] for q in queries})})

def main():
    p=argparse.ArgumentParser();p.add_argument('--freeze-record',type=pathlib.Path,required=True);p.add_argument('--output-dir',type=pathlib.Path,required=True);a=p.parse_args()
    if a.output_dir.exists():raise ValueError('no overwrite')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    eligible,sources=verified_sources();f=json.loads(a.freeze_record.read_text())
    if freeze(eligible,sources)!=f:raise ValueError('freeze mismatch')
    train_sources,dev=split(sources);assert set(m['group'] for m,_,_ in train_sources).isdisjoint(m['group'] for m,_,_ in dev)
    bal=[];audit=collections.Counter()
    for m,arr,t in train_sources:
        w,counts=event_balance(m,arr,t);bal.append(w);audit.update(counts)
    a.output_dir.mkdir();freeze_sha=digest(a.freeze_record);review=json.loads((WORK/'reviewed-absence.json').read_text())
    # All arms trained before any dev scores are accessed; no model selection or tuning.
    trains=[train(arm,train_sources,bal,a.output_dir,freeze_sha) for arm in ('A','B','C')]
    evals=[evaluate(arm,dev,a.output_dir,freeze_sha,review) for arm in ('A','B','C','D')]
    baseline=evals[0];paired={}
    def group_top(r):return {g:v['top_iou50']/v['positive_queries'] for g,v in r['groups'].items() if v['positive_queries']}
    def group_ap(r):return {g:v['provider_label_metrics']['0.5']['ap'] for g,v in r['groups'].items() if v['provider_label_metrics']['0.5']['ap'] is not None}
    for ev in evals[1:]:
        paired[ev['arm']]=dict(top_iou50=paired_group_bootstrap(group_top(ev),group_top(baseline)),AP50=paired_group_bootstrap(group_ap(ev),group_ap(baseline)))
    report=dict(status='studied-fit day-disjoint development ablation; no independent held or promotion',freeze_sha256=freeze_sha,train_count=len(train_sources),dev_count=len(dev),held_opened=0,assigned_event_audit=dict(audit),runtime=dict(torch=torch.__version__,python=platform.python_version(),numpy=np.__version__,threads=4),training=trains,evaluation=evals,paired_group_bootstrap=paired)
    (a.output_dir/'dev-report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(train=[{k:v for k,v in r.items() if k!='epochs'} for r in trains],evaluation=[{k:v for k,v in r.items() if k!='groups'} for r in evals],paired=paired),allow_nan=False),flush=True)
if __name__=='__main__':main()
