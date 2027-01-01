"""Real CPU training. Frozen thresholds; never access held source caches during fit."""
from __future__ import annotations
import argparse,hashlib,json,pathlib,resource,time,os
import numpy as np
import torch
from torch.utils.data import DataLoader
from model import SpatialActionNet,loss
from dataset import PLAN,CLASSES,WORK,Windows,source_rows
R=pathlib.Path(__file__).resolve().parent
def deterministic(seed):
 np.random.seed(seed);torch.manual_seed(seed);torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
def main():
 p=argparse.ArgumentParser();p.add_argument('--epochs',type=int,default=PLAN['epochs']);p.add_argument('--max-per-source',type=int,default=160);p.add_argument('--smoke',action='store_true');p.add_argument('--pooled',action='store_true');p.add_argument('--validation',action='store_true');a=p.parse_args()
 deterministic(PLAN['seed'])
 rows=source_rows(lambda s:s['role'].startswith('fit') and (not a.validation or s['date']!='2018-03-09'))
 assert rows and all(m['role'].startswith('fit') for _,m in rows)
 if not a.smoke:
  expected=[s for s in PLAN['sources'] if s['role'].startswith('fit') and (not a.validation or s['date']!='2018-03-09')]
  if len(rows)!=len(expected):raise ValueError(f'full run requires {len(expected)} exact fit caches, got {len(rows)}')
 dataset=Windows(rows,train=True,max_anchors=a.max_per_source)
 if not len(dataset):raise ValueError('no supervised windows')
 model=SpatialActionNet(len(CLASSES),spatial=not a.pooled)
 # Exact fit-only class reweighting for the final run. Smoke retains prior unweighted settings.
 labels=np.stack([r[4] for r in dataset.anchors]);weights=np.stack([r[5] for r in dataset.anchors])
 positives=(labels*weights).sum(0);negatives=((1-labels)*weights).sum(0)
 pos_scale=torch.tensor(np.clip(negatives/np.maximum(positives,1),1,8),dtype=torch.float32) if not a.smoke else None
 opt=torch.optim.AdamW(model.parameters(),lr=.0015,weight_decay=.0001)
 gen=torch.Generator().manual_seed(PLAN['seed'])
 loader=DataLoader(dataset,batch_size=8,shuffle=True,generator=gen,num_workers=0)
 history=[];start=time.monotonic()
 print('fit',dataset.counts(),'parameters',sum(p.numel() for p in model.parameters()),flush=True)
 for epoch in range(a.epochs):
  totals=np.zeros(4);n=0;t=time.monotonic();model.train()
  for x,y,w,o,h,_ in loader:
   opt.zero_grad(set_to_none=True);value,parts=loss(model(x),y,w,o,h,not a.pooled,pos_scale);value.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),5.);opt.step()
   totals+=np.asarray([float(value.detach()),parts['presence'],parts['boundary'],parts['spatial']])*len(x);n+=len(x)
  row=dict(epoch=epoch+1,loss=float(totals[0]/n),presence_loss=float(totals[1]/n),boundary_loss=float(totals[2]/n),spatial_loss=float(totals[3]/n),wall_s=time.monotonic()-t)
  history.append(row);print(row,flush=True)
 tag=('pooled' if a.pooled else 'spatial')+('-smoke' if a.smoke else '-validation' if a.validation else '-full');path=WORK/(tag+'.pt')
 torch.save({'state':model.state_dict(),'classes':CLASSES,'spatial':not a.pooled},path)
 report=dict(status='fit-only optimization' if a.smoke or a.validation else 'full fit complete; held evaluation not accessed',tag=tag,classes=CLASSES,plan_sha256=hashlib.sha256((R/'plan.json').read_bytes()).hexdigest(),train_sources=[{k:m[k] for k in ['clip','role','date','camera','video_sha256','geometry_sha256','cache_hashes','sampled_frames']} for _,m in rows],counts=dataset.counts(),parameters=sum(p.numel() for p in model.parameters()),history=history,wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,torch=torch.__version__,cpu_threads=4,weight_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),weight_bytes=path.stat().st_size,epochs=a.epochs,max_per_source=a.max_per_source,threshold=PLAN['model_threshold'],nms_iou=PLAN['nms_iou'],presence_positive_scale=dict(zip(CLASSES,pos_scale.tolist())) if pos_scale is not None else None)
 (WORK/(tag+'-report.json')).write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
 if not a.smoke and not a.validation and not a.pooled:
  if a.epochs!=PLAN['epochs']:raise ValueError('final freeze requires predeclared epochs')
  (WORK/'model-frozen.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
 print('done',report['wall_s'],report['weight_sha256'],flush=True)
if __name__=='__main__':main()
