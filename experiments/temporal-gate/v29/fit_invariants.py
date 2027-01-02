"""Bounded non-training check on two exact previously reviewed V28 training caches."""
import pathlib,sys,json,resource,time
import numpy as np,torch
R=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(R.parent/'v27'))
from cache_encoder import digest
from v28_expand import registered_freeze
from v28_extract import ARTIFACT,WORK
from eval_primitives import SUPPORTED
from duration_head import DurationHead,level_targets,loss_level
NEW=pathlib.Path('/tmp/camx2-v28-features')
CLIPS=('2018-03-11.16-35-00.16-40-00.school.G639','2018-03-11.11-50-00.11-55-00.school.G330')
def main():
    torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.manual_seed(2902)
    f=registered_freeze();eligible={r['clip']:r for r in f['train']};assert set(CLIPS)<=eligible.keys()
    review=json.loads((WORK/'reviewed-absence.json').read_text());net=DurationHead();before={k:v.detach().clone() for k,v in net.state_dict().items()}
    rows=[];start=time.monotonic()
    for clip in CLIPS:
        old=WORK/'fit-cache'/clip;m=json.loads((old/'cache-report.json').read_text());a=NEW/clip;r=json.loads((a/'report.json').read_text())
        assert m['role']==r['role']=='fit' and m['group'].startswith('2018-03-11/')
        assert all(eligible[clip][k]==m[k] for k in ('group','source_sha256','cache_sha256'))
        assert r['source_sha256']==m['source_sha256'] and r['old_cache_sha256']==m['cache_sha256'] and r['model_sha256']==ARTIFACT and digest(a/'vectors.npz')==r['cache_sha256']
        with np.load(a/'vectors.npz',allow_pickle=False) as z:
            x=z['features'].astype(np.float32);v=z['valid'];pts=z['anchor_pts']
        assert np.isfinite(x).all() and int(v.sum())==r['valid_anchors']
        valid=torch.from_numpy(v)[None];p=torch.from_numpy(pts)[None];out=net(torch.from_numpy(x)[None],valid,p)
        y=[];losses=[]
        for o in out:
            t=level_targets(pts,v,o['pts'][0].numpy(),o['valid'][0].numpy(),o['stride'],m['events'],{c:review.get(clip,[]) for c in SUPPORTED},list(SUPPORTED))
            losses.append(loss_level(o,{k:torch.from_numpy(z)[None] for k,z in t.items()}));y.append(dict(stride=o['stride'],valid=int(o['valid'].sum()),positive_anchors=t['y'].sum(1).astype(int).tolist(),event_balanced_positive_weight=(t['weights']*t['y']).sum(1).tolist(),boundary_weight=t['boundary_weights'].sum(1).tolist(),reviewed_negative_weight=(t['weights']*(1-t['y'])).sum(1).tolist()))
        total=sum(losses);net.zero_grad(set_to_none=True);total.backward()
        assert torch.isfinite(total) and all(z.grad is not None and torch.isfinite(z.grad).all() for z in net.parameters())
        rows.append(dict(clip=clip,source_sha256=m['source_sha256'],cache_sha256=r['cache_sha256'],valid_anchor_count=int(v.sum()),loss_finite=float(total.detach()),levels=y))
    assert all(torch.equal(v,net.state_dict()[k]) for k,v in before.items()),'weights unexpectedly changed'
    print(json.dumps(dict(status='non-training invariants only; no optimizer step; no held or March9',parameters=sum(p.numel() for p in net.parameters()),wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rows=rows),indent=2))
if __name__=='__main__':main()
