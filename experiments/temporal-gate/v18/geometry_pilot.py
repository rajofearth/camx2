"""V18 diverse real clips; no tuning on held-out sports/EVA. Candidate-only."""
import argparse,json,pathlib,time,resource,hashlib,collections
import numpy as np
from sklearn.linear_model import LogisticRegression
import clip_index as c
import temporal_gate as v1
import span_proposals as p
import presence_gate as g
ROOT=c.ROOT;LABEL_SHA='ab66abfe090b5f5600df21e58551aba9ec562f20224faa03c2274582c3808219'
def encode(src):
 t=time.monotonic();enc=c.model('vision_model_quantized.onnx',c.VISION_SHA);(ROOT/'indices').mkdir(exist_ok=True);stats={}
 for s in src:
  start=time.monotonic();id=s['id'];visual=ROOT/'visual'/(id+'.npz');
  with np.load(visual,allow_pickle=False) as z:
   if str(z['video_sha256'])!=s['source_sha256']:raise ValueError('source mismatch')
   pts=z['pts'];native=z['source_pts'];frames=z['frames'];vec=[]
   for i in range(0,len(pts),8):vec.extend(c.get_embedding(enc,'image',{'pixel_values':np.stack([c.pixels(f) for f in frames[i:i+8]])}))
  if len(vec)!=len(pts):raise ValueError('missing actual frame')
  dst=ROOT/'indices'/(id+'.npz');np.savez_compressed(dst,pts=pts,source_pts=native,vec=np.asarray(vec,np.float16),video_sha256=s['source_sha256'],encoder_sha256=c.VISION_SHA)
  stats[id]=dict(samples=len(pts),index_bytes=dst.stat().st_size,encode_wall_s=time.monotonic()-start);print(id,stats[id],flush=True)
 return stats,time.monotonic()-t

def build(src,meta):
 rows=[];enc=v1.TextEncoder()
 for s in src:
  id=s['id'];
  with np.load(ROOT/'indices'/(id+'.npz'),allow_pickle=False) as z:
   if str(z['video_sha256'])!=s['source_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('source/model mismatch')
   pts=z['pts'];v=c.normalize(z['vec'])
  d=meta[id]['source_last_pts']-meta[id]['source_first_pts']+1e-5;props=p.proposals(pts,d);spans=props[:,2:];
  for q in s['queries']:
   x=p.feature_rows(pts,v,enc(q['text']),props,d);rows.append(dict(file=id,group=s['group'],split=s['split'],query=q,spans=spans,x=x,overlap=p.ious(spans,q['intervals']),pts=pts,props=props))
 return rows

def main():
 if c.sha(ROOT/'labels-frozen.json')!=LABEL_SHA:raise ValueError('frozen labels mismatch')
 src=json.load((ROOT/'labels-frozen.json').open())['sources'];meta={v['id']:v for v in json.load((ROOT/'decoded.json').open())};assert len({s['source_sha256'] for s in src})==6
 training=[s for s in src if s['split']=='train'];held=[s for s in src if s['split']=='heldout'];assert len(training)==4 and len(held)==2 and {s['group'] for s in training}.isdisjoint({s['group'] for s in held})
 stats,enc_s=encode(src);t=time.monotonic();rows=build(src,meta);prep=time.monotonic()-t;train=[r for r in rows if r['split']=='train'];test=[r for r in rows if r['split']=='heldout'];t=time.monotonic();oof={}
 for family in sorted({r['group'] for r in train}):
  tr=[r for r in train if r['group']!=family];va=[r for r in train if r['group']==family];m=p.fit(tr,g.COLS)
  for r in va:oof[g.key(r)]=g.query_features(r,m)
 assert len(oof)==len(train)
 gate=g.headfit(train,oof);span=p.fit(train,g.COLS);raw_x=np.asarray([r['x'][:,0].max() for r in train])[:,None];raw_y=np.asarray([bool(r['query']['intervals']) for r in train],int);mu=raw_x.mean(0);sd=np.maximum(raw_x.std(0),1e-6);raw_cal=LogisticRegression(C=.1,class_weight='balanced',random_state=0).fit((raw_x-mu)/sd,raw_y);fit_s=time.monotonic()-t;t=time.monotonic();sm,ss,m=span;gm,gs,gh=gate;out=[]
 for r in test:
  gt=r['query']['intervals'];vo=m.predict_proba((r['x']-sm)/ss)[:,1];s=float(gh.predict_proba(((g.query_features(r,span)-gm)/gs)[None])[0,1]);i=int(vo.argmax());ri=int(r['x'][:,0].argmax());rp=float(raw_cal.predict_proba((np.array([[r['x'][ri,0]]])-mu)/sd)[0,1]);out.append(dict(file=r['file'],group=r['group'],query=r['query']['text'],expected=gt,raw=dict(top1=r['spans'][ri].tolist(),iou=float(r['overlap'][ri]),gate_probability=rp,candidate=rp>=.8,raw_cosine=float(r['x'][ri,0]),source_pts=r['pts'][int(r['props'][ri,0]):int(r['props'][ri,1])].tolist()),geometry=dict(top1=r['spans'][i].tolist(),iou=float(r['overlap'][i]),span_probability=float(vo[i]),gate_probability=s,candidate=s>=.8 and vo[i]>=.5,source_pts=r['pts'][int(r['props'][i,0]):int(r['props'][i,1])].tolist())))
 metrics={}
 for k in ['raw','geometry']:
  a=[r[k] for r in out if r['expected']];b=[r[k] for r in out if not r['expected']];metrics[k]=dict(positive_queries=len(a),negative_queries=len(b),always_rank_iou_ge_0_5=sum(r['iou']>=.5 for r in a),gated_iou_ge_0_5=sum(r['iou']>=.5 and r['candidate'] for r in a),gated_absent_candidates=sum(r['candidate'] for r in b),mean_top1_iou=float(np.mean([r['iou'] for r in a])))
 report=dict(status='candidate-only diverse-family pilot; no production change',label_sha=LABEL_SHA,train_groups=[r['group'] for r in training],held_groups=[r['group'] for r in held],train_queries=len(train),test_queries=len(test),train_proposals=sum(len(r['spans']) for r in train),test_proposals=sum(len(r['spans']) for r in test),thresholds={'presence':.8,'span':.5},encode_wall_s=enc_s,encode_per_source=stats,query_prep_s=prep,fit_s=fit_s,heldout_score_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,metrics=metrics,per_query=out,note='Single-source per domain, 4 train 2 held; manual labels approx ±1s, sampled scene absence not exhaustive. No V15/V16 challenge use. Tiny learned geometry heads, no foundation fine-tune. Frozen raw CLIP + V9b architecture, only training data changed; no threshold shopping.')
 (ROOT/'geometry-pilot-results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='per_query'},indent=2),flush=True)
if __name__=='__main__':main()
