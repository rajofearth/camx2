"""Exact CLIP comparison on the sealed V10 rows. Fit calibration on train only."""
import argparse,pathlib,json,time
import numpy as np
import temporal_gate as t,clip_index as c
from sklearn.linear_model import LogisticRegression
PAIR_SHA='d2d61c8557c1d5769ac67526b0328457a2503a225ab65e29fbf3e902b38ba918'
def main():
    ap=argparse.ArgumentParser()
    for k in ('pairs','old','new','out'):ap.add_argument(k,type=pathlib.Path)
    a=ap.parse_args()
    if c.sha(a.pairs)!=PAIR_SHA:raise ValueError('sealed protocol')
    x=json.load(a.pairs.open());enc=t.TextEncoder();res=[]
    start=time.monotonic()
    for r in x['rows']:
        idx=a.new/(r['file']+'.npz')
        if not idx.exists():idx=a.old/(r['file']+'.npz')
        with np.load(idx,allow_pickle=False) as z:
            if str(z['video_sha256'])!=r['source_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('index provenance')
            i=[np.where(z['pts']==q)[0].item() for q in r['pts']]
            vec=c.normalize(z['vec'][i])
        score=[float((vec@enc(r[q])).mean()) for q in ('positive','negative')]
        res.append(dict(**r,score_positive=score[0],score_negative=score[1]))
    tr=[r for r in res if r['split']=='development_train']
    xx=np.array([[r['score_positive']] for r in tr]+[[r['score_negative']] for r in tr]);y=[1]*len(tr)+[0]*len(tr)
    lr=LogisticRegression(C=1).fit(xx,y)
    result={}
    for split in ['development_train','heldout_development']:
        r=[z for z in res if z['split']==split]
        pos=np.array([z['score_positive'] for z in r]);neg=np.array([z['score_negative'] for z in r])
        scores=lr.predict_proba(np.r_[pos,neg][:,None])[:,1]
        result[split]=dict(pairs=len(r),pair_consistency=int((pos>neg).sum()),pos_correct=int((scores[:len(r)]>=.5).sum()),neg_correct=int((scores[len(r):]<.5).sum()))
    out=dict(protocol_sha256=c.sha(a.pairs),model='CLIP fixed4 embeddings, mean cosine across 4 real frames',classifier='one feature logistic trained only on development_train C1 fixed .5',coef=lr.coef_.tolist(),intercept=lr.intercept_.tolist(),metrics=result,wall_s=time.monotonic()-start,rows=res)
    a.out.write_text(json.dumps(out,indent=2)+'\n');print(result)
if __name__=='__main__':main()
