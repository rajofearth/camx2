"""Non-identifying local detector/motion regions; no face or person identity tracking."""
import pathlib,json,hashlib,subprocess,threading,queue,re,fractions,time,argparse,resource
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage
import onnxruntime as ort
import clip_index as c
from ingest import probe,events,atomic_json
R=pathlib.Path(__file__).parent;B=pathlib.Path('/tmp/camx2-cctv')
DET_SHA='4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186'
# Source classes are generic person/vehicle/objects only. No identity/reid, faces or plates.
CLASSES={0,1,2,3,5,7,24,26,28,39,63,64,67}
def letterbox(im,w,h):
 p=Image.fromarray(im);sw,sh=p.size;s=min(w/sw,h/sh);nw,nh=max(1,round(sw*s)),max(1,round(sh*s));canvas=Image.new('RGB',(w,h));x,y=(w-nw)//2,(h-nh)//2;canvas.paste(p.resize((nw,nh),Image.Resampling.BILINEAR),(x,y));return np.asarray(canvas),(x,y,nw,nh)
def boxes_iou(a,b):
 x=max(a[0],b[0]);y=max(a[1],b[1]);w=max(0,min(a[2],b[2])-x);h=max(0,min(a[3],b[3])-y);inter=w*h
 return inter/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)
class Detector:
 def __init__(self):
  p=R/'nanodet.onnx';assert c.sha(p)==DET_SHA
  o=ort.SessionOptions();o.log_severity_level=3;o.intra_op_num_threads=2;o.inter_op_num_threads=1
  self.m=ort.InferenceSession(str(p),sess_options=o,providers=['CPUExecutionProvider'])
 def detect(self,im):
  img,(x,y,nw,nh)=letterbox(im,416,416);h,w=im.shape[:2];a=(img[:,:,::-1].astype(np.float32)-np.array([103.53,116.28,123.675],np.float32))/np.array([57.375,57.12,58.395],np.float32)
  tensors=self.m.run(None,{self.m.get_inputs()[0].name:a.transpose(2,0,1)[None]});cls={v.shape[1]:v[0] for v in tensors if v.shape[-1]==80};reg={v.shape[1]:v[0] for v in tensors if v.shape[-1]==32};out=[]
  # Pair class/regression by spatial size, not ONNX export output order (differs from OpenCV reference).
  for n,s in cls.items():
   feat=int(np.sqrt(n));stride=416//feat;assert n==feat*feat and n in reg
   k=np.argmax(s,axis=1);p=s[np.arange(n),k];idx=np.where((p>=.35)&np.isin(k,list(CLASSES)))[0]
   for i in idx:
    d=reg[n][i].reshape(4,8);d=np.exp(d-d.max(axis=1,keepdims=True));d=(d/d.sum(axis=1,keepdims=True))@np.arange(8);d*=stride;cx=(i%feat)*stride+.5*(stride-1);cy=(i//feat)*stride+.5*(stride-1)
    box=np.array([(cx-d[0]-x)*w/nw,(cy-d[1]-y)*h/nh,(cx+d[2]-x)*w/nw,(cy+d[3]-y)*h/nh]);box=np.clip(box,[0,0,0,0],[w,h,w,h]);b=tuple(map(float,box))
    if b[2]-b[0]>=8 and b[3]-b[1]>=8:out.append((b,float(p[i]),int(k[i])))
  keep=[]
  for v in sorted(out,key=lambda z:-z[1]):
   if all(boxes_iou(v[0],q[0])<.6 for q in keep):keep.append(v)
   if len(keep)>=24:break
  return keep
def frames(p):
 w,h=640,360;probe0=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,display_aspect_ratio','-of','json',str(p)]))['streams'][0]
 try:ratio=float(fractions.Fraction(probe0['display_aspect_ratio'].replace(':','/')))
 except (KeyError,ValueError,ZeroDivisionError):ratio=probe0['width']/probe0['height']
 sw=max(2,round(min(w,h*ratio)/2)*2);sh=max(2,round(min(h,w/ratio)/2)*2)
 fil=f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,0.5)',scale={sw}:{sh},setsar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=rgb24,showinfo"
 cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','info','-threads','2','-i',str(p),'-map','0:v:0','-an','-vf',fil,'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','pipe:1'];proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0);q=queue.Queue()
 def drain():
  for line in proc.stderr:
   m=re.search(rb'\bn:\s*(\d+).*?\bpts_time:\s*([-+0-9.eE]+)',line)
   if m:q.put((int(m.group(1)),float(m.group(2))))
  q.put(None)
 th=threading.Thread(target=drain,daemon=True);th.start()
 try:
  i=0
  while True:
   raw=bytearray()
   while len(raw)<w*h*3:
    b=proc.stdout.read(w*h*3-len(raw))
    if not b:break
    raw.extend(b)
   if not raw:break
   assert len(raw)==w*h*3;v=q.get(timeout=30);assert v is not None and v[0]==i;i+=1;yield v[1],np.frombuffer(raw,np.uint8).reshape(h,w,3)
  assert proc.wait()==0 and q.get(timeout=30) is None
 finally:
  if proc.poll() is None:proc.kill();proc.wait()
  th.join(5)
def expand(b,h,w):
 x,y,z,t=b;cx=(x+z)/2;cy=(y+t)/2;ww=max(32,(z-x)*1.6);hh=max(32,(t-y)*1.6);return max(0,int(cx-ww/2)),max(0,int(cy-hh/2)),min(w,int(np.ceil(cx+ww/2))),min(h,int(np.ceil(cy+hh/2)))
class Motion:
 def __init__(self):self.prev=None;self.bg=None
 def run(self,im,det):
  h,w=im.shape[:2];g=im[::4,::4].astype(np.float32).mean(2)/255
  if self.prev is None:self.prev=g;self.bg=g.copy()
  diff=np.abs(g-self.prev);bg=np.abs(g-self.bg);self.prev=g;self.bg=.97*self.bg+.03*g
  # Fixed-camera foreground residual, with lighting change suppression. No persistent track ID.
  diff=np.clip(diff-np.median(diff),0,1);bg=np.clip(bg-np.median(bg),0,1)
  mask=ndimage.binary_dilation((diff>.045)|(bg>.08),iterations=1);lab,n=ndimage.label(mask);components=[]
  for box in ndimage.find_objects(lab):
   if box is None:continue
   y,x=box;area=(y.stop-y.start)*(x.stop-x.start)
   if area<6 or area>g.size*.35:continue
   a=(x.start*4,y.start*4,min(w,x.stop*4),min(h,y.stop*4));weight=float(diff[y,x].sum()+.25*bg[y,x].sum());components.append((a,weight))
  def motion(b):
   x,y,z,t=map(int,b);yy=slice(max(0,y//4),max(1,t//4));xx=slice(max(0,x//4),max(1,z//4));r=diff[yy,xx]
   return float(r.mean()) if r.size else 0.
  rank=sorted(det,key=lambda q:-(q[1]+min(.5,5*motion(q[0]))));regions=[]
  if rank:
   b,p,k=rank[0];regions.append((expand(b,h,w),1,k,p,motion(b)))
  for b,_ in sorted(components,key=lambda x:-x[1]):
   b=expand(b,h,w)
   if all(boxes_iou(b,r[0])<.5 for r in regions):regions.append((b,2,-1,0.,motion(b)));break
  return regions[:2],np.array([float(diff.mean()),float(bg.mean()),float(mask.mean()),float(len(det)),float(sum(k==0 for _,_,k in det)),float(sum(k in {1,2,3,5,7} for _,_,k in det)),float(max([p for _,p,_ in det] or [0]))],np.float32)
def main():
 p=argparse.ArgumentParser();p.add_argument('--max-clips',type=int,default=10);a=p.parse_args();plan=json.loads((R/'region-plan.json').read_text());prev={r['clip']:r for r in json.loads((B/'state.json').read_text())};state=R/'region-state.json';res=json.loads(state.read_text()) if state.exists() else [];done={x['clip'] for x in res}
 for x in res:assert c.sha(R/'indices'/(x['clip']+'.npz'))==x['index_sha256'],x['clip']
 (R/'indices').mkdir(exist_ok=True);det=Detector();clip=c.model('vision_model_quantized.onnx',c.VISION_SHA)
 for s in plan['sources']:
  id=s['clip']
  if id in done:continue
  if len(res)>=a.max_clips:break
  t=time.monotonic();path=R/'temporary.avi'
  try:
   url='https://mevadata-public-01.s3.amazonaws.com/'+s['key'];subprocess.run(['curl','-fLsS','--max-time','180','--max-filesize',str(s['size']),'-o',str(path),url],check=True);assert path.stat().st_size==s['size'];sha=c.sha(path);download=time.monotonic()-t
   if id in prev:assert sha==prev[id]['video_sha256'];cache=np.load(B/'indices'/(id+'.npz'),allow_pickle=False);gp=cache['source_pts'];gv=cache['vec'];cache.close()
   else:gp=gv=None
   t=time.monotonic();native=probe(path);known=native[np.isfinite(native)];audit=time.monotonic()-t;ev,cs,_=events(B/(id+'.activities.yml'),native);motion=Motion();pts=[];global_vec=[];regions_vec=[];masks=[];signals=[];classes=[];dets=[];batches=[];keys=[];det_wall=0.;clip_wall=0.;thumbs=[];pts_errors=[];decode_start=time.monotonic()
   def flush():
    nonlocal clip_wall
    if not batches:return
    t0=time.monotonic();vs=c.get_embedding(clip,'image',{'pixel_values':np.stack(batches)});clip_wall+=time.monotonic()-t0
    for (i,j),v in zip(keys,vs):
     if j==-1:global_vec[i]=v
     else:regions_vec[i][j]=v
    batches.clear();keys.clear()
   for pts0,img in frames(path):
    err=float(np.min(np.abs(known-pts0)))
    if err>=.002:continue
    pts_errors.append(err)
    i=len(pts);pts.append(pts0);global_vec.append(np.zeros(512,np.float16));regions_vec.append(np.zeros((2,512),np.float16));masks.append([False,False]);classes.append([-1,-1]);dets.append([0.,0.]);dt=time.monotonic();boxes=det.detect(img);det_wall+=time.monotonic()-dt;reg,signal=motion.run(img,boxes);signals.append(signal)
    if i%120==0:
     canvas=Image.fromarray(img).resize((320,180));draw=ImageDraw.Draw(canvas)
     for box,kind,cl,conf,mot in reg:draw.rectangle(tuple(int(v/2) for v in box),outline='cyan' if kind==1 else 'orange',width=2)
     thumbs.append((pts0,canvas))
    if gp is not None:
     k=int(np.argmin(np.abs(gp-pts0)));assert abs(gp[k]-pts0)<.002,(id,pts0);global_vec[i]=gv[k]
    else:
     baseline,_=letterbox(img,320,320);batches.append(c.pixels(baseline));keys.append((i,-1))
    for j,(b,kind,cl,conf,mot) in enumerate(reg):
     x,y,z,u=b
     if z<=x or u<=y:continue
     crop,_=letterbox(img[y:u,x:z],320,320);batches.append(c.pixels(crop));keys.append((i,j));masks[i][j]=True;classes[i][j]=cl;dets[i][j]=conf
    if len(batches)>=8:flush()
   flush();pts=np.asarray(pts);assert len(pts)>0
   if gp is not None:assert len(gp)==len(pts) and np.max(np.abs(gp-pts))<.002
   gv=np.asarray(global_vec,np.float16);rv=np.asarray(regions_vec,np.float16);mask=np.asarray(masks,bool);signals=np.asarray(signals,np.float32)
   out=R/'indices'/(id+'.npz');np.savez_compressed(out,source_pts=pts,pts=pts,vec=gv,region_vec=rv,region_mask=mask,motion_signals=signals,region_class=np.asarray(classes,np.int16),region_conf=np.asarray(dets,np.float16),video_sha256=sha,encoder_sha256=c.VISION_SHA,detector_sha256=DET_SHA,preprocessing='CCTV-local-nanodet-motion-640-v1')
   (R/'review').mkdir(exist_ok=True)
   if thumbs:
    sheet=Image.new('RGB',(320*len(thumbs),200),(25,25,25));draw=ImageDraw.Draw(sheet)
    for i,(t0,im) in enumerate(thumbs):sheet.paste(im,(320*i,0));draw.text((320*i+4,183),f'{t0:.2f}s',fill='white')
    sheet.save(R/'review'/(id+'.jpg'))
   record=dict(**s,max_pts_error_s=max(pts_errors),video_sha256=sha,annotation_sha256=c.sha(B/(id+'.activities.yml')),provider_events=ev,annotation_status_counts=cs,decoded_frames=len(native),sampled_frames=len(pts),source_pts=pts.tolist(),missing_source_pts=int((~np.isfinite(native)).sum()),region_count=int(mask.sum()),region_frames=int(mask.any(1).sum()),detector_frames=int((np.asarray(dets)>0).any(1).sum()),index_sha256=c.sha(out),index_bytes=out.stat().st_size,download_s=download,probe_s=audit,detector_s=det_wall,clip_s=clip_wall,ingest_s=time.monotonic()-decode_start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
   res.append(record);atomic_json(state,res);print(id,s['role'],'frames',len(pts),'regions',record['region_count'],'detections',record['detector_frames'],'detector_s',round(det_wall,1),'CLIP_s',round(clip_wall,1),'wall',round(record['ingest_s'],1),flush=True)
  except Exception as e:print('FAILED CLOSED',id,str(e),flush=True);raise
  finally:path.unlink(missing_ok=True)
if __name__=='__main__':main()
