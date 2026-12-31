"""V22 scaled closed-vocab action classification/localization; teacher-region fit only, actual proposals at dev."""
import pathlib,json,hashlib,collections,time,numpy as np
from sklearn.linear_model import LogisticRegression
R=pathlib.Path(__file__).parent;V=R.parent/'camx2-cctv-action'
plan=json.loads((R/'action-plan.json').read_text());state=json.loads((R/'action-state.json').read_text());assert {r['clip'] for r in state}=={r['clip'] for r in plan['sources']}
old=json.loads((V/'action-state.json').read_text());assert not ({r['clip'] for r in old}&{r['clip'] for r in state})
data=[]
for root,sources in [(V,old),(R,state)]:
 for s in sources:
  f=root/'indices'/(s['clip']+'.npz')
  assert hashlib.sha256(f.read_bytes()).hexdigest()==s['index_sha256']
  with np.load(f,allow_pickle=False) as z:
   assert str(z['model_sha256'])=='6125b36e2485eeb5cc1fd6206cf5e5d70235593fbc84610d1dce97fe3aa9c2ac'
   if s['role'].startswith('new-dev'):assert len(z['teacher_vec'])==0 and s['geometry_sha256'] is None
   elif root==R:assert s['date'] not in plan['reserved_dates'] and s['camera'] not in plan['reserved_cameras']
   data.append(dict(id=s['clip'],group=s['date']+'/'+s['camera'],role=s['role'],events=s['events'],g=z['global_vec'].astype(np.float32),p=z['proposal_vec'].astype(np.float32),mask=z['proposal_mask'],tv=z['teacher_vec'].astype(np.float32),tl=z['teacher_labels'],tw=z['teacher_window'],rows=json.loads(z['metadata'].item())))
fit=[r for r in data if r['role'].startswith('fit')];dev=[r for r in data if r['role'].startswith('new-dev')];assert len(fit)==6+len(state) and len(dev)==3
labels=collections.defaultdict(set)
for x in fit:
 for r in x['rows']:
  for q in r['labels']:labels[q].add(x['group'])
supported=sorted(['person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right'])
assert all(len(labels[q])>=2 for q in supported)
def opposite(q):
 for a,b in [('opens','closes'),('enters','exits'),('picks_up','puts_down'),('turns_left','turns_right'),('starts','stops')]:
  if a in q:return q.replace(a,b)
  if b in q:return q.replace(b,a)
 return None
def samples(s,q,kind):
 vec=[];y=[];w=[];opp=opposite(q);empty=not bool(s['events'])
 for i,r in enumerate(s['rows']):
  present=q in r['labels'];hard=opp is not None and opp in r['labels'] and not present
  if kind=='global':
   vec.append(s['g'][i]);y.append(int(present));w.append(1. if present or empty else .75 if hard else .15)
  else:
   for j in range(2):
    if not s['mask'][i,j]:continue
    match=q in r['proposal_labels'][j];vec.append(s['p'][i,j]);y.append(int(match));w.append(1. if match or empty else .75 if hard else .1 if present else .15)
 if kind=='teacher':
  for j,l in enumerate(s['tl']):
   if l==q:vec.append(s['tv'][j]);y.append(1);w.append(1.)
 if not vec:return None
 x=np.asarray(vec);y=np.asarray(y);w=np.asarray(w,float)
 # Each source has bounded weight regardless of duration. Positive/negative totals are balanced across source groups.
 if np.any(y==1):w[y==1]/=w[y==1].sum()
 if np.any(y==0):w[y==0]/=max(1.,w[y==0].sum()/ (1. if empty else .5))
 return x,y,w
def train(rows,q,kind):
 arr=[samples(s,q,kind) for s in rows];arr=[a for a in arr if a is not None];x=np.concatenate([a[0] for a in arr]);y=np.concatenate([a[1] for a in arr]);w=np.concatenate([a[2] for a in arr])
 if y.sum()<3 or len(set(y))<2:return None
 mu=np.average(x,axis=0,weights=w);sd=np.maximum(np.sqrt(np.average((x-mu)**2,axis=0,weights=w)),1e-4);m=LogisticRegression(C=.025,max_iter=1000,random_state=21).fit((x-mu)/sd,y,sample_weight=w*len(rows)*20/w.sum())
 return lambda v:m.predict_proba((v-mu)/sd)[:,1]
def score(s,h,k):
 if k=='global':return h(s['g'])
 mask=s['mask'];p=np.zeros(mask.shape,float)
 if mask.any():p[mask]=h(s['p'][mask])
 return p.max(1)
def summary(p):return np.asarray([p.max(),np.quantile(p,.95),np.quantile(p,.75),p.mean(),p.std(),np.mean(p>=.5),p.max()-np.median(p)])
methods={}
for k in ['global','proposal','teacher']:
 xx=[];yy=[];models={}
 for q in supported:
  h=train(fit,q,k)
  if h is None:continue
  models[q]=h
  for s in fit:
   positive=any(e['label']==q for e in s['events']);empty=not bool(s['events'])
   if not positive and not empty:continue
   f=train([r for r in fit if r['group']!=s['group']],q,k)
   if f is not None:xx.append(summary(score(s,f,k)));yy.append(int(positive))
 if len(set(yy))<2:raise ValueError('not enough OOF calibration classes '+k)
 x=np.asarray(xx);mu=x.mean(0);sd=np.maximum(x.std(0),1e-5);gate=LogisticRegression(C=.1,class_weight='balanced',random_state=21).fit((x-mu)/sd,yy)
 methods[k]=dict(models=models,mu=mu,sd=sd,gate=gate,oof=len(yy))
def best_span(rows,p):
 i=int(p.argmax());a=b=i
 if p[i]<.5:return None
 while a>0 and p[a-1]>=.5:a-=1
 while b<len(p)-1 and p[b+1]>=.5:b+=1
 return [float(rows[a]['span'][0]),float(rows[b]['span'][1])]
def iou(a,b):
 if a is None:return 0.
 return max(0,min(a[1],b[1])-max(a[0],b[0]))/max(1e-8,max(a[1],b[1])-min(a[0],b[0]))
out=[];unsupported=[]
for s in dev:
 observed=sorted({e['label'] for e in s['events']});empty=not bool(observed)
 for q in observed:
  if q not in supported:unsupported.append(dict(clip=s['id'],action=q))
 for q in supported if empty else [q for q in observed if q in supported]:
  gt=[e['span'] for e in s['events'] if e['label']==q];r=dict(clip=s['id'],action=q,expected=gt,provider_empty_contrast=empty)
  for k,m in methods.items():
   h=m['models'].get(q)
   if h is None:r[k]=dict(supported=False,point_hit=False,ungated_iou=0.,candidate=False);continue
   p=score(s,h,k);i=int(p.argmax());span=best_span(s['rows'],p);point=float(np.mean(s['rows'][i]['span']));prob=float(m['gate'].predict_proba((summary(p)[None]-m['mu'])/m['sd'])[0,1]);r[k]=dict(supported=True,point=point,point_hit=any(a<=point<=b for a,b in gt),segment=span,ungated_iou=max([iou(span,b) for b in gt] or [0.]),presence_probability=prob,candidate=span is not None and prob>=.8)
  out.append(r)
pos=[r for r in out if r['expected']];neg=[r for r in out if r['provider_empty_contrast']];metrics={}
for k,m in methods.items():
 metrics[k]=dict(trained_classes=sorted(m['models']),oof_gate_rows=m['oof'],positive_queries=len(pos),positive_top1_points=sum(r[k]['point_hit'] for r in pos),ungated_iou50=sum(r[k]['ungated_iou']>=.5 for r in pos),gated_iou50=sum(r[k]['ungated_iou']>=.5 and r[k]['candidate'] for r in pos),positive_candidates=sum(r[k]['candidate'] for r in pos),provider_empty_queries=len(neg),provider_empty_candidates=sum(r[k]['candidate'] for r in neg))
result=dict(status='V22 fit-scale development comparison against unchanged V21 dev; seen during prior development, same facility; closed six action classes only; never official test',fit_source_count=len(fit),dev_source_count=len(dev),plan_sha256=hashlib.sha256((R/'action-plan.json').read_bytes()).hexdigest(),eligible_action_classes=supported,actual_fit_camera_day_support={q:len(labels[q]) for q in sorted(labels)},unsupported_queries=unsupported,thresholds=dict(saliency=.5,presence=.8),metrics=metrics,per_query=out,note='All inference on actual proposals with no dev annotation boxes. Teacher features from fit geometry only. Unsupported actions explicitly abstain; no broad open-vocab claim. Provider-empty contrasts weak, not certified absence; no threshold shopping.')
(R/'action-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='per_query'},indent=2))
