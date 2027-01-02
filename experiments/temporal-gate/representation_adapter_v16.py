"""Compare identical train-only visual-to-text adapters on CLIP vs native LFM3
projected temporal pair vectors. No teacher/free text generation, no model
weights exported; only compact measured regression diagnostics.
"""
import argparse,pathlib,json,time,resource
from collections import Counter
import numpy as np
from sklearn.linear_model import LogisticRegression
import clip_index as c
import temporal_gate as v1
from smolvlm_verifier_v10 import PAIR_SHA
def unit(v):
    return c.normalize(np.asarray(v,np.float32))
def paired_feature(pair):
    if pair.ndim!=2 or pair.shape[0]!=2:raise ValueError('two genuine paired slices')
    x=unit(pair)
    return unit(np.r_[x.mean(0),x[1]-x[0]])
def load_pairs(path,old,new,projected,expected_sha=PAIR_SHA):
    if c.sha(path)!=expected_sha:raise ValueError('sealed pair protocol')
    rows=json.load(path.open())['rows'];enc=v1.TextEncoder();rr=[]
    for i,r in enumerate(rows):
        f=r['file']+'.npz';idx=new/f if (new/f).exists() else old/f
        with np.load(idx,allow_pickle=False) as z:
            if str(z['video_sha256'])!=r['source_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('source mismatch')
            ix=[np.where(z['pts']==t)[0].item() for t in r['pts']];vec=unit(z['vec'][ix])
        lf=np.fromfile(projected/(str(i)+'.f32'),dtype=np.float32)
        if lf.size!=4096 or not np.isfinite(lf).all():raise ValueError('expected two native dim2048 chunk means')
        rr.append(dict(meta=r,clip=paired_feature(vec.reshape(2,2,-1).mean(1)),lfm=paired_feature(lf.reshape(2,2048)),q=np.stack([enc(r['positive']),enc(r['negative'])]),clip_raw=vec))
    return rr
def ridge(rows,kind):
    x=np.stack([r[kind] for r in rows]);y=unit(np.stack([r['q'][0]-r['q'][1] for r in rows]))
    # Unit vectors, fixed regularization; no hyperparameter fit on heldout.
    coef=np.linalg.solve(x@x.T+np.eye(len(x)),y)
    return x,coef
def score(r,head,kind):
    x,w=head;v=(r[kind]@x.T)@w
    return r['q']@v
def fit_calibrator(scores):
    x=np.asarray(scores,np.float32).reshape(-1,1);y=np.tile([1,0],len(scores));mean=x.mean(0);std=np.maximum(x.std(0),1e-5)
    m=LogisticRegression(C=1,random_state=0).fit((x-mean)/std,y)
    return mean,std,m
def predict_cal(scores,cal):
    mu,sd,m=cal
    return m.predict_proba((np.asarray(scores).reshape(-1,1)-mu)/sd)[:,1]
def train_and_score(train,held):
    models={};oof={kind:{} for kind in ['clip','lfm']}
    gs=sorted({r['meta']['group'] for r in train})
    for group in gs:
        tr=[r for r in train if r['meta']['group']!=group];va=[r for r in train if r['meta']['group']==group]
        for k in oof:
            m=ridge(tr,k)
            for r in va:oof[k][(r['meta']['file'],r['meta']['positive'],tuple(r['meta']['pts']))]=score(r,m,k)
    def key(r):return r['meta']['file'],r['meta']['positive'],tuple(r['meta']['pts'])
    for k in oof:
        if len(oof[k])!=len(train):raise ValueError('calibration OOF coverage')
        models[k]=(ridge(train,k),fit_calibrator([oof[k][key(r)] for r in train]))
    # Freeze equal-weight normalized-score fusion in train-only calibrated
    # probability space. No model choice or threshold selection on held-out.
    res=[]
    for r in held:
        o=dict(**r['meta'],scores={},probs={})
        for k,(head,cal) in models.items():
            s=score(r,head,k);o['scores'][k]=s.tolist();o['probs'][k]=predict_cal(s,cal).tolist()
        o['scores']['clip_raw']=(r['clip_raw']@r['q'].T).mean(0).tolist()
        o['probs']['fusion']=((np.asarray(o['probs']['clip'])+np.asarray(o['probs']['lfm']))/2).tolist()
        res.append(o)
    return res,models,oof
def metrics(rows):
    result={}
    for k in ['clip','lfm','fusion']:
        p=np.asarray([r['probs'][k] for r in rows]);result[k]=dict(pairs=len(p),pair_consistency=int((p[:,0]>p[:,1]).sum()),positive_correct=int((p[:,0]>=.5).sum()),negative_correct=int((p[:,1]<.5).sum()))
        if k in ('clip','lfm'):result[k]['uncalibrated_pair_consistency']=sum(r['scores'][k][0]>r['scores'][k][1] for r in rows)
    result['clip_raw']=dict(pairs=len(rows),pair_consistency=sum(r['scores']['clip_raw'][0]>r['scores']['clip_raw'][1] for r in rows),note='raw cosine rank only; frozen V10 includes separately fitted calibration')
    return result
def main():
    p=argparse.ArgumentParser()
    for k in ('pairs','old','new','projected','out'):p.add_argument(k,type=pathlib.Path)
    a=p.parse_args();t=time.monotonic();rows=load_pairs(a.pairs,a.old,a.new,a.projected);prep=time.monotonic()-t
    train=[r for r in rows if r['meta']['split']=='development_train'];held=[r for r in rows if r['meta']['split']=='heldout_development']
    if {r['meta']['group'] for r in train}&{r['meta']['group'] for r in held} or (len(train),len(held))!=(20,10):raise ValueError('sealed split')
    t=time.monotonic();res,models,oof=train_and_score(train,held);fit=time.monotonic()-t
    report=dict(status='development_only_supervised_representation_adapter_not_finetuned_foundation',protocol_sha256=PAIR_SHA,train_groups=len({r['meta']['group'] for r in train}),held_groups=len({r['meta']['group'] for r in held}),train_pairs=len(train),held_pairs=len(held),fixed_ridge_lambda=1.,heldout=metrics(res),feature_dims={k:len(train[0][k]) for k in ['clip','lfm']},prep_s=prep,fit_s=fit,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rows=res,calibration={k:dict(mean=float(v[1][0][0]),scale=float(v[1][1][0]),coef=float(v[1][2].coef_[0,0]),intercept=float(v[1][2].intercept_[0])) for k,v in models.items()})
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2),flush=True)
if __name__=='__main__':main()
