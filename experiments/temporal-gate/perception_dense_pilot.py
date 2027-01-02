"""Dense PTS visual-only sampling pilot, train sources only. No semantic scoring."""
import argparse,json,pathlib,time,resource,subprocess
import numpy as np
import clip_index as clip
def ingest(video,cadence):
    start=time.monotonic();encoder=clip.model("vision_model_quantized.onnx",clip.VISION_SHA)
    pts=[];batch=[];out=[];infer=0
    def flush():
        nonlocal infer
        if batch:
            t=time.monotonic();out.extend(clip.get_embedding(encoder,"image",{"pixel_values":np.stack(batch)}));infer+=time.monotonic()-t;batch.clear()
    for p,frame in clip.frames(video,min_interval=cadence):
        pts.append(p);batch.append(clip.pixels(frame))
        if len(batch)>=8:flush()
    flush()
    if not len(pts) or len(pts)!=len(out):raise ValueError("missing frame/embedding")
    return np.array(pts),np.asarray(out,np.float16),dict(wall_seconds=time.monotonic()-start,encode_seconds=infer,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
def coverage(s,pts):
    n=[int(np.sum((pts>=a)&(pts<=b))) for q in s["queries"] for a,b in q["intervals"]]
    return dict(intervals=len(n),zero_samples=sum(i==0 for i in n),less_than_two_samples=sum(i<2 for i in n))
def audit_pts(video,pts):
    frames=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_frames","-show_entries","frame=best_effort_timestamp_time","-of","json",str(video)]))["frames"]
    actual=np.array([float(v["best_effort_timestamp_time"]) for v in frames])
    error=max(float(min(abs(actual-p))) for p in pts)
    if error>.002:raise ValueError("dense/sample source timestamp mismatch")
    return error
def main():
    a=argparse.ArgumentParser();a.add_argument("root",type=pathlib.Path);a.add_argument("manifest",type=pathlib.Path);a.add_argument("output",type=pathlib.Path);a.add_argument("--id",required=True);a.add_argument("--compare-baseline",action="store_true");x=a.parse_args()
    source=next(s for s in json.loads(x.manifest.read_text())["sources"] if s["file"]==x.id+".mp4")
    if source["publisher_split"]!="train":raise ValueError("no holdout access")
    video=x.root/"silent"/source["file"]
    if clip.sha(video)!=source["indexed_sha256"]:raise ValueError("source hash mismatch")
    with np.load(x.root/"indices"/(source["file"]+".npz"),allow_pickle=False) as z:
        baseline=z["pts"];old_vec=z["vec"]
        if str(z["video_sha256"])!=source["indexed_sha256"]:raise ValueError("source mismatch")
    pts,vec,metrics=ingest(video,.25)
    dense=x.root/"indices"/(source["file"]+".4hz.npz")
    np.savez_compressed(dense,pts=pts,vec=vec,duration=clip.duration(video),video_sha256=clip.sha(video),encoder_sha256=clip.VISION_SHA)
    report=dict(status="train_sampling_coverage_only_not_semantic_evaluation",file=source["file"],group=source["group"],duration_s=clip.duration(video),
        baseline_1hz=dict(samples=len(baseline),**coverage(source,baseline)),dense_4hz=dict(samples=len(pts),**coverage(source,pts),index_bytes=dense.stat().st_size,**metrics),
        source_sha256=source["source_sha256"],indexed_sha256=source["indexed_sha256"],vision_sha256=clip.VISION_SHA,dense_sample_pts=pts.tolist())
    report["dense_4hz"]["source_pts_max_error_s"]=audit_pts(video,pts)
    if x.compare_baseline:
        bpts,bvec,bmetrics=ingest(video,1)
        if not np.array_equal(bpts,baseline) or not np.array_equal(bvec,old_vec):raise ValueError("1Hz baseline changed")
        report["baseline_1hz"].update(bmetrics,index_bytes=(x.root/"indices"/(source["file"]+".npz")).stat().st_size,exact_pts_vector_parity=True)
    x.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n");print(json.dumps({k:v for k,v in report.items() if k!="dense_sample_pts"},indent=2))
if __name__=="__main__":main()
