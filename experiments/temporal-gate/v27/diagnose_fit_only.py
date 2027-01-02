"""Frozen fit checkpoint diagnostic; no parameter updates or held access."""
from __future__ import annotations
import argparse,collections,json,math,pathlib
import numpy as np
import torch
from cache_encoder import digest,EXPECTED
from train_fit import MANIFEST,CLASSES,verified_sources
from fit_freeze import make_freeze
from model import CachedMultiScale
from eval_primitives import SUPPORTED,candidates,covered_truth,iou,sort_key,THRESHOLD

def stats(x):
    a=np.asarray(x,dtype=np.float64)
    if not len(a):return dict(n=0)
    if not np.isfinite(a).all():raise ValueError('nonfinite diagnostics')
    return dict(n=len(a),mean=float(a.mean()),p10=float(np.quantile(a,.1)),median=float(np.median(a)),p90=float(np.quantile(a,.9)))

def main():
    p=argparse.ArgumentParser();p.add_argument('--weight',type=pathlib.Path,required=True);p.add_argument('--freeze-record',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('refusing overwrite')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    eligible,sources=verified_sources();freeze=json.loads(a.freeze_record.read_text())
    assert freeze==make_freeze(eligible,sources)
    obj=torch.load(a.weight,map_location='cpu',weights_only=True)
    assert not obj['pilot'] and obj['exploratory_freeze_sha256']==digest(a.freeze_record) and obj['encoder_sha256']==EXPECTED and obj['manifest_sha256']==MANIFEST
    net=CachedMultiScale();net.load_state_dict(obj['state'],strict=True);net.eval()
    d={c:collections.defaultdict(list) for c in SUPPORTED};counts={c:collections.Counter() for c in SUPPORTED};all_valid=0;all_grid=0
    for m,arr,t in sources:
        pts=arr['anchor_pts'];valid=arr['valid'];good=pts[valid];all_valid+=int(valid.sum());all_grid+=len(valid)
        with torch.inference_mode():
            out=net(torch.from_numpy(arr['maps'].astype(np.float32))[None],torch.from_numpy(valid)[None],torch.from_numpy(pts)[None])
        prob=out['presence'].sigmoid().numpy()[0];spans=out['span'].numpy()[0]
        for c in SUPPORTED:
            k=CLASSES.index(c);v=d[c];n=counts[c];q=prob[k]
            y=t['y'][k];w=t['weights'][k];pos=(y==1)&valid;strong=(y==0)&(w==1)&valid;weak=(y==0)&(w>0)&(w<1)&valid;unknown=(y==0)&(w==0)&valid
            for name,mask in [('positive',pos),('reviewed_negative',strong),('weak_negative',weak),('unknown',unknown)]:
                z=q[mask];v[name+'_score'].extend(z.tolist());n[name+'_anchors']+=len(z);n[name+'_score_ge_threshold']+=int((z>=THRESHOLD).sum())
                if name!='unknown':
                    target=1 if name=='positive' else 0
                    bce=-np.log(np.clip(z if target else 1-z,1e-8,1.))
                    v[name+'_bce'].extend(bce.tolist())
            gt,unobserved=covered_truth([e['span'] for e in m['events'] if e['label']==c],pts,valid)
            n['unobserved_intervals']+=len(unobserved)
            for lo,hi in gt:
                v['provider_duration_s'].append(hi-lo)
                v['provider_observed_anchors'].append(int(((good>=lo)&(good<=hi)).sum()))
            if not gt: continue
            n['positive_queries']+=1
            pred=candidates(q,spans[k],pts,valid,float(good[0]),float(good[-1]))
            # Unmodified scores and spans, same fixed threshold, before NMS;
            # oracle evidence only, never alternative output or threshold choice.
            raw=[]
            for j in np.flatnonzero(valid & (q>=THRESHOLD)):
                anchor=float(pts[j]);lo=max(float(good[0]),anchor-math.expm1(min(float(spans[k,j,0]),12)));hi=min(float(good[-1]),anchor+math.expm1(min(float(spans[k,j,1]),12)))
                if hi>lo:raw.append(dict(span=[lo,hi],score=float(q[j]),point=anchor))
            raw.sort(key=sort_key)
            def best(p):return max(iou(p['span'],g) for g in gt)
            ranks=[j+1 for j,pred_ in enumerate(raw) if best(pred_)>=.5]
            if ranks:n['oracle_raw_iou50']+=1;v['first_matched_raw_rank'].append(ranks[0])
            ranks_nms=[j+1 for j,pred_ in enumerate(pred) if best(pred_)>=.5]
            if ranks_nms:n['oracle_nms_iou50']+=1;v['first_matched_nms_rank'].append(ranks_nms[0])
            if not pred:n['no_candidate_queries']+=1;continue
            top=pred[0];v['top_score'].append(top['score']);v['top_iou'].append(best(top));n['top_iou50']+=int(best(top)>=.5)
            gt_best=max(gt,key=lambda g:iou(top['span'],g))
            v['top_span_duration_s'].append(top['span'][1]-top['span'][0]);v['top_nearest_truth_duration_s'].append(gt_best[1]-gt_best[0])
            v['top_duration_ratio'].append((top['span'][1]-top['span'][0])/(gt_best[1]-gt_best[0]))
            v['top_start_error_s'].append(abs(top['span'][0]-gt_best[0]));v['top_end_error_s'].append(abs(top['span'][1]-gt_best[1]))
            v['best_raw_iou'].append(max((best(p) for p in raw),default=0))
            if ranks_nms:v['score_margin_top_to_first_matching'].append(top['score']-pred[ranks_nms[0]-1]['score'])
    out=dict(status='fit-only diagnostic; no parameter tuning, held data or independent accuracy',weight_sha256=digest(a.weight),freeze_sha256=digest(a.freeze_record),all_grid_anchors=all_grid,valid_anchors=all_valid,valid_fraction=all_valid/all_grid,classes={c:dict(counts=dict(counts[c]),distributions={k:stats(v) for k,v in d[c].items()}) for c in SUPPORTED})
    a.output.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
