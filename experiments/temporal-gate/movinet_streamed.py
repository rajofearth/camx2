"""Memory-bounded true same-window MoViNet stream with exact prior PTS.
Caches at most one 2-second window of resized inputs, not whole video.
"""
from __future__ import annotations
import argparse,json,pathlib,time,resource
import numpy as np
import clip_index as c
from movinet_windows import Model,MODEL_SHA,pixels,groups
def ingest(model,video,clip_index,out):
    start=time.monotonic();m=Model(model);load=time.monotonic()-start
    with np.load(clip_index,allow_pickle=False) as z:
        old=z["pts"];sha=str(z["video_sha256"]);d=float(z["duration"])
        if sha!=c.sha(video) or str(z["encoder_sha256"])!=c.VISION_SHA:raise ValueError("source provenance")
    windows=groups(old,d);membership={int(i):j for j,(ids,_) in enumerate(windows) for i in ids}
    fwd=[];rev=[];saved=[];active=None;buf=[];seen=0;fs=rs=0.;max_buffer=0
    def flush():
        nonlocal fs,rs
        if not buf:return
        ids,span=windows[active]
        if len(buf)!=len(ids):raise ValueError("incomplete sampled window")
        t=time.monotonic();fwd.append(m.window(buf));fs+=time.monotonic()-t
        t=time.monotonic();rev.append(m.window(buf[::-1]));rs+=time.monotonic()-t;saved.append(span);buf.clear()
    for i,(p,f) in enumerate(c.frames(video,min_interval=.25)):
        if i>=len(old) or p!=old[i]:raise ValueError("source PTS differs from CLIP")
        seen=i+1;j=membership.get(i)
        if j!=active:
            flush();active=j
        if j is not None:
            buf.append(pixels(f));max_buffer=max(max_buffer,len(buf))
    flush()
    if seen!=len(old) or len(fwd)!=len(windows):raise ValueError("incomplete source")
    np.savez_compressed(out,pts=old,spans=np.asarray(saved),forward=np.asarray(fwd),reverse=np.asarray(rev),duration=d,video_sha256=sha,model_sha256=MODEL_SHA)
    return dict(frames=seen,windows=len(windows),max_buffered_frames=max_buffer,model_load_s=load,forward_infer_s=fs,reverse_infer_s=rs,full_diagnostic_wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,exact_clip_pts=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("model",type=pathlib.Path);p.add_argument("video",type=pathlib.Path);p.add_argument("clip_index",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("report",type=pathlib.Path);a=p.parse_args()
    r=ingest(a.model,a.video,a.clip_index,a.output);a.report.write_text(json.dumps(r,indent=2,allow_nan=False));print(json.dumps(r))
if __name__=="__main__":main()
