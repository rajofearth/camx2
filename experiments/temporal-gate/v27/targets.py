"""Build fit-only temporal targets from observed source PTS, never guessed data."""
import numpy as np
CLASSES=['person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right']
OPPOSITE={'person_closes_vehicle_door':'person_opens_vehicle_door','person_opens_vehicle_door':'person_closes_vehicle_door','person_enters_vehicle':'person_exits_vehicle','person_enters_scene_through_structure':'person_exits_scene_through_structure','vehicle_turns_right':'vehicle_turns_left'}
def make_targets(pts,valid,events,reviewed=(),class_names=CLASSES):
    """reviewed entries: (lo, hi) observed sampled context, all supported visible classes absent.
    Absence applies only to anchors whose entire ±1.99s local video context is reviewed.
    Long-context head may use neighboring positive evidence but negative target is anchor-local.
    """
    pts=np.asarray(pts,np.float64);valid=np.asarray(valid,bool);assert pts.shape==valid.shape
    k=len(class_names);t=len(pts);y=np.zeros((k,t),np.float32);w=np.zeros_like(y);span=np.zeros((k,t,2),np.float32);on=np.zeros_like(y);off=np.zeros_like(y);ew=np.zeros_like(y)
    clip_y=np.zeros(k,np.float32);clip_w=np.zeros(k,np.float32)
    observed=np.flatnonzero(valid);assert np.isfinite(pts[valid]).all()
    for j,c in enumerate(class_names):
        rows=[e['span'] for e in events if e['label']==c];clip_y[j]=bool(rows);clip_w[j]=1. if rows else .25 if not events else 0.
        for i in observed:
            a=pts[i];active=[e for e in events if e['span'][0]<=a<=e['span'][1]]
            match=[e['span'] for e in active if e['label']==c]
            audited=any(lo<=a-1.99 and a+1.99<=hi for lo,hi in reviewed)
            if match:
                lo,hi=min(match,key=lambda q:abs((q[0]+q[1])/2-a));y[j,i]=1.;w[j,i]=1.
                span[j,i]=[np.log1p(a-lo),np.log1p(hi-a)]
            elif audited:w[j,i]=1.
            elif any(e['label']==OPPOSITE.get(c) for e in active):w[j,i]=.75
            elif active:w[j,i]=.12
            elif not events:w[j,i]=.25
        ew[j]=w[j]
        if len(observed):
            for lo,hi in rows:
                for h,arr in [(lo,on),(hi,off)]:
                    i=observed[int(np.argmin(np.abs(pts[observed]-h)))]
                    # Do not invent an onset/offset label if no sampled anchor is near it.
                    if abs(pts[i]-h)<=.75:arr[j,i]=1.;ew[j,i]=1.
    return dict(y=y,weights=w,span_target=span,on=on,off=off,endpoint_weights=ew,clip_target=clip_y,clip_weights=clip_w)
