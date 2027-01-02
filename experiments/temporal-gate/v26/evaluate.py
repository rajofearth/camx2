"""Frozen held-source evaluation. No holdout feedback into training or gates."""
import hashlib,json,pathlib,time,resource,math
import numpy as np
import torch
from dataset import WORK,CLASSES,PLAN,Windows,source_rows
from model import SpatialActionNet
from torch.utils.data import DataLoader
def iou(a,b):
 inter=max(0,min(a[1],b[1])-max(a[0],b[0]));union=max(a[1],b[1])-min(a[0],b[0])
 return inter/union if union>0 else 0.
def nms(candidates):
 kept=[]
 for c in sorted(candidates,key=lambda q:-q['score']):
  if all(iou(c['span'],v['span'])<PLAN['nms_iou'] for v in kept):kept.append(c)
 return kept
def main():
 torch.set_num_threads(4);torch.set_num_interop_threads(1)
 frozen=json.loads((WORK/'model-frozen.json').read_text())
 weight=WORK/'spatial-full.pt'
 assert hashlib.sha256(weight.read_bytes()).hexdigest()==frozen['weight_sha256']
 t=time.monotonic();state=torch.load(weight,map_location='cpu',weights_only=True)
 net=SpatialActionNet(len(CLASSES));net.load_state_dict(state['state']);net.eval();load=time.monotonic()-t
 rows=source_rows(lambda s:s['role']=='held-new')
 assert len(rows)==sum(s['role']=='held-new' for s in PLAN['sources'])
 query_rows=[];timings=[];audited_rows=[]
 review_path=WORK/'reviewed-held-absence.json';review=json.loads(review_path.read_text()) if review_path.exists() else {}
 half=(PLAN['window_samples']-1)*PLAN['frame_spacing_s']/2+.24
 for folder,meta in rows:
  d=Windows([(folder,meta)],train=False);preds={c:[] for c in CLASSES};t=time.monotonic()
  with torch.inference_mode():
   for x,_,_,_,_,ids in DataLoader(d,batch_size=8):
    logits,off,_=net(x);scores=logits.sigmoid().numpy();offsets=off.expm1().numpy()
    for i,r in enumerate(ids.tolist()):
     anchor=d.anchors[r][1]
     if any(a<=anchor-half and anchor+half<=b for a,b in review.get(meta['clip'],[])):
      audited_rows.append(dict(clip=meta['clip'],anchor=anchor,positive_classes=[c for k,c in enumerate(CLASSES) if scores[i,k]>=frozen['threshold']]))
     for k,c in enumerate(CLASSES):
      if scores[i,k]<frozen['threshold']:continue
      st=max(meta['first_pts'],anchor-float(offsets[i,k,0]));en=min(meta['last_pts'],anchor+float(offsets[i,k,1]))
      if en>st:preds[c].append(dict(score=float(scores[i,k]),point=anchor,span=[st,en]))
  timings.append(dict(clip=meta['clip'],windows=len(d),wall_s=time.monotonic()-t))
  for c in CLASSES:
   actual=[e['span'] for e in meta['events'] if e['label']==c];p=nms(preds[c]);top=p[0] if p else None
   if actual:
    best=max((iou(top['span'],a) for a in actual),default=0) if top else 0
    event_recalls=[max([iou(q['span'],a) for q in p],default=0)>=.5 for a in actual]
    query_rows.append(dict(clip=meta['clip'],label=c,positive=True,actual=actual,top=top,candidates=len(p),top_iou=best,point_match=bool(top and any(a[0]<=top['point']<=a[1] for a in actual)),recalled_events=sum(event_recalls)))
   elif not meta['events']:
    query_rows.append(dict(clip=meta['clip'],label=c,positive=False,absence='provider-empty weak',candidates=len(p),top=top))
 p=[q for q in query_rows if q['positive']];n=[q for q in query_rows if not q['positive']]
 grouped={}
 for _,m in rows:
  key=m['date']+'/'+m['camera'];g=grouped.setdefault(key,{'positives':0,'iou_05':0,'weak_empty_queries':0,'weak_empty_candidates':0})
  for q in query_rows:
   if q['clip']!=m['clip']:continue
   if q['positive']:g['positives']+=1;g['iou_05']+=int(q['top_iou']>=.5)
   else:g['weak_empty_queries']+=1;g['weak_empty_candidates']+=int(q['candidates']>0)
 out=dict(weight_sha256=frozen['weight_sha256'],threshold=frozen['threshold'],queries=query_rows,held_sources=[{k:m[k] for k in ['clip','camera','date','video_sha256','sampled_frames']} for _,m in rows],positives=len(p),top_iou_05=sum(q['top_iou']>=.5 for q in p),mean_iou=float(np.mean([q['top_iou'] for q in p])) if p else None,point_matches=sum(q['point_match'] for q in p),event_recall=sum(q['recalled_events'] for q in p),actual_events=sum(len(q['actual']) for q in p),weak_empty_queries=len(n),weak_empty_candidates=sum(q['candidates']>0 for q in n),camera_day_groups=grouped,reviewed_absence_windows=len(audited_rows),reviewed_absence_class_rows=len(audited_rows)*len(CLASSES),reviewed_absence_false_positive_rows=sum(len(q['positive_classes']) for q in audited_rows),reviewed_absence_details=audited_rows,load_s=load,inference=timings,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 (WORK/'evaluation.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
 print({k:v for k,v in out.items() if k not in ['queries','held_sources','inference']})
if __name__=='__main__':main()
