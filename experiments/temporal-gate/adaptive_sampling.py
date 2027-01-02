"""Bounded one-pass adaptive video candidate sampling (research, no default change).

Decode at true >=.25s source PTS; select at most four embeddings per 2s
block. Keep nearest actual samples to integer seconds, spend remaining two
slots on high local pixel change. Never use labels or query scores to select.
Motion score includes global illumination/camera changes; not action truth.
"""
from __future__ import annotations
import argparse,json,pathlib,time,resource
import numpy as np
import clip_index as clip
BLOCK_SECONDS=2.0
MAX_PER_BLOCK=4
MOTION_FLOOR=2.0/255.0

def thumbnail(frame):
    # Fast fixed-grid luminance proxy; does not retain large full frame history.
    return frame[::4,::4].astype(np.float32).mean(axis=2)/255.
def motion(prev,cur):
    if prev is None:return 0.
    delta=np.abs(cur-prev)
    # Mean + upper percentile to avoid averaging tiny subject movement into background.
    return float(.5*delta.mean()+.5*np.quantile(delta,.9))
def select_block(block,number):
    if not block:return []
    times=np.asarray([x[0] for x in block])
    if np.any(np.diff(times)<=0):raise ValueError("nonmonotonic block")
    origin=number*BLOCK_SECONDS; keep=set()
    # Ensure bounded 1s background cadence at observed nearest timestamps within block.
    for target in (origin,origin+1):
        if target<=times[-1]+.125:keep.add(int(np.argmin(np.abs(times-target))))
    # Always return at least one actual sample per nonempty block.
    if not keep:keep.add(0)
    for i in sorted(range(len(block)),key=lambda i:(-block[i][1],i)):
        if len(keep)>=MAX_PER_BLOCK:break
        if block[i][1]>=MOTION_FLOOR:keep.add(i)
    return [block[i] for i in sorted(keep)]
def adaptive_frames(video):
    prev=None;block=[];number=None
    for pts,frame in clip.frames(video,min_interval=.25):
        gray=thumbnail(frame);value=motion(prev,gray);prev=gray
        n=int(np.floor(pts/BLOCK_SECONDS))
        if number is not None and number!=n:
            yield from select_block(block,number);block=[]
        number=n;block.append((pts,value,frame))
    if block:yield from select_block(block,number)
def ingest(video,out,mode):
    if mode not in ('fixed1','fixed4','adaptive'):raise ValueError(mode)
    start=time.monotonic();encoder=clip.model("vision_model_quantized.onnx",clip.VISION_SHA);init=time.monotonic()-start
    pts=[];scores=[];batch=[];vec=[];infer=0.
    def flush():
        nonlocal infer
        if batch:
            t=time.monotonic();vec.extend(clip.get_embedding(encoder,'image',{'pixel_values':np.stack(batch)}))
            infer+=time.monotonic()-t;batch.clear()
    frames=adaptive_frames(video) if mode=='adaptive' else ((p,0.,f) for p,f in clip.frames(video,min_interval=1 if mode=='fixed1' else .25))
    for p,m,frame in frames:
        pts.append(p);scores.append(m);batch.append(clip.pixels(frame))
        if len(batch)>=8:flush()
    flush()
    if not len(pts) or len(pts)!=len(vec) or np.any(np.diff(pts)<=0):raise ValueError("missing/mismatched samples")
    duration=clip.duration(video)
    np.savez_compressed(out,pts=np.array(pts),vec=np.asarray(vec,np.float16),duration=duration,video_sha256=clip.sha(video),encoder_sha256=clip.VISION_SHA)
    return dict(mode=mode,samples=len(pts),duration_s=duration,wall_s=time.monotonic()-start,model_init_s=init,encode_s=infer,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,index_bytes=out.stat().st_size,max_gap_s=float(max(np.diff(pts),default=0.)),sample_pts=pts)
def main():
    p=argparse.ArgumentParser();p.add_argument("video",type=pathlib.Path);p.add_argument("index",type=pathlib.Path);p.add_argument("report",type=pathlib.Path);p.add_argument("--mode",choices=['fixed1','fixed4','adaptive'],required=True);a=p.parse_args()
    r=ingest(a.video,a.index,a.mode);a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in r.items() if k!='sample_pts'}))
if __name__=='__main__':main()
