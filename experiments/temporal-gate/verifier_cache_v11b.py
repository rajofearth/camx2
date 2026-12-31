"""Experimental local visual token cache, exact source/model/time/preprocess key.
No use for evidence confirmation; cache only speeds unverified verifier scoring.
"""
import argparse,pathlib,json,hashlib,os,tempfile,time,resource
import numpy as np
import clip_index as c
import smolvlm_verifier_v10 as v
PREPROCESS='ffmpeg exact PTS select abs<20us, 512x512 lanczos RGB, [0,1]*2-1, Q4 global 64 visual tokens per frame; verifier-v10'
def identity(sha,pts):
    if len(pts)!=4 or len(set(pts))!=4 or not np.isfinite(pts).all() or pts!=sorted(pts):raise ValueError('invalid ordered source timestamps')
    d=dict(source_sha256=sha,pts=pts,vision_sha256=v.MODEL_SHA['vision_encoder_q4.onnx'],preprocessing=PREPROCESS)
    return json.dumps(d,sort_keys=True,separators=(',',':'))
def cache_path(root,id):return root/(hashlib.sha256(id.encode()).hexdigest()+'.npz')
def valid(out):
    if out.shape!=(256,576) or out.dtype!=np.float32 or not np.isfinite(out).all():raise ValueError('invalid cached vision data')
    return out
def read(path,id):
    with np.load(path,allow_pickle=False) as z:
        if str(z['identity'])!=id:raise ValueError('cache identity mismatch')
        out=valid(z['value'])
        if str(z['value_sha'])!=hashlib.sha256(out.tobytes()).hexdigest():raise ValueError('cache integrity')
    return out
def write(path,id,out):
    out=valid(out)
    path.parent.mkdir(parents=True,exist_ok=True)
    # Atomic replacement; cache source and visual contents local only.
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.npz',delete=False) as f:
        tmp=pathlib.Path(f.name)
        try:
            np.savez_compressed(f,identity=np.array(id),value=out,value_sha=np.array(hashlib.sha256(out.tobytes()).hexdigest()))
        except Exception:
            tmp.unlink(missing_ok=True);raise
    os.replace(tmp,path)
MAX_ENTRIES=32
MAX_BYTES=32*1024*1024
def room(root):
    paths=list(root.glob('*.npz')) if root.exists() else []
    # Limit entries and reserve worst-case uncompressed tensor+metadata bytes.
    return len(paths)<MAX_ENTRIES and sum(q.stat().st_size for q in paths)+1024*1024<=MAX_BYTES
def retrieve(m,video,sha,pts,root):
    start=time.monotonic()
    if c.sha(video)!=sha:raise ValueError('source byte digest')
    id=identity(sha,pts);path=cache_path(root,id);decode_s=0.;vision_s=0.
    if path.exists():
        out=read(path,id);hit=True
    else:
        t=time.monotonic();pix,got=v.source_frames(video,sha,pts);decode_s=time.monotonic()-t
        t=time.monotonic();out=m.vision(pix);vision_s=time.monotonic()-t
        if room(root):write(path,id,out)
        hit=False
    return out,dict(hit=hit,wall_s=time.monotonic()-start,decode_s=decode_s,vision_s=vision_s,bytes=path.stat().st_size if path.exists() else 0)
def main():
    p=argparse.ArgumentParser()
    for k in ('pairs','model','old','new','cache','out'):p.add_argument(k,type=pathlib.Path)
    a=p.parse_args()
    if c.sha(a.pairs)!=v.PAIR_SHA:raise ValueError('protocol')
    rows=json.load(a.pairs.open())['rows'];row=rows[0]
    # This source and query were already consumed by V10. Repeated exact input
    # solely for performance/parity diagnostics, never use as fresh validation.
    vid=a.new/row['file']
    if not vid.exists():vid=a.old/row['file']
    t=time.monotonic();m=v.Model(a.model);init=time.monotonic()-t
    values=[];timings=[];scores=[]
    for i in range(3):
        t=time.monotonic();out,stats=retrieve(m,vid,row['source_sha256'],row['pts'],a.cache)
        vals=[];qt=[]
        for query in (row['positive'],row['negative']):
            q0=time.monotonic();vals.append(m.score(out,query,row['pts']));qt.append(time.monotonic()-q0)
        values.append(hashlib.sha256(out.tobytes()).hexdigest());timings.append(dict(**stats,decoder_s=qt,end_to_end_s=time.monotonic()-t));scores.append(vals)
    if not (len(set(values))==1 and scores[0]==scores[1]==scores[2]):raise ValueError('cache changed output')
    report=dict(status='timing_only_unverified_candidate_cache',source=row['file'],source_sha256=row['source_sha256'],pts=row['pts'],model_init_s=init,model_hashes=v.MODEL_SHA,input_preprocess=PREPROCESS,exact_visual_tensor_parity=True,exact_logit_parity=True,timings=timings,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,score_status='no validated presence or absence; cache may contain incorrect semantic output')
    a.out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
