import json,sys,types,pathlib,time,platform
import psutil,numpy as np
sys.modules["resource"]=types.ModuleType("resource")
from movinet_windows import Model,pixels,groups,MODEL_SHA
import clip_index as c
r=pathlib.Path.cwd();v=r/"video_11430.mp4";m=r/"models"/"movinet-official.tflite"
assert c.sha(v)=="f18ff32adf868598d92bce3a48e0e824e0b20062402a33001fc7e094122f2452"
assert c.sha(m)==MODEL_SHA
source=json.loads((r/"native-report-verified.json").read_text());old=np.asarray(source["results"]["4"]["pts"]);duration=c.duration(v)
start=time.perf_counter();model=Model(m);load=time.perf_counter()-start
windows=groups(old,duration);membership={int(i):j for j,(ids,_) in enumerate(windows) for i in ids}
buf=[];active=None;logits=[];elapsed=0.;maxbuf=0
def flush():
    global elapsed
    if buf:
        assert len(buf)==len(windows[active][0]);t=time.perf_counter();logits.append(model.window(buf));elapsed+=time.perf_counter()-t;buf.clear()
for i,(pts,frame) in enumerate(c.frames(v,min_interval=.25)):
    assert pts==old[i];j=membership.get(i)
    if j!=active:flush();active=j
    if j is not None:buf.append(pixels(frame));maxbuf=max(maxbuf,len(buf))
flush();assert i+1==len(old) and len(logits)==len(windows) and np.isfinite(logits).all()
wall=time.perf_counter()-start;mi=psutil.Process().memory_info()
report=dict(architecture=platform.machine(),python=platform.python_version(),litert_version="2.5.1",model_sha256=MODEL_SHA,source_original_sha256=source["source_original_sha256"],source_silent_sha256=c.sha(v),duration_s=duration,frames=len(old),windows=len(windows),sample_pts=old.tolist(),exact_cloud_clip_pts=source["dense_pts_exact_cloud_parity"],max_buffered_frames=maxbuf,model_load_s=load,infer_s=elapsed,wall_s=wall,peak_wset_bytes=getattr(mi,"peak_wset",None),cpu_threads=2,accelerator="CPU only",status="native_train_smoke_not_semantic_evaluation")
(r/"native-movinet-report.json").write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!="sample_pts"},indent=2))
