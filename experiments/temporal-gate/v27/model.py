"""One cached spatial feature sequence, learned multi-scale temporal detector.

Input [B,T,C,H,W], observed anchor mask [B,T], timestamps [B,T].
No identity, tracks or source camera ID. Missing anchors are masked, not fabricated.
"""
from __future__ import annotations
import math
import torch
from torch import nn
from torch.nn import functional as F

def masked_window_mean(x, valid, width):
    # x [B,K,T,D], mask [B,T]. Centered windows in 1s anchor-grid indices.
    # Padded or unavailable anchors contribute neither values nor denominators.
    left=(width-1)//2; right=width-1-left
    w=valid[:,None,:,None].to(x.dtype)
    a=F.pad(x*w,(0,0,left,right)); n=F.pad(w,(0,0,left,right))
    a=F.pad(a.cumsum(dim=2),(0,0,1,0))
    n=F.pad(n.cumsum(dim=2),(0,0,1,0))
    return (a[:,:,width:]-a[:,:,:-width])/(n[:,:,width:]-n[:,:,:-width]).clamp_min(1)

def coarse_bins(x, valid, count=16):
    # Adaptive non-overlapping coarse bins per sample's last actual anchor.
    # Batch padding cannot change the partition for an otherwise identical sample.
    b,k,t,d=x.shape;out=[];mask=[]
    for i in range(b):
        nz=torch.nonzero(valid[i],as_tuple=False).flatten()
        end=int(nz[-1])+1 if nz.numel() else 0
        xb=[];mb=[]
        for j in range(count):
            lo=end*j//count;hi=end*(j+1)//count
            v=valid[i,lo:hi];m=v.any()
            z=(x[i,:,lo:hi,:]*v[None,:,None]).sum(1)/v.sum().clamp_min(1)
            xb.append(z);mb.append(m)
        out.append(torch.stack(xb,dim=1));mask.append(torch.stack(mb))
    return torch.stack(out),torch.stack(mask)

class CachedMultiScale(nn.Module):
    def __init__(self,in_channels=32,classes=6,width=48,coarse_count=16,quality=False):
        super().__init__();self.classes=classes;self.width=width;self.coarse_count=coarse_count
        self.spatial_map=nn.Conv2d(in_channels,classes,1)
        self.project=nn.Linear(in_channels,width)
        self.class_embed=nn.Parameter(torch.zeros(classes,width))
        self.scale=nn.ModuleList(nn.Sequential(nn.Linear(width,width),nn.LayerNorm(width),nn.SiLU()) for _ in (4,16,64))
        self.scale_gate=nn.Linear(width,3)
        self.q=nn.Linear(width,width,bias=False); self.k=nn.Linear(width,width,bias=False); self.v=nn.Linear(width,width,bias=False)
        self.fuse=nn.Sequential(nn.Linear(width*3,width),nn.LayerNorm(width),nn.SiLU(),nn.Linear(width,width),nn.LayerNorm(width),nn.SiLU())
        self.presence=nn.Linear(width,1); self.onset=nn.Linear(width,1);self.offset=nn.Linear(width,1);self.span=nn.Linear(width,2)
        self.clip_presence=nn.Linear(width,1)
        # Optional ablation head initialized after baseline parameters; default is unchanged.
        self.quality=nn.Linear(width,1) if quality else None
    def forward(self,x,valid,pts):
        b,t,c,h,w=x.shape
        if valid.shape!=(b,t) or pts.shape!=(b,t):raise ValueError('sequence shape')
        if valid.dtype!=torch.bool or not torch.isfinite(x).all():raise ValueError('invalid sequence')
        # Only genuine monotonic observed source timestamps are permitted.
        for i in range(b):
            p=pts[i,valid[i]]
            if not torch.isfinite(p).all() or (len(p)>1 and (p[1:]-p[:-1]<=0).any()):raise ValueError('invalid observed PTS')
        z=x*valid[:,:,None,None,None]
        maps=self.spatial_map(z.reshape(b*t,c,h,w)).reshape(b,t,self.classes,h,w).permute(0,2,1,3,4)
        attention=maps.flatten(3).softmax(-1)
        feat=z.reshape(b,t,c,h*w)
        y=torch.einsum('bkts,btcs->bktc',attention,feat)
        y=self.project(y)+self.class_embed[None,:,None,:]
        m=valid[:,None,:,None];y=y*m
        scale=torch.stack([layer(masked_window_mean(y,valid,n)) for layer,n in zip(self.scale,(4,16,64))],dim=-2)
        mixed=(scale*self.scale_gate(y).softmax(-1)[...,None]).sum(-2)
        bins,bmask=coarse_bins(y,valid,self.coarse_count)
        a=torch.einsum('bktd,bknd->bktn',self.q(y),self.k(bins))/math.sqrt(self.width)
        a=a.masked_fill(~bmask[:,None,None,:],-1e4).softmax(-1)
        a=a*bmask[:,None,None,:];a=a/a.sum(-1,keepdim=True).clamp_min(1e-8)
        coarse=torch.einsum('bktn,bknd->bktd',a,self.v(bins))
        f=self.fuse(torch.cat([y,mixed,coarse],dim=-1))*m
        p=self.presence(f).squeeze(-1);on=self.onset(f).squeeze(-1);off=self.offset(f).squeeze(-1)
        # Positive log1p seconds to event boundaries; supports durations >64s.
        span=F.softplus(self.span(f))*m
        global_f=(f*m).sum(2)/m.sum(2).clamp_min(1)
        result=dict(presence=p.masked_fill(~valid[:,None,:],-1e4),onset=on.masked_fill(~valid[:,None,:],-1e4),
                    offset=off.masked_fill(~valid[:,None,:],-1e4),span=span,spatial=maps*m[...,None],
                    clip_presence=self.clip_presence(global_f).squeeze(-1),scale_weights=self.scale_gate(y).softmax(-1)*m)
        if self.quality is not None:result['quality']=self.quality(f).squeeze(-1).masked_fill(~valid[:,None,:],-1e4)
        return result

def loss(out,y,weights,span_target,on,off,endpoint_weights,valid,spatial_targets=None,clip_target=None,clip_weights=None):
    """Weights distinguish exact/reviewed, opposite, weak, and missing supervision."""
    m=valid[:,None,:];w=weights*m;ew=endpoint_weights*m
    p=(F.binary_cross_entropy_with_logits(out['presence'],y,reduction='none')*w).sum()/w.sum().clamp_min(1)
    endpoints=((F.binary_cross_entropy_with_logits(out['onset'],on,reduction='none')+F.binary_cross_entropy_with_logits(out['offset'],off,reduction='none'))*ew).sum()/ew.sum().clamp_min(1)
    pos=y*w
    direct=(F.smooth_l1_loss(out['span'],span_target,reduction='none').sum(-1)*pos).sum()/pos.sum().clamp_min(1)
    # Same-anchor interval IoU, predicted and target log1p offsets in seconds.
    a=out['span'].clamp(0,12).expm1();b=span_target.clamp(0,12).expm1()
    iou=torch.minimum(a,b).sum(-1)/torch.maximum(a,b).sum(-1).clamp_min(1e-6)
    overlap=((1-iou)*pos).sum()/pos.sum().clamp_min(1)
    spatial=out['spatial'].sum()*0
    if spatial_targets is not None:
        mass=spatial_targets.flatten(3).sum(-1);sw=(mass>0)*pos
        target=spatial_targets.flatten(3)/mass[...,None].clamp_min(1)
        spatial=(-(target*out['spatial'].flatten(3).log_softmax(-1)).sum(-1)*sw).sum()/sw.sum().clamp_min(1)
    clip=out['clip_presence'].sum()*0
    if clip_target is not None and clip_weights is not None:
        clip=(F.binary_cross_entropy_with_logits(out['clip_presence'],clip_target,reduction='none')*clip_weights).sum()/clip_weights.sum().clamp_min(1)
    total=p+.5*endpoints+.4*direct+.3*overlap+.2*spatial+.3*clip
    return total,dict(presence=p,endpoints=endpoints,direct=direct,overlap=overlap,spatial=spatial,clip=clip)
