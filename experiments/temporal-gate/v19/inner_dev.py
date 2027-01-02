"""Frozen inner dev comparison; never read official sealed MEVA or external challenge."""
import pathlib,json,time,numpy as np,collections,hashlib
from tokenizers import Tokenizer
import clip_index as c
R=pathlib.Path(__file__).parent;freeze=json.loads((R/'inner-dev-frozen.json').read_text());devset=set(freeze['dev_clip_ids']);rng=np.random.default_rng(19)
enc=c.model('text_model_quantized.onnx',c.TEXT_SHA);tok=Tokenizer.from_file(str(c.ROOT/'models'/'tokenizer.json'));tok.enable_truncation(max_length=77);tok.enable_padding(length=77,pad_id=49407,pad_token='<|endoftext|>');cache={}
def textvec(q):
 if q not in cache:
  t=tok.encode(q.replace('_',' '));feeds={'input_ids':np.array([t.ids],np.int64),'attention_mask':np.array([t.attention_mask],np.int64)}
  cache[q]=c.get_embedding(enc,'text',{i.name:feeds[i.name] for i in enc.get_inputs()})[0]
 return cache[q]
def features(v,s):
 out=[]
 for i in range(len(s)):
  lo=max(0,i-2);hi=min(len(s),i+3);wide=s[max(0,i-4):min(len(s),i+5)];local=s[lo:hi]
  out.append([s[i],local.mean(),local.max(),local.std(),wide.mean(),wide.max(),s[i]-s[lo],s[hi-1]-s[i],1-v[i]@v[lo],1-v[i]@v[hi-1]])
 return np.array(out,np.float64)
def source_rows(s,kind):
 id=s['clip'] if kind=='meva' else 'otw-'+s['member'].rsplit('/',1)[-1].split('.')[0]
 with np.load(R/'indices'/(id+'.npz'),allow_pickle=False) as z:
  assert str(z['encoder_sha256'])==c.VISION_SHA
  pts=z['source_pts'];v=c.normalize(z['vec'])
 groups={}
 for e in s['provider_events'] if kind=='meva' else s['events']:
  if kind=='meva':lo=max(e['pts_zero_based'][0],e['pts_one_based'][0]);hi=min(e['pts_zero_based'][1],e['pts_one_based'][1]);outer=[min(e['pts_zero_based'][0],e['pts_one_based'][0]),max(e['pts_zero_based'][1],e['pts_one_based'][1])]
  else:lo,hi=e['source_pts'];outer=[lo,hi]
  groups.setdefault(e['activity'],[]).append((lo,hi,*outer))
 return id,pts,v,groups
train=[];dev=[];empty=[]
for name,kind in [('state.json','meva'),('otw-state.json','otw')]:
 for s in json.loads((R/name).read_text()):
  assert s['split']=='train-ingestion-only'
  if kind=='meva' and s['clip'] in devset:
   row=source_rows(s,kind);dev.append(row)
   if not row[-1]:empty.append(row)
  else:
   if kind=='meva':assert s['date']!=freeze['dev_date'] and s['camera'] not in freeze['dev_cameras']
   train.append(source_rows(s,kind))
assert {r[0] for r in dev}==devset,'wait until entire frozen dev split ingested'
X=[];Y=[];W=[]
for id,pts,v,groups in train:
 for q,intervals in groups.items():
  pos=np.zeros(len(pts),bool);uncertain=np.zeros(len(pts),bool)
  for lo,hi,a,b in intervals:pos|=(pts>=lo)&(pts<=hi);uncertain|=(pts>=a-2)&(pts<=b+2)
  neg=~uncertain
  if not pos.any() or not neg.any():continue
  x=features(v,v@textvec(q));sel=pos|neg;X.append(x[sel]);Y.append(pos[sel].astype(float));W.append(np.where(pos[sel],1/max(1,pos.sum()),.25/max(1,neg.sum())))
X=np.concatenate(X);Y=np.concatenate(Y);W=np.concatenate(W);W/=W.sum()
def train_model(indices):
 x=X[:,indices];mu=x.mean(0);sd=np.maximum(x.std(0),1e-8);x=(x-mu)/sd;rg=np.random.default_rng(19);a=rg.normal(0,.15,(x.shape[1],16));b=np.zeros(16);o=rg.normal(0,.15,16);bias=0.
 for step in range(200):
  h=np.tanh(x@a+b);p=1/(1+np.exp(-np.clip(h@o+bias,-30,30)));d=W*(p-Y);g_o=h.T@d;g_b=d.sum();dh=d[:,None]*o[None,:]*(1-h*h);g_a=x.T@dh;g_h=dh.sum(0);a-=.15*g_a;b-=.15*g_h;o-=.15*g_o;bias-=.15*g_b
 def score(x):
  x=(x[:,indices]-mu)/sd;return 1/(1+np.exp(-np.clip(np.tanh(x@a+b)@o+bias,-30,30)))
 return score
models={'center':train_model([0]),'temporal':train_model(list(range(10)))}
def best_segment(pts,p):
 i=int(np.argmax(p));a=b=i
 if p[i]<.5:return None
 while a>0 and p[a-1]>=.5 and pts[a]-pts[a-1]<=.8:a-=1
 while b+1<len(p) and p[b+1]>=.5 and pts[b+1]-pts[b]<=.8:b+=1
 return [float(pts[a]),float(pts[b]+.5)]
def iou(a,b):
 if a is None:return 0.
 return max(0,min(a[1],b[1])-max(a[0],b[0]))/max(1e-8,max(a[1],b[1])-min(a[0],b[0]))
out=[];queries=sorted({q for _,_,_,g in dev for q in g})
for id,pts,v,groups in dev:
 for q in sorted(groups) if groups else queries:
  gt=[r[:2] for r in groups.get(q,[]) if r[1]>r[0]];row=dict(clip=id,query=q,expected=gt,provider_empty_contrast=not bool(groups));score=v@textvec(q);x=features(v,score);rawi=int(np.argmax(score));row['raw']=dict(top_pts=float(pts[rawi]),point_hit=any(a<=pts[rawi]<=b for a,b in gt))
  for k,f in models.items():
   p=f(x);i=int(np.argmax(p));span=best_segment(pts,p);row[k]=dict(top_pts=float(pts[i]),point_hit=any(a<=pts[i]<=b for a,b in gt),top_probability=float(p[i]),candidate=span is not None,segment=span,iou=max([iou(span,g) for g in gt] or [0.]))
  out.append(row)
positive=[r for r in out if r['expected']];neg=[r for r in out if r['provider_empty_contrast']];metrics={}
for k in ['raw','center','temporal']:
 metrics[k]={'positive_top1_point_hits':sum(r[k]['point_hit'] for r in positive),'positive_queries':len(positive)}
 if k!='raw':metrics[k].update(iou50_hits=sum(r[k]['iou']>=.5 for r in positive),positive_candidates=sum(r[k]['candidate'] for r in positive),provider_empty_candidate_count=sum(r[k]['candidate'] for r in neg),provider_empty_queries=len(neg))
result=dict(status='internal development comparison only, source camera/day held from head fit; not external accuracy',freeze_sha256=hashlib.sha256((R/'inner-dev-frozen.json').read_bytes()).hexdigest(),train_clips=len(train),dev_clips=len(dev),train_rows=len(Y),train_positives=int(Y.sum()),metrics=metrics,per_query=out,note='0.5 probability threshold frozen; no threshold shopping; provider-empty contrasts are not manually certified true absence. Same facility and actor pool may overlap; official sealed partition untouched.')
(R/'inner-dev-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='per_query'},indent=2))
