"""Train-only query-conditioned CCTV temporal head. No heldout access and no model promotion."""
import pathlib,json,numpy as np,time
from tokenizers import Tokenizer
import clip_index as c
R=pathlib.Path(__file__).parent; rng=np.random.default_rng(19)
assert len(json.loads((R/'state.json').read_text()))==4 and len(json.loads((R/'otw-state.json').read_text()))==4
enc=c.model('text_model_quantized.onnx',c.TEXT_SHA)
tok=Tokenizer.from_file(str(c.ROOT/'models'/'tokenizer.json'));tok.enable_truncation(max_length=77);tok.enable_padding(length=77,pad_id=49407,pad_token='<|endoftext|>')
def textvec(q):
 t=tok.encode(q);feeds={'input_ids':np.array([t.ids],np.int64),'attention_mask':np.array([t.attention_mask],np.int64)}
 return c.get_embedding(enc,'text',{i.name:feeds[i.name] for i in enc.get_inputs()})[0]
def features(v,s):
 out=[]
 for i in range(len(s)):
  lo=max(0,i-2);hi=min(len(s),i+3);wide=s[max(0,i-4):min(len(s),i+5)];local=s[lo:hi]
  out.append([s[i],local.mean(),local.max(),local.std(),wide.mean(),wide.max(),s[i]-s[lo],s[hi-1]-s[i],1-v[i]@v[lo],1-v[i]@v[hi-1]])
 return np.array(out,np.float64)
xx=[];yy=[];ww=[];counts=[];event_total=covered=0
for file,kind in [('state.json','meva'),('otw-state.json','otw')]:
 for s in json.loads((R/file).read_text()):
  assert s['split']=='train-ingestion-only'
  id=s['clip'] if kind=='meva' else 'otw-'+s['member'].rsplit('/',1)[-1].split('.')[0]
  with np.load(R/'indices'/(id+'.npz'),allow_pickle=False) as z:
   assert str(z['encoder_sha256'])==c.VISION_SHA and str(z['preprocessing'])=='CCTV-full-frame-letterbox-224-v1'
   pts=z['source_pts'];v=c.normalize(z['vec'])
  events=s['provider_events'] if kind=='meva' else s['events'];groups={}
  for e in events:
   # MEVA ambiguous one-based vs zero-based origin: use overlap of both candidate ranges for positives;
   # expanded boundary region excluded from negatives.
   if kind=='meva': lo=max(e['pts_zero_based'][0],e['pts_one_based'][0]);hi=min(e['pts_zero_based'][1],e['pts_one_based'][1]);outer=[min(e['pts_zero_based'][0],e['pts_one_based'][0]),max(e['pts_zero_based'][1],e['pts_one_based'][1])]
   else:lo,hi=e['source_pts'];outer=[lo,hi]
   event_total+=1;covered+=bool(np.any((pts>=lo)&(pts<=hi)))
   groups.setdefault(e['activity'],[]).append((lo,hi,*outer))
  for q,intervals in groups.items():
   pos=np.zeros(len(pts),bool);uncertain=np.zeros(len(pts),bool)
   for lo,hi,a,b in intervals:pos|=(pts>=lo)&(pts<=hi);uncertain|=(pts>=a-2)&(pts<=b+2)
   neg=~uncertain
   if not pos.any() or not neg.any():continue
   sscore=v@textvec(q.replace('_',' '));x=features(v,sscore);sel=pos|neg;xx.append(x[sel]);yy.append(pos[sel].astype(float))
   # Absence outside observed interval is weak supervision only, not a certified negative.
   w=np.where(pos[sel],1/max(1,pos.sum()),.25/max(1,neg.sum()));ww.append(w)
   counts.append(dict(source=id,query=q,positives=int(pos.sum()),weak_temporal_contrasts=int(neg.sum())))
X=np.concatenate(xx);Y=np.concatenate(yy);W=np.concatenate(ww);W/=W.sum()
def train(indices):
 x=X[:,indices];mu=x.mean(0);sd=np.maximum(x.std(0),1e-8);x=(x-mu)/sd;rg=np.random.default_rng(19);a=rg.normal(0,.15,(x.shape[1],16));b=np.zeros(16);o=rg.normal(0,.15,16);bias=0.
 def forward():
  h=np.tanh(x@a+b);z=h@o+bias
  return h,1/(1+np.exp(-np.clip(z,-30,30)))
 def loss(p):return float(-(W*(Y*np.log(p+1e-9)+(1-Y)*np.log(1-p+1e-9))).sum())
 init=loss(forward()[1]);t=time.monotonic()
 for step in range(200):
  h,p=forward();d=W*(p-Y);g_o=h.T@d;g_b=d.sum();dh=d[:,None]*o[None,:]*(1-h*h);g_a=x.T@dh;g_h=dh.sum(0);lr=.15;a-=lr*g_a;b-=lr*g_h;o-=lr*g_o;bias-=lr*g_b
 return dict(parameters=int(a.size+b.size+o.size+1),initial_weighted_train_bce=init,final_weighted_train_bce=loss(forward()[1]),fit_wall_s=time.monotonic()-t)
result=dict(status='optimization smoke only, not accuracy or validation; no test data accessed',source_clips=8,annotated_event_count=event_total,events_containing_at_least_one_2Hz_sample=covered,queries=counts,total_rows=len(Y),positive_rows=int(Y.sum()),weak_temporal_contrast_rows=int((1-Y).sum()),center_only=train([0]),temporal_shared=train(list(range(10))),note='No identity, no deployed weights. Trained only on current-eight sources; absence outside annotations is weak training contrast; no cross-family label merging; annotation completeness not assumed. No sealed MEVA or prior V15/V16 challenge accessed.')
(R/'training-smoke.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='queries'},indent=2))
