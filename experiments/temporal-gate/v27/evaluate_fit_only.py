"""Regression of frozen scoring pipeline on exact studied fit caches only.
Not independent accuracy or authorization for held acquisition.
"""
from __future__ import annotations
import argparse,json,pathlib,time,resource
import numpy as np
import torch
from cache_encoder import digest,EXPECTED
from train_fit import MANIFEST,WORK,CLASSES,verified_sources
from fit_freeze import make_freeze
from model import CachedMultiScale
from eval_primitives import SUPPORTED,candidates,covered_truth,summarize_queries

def main():
    p=argparse.ArgumentParser();p.add_argument('--weight',type=pathlib.Path,required=True);p.add_argument('--freeze-record',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('refusing overwrite')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    eligible,sources=verified_sources();freeze=json.loads(a.freeze_record.read_text())
    if freeze!=make_freeze(eligible,sources):raise ValueError('freeze mismatch')
    weight=torch.load(a.weight,map_location='cpu',weights_only=True)
    if weight['pilot'] or weight['manifest_sha256']!=MANIFEST or weight['encoder_sha256']!=EXPECTED or weight['exploratory_freeze_sha256']!=digest(a.freeze_record):
        raise ValueError('weight freeze mismatch')
    net=CachedMultiScale();net.load_state_dict(weight['state'],strict=True);net.eval()
    reviewed=json.loads((WORK/'reviewed-absence.json').read_text());queries=[];timing=[]
    for m,arr,_ in sources:
        pts=arr['anchor_pts'];valid=arr['valid'];good=pts[valid]
        if not len(good):raise ValueError('empty actual observations')
        t=time.monotonic()
        with torch.inference_mode():
            out=net(torch.from_numpy(arr['maps'].astype(np.float32))[None],torch.from_numpy(valid)[None],torch.from_numpy(pts)[None])
            if any(not torch.isfinite(v).all() for v in out.values()):raise ValueError('nonfinite network output')
            scores=out['presence'].sigmoid().numpy()[0];spans=out['span'].numpy()[0]
        timing.append(time.monotonic()-t)
        for c in SUPPORTED:
            k=CLASSES.index(c);pred=candidates(scores[k],spans[k],pts,valid,float(good[0]),float(good[-1]))
            gt,unknown=covered_truth([e['span'] for e in m['events'] if e['label']==c],pts,valid)
            queries.append(dict(clip=m['clip'],group=m['group'],label=c,truth=gt,censored_truth=unknown,predictions=pred,reviewed=reviewed.get(m['clip'],[])))
    assert len(queries)==192
    s=summarize_queries(queries)
    g={group:summarize_queries([q for q in queries if q['group']==group])['micro'] for group in sorted({q['group'] for q in queries})}
    result=dict(status='fit-only evaluator integration regression; not independent accuracy',freeze_sha256=digest(a.freeze_record),weight_sha256=digest(a.weight),evaluator_sha256=digest(pathlib.Path(__file__)),primitives_sha256=digest(pathlib.Path(__file__).with_name('eval_primitives.py')),fit_sources=len(sources),query_count=len(queries),held_opened=0,forward_wall_s=sum(timing),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,metrics=s,group_metrics=g)
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='group_metrics'},allow_nan=False))
if __name__=='__main__':main()
