"""V22 scaled closed-vocab action classification/localization; teacher-region fit only, actual proposals at dev."""
import pathlib,json,hashlib,collections,time,numpy as np
from sklearn.linear_model import LogisticRegression
R=pathlib.Path(__file__).parent;V=R.parent/'camx2-cctv-action'
plan=json.loads((R/'action-plan.json').read_text());state=json.loads((R/'action-state.json').read_text());assert {r['clip'] for r in state}=={r['clip'] for r in plan['sources']}
old=json.loads((V/'action-state.json').read_text());assert not ({r['clip'] for r in old}&{r['clip'] for r in state})
data=[]
for root,sources in [(V,old),(R,state)]:
 for s in sources:
  if not s['role'].startswith('fit'):continue
  f=root/'indices'/(s['clip']+'.npz')
  assert hashlib.sha256(f.read_bytes()).hexdigest()==s['index_sha256']
  with np.load(f,allow_pickle=False) as z:
   assert str(z['model_sha256'])=='6125b36e2485eeb5cc1fd6206cf5e5d70235593fbc84610d1dce97fe3aa9c2ac'
   if s['role'].startswith('new-dev'):assert len(z['teacher_vec'])==0 and s['geometry_sha256'] is None
   elif root==R:assert s['date'] not in plan['reserved_dates'] and s['camera'] not in plan['reserved_cameras']
   data.append(dict(id=s['clip'],group=s['date']+'/'+s['camera'],role=s['role'],events=s['events'],g=z['global_vec'].astype(np.float32),p=z['proposal_vec'].astype(np.float32),mask=z['proposal_mask'],tv=z['teacher_vec'].astype(np.float32),tl=z['teacher_labels'],tw=z['teacher_window'],rows=json.loads(z['metadata'].item())))
fit=[r for r in data if r['role'].startswith('fit')];dev=[r for r in data if r['role'].startswith('new-dev')];assert len(fit)==6+len(state) and not dev
labels=collections.defaultdict(set)
for x in fit:
 for r in x['rows']:
  for q in r['labels']:labels[q].add(x['group'])
supported=sorted(['person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right'])
assert all(len(labels[q])>=2 for q in supported)
# V24: no identity linkage, local adjacent motion-embedding alignment only.
import argparse
ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['ordered','orderless'],required=True);args=ap.parse_args()
mode=args.mode
def augment(x,w,spans):
 x=np.asarray(x,dtype=np.float32);w=np.asarray(w,int)
 if not len(x): return np.zeros((0,1442),np.float32),dict(n=0,prev=0,next=0,both=0)
 norms=np.linalg.norm(x,axis=1,keepdims=True);unit=x/np.maximum(norms,1e-8)
 by=collections.defaultdict(list)
 for i,j in enumerate(w):by[int(j)].append(i)
 prev=np.full(len(x),-1,int);nex=prev.copy()
 for j,a in by.items():
  b=by.get(j+1)
  if b is None:continue
  gap=spans[j+1][0]-spans[j][0]
  if not .75<=gap<=1.25:continue
  sim=unit[a]@unit[b].T
  best_b=np.argmax(sim,axis=1);best_a=np.argmax(sim,axis=0)
  for k,l in enumerate(best_b):
   if best_a[l]==k and sim[k,l]>=.75:
    nex[a[k]]=b[l];prev[b[l]]=a[k]
 before=x.copy();after=x.copy();has_p=prev>=0;has_n=nex>=0
 before[has_p]=x[prev[has_p]];after[has_n]=x[nex[has_n]]
 delta=after-before;avg=(before+after)*.5-x
 if mode=='orderless':
  delta=np.abs(delta)
  flags=np.stack([has_p|has_n,has_p&has_n],axis=1)
 else:flags=np.stack([has_p,has_n],axis=1)
 v=np.concatenate([x,delta,avg,flags.astype(np.float32)],axis=1)
 assert np.isfinite(v).all() and len(v)==len(x)
 return v,dict(n=len(x),prev=int(has_p.sum()),next=int(has_n.sum()),both=int((has_p&has_n).sum()))
linkstats={}
for s in fit:
 spans=[r['span'] for r in s['rows']]
 ti,s1=augment(s['tv'],s['tw'],spans);s['tv']=ti
 where=np.argwhere(s['mask']);ps=s['p'][s['mask']]
 pv,s2=augment(ps,where[:,0],spans);pp=np.zeros((*s['mask'].shape,1442),np.float32);pp[s['mask']]=pv;s['p']=pp
 linkstats[s['id']]=dict(teacher=s1,actual=s2)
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
   elif opp is not None and l==opp and q not in s['rows'][int(s['tw'][j])]['labels']:
    vec.append(s['tv'][j]);y.append(0);w.append(1.)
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

from sklearn.metrics import average_precision_score,roc_auc_score
import time
rows=[];t=time.monotonic()
for q in supported:
 for group in sorted({s['group'] for s in fit}):
  tr=[s for s in fit if s['group']!=group];held=[s for s in fit if s['group']==group];h=train(tr,q,'teacher');hg=train(tr,q,'global')
  if h is None or hg is None:continue
  for s in held:
   truth=np.array([q in r['labels'] for r in s['rows']],bool);other=np.array([bool(r['labels']) and not truth[i] for i,r in enumerate(s['rows'])]);covered=np.zeros(len(truth),bool);covered[s['tw']]=True
   if truth.sum()==0 or (other&covered).sum()==0:continue
   actual=score(s,h,'teacher');global_scores=score(s,hg,'global');oracle=np.zeros(len(truth),float)
   np.maximum.at(oracle,s['tw'],h(s['tv']))
   # Same evaluable windows for representation-only comparison, including actual proposal misses.
   keep=covered&(truth|other)
   if len(set(truth[keep]))<2:continue
   weakneg=other&covered;hard=np.array([opposite(q) in r['labels'] and not truth[i] for i,r in enumerate(s['rows'])])&covered
   teacher_pos=(s['tl']==q);teacher_neg=np.array([l!=q and not truth[w] for l,w in zip(s['tl'],s['tw'])],bool)
   teacher_hard=np.array([l==opposite(q) and not truth[w] for l,w in zip(s['tl'],s['tw'])],bool)
   reg_score=h(s['tv']);rr=dict(clip=s['id'],camera_day=group,action=q,positive_windows=int((truth&keep).sum()),other_labeled_windows=int(weakneg.sum()),opposite_windows=int(hard.sum()),oracle_regions_positive=int(teacher_pos.sum()),oracle_regions_other=int(teacher_neg.sum()),oracle_regions_opposite=int(teacher_hard.sum()))
   for k,score_vec in [('actual',actual),('oracle_all_teacher_regions',oracle),('global',global_scores)]:
    rr[k]=dict(ap=float(average_precision_score(truth[keep],score_vec[keep])),auc=float(roc_auc_score(truth[keep],score_vec[keep])),point_hit=bool(truth[np.argmax(np.where(keep,score_vec,-1.))]))
   for key,neg in [('weak_other_region',teacher_neg),('opposite_region',teacher_hard)]:
    m=teacher_pos|neg
    rr[key]=float(roc_auc_score(teacher_pos[m],reg_score[m])) if teacher_pos.any() and neg.any() else None
   rows.append(rr)
out=dict(status='V24 adjacent motion-feature continuity, ordered vs orderless fit-only diagnostic; camera/day groups held out within fit, no V21 dev loaded. Oracle sees all annotated action regions solely for diagnostic, never inference; other-labelled weak negative not certified absence. Window AP on matched GT-region-covered windows only, not full source retrieval.',classes=supported,mode=mode,linkstats=linkstats,rows=rows,wall_s=time.monotonic()-t)
for k in ['actual','oracle_all_teacher_regions','global']:
 out[k]={m:float(np.mean([r[k][m] for r in rows])) for m in ['ap','auc','point_hit']}
for k in ['weak_other_region','opposite_region']:
 a=[r[k] for r in rows if r[k] is not None];out[k]=dict(mean_auc=float(np.mean(a)) if a else None,queries=len(a))
out['coverage']=dict(queries=len(rows),positive_windows=sum(r['positive_windows'] for r in rows),other_labeled_windows=sum(r['other_labeled_windows'] for r in rows),opposite_windows=sum(r['opposite_windows'] for r in rows))
(R/('v24-'+mode+'-results.json')).write_text(json.dumps(out,indent=2)+chr(10));print(json.dumps({k:v for k,v in out.items() if k!='rows'},indent=2))
