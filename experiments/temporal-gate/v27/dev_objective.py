"""Event-balanced focal and IoU-quality ablation, fit-only."""
import numpy as np
import torch
from torch.nn import functional as F
from targets import CLASSES

def event_balance(m,a,t):
    """Inverse assigned-anchor count per annotated event; no duplicated targets."""
    y=t['y'];pts=a['anchor_pts'];valid=a['valid'];w=np.zeros_like(y)
    assigned=0;observed=0
    for k,c in enumerate(CLASSES):
        spans=[e['span'] for e in m['events'] if e['label']==c]
        ids={}
        for i in np.flatnonzero(valid):
            active=[j for j,(lo,hi) in enumerate(spans) if lo<=pts[i]<=hi]
            if bool(active)!=bool(y[k,i]):raise ValueError('positive target mismatch')
            if active:
                j=min(active,key=lambda j:abs((spans[j][0]+spans[j][1])/2-pts[i]))
                ids.setdefault(j,[]).append(i)
        observed+=sum(any(a<=x<=b for x in pts[valid]) for a,b in spans)
        assigned+=len(ids)
        for rows in ids.values():w[k,rows]=1./len(rows)
    return w,dict(assigned=assigned,observed=observed,unassigned=observed-assigned)

def class_mean(value,w,dim=(0,2),denom=None):
    """Class means over classes with known rows; no dilution by missing classes."""
    n=w.sum(dim) if denom is None else denom.sum(dim)
    v=(value*w).sum(dim)/n.clamp_min(1e-12)
    return (v*(n>0)).sum()/(n>0).sum().clamp_min(1)

def balanced_loss(out,y,weights,span_target,on,off,endpoint_weights,valid,event_weights,spatial_targets,clip_target,clip_weights):
    m=valid[:,None,:];w=weights*m;ew=endpoint_weights*m
    pos=event_weights*m;neg=w*(1-y);known_neg=neg>0
    logits=out['presence'];prob=logits.sigmoid()
    base=F.binary_cross_entropy_with_logits(logits,y,reduction='none');focal=base*torch.where(y>0,(1-prob).square(),prob.square())
    ppos=class_mean(focal,pos);pneg=class_mean(focal,neg,denom=known_neg)
    # Absent terms remain zero; weak negatives retain magnitude, not full-weight relabels.
    p=.5*(ppos+pneg)
    endpoints=((F.binary_cross_entropy_with_logits(out['onset'],on,reduction='none')+F.binary_cross_entropy_with_logits(out['offset'],off,reduction='none'))*ew).sum()/ew.sum().clamp_min(1)
    direct=class_mean(F.smooth_l1_loss(out['span'],span_target,reduction='none').sum(-1),pos)
    a=out['span'].clamp(0,12).expm1();b=span_target.clamp(0,12).expm1()
    iou=torch.minimum(a,b).sum(-1)/torch.maximum(a,b).sum(-1).clamp_min(1e-6)
    overlap=class_mean(1-iou,pos)
    mass=spatial_targets.flatten(3).sum(-1);sw=(mass>0)*pos
    target=spatial_targets.flatten(3)/mass[...,None].clamp_min(1)
    spatial=class_mean(-(target*out['spatial'].flatten(3).log_softmax(-1)).sum(-1),sw)
    clip=(F.binary_cross_entropy_with_logits(out['clip_presence'],clip_target,reduction='none')*clip_weights).sum()/clip_weights.sum().clamp_min(1)
    total=p+.5*endpoints+.4*direct+.3*overlap+.2*spatial+.3*clip
    parts=dict(presence=p,positive_focal=ppos,negative_focal=pneg,endpoints=endpoints,direct=direct,overlap=overlap,spatial=spatial,clip=clip)
    if 'quality' in out:
        qlogit=out['quality'];strong=((w==1)&(y==0)).to(w.dtype)
        pos_q=class_mean(F.binary_cross_entropy_with_logits(qlogit,iou.detach(),reduction='none'),pos)
        neg_q=class_mean(F.binary_cross_entropy_with_logits(qlogit,torch.zeros_like(y),reduction='none'),strong)
        q=.5*(pos_q+neg_q);total=total+.5*q;parts['quality']=q
    return total,parts
