"""Freeze/reuse V26's spatial encoder, each unique real frame once.
Only temporary bounded fit media. Anonymous 32x14x24 maps at real anchors.
"""
import pathlib,sys,hashlib,json,time,resource
import torch,numpy as np
from torch.nn import functional as F
R=pathlib.Path(__file__).resolve().parent;V26=R.parent/'v26'
# Import historical V26 encoder without a same-named V27 model collision.
import importlib.util
sp=importlib.util.spec_from_file_location('v26_spatial',V26/'model.py');mod=importlib.util.module_from_spec(sp);sp.loader.exec_module(mod)
EXPECTED='a80dc024028d5c89d8bcf5582476c8c744a63b44606cd5a1a293ff57ec170856'
def digest(p):
 with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load_encoder(path):
 assert digest(path)==EXPECTED
 obj=torch.load(path,map_location='cpu',weights_only=True)
 net=mod.SpatialActionNet(6);net.load_state_dict(obj['state']);net.eval()
 for p in net.parameters():p.requires_grad_(False)
 return net
def anchor_indices(pts,anchor):
 target=anchor+(np.arange(8)-3.5)*.5
 q=np.searchsorted(pts,target);a=np.clip(q-1,0,len(pts)-1);b=np.clip(q,0,len(pts)-1)
 idx=np.where(np.abs(pts[a]-target)<=np.abs(pts[b]-target),a,b)
 if len(np.unique(idx))!=8 or np.max(np.abs(pts[idx]-target))>.24:return None
 return idx
def encode(net,frames,pts,heat):
 assert frames.ndim==4 and len(frames)==len(pts)==len(heat) and np.all(np.diff(pts)>0)
 grid=np.arange(np.ceil(pts[0]),np.floor(pts[-1])+1,1.)
 valid=np.zeros(len(grid),bool);p=np.full(len(grid),np.nan,np.float64);inds={}
 for j,t in enumerate(grid):
  q=anchor_indices(pts,t)
  if q is not None:
   # Anchor truth uses nearest actual source sample; center may differ from nominal.
   k=int(np.argmin(np.abs(pts-t)))
   if abs(pts[k]-t)>.24:continue
   valid[j]=True;p[j]=pts[k];inds[j]=(q,k)
 if not inds:raise ValueError('no exact anchor windows')
 used=np.unique(np.concatenate([q for q,k in inds.values()]));order={int(q):i for i,q in enumerate(used)}
 local=[];start=time.monotonic()
 with torch.inference_mode():
  for i in range(0,len(used),64):
   x=torch.from_numpy(np.array(frames[used[i:i+64]],copy=True).transpose(0,3,1,2)).float()/127.5-1.
   local.append(net.frame(F.avg_pool2d(x,2)))
  features=torch.cat(local);enc_s=time.monotonic()-start;t=time.monotonic()
  out=np.zeros((len(grid),32,14,24),np.float16);target=np.zeros((len(grid),6,14,24),np.uint8)
  entries=list(inds)
  for i in range(0,len(entries),16):
   keys=entries[i:i+16];ix=[[order[int(k)] for k in inds[j][0]] for j in keys]
   f=net.time(features[torch.tensor(ix)].transpose(1,2));mid=(f[:,:,3]+f[:,:,4])*.5
   z=net.context(torch.cat((mid,f.mean(2)),1));out[keys]=z.numpy().astype(np.float16)
   for j in keys:target[j]=heat[inds[j][1]]
 return dict(maps=out,valid=valid,anchor_pts=p,grid_s=grid,spatial_targets=target),dict(unique_encoded_frames=len(used),window_frame_references=len(inds)*8,valid_anchors=int(valid.sum()),all_anchors=len(grid),frame_encoder_s=enc_s,local_temporal_encoder_s=time.monotonic()-t)
