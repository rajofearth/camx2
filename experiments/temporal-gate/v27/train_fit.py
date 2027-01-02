"""Deterministic CPU fit-only training on verified anonymous V27 caches.

Partial corpus pilot is explicitly opt-in and never qualifies for held evaluation.
Training loss is not an accuracy metric. No raw media, identity or held-source reads.
"""
from __future__ import annotations
import argparse, collections, json, pathlib, random, resource, time
import numpy as np
import torch
from cache_encoder import digest, EXPECTED
from model import CachedMultiScale, loss
from targets import make_targets, CLASSES

R = pathlib.Path(__file__).resolve().parent
WORK = pathlib.Path('/tmp/camx2-v27-work')
MANIFEST = 'b5ce6f62b9aafe3ba422cc39b697b3a3a2aba2e7457cdc230f0c7b9db2cb098e'


def verified_sources():
    manifest_path = R / 'manifest.json'
    if digest(manifest_path) != MANIFEST:
        raise ValueError('frozen manifest changed')
    manifest = json.loads(manifest_path.read_text())
    if manifest['classes'] != CLASSES:
        raise ValueError('class ordering changed')
    eligible = {s['clip']: s for s in manifest['sources'] if s['role'] == 'fit'}
    reviewed_path = WORK / 'reviewed-absence.json'
    reviewed = json.loads(reviewed_path.read_text()) if reviewed_path.exists() else {}
    sources = []
    for p in sorted((WORK / 'fit-cache').glob('*/cache-report.json')):
        m = json.loads(p.read_text()); name = m['clip']; s = eligible.get(name)
        if not s or p.parent.name != name or m['role'] != 'fit' or m['manifest_sha256'] != MANIFEST or m['encoder_sha256'] != EXPECTED:
            raise ValueError(f'provenance mismatch {p.parent.name}')
        if m['source_bytes'] != s['size'] or m['group'] != s['date']+'/'+s['camera']:
            raise ValueError(f'source metadata mismatch {name}')
        a = p.parent / 'anonymous-spatial-cache.npz'
        if digest(a) != m['cache_sha256'] or a.stat().st_size != m['cache_bytes']:
            raise ValueError(f'cache integrity mismatch {name}')
        with np.load(a, allow_pickle=False) as z:
            arrays = {key:z[key] for key in z.files}
        if int(arrays['valid'].sum()) != m['valid_anchors']:
            raise ValueError(f'actual anchor mismatch {name}')
        t = make_targets(arrays['anchor_pts'], arrays['valid'], m['events'], reviewed.get(name, []))
        if not np.isfinite(arrays['maps']).all() or not np.isfinite(t['span_target']).all():
            raise ValueError('non-finite cache features or targets')
        # Keep one FP16 map copy per clip; float32 conversion only for active source.
        sources.append((m,arrays,t))
    return eligible, sources


def tally(sources):
    counts = collections.Counter(); observed_counts = collections.Counter(); groups = collections.defaultdict(set); strong_groups = collections.defaultdict(set)
    positives = np.zeros(len(CLASSES), np.int64); strong = np.zeros_like(positives)
    for m,a,t in sources:
        for e in m['events']:
            if e['label'] in CLASSES:
                c=e['label']; counts[c]+=1
                lo,hi=e['span']; observed=a['anchor_pts'][a['valid']]
                if ((observed>=lo)&(observed<=hi)).any():
                    observed_counts[c]+=1;groups[c].add(m['group'])
        positives+=t['y'].sum(1).astype(np.int64)
        strong_rows=((t['weights']==1)&(t['y']==0)).sum(1)
        strong+=strong_rows
        for j,c in enumerate(CLASSES):
            if strong_rows[j]>0:strong_groups[c].add(m['group'])
    return dict(clips=len(sources),groups=len({m['group'] for m,_,_ in sources}),native_frames=sum(m['decoded_native_frames'] for m,_,_ in sources),actual_sample_pts=sum(m['actual_sample_pts'] for m,_,_ in sources),actual_anchors=sum(m['valid_anchors'] for m,_,_ in sources),source_bytes=sum(m['source_bytes'] for m,_,_ in sources),cache_bytes=sum(m['cache_bytes'] for m,_,_ in sources),per_class={c:dict(provider_intervals=counts[c],observed_intervals=observed_counts[c],positive_groups=len(groups[c]),positive_anchors=int(positives[j]),reviewed_negative_anchors=int(strong[j]),reviewed_negative_groups=len(strong_groups[c]),provisional_support=bool(observed_counts[c]>=50 and len(groups[c])>=10)) for j,c in enumerate(CLASSES)})


def compute(net, source):
    m,a,t=source
    x=torch.from_numpy(a['maps'].astype(np.float32))[None]
    v=torch.from_numpy(a['valid'])[None]; p=torch.from_numpy(a['anchor_pts'])[None]
    y={k:torch.from_numpy(b)[None] for k,b in t.items()}
    heat=torch.from_numpy(a['spatial_targets'].transpose(1,0,2,3).astype(np.float32))[None]
    out=net(x,v,p)
    return loss(out,**y,valid=v,spatial_targets=heat)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--pilot',action='store_true',help='Partial corpus, nondeployable fit-only pilot')
    ap.add_argument('--epochs',type=int,default=8)
    ap.add_argument('--output-dir',type=pathlib.Path,required=True)
    ap.add_argument('--inspect-only',action='store_true')
    ap.add_argument('--freeze-record',type=pathlib.Path,help='Required exact exploratory freeze before full optimizer run')
    args=ap.parse_args(); assert 1<=args.epochs<=12
    torch.manual_seed(2702); torch.set_num_threads(4); torch.set_num_interop_threads(1)
    eligible, sources=verified_sources(); counts=tally(sources); print(json.dumps(counts),flush=True)
    if args.inspect_only: return
    if args.output_dir.exists():raise ValueError('refusing to overwrite existing output directory')
    freeze_sha=None
    if args.pilot:
        if args.freeze_record is not None:raise ValueError('pilot cannot claim a full fit freeze')
        if counts['clips']<6 or counts['groups']<4: raise ValueError('pilot requires >=6 verified fit clips and >=4 camera/day groups')
    else:
        if args.freeze_record is None:raise ValueError('full fit requires exact predeclared exploratory freeze')
        from fit_freeze import make_freeze
        expected_freeze=make_freeze(eligible,sources)
        supplied=json.loads(args.freeze_record.read_text())
        if supplied!=expected_freeze or args.epochs!=supplied['training']['epochs']:raise ValueError('fit freeze or epoch schedule changed')
        freeze_sha=digest(args.freeze_record)
        if counts['clips']!=len(eligible):raise ValueError('full fit requires every frozen fit source')
        supported=[c for c in CLASSES if counts['per_class'][c]['provisional_support']]
        if not supported:raise ValueError('full fit requires eligible class supervision')
        if not all(counts['per_class'][c]['reviewed_negative_anchors']>=50 and counts['per_class'][c]['reviewed_negative_groups']>=10 for c in supported):raise ValueError('full fit requires reviewed cross-group local-negative coverage')
    # Snapshot exact input/cache digests once, preventing later file drift from silently changing the trained corpus.
    start=time.monotonic();net=CachedMultiScale();opt=torch.optim.AdamW(net.parameters(),lr=.001,weight_decay=.01)
    metrics=[];rng=random.Random(2702)
    for epoch in range(1,args.epochs+1):
        order=list(range(len(sources)));rng.shuffle(order);values=[];part_values=collections.defaultdict(list)
        net.train()
        for i in order:
            opt.zero_grad(set_to_none=True);value,parts=compute(net,sources[i]);value.backward()
            if not np.isfinite(float(value.detach())) or not all(q.grad is not None and torch.isfinite(q.grad).all() for q in net.parameters()):raise ValueError('nonfinite training step')
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
            opt.step();values.append(float(value.detach()))
            for k,p in parts.items():part_values[k].append(float(p.detach()))
        row=dict(epoch=epoch,optimizer_steps=len(order),mean_fit_loss=sum(values)/len(values),parts={k:sum(v)/len(v) for k,v in part_values.items()})
        metrics.append(row); print(json.dumps(row),flush=True)
    # Keep exact provenance and no held results. An inspectable CPU state_dict only.
    args.output_dir.mkdir(parents=True,exist_ok=False)
    weight=args.output_dir/'fit.pt'
    state={k:v.detach().cpu() for k,v in net.state_dict().items()}
    torch.save(dict(state=state,manifest_sha256=MANIFEST,encoder_sha256=EXPECTED,pilot=args.pilot,classes=CLASSES,seed=2702,epochs=args.epochs,exploratory_freeze_sha256=freeze_sha),weight)
    report=dict(status='fit-only pilot, not eligible for held evaluation or release' if args.pilot else 'exploratory full fit; no held evaluation or release',exploratory_freeze_sha256=freeze_sha,manifest_sha256=MANIFEST,encoder_sha256=EXPECTED,weights_sha256=digest(weight),weights_bytes=weight.stat().st_size,parameters=sum(p.numel() for p in net.parameters()),wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,counts=counts,metrics=metrics,source_cache_ids=[dict(clip=m['clip'],source_sha256=m['source_sha256'],cache_sha256=m['cache_sha256']) for m,_,_ in sources])
    (args.output_dir/'fit-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('metrics','source_cache_ids')}),flush=True)
if __name__=='__main__':main()
