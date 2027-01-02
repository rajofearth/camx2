"""Build semantic + motion indices in one sequential decode; no query/model labels."""
import argparse,json,pathlib,time
import numpy as np
import temporal_gate as v1
from temporal_fusion_v3 import motion_pair, MOTION_NAMES

def ingest(video,index,motion_out):
    t=time.monotonic();encoder=v1.clip.model("vision_model_quantized.onnx",v1.clip.VISION_SHA)
    rows=[];output=[];batch=[];motion=[];prev=None
    def flush():
        if batch:
            output.extend(v1.clip.get_embedding(encoder,"image",{"pixel_values":np.stack(batch)}))
            batch.clear()
    for pts,frame in v1.clip.frames(video):
        rows.append(float(pts));batch.append(v1.clip.pixels(frame))
        gray=frame[::3,::3].astype(np.float32).mean(axis=2)/255
        motion.append(np.zeros(len(MOTION_NAMES)) if prev is None else motion_pair(prev,gray));prev=gray
        if len(batch)>=8:flush()
    flush()
    if not rows or len(rows)!=len(output) or len(rows)!=len(motion):raise ValueError("unaligned frame, embedding or motion")
    # Match the separate-index quantization contract before embedding differences.
    vec16=np.asarray(output,np.float16);vec=v1.clip.normalize(vec16)
    delta=np.zeros(len(vec));delta[1:]=1-np.sum(vec[1:]*vec[:-1],axis=1)
    mov=np.column_stack([np.asarray(motion),delta]);first=np.zeros(len(rows));first[0]=1.
    if len(rows)>1:mov[0]=mov[1]
    mov=np.column_stack([mov,first]);pts=np.array(rows)
    sha=v1.clip.sha(video);duration=v1.clip.duration(video)
    if index.resolve()==motion_out.resolve(): raise ValueError("distinct outputs required")
    np.savez_compressed(index,pts=pts,vec=vec16,duration=duration,video_sha256=sha,encoder_sha256=v1.clip.VISION_SHA)
    np.savez_compressed(motion_out,pts=pts,motion=mov,video_sha256=sha,encoder_sha256=v1.clip.VISION_SHA)
    return dict(seconds=time.monotonic()-t,samples=len(rows),duration_s=duration,semantic_bytes=index.stat().st_size,motion_bytes=motion_out.stat().st_size)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("video",type=pathlib.Path);p.add_argument("index",type=pathlib.Path);p.add_argument("motion",type=pathlib.Path);a=p.parse_args()
    print(json.dumps(ingest(a.video,a.index,a.motion),allow_nan=False))
