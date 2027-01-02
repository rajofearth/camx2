"""Single script group training smoke, explicitly NOT cross-source validation."""
from __future__ import annotations
import argparse, json, pathlib, subprocess, hashlib, time
import numpy as np
import perception_import as imp
import temporal_gate as v1
import temporal_representation_v4 as v4

def verify_pts(src,record,video,index):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_frames","-show_entries","frame=best_effort_timestamp_time","-of","json",str(video)]))
    actual=np.array([float(x["best_effort_timestamp_time"]) for x in data["frames"]])
    if np.any(np.diff(actual)<=0):raise ValueError("non-monotonic source PTS")
    with np.load(index,allow_pickle=False) as z:
        pts=z["pts"];duration=float(z["duration"])
    if abs(actual[0])>.05:raise ValueError("nonzero start PTS not supported")
    sample_error=float(max(min(abs(actual-p)) for p in pts))
    # FFmpeg showinfo printed precision is limited.
    if sample_error>.002:raise ValueError("sample/source PTS mismatch")
    errs=[]
    for a in record["action_localisation"]:
        for frame,us in zip(a["frame_ids"],a["timestamps"]):
            if not 0<=frame<len(actual):raise ValueError("annotation frame out of bounds")
            errs.append(abs(actual[frame]-us/1e6))
    # Source annotations use frame index divided by average fps, so VFR
    # mismatches larger than half second are not treated as usable.
    if max(errs)>.5:raise ValueError("publisher intervals disagree with source PTS")
    return {"source_frames":len(actual),"sample_frames":len(pts),"duration_s":duration,
            "source_sample_max_error_s":sample_error,"annotation_endpoint_max_error_s":max(errs),
            "annotation_endpoint_median_error_s":float(np.median(errs)),
            "repeated_labels":sum(len(q["intervals"])>1 for q in src["queries"])}
def mode_windows(w,mode,seed):
    n=w.shape[1]//4
    if mode=="ordered":return w.copy()
    if mode=="center":
        c=w[:,n:2*n];return np.concatenate([c,c,c,np.zeros_like(c)],axis=1)
    if mode=="shuffled":
        # Keep center, randomly swap temporal direction per window using fixed seed.
        out=w.copy();swap=np.random.default_rng(seed).random(len(w))<.5
        out[swap,:n]=w[swap,2*n:3*n];out[swap,2*n:3*n]=w[swap,:n];out[swap,3*n:]=-w[swap,3*n:]
        return out
    raise ValueError(mode)
def main():
    p=argparse.ArgumentParser();p.add_argument("root",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);a=p.parse_args()
    root=a.root;ann=imp.load_annotations(root/"sample_annotations.zip");probe=json.loads((root/"probe.json").read_text())
    sources=[]
    for rec in probe["selected"]:
        id=rec["id"];name=id+".mp4";vid=root/"silent"/name
        checks=verify_pts(rec,ann[id],vid,root/"indices"/(name+".npz"))
        # Explicit visual scan of full-duration 1 Hz contact sheets; these are
        # obvious scene/object negatives, not hard negatives or exhaustive events.
        q=rec["queries"]+[{"text":"A car driving through the kitchen","intervals":[]},{"text":"An aircraft flying across the scene","intervals":[]},{"text":"A dog running across the kitchen counter","intervals":[]}]
        sources.append(dict(file=name,publisher_split="train",group="perception-test-script-hot-drink",
            source_sha256=rec["sample_member_sha256"],indexed_sha256=v1.clip.sha(vid),attribution="DeepMind Perception Test, CC BY 4.0",
            queries=q,pts_audit=checks,negative_review="Manually reviewed full-duration 1 Hz contact sheet; scene-level obvious negatives only; not dense frame verification."))
    proj=v4.projection();encoder=v1.TextEncoder();rows=v4.build_rows(sources,root/"indices",encoder,proj)
    results={}
    for mode in ("ordered","center","shuffled"):
        r=[dict(x,windows=mode_windows(x["windows"],mode,20261231+i)) for i,x in enumerate(rows)]
        start=time.monotonic();m=v4.fit(r,proj)
        results[mode]={"training_only":v1.evaluation(r,lambda x:v4.predict(x,m)),
          "objective":m["loss_history"],"model_parameters":m["parameter_count"],"train_windows":m["training_query_windows"],"fit_s":time.monotonic()-start}
    a.output.write_text(json.dumps(dict(status="same_script_training_only_no_independent_evaluation",sources=sources,
        train_groups=1,validation_groups=0,heldout_groups=0,results=results),indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
