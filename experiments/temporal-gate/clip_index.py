"""Experimental local-only sparse video retrieval. Similarity candidates, not verified events."""
import argparse, pathlib, subprocess, threading, queue, re, json, hashlib, time, resource, sys, fractions, os
import numpy as np
from PIL import Image
import onnxruntime as ort
from tokenizers import Tokenizer
ROOT=pathlib.Path(os.environ.get('CAMX2_GATE_ROOT', pathlib.Path(__file__).resolve().parent))
VISION_SHA='583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299'
TEXT_SHA='73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a'
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  while b:=f.read(1024*1024): h.update(b)
 return h.hexdigest()
def model(name,expected):
 p=ROOT/'models'/name
 if sha(p)!=expected: raise ValueError('unexpected model digest')
 o=ort.SessionOptions();o.intra_op_num_threads=2;o.inter_op_num_threads=1
 return ort.InferenceSession(str(p),sess_options=o,providers=['CPUExecutionProvider'])
def normalize(x):
 x=np.asarray(x,dtype=np.float32)
 if not np.isfinite(x).all():raise ValueError('invalid embedding')
 n=np.linalg.norm(x,axis=-1,keepdims=True)
 if (n<=1e-8).any():raise ValueError('zero embedding')
 return x/n
def pixels(frame):
 # Standard CLIP resize shortest edge 224 then center crop, bicubic RGB
 im=Image.fromarray(frame); w,h=im.size;s=224/min(w,h)
 im=im.resize((round(w*s),round(h*s)),Image.Resampling.BICUBIC)
 w,h=im.size; im=im.crop(((w-224)//2,(h-224)//2,(w-224)//2+224,(h-224)//2+224))
 a=np.asarray(im,np.float32)/255
 a=(a-np.array([.48145466,.4578275,.40821073],np.float32))/np.array([.26862954,.26130258,.27577711],np.float32)
 return a.transpose(2,0,1)
def get_embedding(sess,kind,feeds):
 outs=sess.run(None,feeds)
 for o,v in zip(sess.get_outputs(),outs):
  if o.name in (kind+'_embeds',kind+'_embeddings') and v.ndim==2:return normalize(v)
 raise ValueError('embedding output unavailable: '+str([(o.name,v.shape) for o,v in zip(sess.get_outputs(),outs)]))
def frames(p,min_interval=1):
 if not .1<=min_interval<=1:raise ValueError("experimental sample interval outside bounds")
 # actual source PTS emitted by showinfo; not a synthetic CFR counter
 w,h=320,180
 probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,display_aspect_ratio','-of','json',str(p)]))['streams'][0]
 try: ratio=float(fractions.Fraction(probe['display_aspect_ratio'].replace(':','/')))
 except (ValueError,KeyError,ZeroDivisionError):ratio=probe['width']/probe['height']
 if not .05<=ratio<=20:raise ValueError('unsupported display aspect ratio')
 sw=max(2,round(min(w,h*ratio)/2)*2);sh=max(2,round(min(h,w/ratio)/2)*2)
 fil=f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{min_interval})',scale={sw}:{sh},setsar=1,pad=320:180:(ow-iw)/2:(oh-ih)/2,format=rgb24,showinfo"
 cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','info','-threads','2','-i',str(p),'-map','0:v:0','-an','-vf',fil,'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','pipe:1']
 proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
 q=queue.Queue();tail=[]
 def drain():
  for line in proc.stderr:
   s=line.decode('utf-8','replace')
   if 'showinfo' in s:
    m=re.search(r'\bn:\s*(\d+).*?\bpts_time:\s*([-+0-9.eE]+)',s)
    if m:q.put((int(m.group(1)),float(m.group(2))))
   tail.append(s);del tail[:-16]
  q.put(None)
 thread=threading.Thread(target=drain,daemon=True);thread.start()
 try:
  i=0;prev=-float('inf')
  while True:
   raw=bytearray()
   while len(raw)<w*h*3:
    b=proc.stdout.read(w*h*3-len(raw))
    if not b:break
    raw.extend(b)
   if not raw:break
   if len(raw)!=w*h*3:raise ValueError('truncated frame')
   obj=q.get(timeout=20)
   if obj is None or obj[0]!=i or obj[1]<=prev:raise ValueError('bad PTS pairing')
   i+=1;prev=obj[1]
   yield prev,np.frombuffer(raw,np.uint8).reshape(h,w,3)
  if proc.wait()!=0:raise ValueError('ffmpeg decode failed: '+''.join(tail))
  if q.get(timeout=20) is not None:raise ValueError('unpaired PTS')
 finally:
  if proc.poll() is None:proc.kill();proc.wait()
  thread.join(5)
def duration(p):
 a=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(p)]))
 d=float(a['format']['duration'])
 if not 0<d<=7200:raise ValueError('duration out of lab bounds')
 return d
def ingest(p,out):
 t=time.monotonic();d=duration(p);vid=sha(p);s=model('vision_model_quantized.onnx',VISION_SHA);init=time.monotonic()-t
 rows=[];vec=[];batch=[];prev=None;last=-1e9;next_regular=0;scan=0;enc_sec=0;motion_count=0;regular_count=0; per_minute={}
 def flush():
  nonlocal enc_sec
  if not batch:return
  start=time.monotonic();vec.extend(get_embedding(s,'image',{'pixel_values':np.stack(batch)}))
  enc_sec+=time.monotonic()-start;batch.clear()
 for ts,frame in frames(p):
  scan+=1
  grey=frame[::4,::4].astype(np.float32).mean(axis=2)
  delta=0 if prev is None else float(np.abs(grey-prev).mean()/255);prev=grey
  regular=ts>=next_regular
  if regular:
   next_regular=5*(int(ts//5)+1)
  minute=int(ts//60);budget=per_minute.get(minute,0)
  adaptive=(delta>=.035 and ts-last>=1.9 and budget<24)
  if not (regular or adaptive): continue
  if regular:regular_count+=1
  else:motion_count+=1;per_minute[minute]=budget+1
  last=ts;why='uniform' if regular else ('shot' if delta>=.15 else 'motion')
  rows.append({'id':f'{vid}:{len(rows):06d}','pts_s':ts,'reason':why,'mean_abs_delta':delta,'video_sha256':vid,'source':'clip-image','model_sha256':VISION_SHA})
  batch.append(pixels(frame))
  if len(batch)==8:flush()
 flush()
 if len(rows)!=len(vec) or not rows:raise ValueError('no aligned index')
 embeddings=np.array(vec,dtype=np.float16)
 meta={'schema':1,'duration_s':d,'video_sha256':vid,'source_name':p.name,'scan_sample_count':scan,'regular_count':regular_count,'adaptive_count':motion_count,'max_sample_gap_s':max(np.diff([x['pts_s'] for x in rows]),default=0.),'model_version':'Xenova/clip-vit-base-patch32@6ef1ebc int8','vision_sha256':VISION_SHA,'text_sha256':TEXT_SHA,'rows':rows,'warning':'similarity candidates only; no behavior, presence or absence certification'}
 np.savez_compressed(out,embeddings=embeddings,metadata=np.array(json.dumps(meta,separators=(',',':'))))
 wall=time.monotonic()-t;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;child=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
 return {'ingest_wall_s':wall,'wall_s_per_source_min':wall*60/d,'model_init_s':init,'encoder_s':enc_sec,'self_peak_KiB':rss,'child_peak_KiB':child,'index_bytes':out.stat().st_size,'rows':len(rows),'duration_s':d,'scan_count':scan,'uniform':regular_count,'adaptive':motion_count,'max_gap_s':meta['max_sample_gap_s']}
class Search:
 def __init__(self,p):
  with np.load(p,allow_pickle=False) as f:
   self.meta=json.loads(f['metadata'].item());self.vec=normalize(f['embeddings'].astype(np.float32))
  if self.meta['text_sha256']!=TEXT_SHA or self.meta['vision_sha256']!=VISION_SHA or len(self.vec)!=len(self.meta['rows']):raise ValueError('index model or dimension mismatch')
  self.s=model('text_model_quantized.onnx',TEXT_SHA)
  self.tokenizer=Tokenizer.from_file(str(ROOT/'models'/'tokenizer.json'))
  self.tokenizer.enable_truncation(max_length=77);self.tokenizer.enable_padding(length=77,pad_id=49407,pad_token='<|endoftext|>')
 def query(self,q,k):
  t=time.monotonic();e=self.tokenizer.encode(q)
  feeds={'input_ids':np.array([e.ids],dtype=np.int64),'attention_mask':np.array([e.attention_mask],dtype=np.int64)}
  v=get_embedding(self.s,'text',{i.name:feeds[i.name] for i in self.s.get_inputs()})
  scores=(self.vec@v[0]).tolist()
  rank=sorted(range(len(scores)),key=lambda i:(-scores[i],i));rows=self.meta['rows'];d=self.meta['duration_s']
  # Diverse 10-second snippets around top frames. This is retrieval, not model-proposed exact event boundaries.
  selected=[]
  for i in rank:
   p=rows[i]['pts_s'];lo=max(0,p-5);hi=min(d,p+5)
   if any(abs(p-x['pts_s'])<10 for x in selected):continue
   selected.append({**rows[i],'cosine':scores[i],'candidate_start_s':lo,'candidate_end_s':hi})
   if len(selected)==k:break
  return {'query':q,'candidate_only':True,'presence_status':'requires_verification','query_wall_s':time.monotonic()-t,'ranked_segments':selected,'sample_count':len(rows),'max_sample_gap_s':self.meta['max_sample_gap_s']}
def score(query,intervals,k):
 # recall@K for pre-annotated intervals; union coverage by candidate windows.
 hits=[]
 for lo,hi in intervals:
  ranges=sorted((max(lo,x['candidate_start_s']),min(hi,x['candidate_end_s'])) for x in query['ranked_segments'][:k])
  merged=[]
  for a,b in ranges:
   if a>=b:continue
   if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
   else:merged.append([a,b])
  cov=sum(b-a for a,b in merged)/(hi-lo)
  hits.append({'truth':[lo,hi],'hit':cov>0,'coverage':cov})
 return {'event_recall':sum(x['hit'] for x in hits)/len(hits) if hits else None,'mean_interval_coverage':sum(x['coverage'] for x in hits)/len(hits) if hits else None,'events':hits}
def main():
 a=argparse.ArgumentParser();sub=a.add_subparsers(dest='mode',required=True)
 x=sub.add_parser('ingest');x.add_argument('video',type=pathlib.Path);x.add_argument('index',type=pathlib.Path)
 x=sub.add_parser('evaluate');x.add_argument('index',type=pathlib.Path);x.add_argument('labels',type=pathlib.Path);x.add_argument('--k',type=int,default=5)
 args=a.parse_args()
 if args.mode=='ingest':result=ingest(args.video,args.index)
 else:
  label=json.loads(args.labels.read_text());s=Search(args.index)
  if label['video_sha256']!=s.meta['video_sha256']:raise ValueError('annotation/video mismatch')
  result=[]
  for q in label['queries']:
   pred=s.query(q['text'],args.k)
   pred['metrics_top1']=score(pred,q['intervals'],1);pred['metrics_top5']=score(pred,q['intervals'],args.k)
   pred['truth_negative']=not bool(q['intervals']);result.append(pred)
 print(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main()
