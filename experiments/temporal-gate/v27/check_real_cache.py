"""Bounded real fit-cache integration check. No optimizer or weight update."""
import pathlib,json,hashlib,time,resource
import numpy as np,torch
from model import CachedMultiScale,loss
from targets import make_targets
from cache_encoder import digest
R=pathlib.Path(__file__).resolve().parent;WORK=pathlib.Path('/tmp/camx2-v27-work')
def main():
    torch.manual_seed(2701);torch.set_num_threads(4);torch.set_num_interop_threads(1)
    manifest=digest(R/'manifest.json');review=WORK/'reviewed-absence.json'
    reviewed=json.loads(review.read_text()) if review.exists() else {}
    sources=[]
    for p in sorted((WORK/'fit-cache').glob('*/cache-report.json')):
        m=json.loads(p.read_text());assert m['manifest_sha256']==manifest and m['role']=='fit'
        artifact=p.parent/'anonymous-spatial-cache.npz';assert digest(artifact)==m['cache_sha256']
        with np.load(artifact,allow_pickle=False) as z:
            arrays={k:z[k] for k in z.files}
        sources.append((m,arrays,make_targets(arrays['anchor_pts'],arrays['valid'],m['events'],reviewed.get(m['clip'],[]))))
    assert 1<=len(sources)<=8
    net=CachedMultiScale();counts=[];start=time.monotonic()
    for m,a,t in sources:
        x=torch.from_numpy(a['maps'].astype(np.float32))[None];v=torch.from_numpy(a['valid'])[None];p=torch.from_numpy(a['anchor_pts'])[None]
        y={k:torch.from_numpy(b)[None] for k,b in t.items()}
        heat=torch.from_numpy(a['spatial_targets'].transpose(1,0,2,3).astype(np.float32))[None]
        net.zero_grad(set_to_none=True);result=net(x,v,p)
        value,parts=loss(result,**y,valid=v,spatial_targets=heat);value.backward()
        assert all(q.grad is not None and torch.isfinite(q.grad).all() for q in net.parameters())
        counts.append(dict(clip=m['clip'],actual_anchor_count=int(a['valid'].sum()),positive_by_class=t['y'].sum(1).astype(int).tolist(),reviewed_negative_rows=int(((t['weights']==1)&(t['y']==0)).sum()),weight_positive_rows=int((t['weights']>0).sum()),loss=float(value.detach()),gradient_finite=True))
    out=dict(status='real fit-cache integration forward/backward only, no optimizer or weight changes',manifest_sha256=manifest,sources=counts,parameters=sum(q.numel() for q in net.parameters()),wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (WORK/'real-cache-check.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
