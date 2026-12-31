"""Reuse a single dense scan to build fixed4 and selected adaptive index.
Offline batch evaluation only; actual adaptive runtime measured separately.
"""
from __future__ import annotations
import argparse,json,pathlib,time,resource
import numpy as np
import adaptive_sampling as a
import clip_index as c

def paired(video,dense,adapt):
    start=time.monotonic();enc=c.model("vision_model_quantized.onnx",c.VISION_SHA)
    pts=[];vec=[];batch=[];block=[];selected=[];number=None;prev=None
    def flush():
        if batch:vec.extend(c.get_embedding(enc,'image',{'pixel_values':np.stack(batch)}));batch.clear()
    for t,frame in c.frames(video,min_interval=.25):
        gray=a.thumbnail(frame);m=a.motion(prev,gray);prev=gray
        n=int(np.floor(t/a.BLOCK_SECONDS))
        if number is not None and number!=n:
            selected.extend(i for _,_,i in a.select_block(block,number));block=[]
        number=n;block.append((t,m,len(pts)))
        pts.append(t);batch.append(c.pixels(frame))
        if len(batch)>=8:flush()
    if block:selected.extend(i for _,_,i in a.select_block(block,number))
    flush();pts=np.asarray(pts);vec=np.asarray(vec,np.float16);idx=np.asarray(selected)
    d=c.duration(video);sha=c.sha(video)
    for dest,p,v in ((dense,pts,vec),(adapt,pts[idx],vec[idx])):
        np.savez_compressed(dest,pts=p,vec=v,duration=d,video_sha256=sha,encoder_sha256=c.VISION_SHA)
    return dict(dense_samples=len(pts),adaptive_samples=len(idx),duration_s=d,paired_wall_s=time.monotonic()-start,paired_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,dense_pts=pts.tolist(),adaptive_pts=pts[idx].tolist(),note="paired offline index reuse; not standalone adaptive latency")
def main():
    p=argparse.ArgumentParser();p.add_argument("video",type=pathlib.Path);p.add_argument("dense",type=pathlib.Path);p.add_argument("adaptive",type=pathlib.Path);p.add_argument("report",type=pathlib.Path);a=p.parse_args();r=paired(a.video,a.dense,a.adaptive);a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in r.items() if not k.endswith('_pts')}))
if __name__=='__main__':main()
