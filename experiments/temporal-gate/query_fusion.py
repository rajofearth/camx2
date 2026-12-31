"""V3 research inference. Not an event detector; explicit --experimental only."""
import argparse,json,pathlib,time
import numpy as np
import temporal_gate as v1
import temporal_fusion_v3 as v3

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--experimental",action="store_true",required=True)
    p.add_argument("--model",required=True,type=pathlib.Path)
    p.add_argument("--query",required=True)
    p.add_argument("--range",nargs=2,type=float)
    p.add_argument("--recording",action="append",nargs=2,metavar=("SEMANTIC_INDEX","MOTION_INDEX"),required=True)
    a=p.parse_args()
    if not 1<=len(a.recording)<=8:raise ValueError("choose 1–8 recordings")
    if a.range and (not np.isfinite(a.range).all() or a.range[0]<0 or a.range[1]<a.range[0]):raise ValueError("invalid requested range")
    model=json.loads(a.model.read_text())
    if model.get("status")!="research_candidate_not_verified" or model.get("action_anchors")!=v3.ACTION_ANCHORS:raise ValueError("model provenance unknown")
    encoder=v1.TextEncoder();basis=np.stack([encoder(q) for q in v3.ACTION_ANCHORS]);t=time.monotonic();query=encoder(a.query);results=[];seen=set()
    for ip,mp in a.recording:
        with np.load(ip,allow_pickle=False) as z:
            sha=str(z["video_sha256"]);p=z["pts"];v=v1.clip.normalize(z["vec"]);duration=float(z["duration"])
            if str(z["encoder_sha256"])!=v1.clip.VISION_SHA:raise ValueError("encoder mismatch")
        if sha in seen:continue
        seen.add(sha)
        with np.load(mp,allow_pickle=False) as z:
            if str(z["video_sha256"])!=sha or not np.array_equal(p,z["pts"]):raise ValueError("motion index mismatch")
            m=z["motion"]
        keep=np.ones(len(p),dtype=bool) if not a.range else (p>=a.range[0])&(p<=a.range[1])
        ids=np.flatnonzero(keep);p=p[keep];v=v[keep];m=m[keep]
        if not len(p):
            results.append(dict(recording=pathlib.Path(ip).name,sha256=sha,status="insufficient_samples_in_scope",candidate_spans=[],sample_citations=[]));continue
        scores=v@query;r=dict(pts=p,scores=scores,motion=m,action_affinity=basis@query)
        mask=v3.predict(r,model);spans=v1.group_intervals(p,mask,duration)
        cited=[dict(sample_id=f"{sha}:{int(ids[i])}:{float(p[i]):.6f}",sample_pts_s=float(p[i]),cosine=float(scores[i])) for i in np.flatnonzero(mask)]
        results.append(dict(recording=pathlib.Path(ip).name,sha256=sha,status="requires_visual_verification" if spans else "insufficient_evidence",candidate_spans=spans,samples_in_scope=len(p),sample_citations=cited))
    print(json.dumps(dict(status="research_only_not_verified",query=a.query,wall_ms=1000*(time.monotonic()-t),recordings=results),indent=2,allow_nan=False))
if __name__=="__main__":main()
