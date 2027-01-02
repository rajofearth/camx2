"""Bounded exact-PTS pretrained X-CLIP projected tower trial; candidate-only."""
from __future__ import annotations
import pathlib,argparse,json,time,resource
import numpy as np
import onnxruntime as ort
from PIL import Image
from tokenizers import Tokenizer
import clip_index as c
import temporal_gate as v1
from movinet_windows import groups
PROTOCOL_SHA="9a38673eaa976084362af1f30c0f6757d3111c7f55f4076d08b2f976098c4101"
VIDEO_SHA="87a87b51ae52efa549e6e48f3a3b41f4fe0e5b91e154afcda5d9ac8dd1b975b4"
TEXT_SHA="c14df0fdda1ba530330e278b8fabeb0bfd9a58c8caa10dfdee38b6ea197d0afc"
PROCESSOR_SHA="3376c13ec67e5505734b3d5b61d51b7f753cb1896d9661171c25ad35afcb69b6"
TOKENIZER_SHA="f3dba9c5f2100fc09edb20622a18083f1fbf5041e4c0af371959bd7502428d44"
def session(path,digest):
    if c.sha(path)!=digest:raise ValueError("model digest")
    o=ort.SessionOptions();o.intra_op_num_threads=2;o.inter_op_num_threads=1
    return ort.InferenceSession(str(path),sess_options=o,providers=['CPUExecutionProvider'])
def pixels(frame,cfg):
    im=Image.fromarray(frame);w,h=im.size;s=224/min(w,h)
    im=im.resize((int(w*s),int(h*s)),Image.Resampling.BILINEAR);w,h=im.size
    im=im.crop(((w-224)//2,(h-224)//2,(w-224)//2+224,(h-224)//2+224))
    a=np.asarray(im,np.float32)/255
    return ((a-np.array(cfg['image_mean'],np.float32))/np.array(cfg['image_std'],np.float32)).transpose(2,0,1)
def padded(buf):
    if not 4<=len(buf)<=8:raise ValueError("frame count")
    return np.stack(list(buf)+[buf[-1]]*(8-len(buf)))[None]
def rank(scores,spans,gt):
    order=np.argsort(-scores,kind='stable');ranked=[spans[i].tolist() for i in order[:3]]
    best=[max([v1.iou(g,p) for p in ranked[:k] for g in gt],default=0.) for k in (1,3)]
    return dict(top1_hit=bool(gt) and best[0]>=.3,top3_hit=bool(gt) and best[1]>=.3,top1_iou=best[0],top3_iou=best[1],max_score=float(np.max(scores)),ranked_windows=ranked,scores=scores.tolist())
def main():
    p=argparse.ArgumentParser()
    for k in ("manifest","protocol","model_dir","video","clip_index","out"):p.add_argument(k,type=pathlib.Path)
    a=p.parse_args()
    protocol=json.loads(a.protocol.read_text())
    if c.sha(a.protocol)!=PROTOCOL_SHA or c.sha(a.manifest)!=protocol['manifest_sha256'] or a.video.name not in protocol['sources']:raise ValueError("wrong scope")
    src=next(s for s in json.loads(a.manifest.read_text())['sources'] if s['file']==a.video.name)
    if src['publisher_split']!='train' or c.sha(a.video)!=src['indexed_sha256']:raise ValueError("wrong source")
    if c.sha(a.model_dir/'preprocessor_config.json')!=PROCESSOR_SHA or c.sha(a.model_dir/'tokenizer.json')!=TOKENIZER_SHA:raise ValueError("processor digest")
    cfg=json.loads((a.model_dir/'preprocessor_config.json').read_text());start=time.monotonic()
    vis=session(a.model_dir/'video_tower.onnx',VIDEO_SHA);init=time.monotonic()-start
    with np.load(a.clip_index,allow_pickle=False) as z:
        pts=z['pts'];cv=c.normalize(z['vec']);duration=float(z['duration'])
        if str(z['video_sha256'])!=src['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("clip SHA")
    ws=groups(pts,duration);members={int(i):j for j,(ids,_) in enumerate(ws) for i in ids}
    forward=[];reverse=[];spans=[];cnt=[];clip=[];pts_rows=[];buf=[];active=None;seen=0;times=[]
    def flush():
        if not buf:return
        ids,s=ws[active]
        if len(ids)!=len(buf):raise ValueError("frame count parity")
        if len(buf)>=4:
            t=time.monotonic();f=c.get_embedding(vis,'video',{'pixel_values':padded(buf)})[0];r=c.get_embedding(vis,'video',{'pixel_values':padded(buf[::-1])})[0]
            times.append(time.monotonic()-t)
            forward.append(f);reverse.append(r);spans.append(s);cnt.append(len(buf));clip.append(cv[ids].mean(axis=0));pts_rows.append(pts[ids].tolist())
            print(f"window {len(spans)} count={len(buf)} both_directions={times[-1]:.3f}s",flush=True)
            if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss>4*1024*1024 or time.monotonic()-start>300:raise RuntimeError("pilot resource cap")
        buf.clear()
    for i,(pt,fr) in enumerate(c.frames(a.video,min_interval=.25)):
        if i>=len(pts) or pt!=pts[i]:raise ValueError("PTS parity")
        seen=i+1;j=members.get(i)
        if j!=active:flush();active=j
        if j is not None:buf.append(pixels(fr,cfg))
    flush()
    if seen!=len(pts) or not spans:raise ValueError("incomplete input")
    # Release large vision session before text session to bound peak RSS.
    del vis
    import gc;gc.collect()
    video_wall=time.monotonic()-start;st=time.monotonic();text_sess=session(a.model_dir/'text_tower.onnx',TEXT_SHA);text_init=time.monotonic()-st
    tok=Tokenizer.from_file(str(a.model_dir/'tokenizer.json'));tok.enable_truncation(max_length=77);tok.enable_padding(length=77,pad_id=49407,pad_token='<|endoftext|>')
    text_clip=v1.TextEncoder();spans=np.array(spans);f=np.stack(forward);r=np.stack(reverse);clip=np.stack(clip);cnt=np.asarray(cnt);rows=[];text_times=[]
    for q in src['queries']:
        st=time.monotonic();e=tok.encode(q['text']);feeds={'input_ids':np.array([e.ids],np.int64),'attention_mask':np.array([e.attention_mask],np.int64)};x=c.get_embedding(text_sess,'text',feeds)[0];text_times.append(time.monotonic()-st)
        scores={'clip':clip@text_clip(q['text']),'xclip_forward':f@x,'xclip_reverse':r@x}
        row={'query':q['text'],'intervals':q['intervals'],'all_windows':{k:rank(v,spans,q['intervals']) for k,v in scores.items()},'complete8_only':{k:rank(v[cnt==8],spans[cnt==8],q['intervals']) for k,v in scores.items()} if np.any(cnt==8) else None}
        rows.append(row)
    report=dict(status="pretrained_candidate_ranking_development_only",file=a.video.name,source_sha256=src['indexed_sha256'],manifest_sha256=c.sha(a.manifest),protocol_sha256=c.sha(a.protocol),duration_s=duration,source_pts=seen,windows=len(spans),complete8=int(np.sum(cnt==8)),padded=int(np.sum(cnt<8)),skipped=len(ws)-len(spans),window_spans=spans.tolist(),window_source_pts=pts_rows,actual_sample_counts=cnt.tolist(),vision_init_s=init,video_wall_s=video_wall,vision_infer_both_s=sum(times),vision_infer_each_window_s=times,text_init_s=text_init,text_infer_query_s=text_times,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,full_wall_s=time.monotonic()-start,rows=rows)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('rows','window_source_pts','window_spans','vision_infer_each_window_s','text_infer_query_s','actual_sample_counts')}))
if __name__=='__main__':main()
