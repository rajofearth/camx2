"""Predeclared exploratory evaluator primitives; no media or held access paths."""
from __future__ import annotations
import math
import random

SUPPORTED = ("person_enters_scene_through_structure", "person_talks_to_person")
THRESHOLD = .5
NMS_IOU = .5
CAP = 100

def overlap(a, b):
    return max(0., min(a[1], b[1]) - max(a[0], b[0]))

def iou(a, b):
    n = overlap(a,b)
    d = (a[1]-a[0])+(b[1]-b[0])-n
    return n/d if d>0 else 0.

def union(intervals):
    out=[]
    for lo,hi in sorted((float(a),float(b)) for a,b in intervals if b>a):
        if not (math.isfinite(lo) and math.isfinite(hi)):
            raise ValueError('non-finite interval')
        if out and lo<=out[-1][1]:out[-1][1]=max(out[-1][1],hi)
        else:out.append([lo,hi])
    return out

def total(intervals):
    return sum(b-a for a,b in union(intervals))

def sort_key(x):
    return (-x['score'],x['span'][0],x['span'][1],x['point'])

def candidates(scores, spans_log1p, pts, valid, start, end):
    if not (len(scores)==len(spans_log1p)==len(pts)==len(valid)):
        raise ValueError('length mismatch')
    if not (math.isfinite(start) and math.isfinite(end) and end>start):
        raise ValueError('invalid source bounds')
    out=[];last=None
    for score,span,anchor,ok in zip(scores,spans_log1p,pts,valid):
        if not ok:continue
        score=float(score);anchor=float(anchor)
        if not (math.isfinite(anchor) and start<=anchor<=end and (last is None or anchor>last)):
            raise ValueError('invalid observed timestamp')
        last=anchor
        if not (0<=score<=1 and math.isfinite(score)):raise ValueError('invalid probability')
        if score<THRESHOLD:continue
        if len(span)!=2 or not all(math.isfinite(float(x)) and x>=0 for x in span):
            raise ValueError('invalid span offset')
        st=max(start,anchor-math.expm1(min(float(span[0]),12)))
        en=min(end,anchor+math.expm1(min(float(span[1]),12)))
        if en>st:out.append(dict(score=score,point=anchor,span=[st,en]))
    keep=[]
    for c in sorted(out,key=sort_key):
        if all(iou(c['span'],v['span'])<NMS_IOU for v in keep):
            keep.append(c)
        if len(keep)==CAP:break
    return keep

def covered_truth(spans, pts, valid):
    """Separate provider intervals with/without actual observed anchor coverage."""
    p=[float(t) for t,ok in zip(pts,valid) if ok]
    if any(not math.isfinite(t) for t in p) or any(a>=b for a,b in zip(p,p[1:])):
        raise ValueError('invalid observed PTS')
    good=[];censored=[]
    for a,b in spans:
        if not (math.isfinite(a) and math.isfinite(b) and b>a):raise ValueError('invalid provider interval')
        (good if any(a<=t<=b for t in p) else censored).append([float(a),float(b)])
    return good,censored

def ranked_metrics(queries, threshold):
    """Provider-label AP. Match each truth once within its clip/class.
    Unknown/unannotated queries and predictions inside unsampled truth are censored.
    This is not definitive real-world precision for nonexhaustive annotations.
    """
    truth={};ranked=[];censored=0;total_gt=0
    for q in queries:
        key=(q['clip'],q['label'])
        if key in truth:raise ValueError('duplicate query')
        gt=q['truth'];truth[key]=gt;total_gt+=len(gt)
        for p in q['predictions']:
            if not gt:
                censored+=1;continue
            # Censor a candidate that matches an unobserved provider interval,
            # unless it can also match an observed one at the same criterion.
            if (any(iou(p['span'],a)>=threshold for a in q.get('censored_truth',[]))
                and not any(iou(p['span'],a)>=threshold for a in gt)):
                censored+=1;continue
            ranked.append((key,p))
    ranked.sort(key=lambda row:(*sort_key(row[1]),row[0]))
    used={k:set() for k in truth};hits=[];tp=0
    for key,p in ranked:
        g=truth[key]
        choices=[(iou(p['span'],a),j) for j,a in enumerate(g) if j not in used[key]]
        best=max(choices,default=(0,-1),key=lambda v:(v[0],-v[1]))
        ok=best[0]>=threshold and best[1]>=0
        if ok:used[key].add(best[1]);tp+=1
        hits.append(int(ok))
    # Monotone precision envelope integrated over attained recall.
    precision=[];s=0
    for j,h in enumerate(hits,1):
        s+=h;precision.append(s/j)
    for j in range(len(precision)-2,-1,-1):precision[j]=max(precision[j],precision[j+1])
    ap=sum(p*h for p,h in zip(precision,hits))/total_gt if total_gt else None
    return dict(ap=ap,recall=tp/total_gt if total_gt else None,precision=tp/len(hits) if hits else (0. if total_gt else None),true_positive=tp,scored_predictions=len(hits),actual_events=total_gt,censored_predictions=censored)

def reviewed_false_alarm(predictions, reviewed):
    """Only verified absence seconds contribute to the denominator.
    Event count only for candidates strictly contained in reviewed absence;
    crossing unknown intervals contributes observable time but is censored as event.
    """
    r=union(reviewed);p=union(q['span'] for q in predictions)
    intersections=[[max(a[0],b[0]),min(a[1],b[1])] for a in r for b in p if overlap(a,b)>0]
    sec=total(r);false_sec=total(intersections)
    event=sum(any(a<=q['span'][0] and q['span'][1]<=b for a,b in r) for q in predictions)
    crossed=sum(any(overlap(a,q['span'])>0 for a in r) and not any(a[0]<=q['span'][0] and q['span'][1]<=a[1] for a in r) for q in predictions)
    return dict(reviewed_seconds=sec,false_alarm_seconds=false_sec,time_false_alarm_rate=false_sec/sec if sec else None,fully_contained_false_alarm_events=event,censored_crossing_events=crossed,events_per_reviewed_hour=event*3600/sec if sec else None)

def paired_group_bootstrap(a,b,seed=2702,n=2000):
    """Paired camera/day means over identical nonempty group keys."""
    if set(a)!=set(b) or not a:raise ValueError('different group coverage')
    if n<=0:raise ValueError('invalid resample count')
    keys=sorted(a);diff=[float(a[k])-float(b[k]) for k in keys]
    if not all(math.isfinite(x) for x in diff):raise ValueError('nonfinite group metric')
    rng=random.Random(seed);v=sorted(sum(rng.choice(diff) for _ in keys)/len(keys) for _ in range(n))
    return dict(groups=len(keys),mean_difference=sum(diff)/len(keys),ci95=[v[int(.025*(n-1))],v[int(.975*(n-1))]],seed=seed,resamples=n)

def summarize_queries(queries):
    """Per-class and micro metrics, positive-query top match and fragmentation."""
    if len({(q['clip'],q['label']) for q in queries})!=len(queries):raise ValueError('duplicate query')
    if any(q['label'] not in SUPPORTED for q in queries):raise ValueError('unsupported label')
    def stats(rows):
        pos=[q for q in rows if q['truth']]
        top=[max((iou(q['predictions'][0]['span'],a) for a in q['truth']),default=0.) if q['predictions'] else 0. for q in pos]
        fragments=[sum(overlap(p['span'],a)>0 for p in q['predictions']) for q in pos for a in q['truth']]
        absence=[reviewed_false_alarm(q['predictions'],q.get('reviewed',[])) for q in rows]
        secs=sum(v['reviewed_seconds'] for v in absence);false_sec=sum(v['false_alarm_seconds'] for v in absence)
        events=sum(v['fully_contained_false_alarm_events'] for v in absence)
        return dict(positive_queries=len(pos),top_iou50=sum(x>=.5 for x in top),mean_top_iou=sum(top)/len(top) if top else None,candidates=sum(len(q['predictions']) for q in rows),mean_fragment_count=sum(fragments)/len(fragments) if fragments else None,missed_top_queries=sum(x<.5 for x in top),reported_truth_censored=sum(len(q.get('censored_truth',[])) for q in rows),provider_label_metrics={str(t):ranked_metrics(rows,t) for t in (.3,.5,.7)},verified_absence_seconds=secs,false_alarm_seconds=false_sec,time_false_alarm_rate=false_sec/secs if secs else None,fully_contained_false_alarm_events=events,censored_crossing_events=sum(v['censored_crossing_events'] for v in absence),events_per_reviewed_hour=events*3600/secs if secs else None)
    return dict(micro=stats(queries),per_class={c:stats([q for q in queries if q['label']==c]) for c in SUPPORTED})
