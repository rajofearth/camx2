"""V4 development starter inference (not independently validated). Explicit opt-in."""
import argparse,json,pathlib,time,hashlib
import numpy as np
import temporal_gate as v1
import temporal_representation_v4 as v4

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--experimental",action="store_true",required=True);cli.add_argument("--model",type=pathlib.Path,required=True)
    cli.add_argument("--query",required=True);cli.add_argument("--range",nargs=2,type=float);cli.add_argument("indices",nargs="+",type=pathlib.Path)
    args=cli.parse_args()
    if not 1<=len(args.indices)<=8:raise ValueError("choose 1–8 recording indices")
    if args.range and (not np.isfinite(args.range).all() or args.range[0]<0 or args.range[1]<args.range[0]):raise ValueError("invalid range")
    m=json.loads(args.model.read_text());proj=v4.projection()
    if m.get("status")!="development_starter_not_validated" or m.get("projection_sha256")!=hashlib.sha256(proj.tobytes()).hexdigest():raise ValueError("model or projection provenance mismatch")
    encoder=v1.TextEncoder();t=time.monotonic();q=encoder(args.query);out=[];seen=set()
    for idx in args.indices:
        with np.load(idx,allow_pickle=False) as z:
            if str(z["encoder_sha256"])!=v1.clip.VISION_SHA:raise ValueError("encoder mismatch")
            p=z["pts"];v=v1.clip.normalize(z["vec"]);sha=str(z["video_sha256"]);duration=float(z["duration"])
        if sha in seen:continue
        seen.add(sha)
        mask=np.ones(len(p),bool) if args.range is None else (p>=args.range[0])&(p<=args.range[1])
        ids=np.flatnonzero(mask);p=p[mask];v=v[mask]
        if not len(p):
            out.append(dict(recording=idx.name,sha256=sha,status="insufficient_samples_in_scope",candidate_spans=[],sample_citations=[]));continue
        scores=v@q;r=dict(pts=p,scores=scores,windows=v4.temporal_windows(p,v,proj),q_projected=v4.unit_p(q@proj))
        selected=v4.predict(r,m);spans=v1.group_intervals(p,selected,duration)
        out.append(dict(recording=idx.name,sha256=sha,status="requires_visual_verification" if spans else "insufficient_evidence",
                        candidate_spans=spans,samples_in_scope=len(p),sample_citations=[dict(sample_id=f"{sha}:{int(ids[i])}:{float(p[i]):.6f}",sample_pts_s=float(p[i])) for i in np.flatnonzero(selected)]))
    print(json.dumps(dict(status="development_starter_not_verified",query=args.query,wall_ms=1000*(time.monotonic()-t),recordings=out),indent=2,allow_nan=False))
if __name__=="__main__":main()
