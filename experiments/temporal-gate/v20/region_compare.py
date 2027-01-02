"""Iterative V19 inner development only: hard temporal contrasts and OOF presence, scene vs ROI."""
import pathlib,json,time,hashlib,collections,numpy as np
from sklearn.linear_model import LogisticRegression
from tokenizers import Tokenizer
import clip_index as c
R=pathlib.Path(__file__).parent;plan=json.loads((R/'region-plan.json').read_text());state=json.loads((R/'region-state.json').read_text());assert {r['clip'] for r in state}=={r['clip'] for r in plan['sources']}
enc=c.model('text_model_quantized.onnx',c.TEXT_SHA);tok=Tokenizer.from_file(str(c.ROOT/'models'/'tokenizer.json'));tok.enable_truncation(max_length=77);tok.enable_padding(length=77,pad_id=49407,pad_token='<|endoftext|>');tc={}
def textvec(q):
 if q not in tc:
  t=tok.encode(q.replace('_',' '));f={'input_ids':np.array([t.ids],np.int64),'attention_mask':np.array([t.attention_mask],np.int64)};tc[q]=c.get_embedding(enc,'text',{i.name:f[i.name] for i in enc.get_inputs()})[0]
 return tc[q]
def temporal(s):
 # fixed offsets, clip-relative normalization and directional contrast; no annotation input.
 lo=np.r_[s[0],s[:-1]];hi=np.r_[s[1:],s[-1]];local=np.stack([np.r_[s[0],lo[:-1]],lo,s,hi,np.r_[hi[1:],s[-1]]],axis=1)
 return np.column_stack([s,(s-np.median(s))/(np.std(s)+1e-5),local.mean(1),local.max(1),local.std(1),s-lo,hi-s])
def data(s):
 id=s['clip']
 with np.load(R/'indices'/(id+'.npz'),allow_pickle=False) as d:
  assert str(d['encoder_sha256'])==c.VISION_SHA and str(d['preprocessing'])=='CCTV-local-nanodet-motion-640-v1'
  pts=d['source_pts'];g=c.normalize(d['vec']);r=d['region_vec'].astype(np.float32);mask=d['region_mask'];signals=d['motion_signals'];rnorm=np.linalg.norm(r,axis=-1,keepdims=True);r=np.divide(r,rnorm,out=np.zeros_like(r),where=rnorm>1e-6);classes=d['region_class'];conf=d['region_conf']
 groups={}
 for e in s['provider_events']:
  lo=max(e['pts_zero_based'][0],e['pts_one_based'][0]);hi=min(e['pts_zero_based'][1],e['pts_one_based'][1]);outer=[min(e['pts_zero_based'][0],e['pts_one_based'][0]),max(e['pts_zero_based'][1],e['pts_one_based'][1])]
  groups.setdefault(e['activity'],[]).append((lo,hi,*outer))
 return dict(id=id,role=s['role'],pts=pts,g=g,r=r,mask=mask,motion=signals,classes=classes,conf=conf,groups=groups)
src=[data(s) for s in state];fit=[s for s in src if s['role'].startswith('fit')];dev=[s for s in src if s['role']=='inner-dev-reprocess'];assert len(fit)==len(dev)==5
fit_labels=sorted({q for s in fit for q in s['groups']});dev_labels=sorted({q for s in dev for q in s['groups']})
def build(s,q):
 pts=s['pts'];gt=s['groups'].get(q,[]);v=textvec(q);global_score=s['g']@v;ro=s['r']@v;ro=np.where(s['mask'],ro,-1.);best=ro.max(1);best=np.where(s['mask'].any(1),best,0.);mean=(np.where(s['mask'],ro,0).sum(1)/np.maximum(1,s['mask'].sum(1)))
 det_mask=s['mask']&(s['classes']>=0);mot_mask=s['mask']&(s['classes']<0)
 det_score=np.where(det_mask,ro,-1.).max(1);mot_score=np.where(mot_mask,ro,-1.).max(1)
 scene=temporal(global_score);motion=s['motion'];local=np.column_stack([scene,temporal(best),mean,s['mask'].sum(1),s['mask'].any(1),s['conf'].max(1),motion,temporal(motion[:,0])[:,[1,2,4,5,6]]])
 pos=np.zeros(len(pts),bool);uncertain=np.zeros(len(pts),bool)
 for lo,hi,a,b in gt:pos|=(pts>=lo)&(pts<=hi);uncertain|=(pts>=a-2)&(pts<=b+2)
 # Hard temporal contrast limited to mutually directional pairs already positively annotated.
 pairs=[('opens','closes'),('enters','exits'),('picks_up','puts_down'),('starts','stops'),('turns_left','turns_right')]
 hard=np.zeros(len(pts),bool)
 for a,b in pairs:
  opposite=q.replace(a,b) if a in q else q.replace(b,a) if b in q else None
  if opposite and opposite in s['groups']:
   for lo,hi,_,_ in s['groups'][opposite]:hard|=(pts>=lo)&(pts<=hi)
 hard&=~uncertain
 neg=~uncertain & ~hard;empty=not bool(s['groups'])
 weight=np.zeros(len(pts));weight[pos]=1/max(1,pos.sum());weight[hard]=.75/max(1,hard.sum());weight[neg]=(1. if empty else .25)/max(1,neg.sum())
 return dict(id=s['id'],q=q,pts=pts,expected=[r[:2] for r in gt if r[1]>r[0]],raw=global_score,region=np.where(s['mask'].any(1),best,-1.),detector=det_score,motion_roi=mot_score,scene=scene,local=local,y=pos.astype(int),w=weight,hard=int(hard.sum()),empty=empty)
fitrows=[build(s,q) for s in fit for q in (sorted(s['groups']) if s['groups'] else fit_labels)]
devrows=[build(s,q) for s in dev for q in (sorted(s['groups']) if s['groups'] else dev_labels)]
# If a sub-frame positive has no sampled evidence, omit from frame supervision, but keep as positive query for evaluation.
def head(rows,k):
 rows=[r for r in rows if r['empty'] or np.any(r['y'])];x=np.concatenate([r[k] for r in rows]);y=np.concatenate([r['y'] for r in rows]);w=np.concatenate([r['w'] for r in rows]);assert len(set(y))==2
 mu=np.average(x,weights=w,axis=0);sd=np.sqrt(np.average((x-mu)**2,weights=w,axis=0));sd=np.maximum(sd,1e-5);m=LogisticRegression(C=.5,max_iter=1000,random_state=19).fit((x-mu)/sd,y,sample_weight=w*len(y)/w.sum())
 return lambda x:m.predict_proba((x-mu)/sd)[:,1]
def qfeatures(p):
 return [float(p.max()),float(np.quantile(p,.95)),float(np.quantile(p,.75)),float(p.mean()),float(p.std()),float(np.mean(p>=.5)),float(p.max()-np.median(p))]
def presence(rows,kind):
 # OOF by complete source clip. Two provider-empty training contrasts retained as weak negatives.
 xx=[];yy=[]
 for id in sorted({r['id'] for r in rows}):
  h=head([r for r in rows if r['id']!=id],kind)
  for r in rows:
   if r['id']==id and (r['expected'] or r['empty']):
    xx.append(qfeatures(h(r[kind])));yy.append(int(bool(r['expected'])))
 x=np.asarray(xx);mu=x.mean(0);sd=np.maximum(x.std(0),1e-5);m=LogisticRegression(C=.1,class_weight='balanced',random_state=19).fit((x-mu)/sd,yy)
 return lambda p:float(m.predict_proba((np.asarray(qfeatures(p))[None]-mu)/sd)[0,1]),len(yy)
def bestseg(pts,p):
 i=int(p.argmax());a=b=i
 if p[i]<.5:return None
 while a>0 and p[a-1]>=.5 and pts[a]-pts[a-1]<=.8:a-=1
 while b<len(p)-1 and p[b+1]>=.5 and pts[b+1]-pts[b]<=.8:b+=1
 return [float(pts[a]),float(pts[b]+.5)]
def iou(a,b):
 if a is None:return 0.
 return max(0,min(a[1],b[1])-max(a[0],b[0]))/max(1e-8,max(a[1],b[1])-min(a[0],b[0]))
models={}
for k in ['scene','local']:
 gate,n=presence(fitrows,k);models[k]=(head(fitrows,k),gate,n)
out=[]
for r in devrows:
 gt=r['expected'];pts=r['pts'];row=dict(clip=r['id'],query=r['q'],expected=gt,provider_empty_contrast=r['empty'])
 for k in ['raw','region','detector','motion_roi']:
  score=r[k];valid=bool(np.max(score)>-1.);t=float(pts[np.argmax(score)]) if valid else None;row[k]=dict(top_pts=t,point_hit=valid and any(a<=t<=b for a,b in gt))
 for k,(h,g,_) in models.items():
  p=h(r[k]);top=float(pts[p.argmax()]);span=bestseg(pts,p);gate=g(p);row[k]=dict(top_pts=top,point_hit=any(a<=top<=b for a,b in gt),segment=span,gate_probability=gate,candidate=span is not None and gate>=.8,iou=max([iou(span,b) for b in gt] or [0]))
 out.append(row)
p=[r for r in out if r['expected']];n=[r for r in out if r['provider_empty_contrast']];metrics={}
for k in ['raw','region','detector','motion_roi','scene','local']:
 metrics[k]=dict(positive_top1_point_hits=sum(r[k]['point_hit'] for r in p),positive_queries=len(p))
 if k in models:metrics[k].update(ungated_iou50=sum(r[k]['iou']>=.5 for r in p),gated_iou50=sum(r[k]['iou']>=.5 and r[k]['candidate'] for r in p),positive_candidates=sum(r[k]['candidate'] for r in p),provider_empty_candidates=sum(r[k]['candidate'] for r in n),provider_empty_queries=len(n),oof_gate_rows=models[k][2])
result=dict(status='iterative inner development comparison only; no official holdout or external challenge',plan_sha256=hashlib.sha256((R/'region-plan.json').read_bytes()).hexdigest(),fit_clips=len(fit),dev_clips=len(dev),fit_queries=len(fitrows),fit_positives=sum(int(r['y'].sum()) for r in fitrows),hard_directional_contrast_rows=sum(r['hard'] for r in fitrows),metrics=metrics,per_query=out,thresholds={'saliency':.5,'presence':.8},note='Matched same source and PTS across scene and ROI. OOF calibration by clip with provider-empty weak negatives, directional contrasting annotated actions where present. Same facility/actor pool; prior dev used for iterative comparison, not unbiased final accuracy. No identity and no production weights.')
(R/'region-comparison-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='per_query'},indent=2))
