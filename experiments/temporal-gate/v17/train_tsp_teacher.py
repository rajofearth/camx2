"""Offline publisher-feature temporal action teacher. Not a CLIP model or app backend.
No PTS invented: use native frame IDs, documented nonoverlapping 32-frame support.
Perception train only, source+exact action-signature group split; actors unknown.
"""
import argparse,io,zipfile,json,pathlib,hashlib,time,resource,collections
import numpy as np
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import balanced_accuracy_score
import clip_index as clip
BAN={'Other','Holding something in a state','Moving object(s) around'}

def signature(rec):return ','.join(map(str,sorted({a['label_id'] for a in rec['action_localisation']})))
def support(i):return (32*i,32*(i+1)-1)
def extract(rec,arr):
    m=rec['metadata'];n=m['num_frames'];
    if m['split']!='train' or n/m['frame_rate']<30 or arr.shape!=(n//32,512) or not np.isfinite(arr).all():return None
    v=clip.normalize(arr);out=[]
    for i in range(len(v)):
        lo,hi=support(i); strong=set();weak=set()
        for a in rec['action_localisation']:
            if a['label'] in BAN:continue
            s,e=a['frame_ids'];ov=max(0,min(e,hi)-max(s,lo)+1)
            if ov>0:weak.add(a['label_id'])
            if ov>=16:strong.add(a['label_id'])
        if len(strong)!=1 or len(weak)!=1:continue
        prev=v[max(0,i-1)];nxt=v[min(len(v)-1,i+1)];delta=nxt-prev
        fs=np.stack([v[i],(prev+nxt)/2,delta])
        out.append((i,next(iter(strong)),fs))
    return out

def main():
    p=argparse.ArgumentParser()
    for x in ['root','old','out']:p.add_argument(x,type=pathlib.Path)
    a=p.parse_args();root=a.root;t=time.monotonic();plan=json.load((root/'plan.json').open());excluded={x['id'] for x in plan['selected']};old=json.load(a.old.open());excluded.update(pathlib.Path(x['file']).stem for x in old['sources']);
    with zipfile.ZipFile(root.parent/'train_actions.zip') as z:d=json.loads(z.read(z.namelist()[0]));
    names={a['label_id']:a['label'] for rec in d.values() for a in rec['action_localisation']}
    all_rows=[];sources=[];reject=collections.Counter()
    with zipfile.ZipFile(root/'train_tsp.zip') as z:
        archive={pathlib.PurePosixPath(x).stem:x for x in z.namelist() if x.endswith('.npy')}
        if set(archive)!=set(d):raise ValueError('feature and annotation source IDs differ')
        for id,rec in sorted(d.items()):
            m=rec['metadata']
            if id in excluded:reject['excluded_prior_or_CLIP_plan']+=1;continue
            if m['num_frames']/m['frame_rate']<30:reject['shorter_30s']+=1;continue
            arr=np.load(io.BytesIO(z.read(archive[id])),allow_pickle=False);rows=extract(rec,arr)
            if not rows:reject['no_eligible_unambiguous_features_or_shape']+=1;continue
            sig=signature(rec);spl='held' if int(hashlib.sha256(('v17-tsp-teacher-frozen:'+sig).encode()).hexdigest()[:8],16)%5==0 else 'train'
            sources.append(dict(id=id,group_proxy=sig,split=spl,num_frames=m['num_frames'],feature_shape=list(arr.shape),annotated_examples=len(rows),duration_s=m['num_frames']/m['frame_rate']))
            for i,label,fs in rows:all_rows.append((id,spl,i,label,fs))
    if {s['group_proxy'] for s in sources if s['split']=='train'}&{s['group_proxy'] for s in sources if s['split']=='held'}:raise ValueError('signature leakage')
    train=[x for x in all_rows if x[1]=='train'];held=[x for x in all_rows if x[1]=='held'];y=np.asarray([r[3] for r in train]);yh=np.asarray([r[3] for r in held]);classes=set(y);known=np.asarray([v in classes for v in yh]);
    # No heldout tuning. Fixed 20 passes, class balancing inverse sqrt and
    # equal-source weighting to limit duplicated windows dominating fit.
    cc=collections.Counter(y);sc=collections.Counter(x[0] for x in train);weights=np.asarray([1/(np.sqrt(cc[x[3]])*sc[x[0]]) for x in train]);weights/=weights.mean()
    def features(rows,mode):
        fs=np.stack([x[4] for x in rows]);
        if mode=='center':fs[:,1]=fs[:,0];fs[:,2]=0
        if mode=='shuffled':
            rng=np.random.default_rng(32017);fs[:,2]*=rng.choice([-1.,1.],size=(len(fs),1))
        return fs.reshape(len(fs),-1)
    prep=time.monotonic()-t;preds={};results={};models={}
    for mode in ['center','ordered','shuffled']:
        tr=features(train,mode);va=features(held,mode);m=SGDClassifier(loss='log_loss',alpha=.001,random_state=2026,max_iter=20,tol=None,average=True);t=time.monotonic();m.fit(tr,y,sample_weight=weights);fit=time.monotonic()-t;t=time.monotonic();pred=m.predict(va);inf=time.monotonic()-t
        per=collections.defaultdict(list)
        for r,prediction in zip(held,pred):per[r[0]].append(int(r[3]==prediction))
        results[mode]=dict(fit_s=fit,held_s=inf,top1_correct=int(np.sum(pred==yh)),total=len(yh),macro_source_accuracy=float(np.mean([np.mean(z) for z in per.values()])),balanced_accuracy_known_classes=float(balanced_accuracy_score(yh[known],pred[known])),known_labels=int(known.sum()),class_count=len(classes))
        preds[mode]=pred.tolist();models[mode]=m
    # Save only local research teacher coefficients; not to git. Exact model
    # serialized numeric arrays, no third-party pickle/code.
    m=models['ordered'];np.savez_compressed(root/'tsp-teacher-local.npz',coef=m.coef_.astype(np.float32),intercept=m.intercept_.astype(np.float32),classes=m.classes_)
    maj=cc.most_common(1)[0][0];report=dict(status='publisher_feature_offline_teacher_development_only',archive_sha=clip.sha(root/'train_tsp.zip'),annotation_sha=clip.sha(root.parent/'train_actions.zip'),excluded=sorted(excluded),excluded_reasons=reject,feature_temporal_support='32 original frame IDs; no exact video PTS supplied; not compatible with CLIP',source_count=len(sources),split_counts={s:sum(r['split']==s for r in sources) for s in ['train','held']},group_proxy_counts={s:len({r['group_proxy'] for r in sources if r['split']==s}) for s in ['train','held']},train_windows=len(train),held_windows=len(held),class_names=names,majority_correct=int(np.sum(yh==maj)),prep_s=prep,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,results=results,sources=sources,held_predictions=[dict(id=x[0],frame_window=support(x[2]),label=int(x[3]),**{k:int(v[i]) for k,v in preds.items()}) for i,x in enumerate(held)],note='Source IDs and exact annotation-label signatures disjoint; actor/session/script identity not exposed. Action classification on unambiguous publisher-labeled feature windows, not arbitrary natural-language localization, teacher distillation, or absence. No V15/V16 challenge read.')
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['class_names','excluded','sources','held_predictions']},indent=2),flush=True)
if __name__=='__main__':main()
