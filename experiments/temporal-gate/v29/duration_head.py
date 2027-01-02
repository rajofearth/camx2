"""V29 duration-aware pyramid and relative boundary target invariants.

Prototype only: no optimizer invocation or benchmark quality claim.
"""
from __future__ import annotations
import math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
STRIDES=(1,2,4,8,16)
BINS=16
WIDTH=64

def pyramid_level(x,valid,pts,stride):
    """Full contiguous bins; return actual center observed PTS, no interpolation."""
    b,t,d=x.shape;assert valid.shape==pts.shape==(b,t) and valid.dtype==torch.bool
    if not torch.isfinite(x).all():raise ValueError('features')
    if stride not in STRIDES:raise ValueError('stride')
    n=t//stride
    if n==0:
        return x[:,:0],valid[:,:0],pts[:,:0]
    v=valid[:,:n*stride].reshape(b,n,stride);p=pts[:,:n*stride].reshape(b,n,stride)
    ok=v.all(-1)&torch.isfinite(p).all(-1)
    if stride>1:
        diff=p[:,:,1:]-p[:,:,:-1];ok=ok&(diff>0).all(-1)&(diff<=1.5).all(-1)
    feat=x[:,:n*stride].reshape(b,n,stride,d).mean(2)*ok[:,:,None]
    rep=p[:,:,(stride-1)//2].masked_fill(~ok,float('nan'))
    return feat,ok,rep

class LocalGapBlock(nn.Module):
    """Depthwise local neighbor mixing that cannot span a missing/time-gap token."""
    def __init__(self,width=WIDTH):
        super().__init__();self.weight=nn.Parameter(torch.ones(3,width)/3)
        self.proj=nn.Linear(width,width);self.norm=nn.LayerNorm(width)
    def forward(self,x,valid,pts,stride):
        if x.shape[1]==0:return x
        m=valid[:,:,None];z=x*m
        time=pts[:,1:]-pts[:,:-1];edge=valid[:,1:]&valid[:,:-1]&(time>0)&(time<=1.5*stride)
        left=F.pad(z[:,:-1]*edge[:,:,None],(0,0,1,0))
        right=F.pad(z[:,1:]*edge[:,:,None],(0,0,0,1))
        y=z*self.weight[1]+left*self.weight[0]+right*self.weight[2]
        return self.norm(z+F.silu(self.proj(y)))*m

class DurationHead(nn.Module):
    def __init__(self,dim=960,classes=2,width=WIDTH,bins=BINS):
        super().__init__();self.classes=classes;self.bins=bins;self.project=nn.Linear(dim,width)
        self.local=nn.ModuleList(LocalGapBlock(width) for _ in STRIDES)
        self.presence=nn.Linear(width,classes);self.foreground=nn.Linear(width,classes)
        self.boundary=nn.Linear(width,classes*2*(bins+1));self.quality=nn.Linear(width,classes)
    def forward(self,x,valid,pts):
        z=self.project(x)*valid[:,:,None];out=[]
        for stride,local in zip(STRIDES,self.local):
            f,m,p=pyramid_level(z,valid,pts,stride);f=local(f,m,p,stride)
            shape=(x.shape[0],f.shape[1],self.classes,2,self.bins+1)
            out.append(dict(stride=stride,pts=p,valid=m,presence=self.presence(f).permute(0,2,1).masked_fill(~m[:,None,:],-1e4),foreground=self.foreground(f).permute(0,2,1).masked_fill(~m[:,None,:],-1e4),boundary=self.boundary(f).reshape(shape).permute(0,2,1,3,4),quality=self.quality(f).permute(0,2,1).masked_fill(~m[:,None,:],-1e4)))
        return out

def assigned_stride(duration):
    if not np.isfinite(duration) or duration<=0:return None
    return next((s for s in STRIDES if duration<=BINS*s),None)

def soft_bin(distance,stride):
    """Fractional target in relative bins, reject unsupported distances."""
    f=distance/stride
    if not np.isfinite(f) or not 0<=f<=BINS:raise ValueError('distance out of range')
    lo=int(math.floor(f));hi=min(lo+1,BINS);t=np.zeros(BINS+1,np.float32)
    t[lo]=1-(f-lo);t[hi]+=f-lo
    return t

def level_targets(base_pts,base_valid,level_pts,level_valid,stride,events,reviewed,classes):
    """Event-balanced relative onset/end distributions using actual observed boundaries.

    reviewed maps class -> [(lo,hi)] manually reviewed scene-local absence.
    Unannotated/unknown anchors remain unweighted; no empty clip assumption.
    A positive may contribute only on its assigned duration level, and boundary
    target is censored if actual PTS near either boundary are unavailable.
    """
    base_pts=np.asarray(base_pts,np.float64);base_valid=np.asarray(base_valid,bool)
    p=np.asarray(level_pts,np.float64);v=np.asarray(level_valid,bool);q=base_pts[base_valid]
    assert np.all(np.diff(q)>0) and np.all(np.diff(p[v])>0) and np.isfinite(q).all()
    k=len(classes);n=len(p);y=np.zeros((k,n),np.float32);w=np.zeros_like(y);bw=np.zeros_like(y);fg=np.zeros_like(y)
    d=np.zeros((k,n,2,BINS+1),np.float32);distance=np.zeros((k,n,2),np.float32)
    for j,c in enumerate(classes):
        all_events=[e['span'] for e in events if e['label']==c]
        rows=[(i,np.asarray(r,dtype=np.float64)) for i,r in enumerate(all_events) if assigned_stride(r[1]-r[0])==stride]
        assigned=collections_assign(p,v,rows)
        counts={i:sum(z==i for z in assigned) for i,_ in rows}
        for a,t in enumerate(p):
            if not v[a]:continue
            m=assigned[a]
            if m is not None:
                r=next(r for i,r in rows if i==m);lo,hi=float(r[0]),float(r[1]);y[j,a]=1.;w[j,a]=1/max(1,counts[m]);fg[j,a]=1.
                # Supervise endpoints only if both have real nearby observations.
                if len(q) and min(abs(q-lo))<=.75 and min(abs(q-hi))<=.75:
                    d[j,a,0]=soft_bin(t-lo,stride);d[j,a,1]=soft_bin(hi-t,stride);distance[j,a]=[t-lo,hi-t];bw[j,a]=w[j,a]
            # Active event on another duration level is unknown here, not negative.
            elif not any(lo<=t<=hi for lo,hi in all_events) and any(lo<=t-(stride+2) and t+(stride+2)<=hi for lo,hi in reviewed.get(c,[])):
                w[j,a]=1.
    return dict(y=y,weights=w,foreground=fg,boundary_target=d,boundary_weights=bw,distance=distance)

def collections_assign(pts,valid,rows):
    result=[]
    for t,ok in zip(pts,valid):
        candidates=[(abs(float((lo+hi)/2-t)),i) for i,(lo,hi) in rows if ok and lo<=t<=hi]
        result.append(min(candidates)[1] if candidates else None)
    return result

def loss_level(out,t):
    m=out['valid'][:,None,:];w=t['weights']*m;bw=t['boundary_weights']*m
    p=(F.binary_cross_entropy_with_logits(out['presence'],t['y'],reduction='none')*w).sum()/w.sum().clamp_min(1)
    fg=(F.binary_cross_entropy_with_logits(out['foreground'],t['foreground'],reduction='none')*w).sum()/w.sum().clamp_min(1)
    boundary=(-(t['boundary_target']*out['boundary'].log_softmax(-1)).sum(-1).sum(-1)*bw).sum()/bw.sum().clamp_min(1)
    bins=torch.arange(BINS+1,device=out['boundary'].device,dtype=out['boundary'].dtype)
    pred=(out['boundary'].softmax(-1)*bins).sum(-1)*out['stride'];truth=t['distance']
    q=(torch.minimum(pred,truth).sum(-1)/torch.maximum(pred,truth).sum(-1).clamp_min(1e-6)).detach()
    quality=(F.binary_cross_entropy_with_logits(out['quality'],q,reduction='none')*bw).sum()/bw.sum().clamp_min(1)
    return p+.5*fg+.5*boundary+.25*quality
