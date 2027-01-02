"""Fixed nested candidate grid and boundary-aware peak method."""
import math
import numpy as np
from eval_primitives import sort_key,iou
THRESHOLDS=(.50,.65,.80,.90)
CAPS=(5,10,25,50)
def proposals(p,span,pts,valid,threshold,peak=False,on=None,off=None):
    if threshold not in THRESHOLDS:raise ValueError('unregistered threshold')
    if not(len(p)==len(span)==len(pts)==len(valid)):raise ValueError('length')
    ids=np.flatnonzero(valid);times=np.asarray(pts)[ids]
    if len(times)<2 or not np.isfinite(times).all() or np.any(np.diff(times)<=0):raise ValueError('invalid PTS')
    if peak and (on is None or off is None or not len(on)==len(off)==len(p)):raise ValueError('boundary length')
    start,end=float(times[0]),float(times[-1]);out=[]
    for j in ids:
        score=float(p[j]);t=float(pts[j])
        if not math.isfinite(score) or not 0<=score<=1:raise ValueError('invalid presence')
        if score<threshold:continue
        if peak:
            near=[j]
            for direction in (-1,1):
                other=j
                for _ in range(2):
                    k=other+direction
                    if k<0 or k>=len(p) or not valid[k] or abs(float(pts[k])-float(pts[other]))>1.5:break
                    near.append(k);other=k
            if any(p[k]>score or (p[k]==score and k<j) for k in near):continue
        s=span[j]
        if len(s)!=2 or not all(math.isfinite(float(x)) and x>=0 for x in s):raise ValueError('span')
        lo=max(start,t-math.expm1(min(float(s[0]),12)));hi=min(end,t+math.expm1(min(float(s[1]),12)))
        if hi<=lo:continue
        if peak:
            b0=ids[int(np.argmin(np.abs(times-lo)))];b1=ids[int(np.argmin(np.abs(times-hi)))]
            o,e=float(on[b0]),float(off[b1])
            if not (0<=o<=1 and 0<=e<=1):raise ValueError('invalid boundary probabilities')
            score*=.5+.5*math.sqrt(o*e)
        out.append(dict(score=score,point=t,span=[lo,hi]))
    keep=[]
    for c in sorted(out,key=sort_key):
        if all(iou(c['span'],q['span'])<.5 for q in keep):keep.append(c)
        if len(keep)==max(CAPS):break
    return keep
