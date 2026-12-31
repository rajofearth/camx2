"""Explicit opt-in research candidate search over 1–8 independent recording indices."""
import argparse,json,pathlib,time
import numpy as np
import temporal_gate as v1
import temporal_gate_v2 as v2

def search(indices,query,model,variant,start=None,end=None):
    if not 1<=len(indices)<=8:raise ValueError("select 1–8 recording indices")
    if start is not None and (not np.isfinite(start) or not np.isfinite(end) or start<0 or end<start):raise ValueError("invalid range")
    encoder=v1.TextEncoder();t=time.monotonic();q=encoder(query)
    results=[];seen=set()
    for p in indices:
        with np.load(p,allow_pickle=False) as z:
            if str(z["encoder_sha256"])!=v1.clip.VISION_SHA:raise ValueError("encoder digest mismatch")
            pts=z["pts"];vec=v1.clip.normalize(z["vec"]);sha=str(z["video_sha256"]);duration=float(z["duration"])
        if sha in seen:continue
        seen.add(sha)
        include=np.ones(len(pts),dtype=bool) if start is None else (pts>=start)&(pts<=end)
        ids=np.flatnonzero(include);pts=pts[include];vec=vec[include]
        if not len(pts):
            results.append(dict(recording=p.name,sha256=sha,status="insufficient_samples_in_scope",candidates=[]));continue
        scores=vec@q;features=v1.temporal_features(pts,scores)
        row=dict(pts=pts,scores=scores,x=features)
        mask=v2.predict(row,model) if variant=="v2" else v1.predict_gate(row,model)
        spans=v1.group_intervals(pts,mask,duration)
        # Point citations are exact emitted sample PTS; spans are merely candidate approximations.
        citations=[dict(sample_id=f"{sha}:{int(ids[i])}:{float(pts[i]):.6f}",sample_pts_s=float(pts[i]),cosine=float(scores[i])) for i in np.flatnonzero(mask)]
        results.append(dict(recording=p.name,sha256=sha,status="requires_visual_verification" if spans else "insufficient_evidence",
                            samples_in_scope=len(pts),candidates=spans,sample_citations=citations))
    return dict(status="research_only_not_verified",query=query,variant=variant,wall_ms=1000*(time.monotonic()-t),recordings=results)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--experimental",action="store_true",required=True,help="Opt in to an unverified learned candidate generator")
    a.add_argument("--variant",choices=["v1","v2"],required=True);a.add_argument("--model",type=pathlib.Path,required=True)
    a.add_argument("--query",required=True);a.add_argument("--range",nargs=2,type=float);a.add_argument("indices",nargs="+",type=pathlib.Path)
    args=a.parse_args(); m=json.loads(args.model.read_text())
    if m.get("status")!="research_candidate_not_verified":raise ValueError("model provenance not recognized")
    print(json.dumps(search(args.indices,args.query,m,args.variant,*(args.range or (None,None))),indent=2,allow_nan=False))
