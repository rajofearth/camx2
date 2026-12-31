"""Full-video candidate ranking for frozen V17; train-only OOF proxy-group calibration.
Same proposals as V9; no verified presence/output, no V15 challenge access.
"""
import argparse,collections,json,pathlib,time,resource
import numpy as np
from sklearn.linear_model import LogisticRegression
import clip_index as c
import temporal_gate as v1
from span_proposals import proposals,ious
from train_scaled import prepare,fit,loadidx,RESIDUAL_WEIGHT

def feats(v,p):
    # All actual source samples, equal-split order feature; per-proposal
    # normalized mean and signed difference. One-sample windows are raw only.
    v=c.normalize(v);prefix=np.vstack([np.zeros((1,v.shape[1]),np.float32),np.cumsum(v,axis=0)]);i=p[:,0].astype(int);j=p[:,1].astype(int);n=j-i;mid=i+n//2;mid2=j-n//2;mean=(prefix[j]-prefix[i])/n[:,None];delta=(prefix[j]-prefix[mid2])/np.maximum(1,n//2)[:,None]-(prefix[mid]-prefix[i])/np.maximum(1,n//2)[:,None];return mean,c.normalize(np.c_[mean,delta]),n

def project(desc,w):
    y=desc@w;norm=np.linalg.norm(y,axis=1);return y/np.maximum(norm[:,None],1e-8),norm

def scores(mean,adapted,n,norm,qs):
    raw=mean@qs.T;mix=(1-RESIDUAL_WEIGHT)*raw+RESIDUAL_WEIGHT*(adapted@qs.T);mix[(n<2)|(norm<=1e-8)]=raw[(n<2)|(norm<=1e-8)];return raw,mix

def fit_cal(x,y):
    x=np.asarray(x).reshape(-1,1);y=np.asarray(y);mu=x.mean(0);sd=np.maximum(x.std(0),1e-8);m=LogisticRegression(C=1,random_state=2026).fit((x-mu)/sd,y);return mu,sd,m

def prob(x,head):mu,sd,m=head;return float(m.predict_proba((np.asarray([[x]])-mu)/sd)[0,1])

def main():
    a=argparse.ArgumentParser()
    for k in ['root','manifest','protocol','out']:a.add_argument(k,type=pathlib.Path)
    a.add_argument('--count',type=int,required=True);a.add_argument('--scene-grouping',type=pathlib.Path);x=a.parse_args();t=time.monotonic();r=x.root;obj=json.load((r/'object-annotations.json').open());ing=json.load((r/'ingest.json').open());review=json.load((r/'review.json').open());enc=v1.TextEncoder();rows,schema=prepare(ing,obj,review,r,x.count,enc)
    if len({m['source'] for m in schema})<x.count-2:raise ValueError('too few training sources')
    if any(m['reviewed_absent'] is None for m in schema):raise ValueError('all train windows require actual sampled scene review')
    source={s['id']:s for s in ing['sources'][:x.count]};group={s:'|'.join(sorted({e['label'] for e in obj['records'][s]['events']})) for s in source};
    if x.scene_grouping:
        scenes=json.load(x.scene_grouping.open()); roots={k:k for k in source}
        def find(k):
            while roots[k]!=k:k=roots[k]
            return k
        for a in source:
            if a not in scenes:raise ValueError('unreviewed scene grouping')
            for b in source:
                if group[a]==group[b] or scenes[a]==scenes[b]:roots[find(a)]=find(b)
        group={k:find(k) for k in source}
    gset=sorted({group[m['source']] for m in schema});oof={'raw':[],'adapted':[]};labels=[]
    for g in gset:
        tr=[row for row in rows if group[row['meta']['source']]!=g];held=[row for row in rows if group[row['meta']['source']]==g];w=fit(tr)
        for id in sorted({row['meta']['source'] for row in held}):
            qrows=[row for row in held if row['meta']['source']==id];p,v=loadidx(r/'indices'/(id+'.mp4.npz'),source[id]['indexed_sha256']);props=proposals(p,source[id]['actual_duration']);mean,desc,n=feats(v,props);z,norm=project(desc,w);q=np.concatenate([row['q'] for row in qrows]);raw,mix=scores(mean,z,n,norm,q);oof['raw'].extend(raw.max(0).tolist());oof['adapted'].extend(mix.max(0).tolist());labels.extend([1,0]*len(qrows))
    cal={k:fit_cal(v,labels) for k,v in oof.items()};w=fit(rows);fit_s=time.monotonic()-t;old=c.ROOT/'indices'/'fixed4';new=c.ROOT/'marlin-lab'/'dense';manifest=json.load(x.manifest.open());result=[];t=time.monotonic()
    for s in manifest['sources']:
        if s['group'].startswith('perception-'):continue
        f=s['file']+'.npz';idx=new/f if (new/f).exists() else old/f;p,v=loadidx(idx,s['indexed_sha256']);
        with np.load(idx,allow_pickle=False) as z:duration=float(z['duration'])
        pr=proposals(p,duration);mean,desc,n=feats(v,pr);z,norm=project(desc,w);q=np.stack([enc(q['text']) for q in s['queries']]);raw,mix=scores(mean,z,n,norm,q)
        for j,qr in enumerate(s['queries']):
            item=dict(group=s['group'],file=s['file'],query=qr['text'],expected=qr['intervals'],results={})
            gt=qr['intervals'];oracle=ious(pr[:,2:],gt)
            for k,ss in [('raw',raw[:,j]),('adapted',mix[:,j])]:
                i=int(ss.argmax());p1=prob(ss[i],cal[k]);item['results'][k]=dict(top1=pr[i,2:].tolist(),source_pts=p[int(pr[i,0]):int(pr[i,1])].tolist(),score=float(ss[i]),best_iou=float(oracle[i]),presence_candidate_score=p1,candidate_abstained=p1<.8)
            result.append(item)
    metrics={}
    for k in ('raw','adapted'):
        pos=[v['results'][k] for v in result if v['expected']];neg=[v['results'][k] for v in result if not v['expected']];metrics[k]=dict(positive_queries=len(pos),negative_queries=len(neg),always_rank_positive_iou_ge_0_5=sum(r['best_iou']>=.5 for r in pos),gated_positive_iou_ge_0_5=sum(r['best_iou']>=.5 and not r['candidate_abstained'] for r in pos),gated_absent_candidates=sum(not r['candidate_abstained'] for r in neg),mean_top1_iou=float(np.mean([r['best_iou'] for r in pos])))
    out=dict(status='candidate_only_external_development_full_video_localization',sources=x.count,train_pairs=len(rows),proxy_calibration_groups=len(gset),proxy_calibration_note='conservative scene-family and exact label signature union; actor/session unknown' if x.scene_grouping else 'exact action label signature; actor/session unknown',oof_count=len(labels),threshold=.8,fit_cal_s=fit_s,external_wall_s=time.monotonic()-t,manifest_sha=c.sha(x.manifest),protocol_sha=c.sha(x.protocol),results=metrics,rows=result,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,note='Known external development groups reused, no heldout challenge access. Presence score based on sampled scene review; candidate status is never verified.')
    x.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='rows'},indent=2),flush=True)
if __name__=='__main__':main()
