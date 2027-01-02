"""Fixed V27A alternate scoring; no held path."""
import math
from eval_primitives import THRESHOLD,NMS_IOU,CAP,sort_key,iou,candidates
def quality_candidates(scores,quality,spans,pts,valid,start,end):
    """Eligibility by original presence; rank independently by quality."""
    if not len(scores)==len(quality)==len(spans)==len(pts)==len(valid):raise ValueError('length')
    out=[];last=None
    for p,q,s,t,v in zip(scores,quality,spans,pts,valid):
        if not v:continue
        p,q,t=float(p),float(q),float(t)
        if not (0<=p<=1 and 0<=q<=1 and math.isfinite(t) and start<=t<=end and (last is None or last<t)):raise ValueError('invalid observed')
        last=t
        if p<THRESHOLD:continue
        if len(s)!=2 or not all(math.isfinite(float(x)) and x>=0 for x in s):raise ValueError('invalid span')
        lo=max(start,t-math.expm1(min(float(s[0]),12)));hi=min(end,t+math.expm1(min(float(s[1]),12)))
        if hi>lo:out.append(dict(score=p*math.sqrt(q),point=t,span=[lo,hi]))
    kept=[]
    for c in sorted(out,key=sort_key):
        if all(iou(c['span'],a['span'])<NMS_IOU for a in kept):kept.append(c)
        if len(kept)==CAP:break
    return kept

def contiguous(scores,pts,valid,start,end):
    """Threshold run on adjacent valid grid entries; do not bridge invalid anchors."""
    if not len(scores)==len(pts)==len(valid):raise ValueError('length')
    out=[];run=[];last=None
    def flush():
        if not run:return
        p,t=max(run,key=lambda s:(s[0],-s[1]));lo=max(start,run[0][1]-.5);hi=min(end,run[-1][1]+.5)
        if hi>lo:out.append(dict(score=p,point=t,span=[lo,hi]))
        run.clear()
    for p,t,v in zip(scores,pts,valid):
        if not v:flush();continue
        p,t=float(p),float(t)
        if not (0<=p<=1 and math.isfinite(t) and start<=t<=end and (last is None or last<t)):raise ValueError('invalid observed')
        if last is not None and t-last>1.5:flush()
        last=t
        if p<THRESHOLD:flush()
        else:run.append((p,t))
    flush()
    return sorted(out,key=sort_key)[:CAP]
