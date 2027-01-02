"""Extract actual pooled spatiotemporal state, preserving exact trial logits."""
from __future__ import annotations
import argparse,json,pathlib,time,resource
import numpy as np
import clip_index as c
from movinet_windows import Model,MODEL_SHA,pixels,groups
def unit(v):
    x=np.asarray(v,dtype=np.float32)
    n=np.linalg.norm(x)
    if not np.isfinite(n) or n<=1e-8:raise ValueError("empty/nonfinite pooled state")
    return x/n
def feature_window(m,frames):
    state={k:v.copy() for k,v in m.init.items()}
    for f in frames:
        out=m.runner(**state,image=f);logits=out.pop('logits');state=out
    p=state['state_head_pool_buffer'];count=state['state_head_pool_frame_count']
    if p.shape!=(1,1,1,1,480) or count.shape!=(1,) or int(count[0])!=len(frames) or not np.isfinite(logits).all():raise ValueError("pooled state spec/parity")
    return logits[0].astype(np.float32),unit(p.reshape(480)/int(count[0]))
def ingest(model,video,clip_path,prior_path,out):
    start=time.monotonic();m=Model(model)
    with np.load(clip_path,allow_pickle=False) as z:
        pts=z['pts'];d=float(z['duration']);sha=str(z['video_sha256'])
        if sha!=c.sha(video) or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("source hash")
    windows=groups(pts,d);membership={int(i):j for j,(ids,_) in enumerate(windows) for i in ids}
    spans=[];forward=[];reverse=[];lf=[];lr=[];buf=[];active=None;seen=0;maxbuf=0
    def flush():
        if not buf:return
        ids,span=windows[active]
        if len(buf)!=len(ids):raise ValueError("missing window samples")
        log,vec=feature_window(m,buf);lf.append(log);forward.append(vec)
        log,vec=feature_window(m,buf[::-1]);lr.append(log);reverse.append(vec)
        spans.append(span);buf.clear()
    for i,(p,f) in enumerate(c.frames(video,min_interval=.25)):
        if i>=len(pts) or p!=pts[i]:raise ValueError("source PTS mismatch")
        seen=i+1;j=membership.get(i)
        if j!=active:flush();active=j
        if j is not None:buf.append(pixels(f));maxbuf=max(maxbuf,len(buf))
    flush()
    if seen!=len(pts) or len(spans)!=len(windows):raise ValueError("incomplete source")
    with np.load(prior_path,allow_pickle=False) as z:
        if str(z['video_sha256'])!=sha or str(z['model_sha256'])!=MODEL_SHA or not np.array_equal(z['pts'],pts) or not np.array_equal(z['spans'],spans) or not np.array_equal(z['forward'],lf) or not np.array_equal(z['reverse'],lr):raise ValueError("prior logits/PTS mismatch")
    np.savez_compressed(out,pts=pts,spans=np.asarray(spans),forward=np.asarray(forward),reverse=np.asarray(reverse),duration=d,video_sha256=sha,model_sha256=MODEL_SHA)
    return dict(source_duration_s=d,samples=seen,windows=len(spans),max_buffered_frames=maxbuf,wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,exact_prior_logits_pts=True,feature_dimension=480,bytes=out.stat().st_size)
def main():
    p=argparse.ArgumentParser();p.add_argument("model",type=pathlib.Path);p.add_argument("video",type=pathlib.Path);p.add_argument("clip_index",type=pathlib.Path);p.add_argument("prior",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);p.add_argument("report",type=pathlib.Path);a=p.parse_args()
    r=ingest(a.model,a.video,a.clip_index,a.prior,a.out);a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps(r))
if __name__=="__main__":main()
