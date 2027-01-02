"""Nested calibration only, with March9 and original held excluded from scoring."""
import argparse,collections,json,pathlib,time,resource
import numpy as np
import torch
from cache_encoder import digest
from train_fit import verified_sources,WORK,R,CLASSES
from freeze_nested import freeze_nested,nested
from dev_objective import event_balance
from dev_run import train
from model import CachedMultiScale
from eval_primitives import SUPPORTED,covered_truth,summarize_queries
from nested_decoder import proposals,THRESHOLDS,CAPS

def distribution(x):
    a=np.asarray(x,dtype=float)
    return dict(n=len(a),median=float(np.median(a)),p10=float(np.quantile(a,.1)),p90=float(np.quantile(a,.9))) if len(a) else dict(n=0)
def predict(arm,cal,output,freeze_sha,review):
    obj=torch.load(output/f'{arm}.pt',map_location='cpu',weights_only=True);assert obj['freeze_sha256']==freeze_sha
    model=CachedMultiScale();model.load_state_dict(obj['state'],strict=True);model.eval()
    records=[];wall=0.;audit={c:collections.defaultdict(list) for c in SUPPORTED}
    for m,a,t in cal:
        pts=a['anchor_pts'];valid=a['valid'];g=pts[valid]
        st=time.monotonic()
        with torch.inference_mode():
            out=model(torch.from_numpy(a['maps'].astype(np.float32))[None],torch.from_numpy(valid)[None],torch.from_numpy(pts)[None])
            assert all(torch.isfinite(v).all() for v in out.values())
        wall+=time.monotonic()-st
        p=out['presence'].sigmoid().numpy()[0];sp=out['span'].numpy()[0];on=out['onset'].sigmoid().numpy()[0];off=out['offset'].sigmoid().numpy()[0]
        rr=review.get(m['clip'],[])
        for c in SUPPORTED:
            k=CLASSES.index(c);gt,unknown=covered_truth([e['span'] for e in m['events'] if e['label']==c],pts,valid)
            # Additional reviewed windows are calibration-only evidence, not training labels; require full local context.
            strong=np.asarray([ok and any(lo<=pt-1.99 and pt+1.99<=hi for lo,hi in rr) for pt,ok in zip(pts,valid)],bool)
            y=t['y'][k];weak=(t['weights'][k]>0)&(t['weights'][k]<1)&(y==0)&valid&~strong
            for name,mask in [('positive',(y>0)&valid),('reviewed_negative',strong&(y==0)),('weak_negative',weak),('unknown',(t['weights'][k]==0)&valid&~strong&(y==0))]:
                audit[c][name].extend(p[k,mask].tolist())
            records.append(dict(clip=m['clip'],group=m['group'],label=c,truth=gt,censored_truth=unknown,reviewed=rr,p=p[k],sp=sp[k],on=on[k],off=off[k],pts=pts,valid=valid))
    return records,wall,{c:{k:distribution(v) for k,v in rows.items()} for c,rows in audit.items()}

def grid(records,method):
    rows=[];st=time.monotonic()
    for c in SUPPORTED:
        rs=[r for r in records if r['label']==c]
        for threshold in THRESHOLDS:
            decoded=[proposals(r['p'],r['sp'],r['pts'],r['valid'],threshold,peak=method=='B-peak-boundary',on=r['on'],off=r['off']) for r in rs]
            for cap in CAPS:
                qs=[{k:r[k] for k in ('clip','group','label','truth','censored_truth','reviewed')}|dict(predictions=pred[:cap]) for r,pred in zip(rs,decoded)]
                m=summarize_queries(qs)['micro']
                rows.append(dict(method=method,label=c,threshold=threshold,cap=cap,metrics=m))
    return rows,time.monotonic()-st

def select(rows):
    selected={}
    for c in SUPPORTED:
        feasible=[]
        for r in rows:
            if r['label']!=c or r['cap']>25:continue
            m=r['metrics'];q=m['provider_label_metrics']['0.5']
            if q['recall'] is not None and q['recall']>=.25 and m['time_false_alarm_rate'] is not None and m['time_false_alarm_rate']<=.1:
                feasible.append(r)
        def key(r):
            v=r['metrics']['provider_label_metrics']['0.5'];return (v['ap'],v['recall'],-r['metrics']['candidates'],r['threshold'])
        selected[c]=max(feasible,key=key) if feasible else None
    return selected

def main():
    p=argparse.ArgumentParser();p.add_argument('--freeze-record',type=pathlib.Path,required=True);p.add_argument('--output-dir',type=pathlib.Path,required=True);a=p.parse_args()
    if a.output_dir.exists():raise ValueError('no overwrite')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    eligible,all_sources=verified_sources();f=json.loads(a.freeze_record.read_text());assert f==freeze_nested(eligible,all_sources)
    tr,cal=nested(all_sources);assert all(m['group'].startswith('2018-03-12/') for m,_,_ in cal)
    # Only new train/calibration groups remain for all model input/scoring.
    del all_sources
    bal=[];audit=collections.Counter()
    for m,arr,t in tr:
        w,n=event_balance(m,arr,t);bal.append(w);audit.update(n)
    a.output_dir.mkdir();sha=digest(a.freeze_record);review=json.loads((WORK/'reviewed-absence.json').read_text())
    new=json.loads((R/'V27B_NEW_REVIEW.json').read_text());assert new['clip'] not in review
    review[new['clip']]=[r['span'] for r in new['accepted']]
    # Both training runs complete before nested calibration predictions.
    training=[train(arm,tr,bal,a.output_dir,sha) for arm in ('A','B')]
    av,at,aa=predict('A',cal,a.output_dir,sha,review);bv,bt,ba=predict('B',cal,a.output_dir,sha,review)
    results=[];timing={}
    for method,r in [('A-NMS',av),('B-NMS',bv),('B-peak-boundary',bv)]:
        rows,secs=grid(r,method);results+=rows;timing[method]=secs
    result=dict(status='nested calibration only; no held or March9 scoring, no production promotion',freeze_sha256=sha,train_clips=len(tr),calibration_clips=len(cal),held_opened=0,march9_scored=0,assigned_event_audit=dict(audit),training=training,forward_wall_s={'A':at,'B':bt},score_distributions={'A':aa,'B':ba},grid_decode_and_score_wall_s=timing,grid=results,exploratory_feasible_profile=select(results),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (a.output_dir/'nested-report.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='grid'},allow_nan=False))
if __name__=='__main__':main()
