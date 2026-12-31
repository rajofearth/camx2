"""V17 bounded CLIP adaptation: publisher action events + reviewed scene absences.
All Perception Test sources train-only; dataset-family-disjoint external dev
pairs are observations, not hyperparameter selection. No challenge reads.
"""
import argparse,pathlib,json,time,hashlib,resource,collections
import numpy as np
from sklearn.linear_model import LogisticRegression
import clip_index as c
import temporal_gate as v1
BAN={'Other','Holding something in a state','Moving object(s) around'}
RIDGE_LAMBDA=2.0;RESIDUAL_WEIGHT=.5

def feature(v):
    v=c.normalize(v);n=len(v)
    if n<2:raise ValueError('needs ≥2 actual frame timestamps')
    return c.normalize(np.r_[v.mean(0),v[(n+1)//2:].mean(0)-v[:n//2].mean(0)])
def wording(e):
    objects=[x.replace('-', ' ') for x in e['objects'] if x not in {'person','hand','left-hand','right-hand'}]
    return e['label']+(' involving '+', '.join(objects) if objects else '')
def overlap(a,b):return max(0,min(a[1],b[1])-max(a[0],b[0]))
def samples(pts,span):
    ids=np.flatnonzero((pts>=span[0])&(pts<=span[1]));
    if len(ids)>4:ids=ids[np.linspace(0,len(ids)-1,4).round().astype(int)]
    return ids

def fit(rows):
    # Learned linear alignment on ordered visual summary; negative temporal
    # labels have only interval-level contrast, no unsupported absence claim.
    x=np.stack([r['x'] for r in rows]);y=np.stack([r['target'] for r in rows]);
    coef=np.linalg.solve(x.T@x+RIDGE_LAMBDA*np.eye(x.shape[1]),x.T@y)
    return coef

def score(vec,q,w):
    raw=c.normalize(vec).mean(0)@q.T
    pred=feature(vec)@w
    norm=np.linalg.norm(pred)
    if norm<=1e-8:return raw,raw
    adapted=c.normalize(pred)@q.T
    return raw,(1-RESIDUAL_WEIGHT)*raw+RESIDUAL_WEIGHT*adapted

def loadidx(p,sha):
    with np.load(p,allow_pickle=False) as z:
        if str(z['video_sha256'])!=sha or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('indexed source/model mismatch')
        return z['pts'],c.normalize(z['vec'])

def prepare(ingest,obj,review,root,num,enc):
    rows=[];schema=[];cache={}
    def q(s):
        if s not in cache:cache[s]=enc(s)
        return cache[s]
    # Freeze one longest eligible interval per distinct action-wording. Max
    # five windows per source; deterministic by label diversity, then duration.
    for s in ingest['sources'][:num]:
        id=s['id'];p,v=loadidx(root/'indices'/(id+'.mp4.npz'),s['indexed_sha256']);events=obj['records'][id]['events'];good=[]
        for e in events:
            j=samples(p,e['span']);
            if e['label'] in BAN or e['span'][1]-e['span'][0]<1 or len(j)<2 or not e['objects']:continue
            good.append((e,j))
        chosen=[];labels=set()
        for e,j in sorted(good,key=lambda r:(-len(r[1]),-(r[0]['span'][1]-r[0]['span'][0]),r[0]['id'])):
            if e['label'] in labels:continue
            chosen.append((e,j));labels.add(e['label'])
            if len(chosen)==5:break
        absents=review.get(id,{}).get('absent',[])
        for i,(e,j) in enumerate(chosen):
            # A same-source, different action non-overlapping any interval of
            # its class is weak temporal contrast, NOT a true absence label.
            alts=[a for a,_ in good if a['label']!=e['label'] and all(overlap(e['span'],z['span'])==0 for z in events if z['label']==a['label'])]
            if not alts:continue
            neg=max(alts,key=lambda a:(len(set(a['objects'])&set(e['objects'])),len(a['objects']),-a['id']))
            pos=wording(e);negative=wording(neg);target=q(pos)-q(negative)
            absent=absents[i%len(absents)] if absents else None
            if absent:target=.7*target+.3*(q(pos)-q(absent))
            if np.linalg.norm(target)<=1e-8:continue
            meta=dict(source=id,source_sha=s['source_sha256'],index_sha=s['indexed_sha256'],event_id=e['id'],interval=e['span'],pts=p[j].tolist(),positive=pos,temporal_contrast=negative,contrast_publisher_interval=neg['span'],reviewed_absent=absent,review_scope='sampled visible scene, not exhaustive absence' if absent else None)
            rows.append(dict(x=feature(v[j]),target=c.normalize(target),vec=v[j],q=np.stack([q(pos),q(absent)]) if absent else None,meta=meta));schema.append(meta)
    return rows,schema

def external(protocol,old,new,enc,w):
    rows=[]
    for r in protocol['rows']:
        if r['group'].startswith('perception-'):continue
        filename=r['file']+'.npz';p,v=loadidx(new/filename if (new/filename).exists() else old/filename,r['source_sha256']);j=np.asarray([np.where(p==t)[0].item() for t in r['pts']]);q=np.stack([enc(r['positive']),enc(r['negative'])]);raw,adapted=score(v[j],q,w);rows.append(dict(group=r['group'],file=r['file'],positive=r['positive'],negative=r['negative'],pts=r['pts'],raw=raw.tolist(),adapted=adapted.tolist()))
    return rows

def summarize(rows):
    return {k:dict(pairs=len(rows),ranking_correct=sum(r[k][0]>r[k][1] for r in rows),mean_margin=float(np.mean([r[k][0]-r[k][1] for r in rows]))) for k in ['raw','adapted']}

def main():
    a=argparse.ArgumentParser();
    for k in ('root','protocol','out'):a.add_argument(k,type=pathlib.Path)
    a.add_argument('--count',type=int,required=True);x=a.parse_args();t=time.monotonic();root=x.root
    obj=json.load((root/'object-annotations.json').open());ing=json.load((root/'ingest.json').open());review=json.load((root/'review.json').open());prot=json.load(x.protocol.open());enc=v1.TextEncoder()
    if len(ing['sources'])<x.count:raise ValueError('stage not ready')
    rows,schema=prepare(ing,obj,review,root,x.count,enc);prep=time.monotonic()-t
    t=time.monotonic();w=fit(rows);fit_s=time.monotonic()-t
    # Stage is measured without choosing thresholds or selecting the best stage.
    old=c.ROOT/'indices'/'fixed4';new=c.ROOT/'marlin-lab'/'dense';external_rows=external(prot,old,new,enc,w)
    report=dict(status='development_only_cross_dataset_known_window_pair_ranking',requested_sources=x.count,actual_sources=len({r['source'] for r in schema}),train_pairs=len(rows),reviewed_absence_pairs=sum(r['reviewed_absent'] is not None for r in schema),train_action_types=len({r['positive'] for r in schema}),training_family='Perception Test only; actor/session metadata absent',evaluation_family_groups=sorted({r['group'] for r in external_rows}),ridge_lambda=RIDGE_LAMBDA,residual_weight=RESIDUAL_WEIGHT,prep_seconds=prep,fit_seconds=fit_s,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,protocol_sha256=c.sha(x.protocol),external=summarize(external_rows),training_schema=schema,external_rows=external_rows,note='No claim of whole-video absence, localization, or model promotion. External dev pairs reused from prior research, untouched challenge not read.')
    x.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['training_schema','external_rows']},indent=2),flush=True)
if __name__=='__main__':main()
