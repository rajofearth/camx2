"""Use verified actual sampled frames and event annotations. No raw data shipped."""
from __future__ import annotations
import json,pathlib,collections,hashlib
import numpy as np
import torch
from torch.utils.data import Dataset
R=pathlib.Path(__file__).resolve().parent
PLAN=json.loads((R/'plan.json').read_text());CLASSES=PLAN['classes'];WORK=pathlib.Path('/tmp/camx2-v26-work')
OPPOSITE={'person_closes_vehicle_door':'person_opens_vehicle_door','person_enters_scene_through_structure':'person_exits_scene_through_structure','person_enters_vehicle':'person_exits_vehicle','person_opens_vehicle_door':'person_closes_vehicle_door','vehicle_turns_right':'vehicle_turns_left'}
def source_rows(role_filter):
 out=[]
 for s in PLAN['sources']:
  if not role_filter(s):continue
  p=WORK/s['role']/s['clip']/'meta.json'
  if p.exists():
   m=json.loads(p.read_text())
   assert all(m[k]==s[k] for k in ('clip','role','date','camera','etag','size','blob'))
   for n,expected in m['cache_hashes'].items():
    with (p.parent/n).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==expected
   if s['role']=='held-new':assert m['geometry_sha256'] is None
   out.append((p.parent,m))
 return out
def allowed_negatives():
 p=WORK/'reviewed-absence.json'
 return json.loads(p.read_text()) if p.exists() else {}
def anchor_indices(pts,anchor):
 target=anchor+(np.arange(PLAN['window_samples'])-(PLAN['window_samples']-1)/2)*PLAN['frame_spacing_s']
 j=np.searchsorted(pts,target);a=np.clip(j-1,0,len(pts)-1);b=np.clip(j,0,len(pts)-1)
 q=np.where(np.abs(pts[a]-target)<=np.abs(pts[b]-target),a,b)
 if len(np.unique(q))!=len(q) or np.max(np.abs(pts[q]-target))>.24:return None
 return q
def labels(meta,anchor,review):
 events=[e for e in meta['events'] if e['span'][0]<=anchor<=e['span'][1]]
 active={e['label'] for e in events};labels=[];weights=[];offsets=[]
 half=(PLAN['window_samples']-1)*PLAN['frame_spacing_s']/2+.24
 audited=any(a<=anchor-half and anchor+half<=b for a,b in review.get(meta['clip'],[]))
 for c in CLASSES:
  e=[e for e in events if e['label']==c]
  if e:
   st,en=min([e['span'] for e in e],key=lambda t:abs((t[0]+t[1])/2-anchor))
   labels.append(1.);weights.append(1.);offsets.append([np.log1p(anchor-st),np.log1p(en-anchor)])
  else:
   labels.append(0.);offsets.append([0.,0.])
   weights.append(1. if audited else PLAN['opposite_weight'] if OPPOSITE.get(c) in active else PLAN['weak_other_weight'] if active else PLAN['weak_empty_weight'] if not meta['events'] else 0.)
 return np.asarray(labels,np.float32),np.asarray(weights,np.float32),np.asarray(offsets,np.float32),audited
class Windows(Dataset):
 def __init__(self,rows,train=False,max_anchors=0,seed=2601):
  self.anchors=[];self.sources=[];review=allowed_negatives();rng=np.random.default_rng(seed)
  for folder,meta in rows:
   pts=np.load(folder/'pts.npy',mmap_mode='r');heat=np.load(folder/'heat.npy',mmap_mode='r');frames=np.load(folder/'frames.npy',mmap_mode='r')
   assert len(pts)==len(heat)==len(frames)==meta['sampled_frames']
   source=len(self.sources);self.sources.append((meta,frames,heat));local=[]
   for t in np.arange(np.ceil(pts[0]),np.floor(pts[-1])+1,PLAN['anchor_stride_s']):
    q=anchor_indices(pts,t)
    if q is None:continue
    center=int(q[PLAN['window_samples']//2]);y,w,o,aud=labels(meta,t,review)
    if train and not w.any():continue
    # Choose observed center-near frame for spatial annotation; no interpolation/identity.
    local.append((source,float(t),q,center,y,w,o,aud))
   if train and max_anchors and len(local)>max_anchors:
    # Fix source influence, retain positives preferentially and sample weak negatives reproducibly.
    pos=[v for v in local if v[4].any()];neg=[v for v in local if not v[4].any()]
    keep=pos[:]
    if len(keep)>int(.7*max_anchors):keep=[pos[i] for i in rng.choice(len(pos),int(.7*max_anchors),replace=False)]
    audited=[a for a in neg if a[-1]];weak=[a for a in neg if not a[-1]]
    budget=max_anchors-len(keep)
    if len(audited)>budget:audited=[audited[i] for i in rng.choice(len(audited),budget,replace=False)]
    keep.extend(audited);n=min(max_anchors-len(keep),len(weak))
    keep.extend(weak[i] for i in rng.choice(len(weak),n,replace=False));local=sorted(keep,key=lambda a:a[1])
   self.anchors.extend(local)
 def __len__(self):return len(self.anchors)
 def __getitem__(self,i):
  s,t,q,center,y,w,o,aud=self.anchors[i];meta,f,h=self.sources[s]
  x=np.array(f[q],copy=True).transpose(0,3,1,2).astype(np.float32)/255.
  # Normalize global recording brightness, preserve spatial and temporal changes.
  x=(x-.5)/.5;heat=np.asarray(h[center],dtype=np.float32).copy()
  return torch.from_numpy(x),torch.from_numpy(y),torch.from_numpy(w),torch.from_numpy(o),torch.from_numpy(heat),i
 def counts(self):
  if not self.anchors:return {}
  y=np.stack([a[4] for a in self.anchors]);w=np.stack([a[5] for a in self.anchors])
  return {'windows':len(self.anchors),'source_count':len(self.sources),'positive_by_class':dict(zip(CLASSES,y.sum(0).astype(int).tolist())),'opposite_negative_rows':int(((w==PLAN['opposite_weight'])&(y==0)).sum()),'reviewed_absence_rows':int(((w==1)&(y==0)).sum()),'weak_other_rows':int(((w==PLAN['weak_other_weight'])&(y==0)).sum()),'weak_empty_rows':int(((w==PLAN['weak_empty_weight'])&(y==0)).sum())}
