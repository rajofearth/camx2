"""Read-only fixed-score diagnostic of completed V28 expanded fit calibration.

No training, threshold/architecture changes, March9 or original held access.
"""
import argparse,json,pathlib,statistics,collections,math
import numpy as np,torch
from v28_fit import Head,load_sources,x_input
from v28_expand import registered_freeze
from eval_primitives import SUPPORTED,covered_truth,iou,reviewed_false_alarm
from nested_decoder import proposals
from cache_encoder import digest
EXPECTED_FREEZE='ae19cf8cd3c2fc9d5884a7c53622739a4b1c6c2a51b79914a8e15e73bbcca796'
EXPECTED={'old':'bfe9b7e35ea83608e3ffef6e92a8745600f49681e680d5942152be59d8a5f0c1','fresh':'4589e0de6c501071305a6d623418c1ce8e7882b45d73e86c1d409ca15bc4c5fc'}
def dist(x):
    return dict(n=len(x),median=float(np.median(x)),p10=float(np.quantile(x,.1)),p90=float(np.quantile(x,.9))) if len(x) else dict(n=0)
def main():
    p=argparse.ArgumentParser();p.add_argument('--cache',type=pathlib.Path,required=True);p.add_argument('--weights',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    assert not a.output.exists() and digest(a.weights/'freeze.json')==EXPECTED_FREEZE
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    train,cal=load_sources(a.cache,registered_freeze())
    for xs,key in [(train,'train'),(cal,'calibration')]:
        f=json.loads((a.weights/'freeze.json').read_text())[key]
        assert [{k:r[k] for k in ('clip','group','source_sha256','old_cache_sha256','new_cache_sha256')} for r in xs]==f
    result={}
    for arm in EXPECTED:
        weight=a.weights/f'{arm}.pt';assert digest(weight)==EXPECTED[arm]
        o=torch.load(weight,weights_only=True,map_location='cpu');assert o['freeze_sha256']==EXPECTED_FREEZE
        model=Head(cal[0][arm].shape[1]);model.load_state_dict(o['state']);model.eval();stats=(o['norm_mean'].numpy(),o['norm_std'].numpy())
        record={c:[] for c in SUPPORTED};scores={c:collections.defaultdict(list) for c in SUPPORTED}
        for r in cal:
            x,v=x_input(r,arm,stats)
            with torch.inference_mode():out=model(x,v)
            p=out['presence'].sigmoid().numpy()[0];span=out['span'].numpy()[0];ids=np.flatnonzero(r['valid']);pts=r['pts'];valid=r['valid'];first,last=pts[ids[0]],pts[ids[-1]]
            for j,c in enumerate(SUPPORTED):
                gt,unknown=covered_truth([e['span'] for e in r['events'] if e['label']==c],pts,valid)
                pred=proposals(p[j],span[j],pts,valid,.65)[:25]
                raw=[]
                for i in ids:
                    if p[j,i]<.65:continue
                    l,h=span[j,i];t=pts[i];raw.append((float(p[j,i]),[max(float(first),float(t-math.expm1(min(l,12)))),min(float(last),float(t+math.expm1(min(h,12))))]))
                raw.sort(key=lambda x:-x[0]);raw_overlaps=[max((iou(q,g) for g in gt),default=0.) for _,q in raw]
                overlaps=[max((iou(q['span'],g) for g in gt),default=0.) for q in pred]
                top=pred[0] if pred else None;match_idx=next((i for i,x in enumerate(overlaps) if x>=.5),None);raw_rank=next((i for i,x in enumerate(raw_overlaps) if x>=.5),None)
                target=r['targets'];y=target['y'][j];w=target['weights'][j]
                strong=np.asarray([ok and any(lo<=t-1.99 and t+1.99<=hi for lo,hi in r['review']) for t,ok in zip(pts,valid)],bool)&(y==0)
                masks={'positive':(y>0)&valid,'reviewed_negative':strong,'weak_negative':(w>0)&(w<1)&(y==0)&valid&~strong,'unknown':(w==0)&valid&~strong&(y==0)}
                for k,mask in masks.items():scores[c][k].extend(p[j,mask].tolist())
                audit=reviewed_false_alarm(pred,r['review']);bad_best=max((iou(top['span'],g) for g in gt),default=0.) if top else 0.
                match_best=max(gt,key=lambda g:iou(top['span'],g)) if gt and top else None
                record[c].append(dict(clip=r['clip'],group=r['group'],truth=len(gt),top_iou=bad_best,raw_oracle_iou=max(raw_overlaps,default=0.),capped_oracle_iou=max(overlaps,default=0.),first_match_rank=(match_idx+1 if match_idx is not None else None),raw_first_match_rank=(raw_rank+1 if raw_rank is not None else None),raw_candidate_count=len(raw),candidate_count=len(pred),top_score=top['score'] if top else None,rank_gap_to_match=top['score']-pred[match_idx]['score'] if match_idx is not None else None,top_start_error_s=top['span'][0]-match_best[0] if match_best else None,top_end_error_s=top['span'][1]-match_best[1] if match_best else None,top_duration_s=top['span'][1]-top['span'][0] if top else None,matched_truth_duration_s=match_best[1]-match_best[0] if match_best else None,reviewed_absence=audit,reviewed_anchor_count=int(strong.sum()),reviewed_anchor_score=dist(p[j,strong])))
        summaries={}
        for c,rows in record.items():
            pos=[q for q in rows if q['truth']]
            summaries[c]=dict(positive_queries=len(pos),top_hit=sum(q['top_iou']>=.5 for q in pos),raw_oracle=sum(q['raw_oracle_iou']>=.5 for q in pos),capped_oracle=sum(q['capped_oracle_iou']>=.5 for q in pos),no_candidate=sum(q['candidate_count']==0 for q in pos),rank_gap=dist([q['rank_gap_to_match'] for q in pos if q['rank_gap_to_match'] is not None]),first_match_rank=dist([q['first_match_rank'] for q in pos if q['first_match_rank'] is not None]),absolute_onset_error=dist([abs(q['top_start_error_s']) for q in pos if q['top_start_error_s'] is not None]),absolute_offset_error=dist([abs(q['top_end_error_s']) for q in pos if q['top_end_error_s'] is not None]),scores={k:dist(v) for k,v in scores[c].items()},reviewed_false_alarm_sources=[q for q in rows if q['reviewed_absence']['false_alarm_seconds']>0])
        result[arm]=dict(summaries=summaries,records=record)
    out=dict(status='read-only fixed expanded calibration diagnosis; not tuning or new evidence',freeze_sha256=EXPECTED_FREEZE,threshold=.65,nms=.5,cap25=25,held_opened=0,march9_scored=0,arms=result)
    a.output.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v['summaries'] for k,v in result.items()},indent=2))
if __name__=='__main__':main()
