"""Compact learned spatial-temporal action maps and supervised temporal boundaries."""
import torch
from torch import nn
from torch.nn import functional as F

class SpatialActionNet(nn.Module):
 def __init__(self,classes:int,spatial:bool=True):
  super().__init__();self.classes=classes;self.spatial=spatial
  # Early cheap pooling; learned spatial convolutions retain a 14x24 grid.
  self.frame=nn.Sequential(nn.Conv2d(3,12,3,stride=2,padding=1,bias=False),nn.GroupNorm(3,12),nn.SiLU(),
                           nn.Conv2d(12,24,3,stride=2,padding=1,bias=False),nn.GroupNorm(6,24),nn.SiLU())
  self.time=nn.Sequential(nn.Conv3d(24,24,(3,1,1),padding=(1,0,0),groups=24,bias=False),nn.GroupNorm(6,24),nn.SiLU(),
                          nn.Conv3d(24,32,(1,3,3),padding=(0,1,1),bias=False),nn.GroupNorm(8,32),nn.SiLU(),
                          nn.Conv3d(32,32,(3,1,1),padding=(1,0,0),groups=32,bias=False),nn.GroupNorm(8,32),nn.SiLU())
  self.context=nn.Sequential(nn.Conv2d(64,32,1,bias=False),nn.GroupNorm(8,32),nn.SiLU())
  self.maps=nn.Conv2d(32,classes,1)
  self.global_class=nn.Linear(32,classes)
  self.boundary=nn.Linear(32,2)
  self.boundary_bias=nn.Parameter(torch.zeros(classes,2))
 def forward(self,x):
  # x [B,T,3,H,W], 8 actual source frames. No identity, tracking or per-camera ID input.
  b,t,c,h,w=x.shape
  f=self.frame(F.avg_pool2d(x.reshape(b*t,c,h,w),2));_,ch,gh,gw=f.shape
  f=self.time(f.reshape(b,t,ch,gh,gw).transpose(1,2))
  mid=(f[:,:,t//2-1]+f[:,:,t//2])*.5
  f=self.context(torch.cat((mid,f.mean(2)),dim=1))
  maps=self.maps(f);global_logits=self.global_class(f.mean((2,3)))
  if self.spatial:
   flat=maps.flatten(2);att=flat.softmax(-1)
   # Each class has its own learned map and local feature readout.
   pooled=torch.einsum('bks,bcs->bkc',att,f.flatten(2))
   top=torch.topk(flat,k=4,dim=-1).values.mean(-1)
   logits=.75*top+.25*global_logits
  else:
   pooled=f.mean((2,3))[:,None,:].expand(-1,self.classes,-1);logits=global_logits
  # Predict log(1 + seconds) from center point back to onset and forward to end.
  offsets=F.softplus(self.boundary(pooled)+self.boundary_bias)
  return logits,offsets,maps

def loss(pred,label,weights,offset_target,heat,spatial=True,presence_pos_scale=None):
 logits,offsets,maps=pred
 pw=weights if presence_pos_scale is None else weights*torch.where(label>.5,presence_pos_scale[None,:],1.)
 cls=(F.binary_cross_entropy_with_logits(logits,label,reduction='none')*pw).sum()/pw.sum().clamp_min(1)
 pos=(label*weights).sum().clamp_min(1)
 boundary=(F.smooth_l1_loss(offsets,offset_target,reduction='none').sum(-1)*label*weights).sum()/pos
 if spatial:
  target=heat.flatten(2);mass=target.sum(-1);supervised=(mass>0)&(label>.5)
  # Supervise distribution over action cells; no claim unsupported exterior cells are true negatives.
  norm=target/mass.clamp_min(1)[...,None]
  location=-(norm*maps.flatten(2).log_softmax(-1)).sum(-1)
  location=(location*supervised).sum()/supervised.sum().clamp_min(1)
 else: location=maps.sum()*0
 return cls+.35*boundary+.20*location,{'presence':float(cls.detach()),'boundary':float(boundary.detach()),'spatial':float(location.detach())}
