import pathlib,zipfile,hashlib,subprocess,sys,types,time,json,platform
import numpy as np
import psutil
# resource is POSIX-only. Vision import requires it but no resource calls are made.
sys.modules["resource"]=types.ModuleType("resource")
import clip_index as c
import perception_import as p
root=pathlib.Path.cwd()
def run():
    original=root/"original.mp4"; silent=root/"video_11430.mp4"
    remote=p.RangeZip(cap=50_000_000)
    with zipfile.ZipFile(remote) as z:
        data=z.read(p.selected_member(z,"video_11430"))
    digest=hashlib.sha256(data).hexdigest()
    assert digest=="636ef43203138faa372675f24d229cf8b0d88b6f680edaee40891bbfdc73e2e9"
    original.write_bytes(data)
    subprocess.run(["ffmpeg","-v","error","-threads","2","-y","-i",str(original),"-map","0:v:0","-c:v","copy","-an",str(silent)],check=True)
    original.unlink()
    print("download bytes",remote.transferred,"original SHA",digest,"silent SHA",c.sha(silent),flush=True)
    # Windows ffmpeg remux container hash may differ; compare actual sample PTS separately.
    results={}
    for hz in (1,4):
        start=time.perf_counter();enc=c.model("vision_model_quantized.onnx",c.VISION_SHA);init=time.perf_counter()-start
        pts=[];batch=[];vec=[];infer=0
        def flush():
            nonlocal infer
            if batch:
                t=time.perf_counter();vec.extend(c.get_embedding(enc,"image",{"pixel_values":np.stack(batch)}));infer+=time.perf_counter()-t;batch.clear()
        for ts,frame in c.frames(silent,min_interval=1/hz):
            pts.append(ts);batch.append(c.pixels(frame))
            if len(batch)>=8:flush()
        flush()
        assert len(pts)==len(vec) and np.isfinite(vec).all()
        rss=psutil.Process().memory_info()
        results[str(hz)]={"samples":len(pts),"pts":pts,"wall_s":time.perf_counter()-start,"init_s":init,"inference_s":infer,"working_set_bytes":rss.rss,"peak_wset_bytes":getattr(rss,"peak_wset",None)}
        del enc
    report=dict(architecture=platform.machine(),python=platform.python_version(),onnxruntime=c.ort.__version__,provider="CPUExecutionProvider",source_original_sha256=digest,source_silent_sha256=c.sha(silent),vision_sha256=c.VISION_SHA,source_duration_s=c.duration(silent),transfer_bytes=remote.transferred,results=results)
    (root/"native-report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__":
    run()
