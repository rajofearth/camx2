"""Official MoViNet streaming backbone, sealed development windows only."""
from __future__ import annotations
import argparse,json,pathlib,time,resource
import numpy as np
from PIL import Image
from ai_edge_litert.interpreter import Interpreter
import clip_index as c
MODEL_SHA="6125b36e2485eeb5cc1fd6206cf5e5d70235593fbc84610d1dce97fe3aa9c2ac"
WINDOW=2.
def groups(pts,duration):
    pts=np.asarray(pts)
    if not len(pts) or np.any(np.diff(pts)<=0):raise ValueError("bad source PTS")
    # Actual midpoint sample support; avoid bridging a gap beyond .4s.
    out=[]
    for b in np.unique(np.floor(pts/WINDOW)):
        ii=np.flatnonzero(np.floor(pts/WINDOW)==b)
        if len(ii)<2:continue
        first,last=int(ii[0]),int(ii[-1])
        left=(pts[first-1]+pts[first])/2 if first and pts[first]-pts[first-1]<=.4 else pts[first]
        right=(pts[last]+pts[last+1])/2 if last+1<len(pts) and pts[last+1]-pts[last]<=.4 else pts[last]
        if last+1==len(pts):right=min(duration,pts[last]+.125)
        out.append((ii,[float(max(0,left)),float(min(duration,right))]))
    return out
def pixels(frame):
    # Letterboxed 320x180, square pad instead of distorting aspect.
    im=Image.fromarray(frame).resize((172,97),Image.Resampling.BILINEAR)
    sq=Image.new("RGB",(172,172));sq.paste(im,(0,37))
    return np.asarray(sq,dtype=np.float32)[None,None]/255.
class Model:
    def __init__(self,path):
        if c.sha(path)!=MODEL_SHA:raise ValueError("model digest mismatch")
        self.interpreter=Interpreter(model_path=str(path),num_threads=2)
        self.interpreter.allocate_tensors();self.runner=self.interpreter.get_signature_runner()
        ins=self.runner.get_input_details();outs=self.runner.get_output_details()
        if tuple(ins['image']['shape'])!=(1,1,172,172,3) or ins['image']['dtype']!=np.float32 or tuple(outs['logits']['shape'])!=(1,600):raise ValueError("unexpected specification")
        self.init={}
        for n,x in ins.items():
            if n=='image':continue
            if x['dtype'] not in (np.float32,np.int32) or x['quantization'][0]!=0:raise ValueError("external state differs")
            self.init[n]=np.zeros(x['shape'],dtype=x['dtype'])
        if set(self.init)!=set(outs)-{'logits'}:raise ValueError("state signature mismatch")
    def window(self,frames):
        state={k:v.copy() for k,v in self.init.items()}
        for f in frames:
            out=self.runner(**state,image=f)
            logits=out.pop('logits');state=out
        if not np.isfinite(logits).all():raise ValueError("nonfinite output")
        return logits[0].astype(np.float32)
def ingest(model,video,clip_index,out):
    start=time.monotonic();m=Model(model);load_s=time.monotonic()-start
    with np.load(clip_index,allow_pickle=False) as z:
        old=z['pts'];sha=str(z['video_sha256']);d=float(z['duration'])
        if sha!=c.sha(video) or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("input provenance mismatch")
    frames=[];pts=[]
    decode=time.monotonic()
    for p,f in c.frames(video,min_interval=.25):pts.append(p);frames.append(pixels(f))
    decode_s=time.monotonic()-decode;pts=np.asarray(pts)
    if not np.array_equal(pts,old):raise ValueError("CLIP sampling PTS differs from video model")
    win=groups(pts,d);forward=[];reverse=[];spans=[];lengths=[]
    fwd_s=rev_s=0.
    for ids,span in win:
        selected=[frames[int(i)] for i in ids];t=time.monotonic();forward.append(m.window(selected));fwd_s+=time.monotonic()-t
        t=time.monotonic();reverse.append(m.window(selected[::-1]));rev_s+=time.monotonic()-t;spans.append(span);lengths.append(len(ids))
    np.savez_compressed(out,pts=pts,spans=np.asarray(spans),forward=np.asarray(forward),reverse=np.asarray(reverse),duration=d,video_sha256=sha,model_sha256=MODEL_SHA)
    return dict(source_duration_s=d,frames=len(pts),windows=len(win),frames_per_window=lengths,model_load_s=load_s,decode_s=decode_s,forward_infer_s=fwd_s,reverse_infer_s=rev_s,forward_only_e2e_s=load_s+decode_s+fwd_s,full_diagnostic_wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,exact_clip_pts=True,bytes=out.stat().st_size)
def main():
    p=argparse.ArgumentParser();p.add_argument("model",type=pathlib.Path);p.add_argument("video",type=pathlib.Path);p.add_argument("clip_index",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("report",type=pathlib.Path);a=p.parse_args()
    report=ingest(a.model,a.video,a.clip_index,a.output);a.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps(report,allow_nan=False))
if __name__=='__main__':main()
