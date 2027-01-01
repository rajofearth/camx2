"""V25: real local physical optical flow, same original proposal/teacher windows. No retained tracks or raw frames."""
import pathlib,json,hashlib,subprocess,threading,queue,re,fractions,time,argparse,resource,ast,urllib.parse,collections
import numpy as np,yaml
from PIL import Image
from scipy import ndimage
import clip_index as c
import cv2
FLOW_DIM=252
cv2.setNumThreads(2)
from region_ingest import Detector,letterbox,expand,boxes_iou,DET_SHA
from ingest import probe,atomic_json
R=pathlib.Path(__file__).parent;B=pathlib.Path('/tmp/camx2-cctv');REV='421841a75577b697c314e952e585aecbb1b99e17'
def video_spec(p):
 s=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,display_aspect_ratio','-of','json',str(p)]))['streams'][0]
 try:ratio=float(fractions.Fraction(s['display_aspect_ratio'].replace(':','/')))
 except (KeyError,ValueError,ZeroDivisionError):ratio=s['width']/s['height']
 sw=max(2,round(min(640,360*ratio)/2)*2);sh=max(2,round(min(360,640/ratio)/2)*2)
 return s['width'],s['height'],sw,sh
def frames(p,spec):
 _,_,sw,sh=spec;w,h=640,360;fil=f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,0.2)',scale={sw}:{sh},setsar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=rgb24,showinfo"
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
def targets(s,native,spec,fit):
 # Retain no actor IDs: internal, clip-local link used only to derive training target region unions.
 p=B/(s['clip']+'.activities.yml');raw=p.read_bytes();assert hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==s['blob'];acts=yaml.safe_load(raw);events=[];links=collections.defaultdict(list);w,h,sw,sh=spec
 for r in acts:
  if 'act' not in r or r['act'].get('src_status')!='good':continue
  a=r['act']
  for span in a['timespan']:
   if 'tsr0' not in span:continue
   st,en=map(int,span['tsr0'])
   if not 0<=st<=en<len(native) or not np.isfinite(native[[st,en,max(0,st-1),max(0,en-1)]]).all():continue
   lo=max(float(native[st]),float(native[max(0,st-1)]));hi=min(float(native[en]),float(native[max(0,en-1)]))
   if hi<=lo:continue
   for label in a['act2']:
    i=len(events);events.append(dict(label=label,span=[lo,hi],native_frames=[st,en],boxes=[]))
    if fit:
     for actor in a.get('actors',[]):
      for t in actor.get('timespan',[]):
       if 'tsr0' in t:
        x,y=map(int,t['tsr0']);links[actor['id1']].append((i,max(st,x),min(en,y)))
 geometry_sha=None
 if fit and links:
  id=s['clip'];parts=id.split('.');hour=s['key'].split('/')[-2];path=f'annotation/DIVA-phase-2/MEVA/kitware-meva-training/{parts[0]}/{hour}/{id}.geom.yml';url='https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/files/'+urllib.parse.quote(path,safe='')+'/raw?ref='+REV
  if id.endswith('10-20-01.10-25-01.school.G423') and (R/'first-geom.yml').exists():b=(R/'first-geom.yml').read_bytes();(R/'first-geom.yml').unlink()
  else:b=subprocess.check_output(['curl','-fsS','--max-time','90','--max-filesize','40000000',url])
  geometry_sha=hashlib.sha256(b).hexdigest()
  for line in b.splitlines():
   if not line.startswith(b'- '):continue
   r=ast.literal_eval(line[2:].decode('utf8'))
   if 'geom' not in r:continue
   g=r['geom'];a=g.get('id1');ts=g.get('ts0')
   if a not in links or ts is None:continue
   x,y,z,t=map(float,g['g0'].split());box=(x*sw/w+(640-sw)/2,y*sh/h+(360-sh)/2,z*sw/w+(640-sw)/2,t*sh/h+(360-sh)/2)
   if box[2]<=box[0] or box[3]<=box[1]:continue
   for i,st,en in links[a]:
    if st<=ts<=en:events[i]['boxes'].append((ts,box))
  del b,links
 return events,geometry_sha
def union(boxes):
 return tuple([min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)])
def near_overlap(a,b):
 inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));small=min((a[2]-a[0])*(a[3]-a[1]),(b[2]-b[0])*(b[3]-b[1]))
 return boxes_iou(a,b)>=.05 and inter/max(1,small)>=.3
def proposals(fs,det):
 arr=np.stack([f[::4,::4].astype(np.float32).mean(2)/255 for f in fs]);d=np.abs(np.diff(arr,axis=0));d-=np.median(d,axis=(1,2),keepdims=True);motion=np.maximum(0,d).mean(0)
 # Same fixed-camera proposal rule for fit and dev; aggregate non-identifying window motion, no oracle.
 mask=ndimage.binary_dilation(motion>.025,iterations=1);lab,n=ndimage.label(mask);mb=[]
 for k in ndimage.find_objects(lab):
  if k is None:continue
  y,x=k;area=(y.stop-y.start)*(x.stop-x.start)
  if 6<=area<=motion.size*.35:mb.append(((x.start*4,y.start*4,x.stop*4,y.stop*4),float(motion[y,x].sum())))
 ds=det.detect(fs[len(fs)//2]);regions=[]
 def score(q):
  b,p,k=q;x,y,z,t=map(int,b);m=motion[max(0,y//4):max(1,t//4),max(0,x//4):max(1,z//4)];return p+min(.6,float(m.mean())*8 if m.size else 0.)
 for b,_,_ in sorted(ds,key=score,reverse=True)[:1]:regions.append(expand(b,360,640))
 for b,_ in sorted(mb,key=lambda r:-r[1]):
  b=expand(b,360,640)
  if all(boxes_iou(b,r)<.5 for r in regions):regions.append(b);break
 return regions[:2]
def gray(f):return cv2.resize(cv2.cvtColor(f,cv2.COLOR_RGB2GRAY),(320,180),interpolation=cv2.INTER_AREA)
def physical_flow(a,b,dt):
 # Displacement estimated on real adjacent grayscale images, not embeddings or actor boxes.
 f=cv2.calcOpticalFlowFarneback(a,b,None,.5,3,15,3,5,1.2,0)
 f=(f-np.median(f,axis=(0,1),keepdims=True))/max(dt,.05)
 return np.clip(f,-100.,100.).astype(np.float32)/100.
def pooled(flows,b=None):
 # 2 temporal halves x 3x3 fixed spatial cells x 14 physical-motion values.
 if b is None:b=(0,0,640,360)
 x,y,z,t=np.array(b)/2
 x,y,z,t=max(0,int(x)),max(0,int(y)),min(320,max(int(x)+1,int(np.ceil(z)))),min(180,max(int(y)+1,int(np.ceil(t))))
 if z<=x or t<=y:raise ValueError('empty region')
 a=np.stack(flows)[:,y:t,x:z,:];fx=np.linspace(0,a.shape[2],4).astype(int);fy=np.linspace(0,a.shape[1],4).astype(int);out=[]
 for half in np.array_split(a,2,axis=0):
  for iy in range(3):
   for ix in range(3):
    f=half[:,fy[iy]:fy[iy+1],fx[ix]:fx[ix+1],:].reshape(-1,2)
    if not len(f):out.extend([0.]*14);continue
    vx,vy=f.T;m=np.sqrt(vx*vx+vy*vy);ang=np.arctan2(vy,vx);bins=np.floor((ang+np.pi)*8/(2*np.pi)).astype(int)%8
    hist=np.bincount(bins,weights=m,minlength=8)/max(1e-6,float(m.sum()))
    out.extend([float(vx.mean()),float(vy.mean()),float(abs(vx).mean()),float(abs(vy).mean()),float(m.mean()),float((m>.01).mean()),*hist.tolist()])
 out=np.asarray(out,np.float32);assert out.shape==(FLOW_DIM,) and np.isfinite(out).all()
 return out
def ingest_one(s,det):
 id=s['clip'];fit=s['role'].startswith('fit');p=R/'temporary.avi';t=time.monotonic()
 try:
  subprocess.run(['curl','-fLsS','--max-time','180','--max-filesize',str(s['size']),'-o',str(p),'https://mevadata-public-01.s3.amazonaws.com/'+s['key']],check=True);assert p.stat().st_size==s['size'];sha=c.sha(p);assert sha==s['video_sha256'];dl=time.monotonic()-t;t=time.monotonic();spec=video_spec(p);native=probe(p);knownidx=np.flatnonzero(np.isfinite(native));known=native[knownidx];probe_s=time.monotonic()-t;ev,geom_sha=targets(s,native,spec,fit);assert geom_sha==s["geometry_sha256"]
  srcpts=[];maxerr=0.;buff=collections.deque();rows=[];glob=[];local=[];mask=[];teach=[];teach_labels=[];teach_win=[];model_s=0.;proposal_s=0.;oracle_count=0;oracle_hit=0;maxbuf=0
  def emit(start,end,buf):
   nonlocal model_s,proposal_s,oracle_count,oracle_hit
   seq=[v for v in buf if start<=v[0]<end]
   if len(seq)<3:return
   ts=[v[0] for v in seq];fs=[v[1] for v in seq];ix=[v[2] for v in seq];lo,hi=ts[0],min(float(known[-1]),ts[-1]+.2)
   lab=[];pos=[];targets1=[]
   for e in ev:
    a,b=e['span'];ov=max(0,min(b,hi)-max(a,lo))
    if ov<min(.20,.5*(b-a)):continue
    lab.append(e['label']);pos.append(e)
   t=time.monotonic();reg=proposals(fs,det);proposal_s+=time.monotonic()-t;t=time.monotonic();flow=[v[3] for v in seq[1:]];assert all(f is not None for f in flow);g=pooled(flow);lv=[pooled(flow,b) for b in reg];model_s+=time.monotonic()-t
   teach_for=[];reg_labels=[[] for _ in reg]
   if fit:
    for e in pos:
     bs=[b for n,b in e['boxes'] if ix[0]<=n<=ix[-1]]
     if not bs:continue
     target=expand(union(bs),360,640);oracle_count+=1;hit=False
     for j,b in enumerate(reg):
      if near_overlap(b,target):reg_labels[j].append(e['label']);hit=True
     oracle_hit+=int(hit)
     t=time.monotonic();v=pooled(flow,target);model_s+=time.monotonic()-t;teach.append(v);teach_labels.append(e['label']);teach_win.append(len(rows))
   rows.append(dict(span=[float(lo),float(hi)],labels=sorted(set(lab)),proposal_labels=[sorted(set(a)) for a in reg_labels] if fit else None,proposal_count=len(reg)));glob.append(g);a=np.zeros((2,FLOW_DIM),np.float16);m=np.zeros(2,bool)
   for j,v in enumerate(lv):a[j]=v;m[j]=True
   local.append(a);mask.append(m)
  t=time.monotonic();start=float(np.floor(known[0]));end=start+2;previous=None;previous_sec=None;flow_s=0.
  for sec,im in frames(p,spec):
   k=int(np.argmin(np.abs(known-sec)));err=float(abs(known[k]-sec))
   if err>=.002:continue
   maxerr=max(maxerr,err);srcpts.append(sec)
   while sec>=end:
    emit(start,end,buff);start+=1;end=start+2
    while buff and buff[0][0]<start:buff.popleft()
   a=gray(im);tflow=time.monotonic();f=None if previous is None else physical_flow(previous,a,sec-previous_sec);flow_s+=time.monotonic()-tflow;previous=a;previous_sec=sec;buff.append((sec,im,int(knownidx[k]),f));maxbuf=max(maxbuf,len(buff))
  while buff:
   emit(start,end,buff);start+=1;end=start+2
   while buff and buff[0][0]<start:buff.popleft()
  wall=time.monotonic()-t;assert len(rows)>0 and len(glob)==len(local)==len(mask)==len(rows)
  out=R/'indices'/(id+'.npz');np.savez_compressed(out,pts=np.asarray(srcpts),global_vec=np.asarray(glob,np.float16),proposal_vec=np.asarray(local,np.float16),proposal_mask=np.asarray(mask,bool),teacher_vec=np.asarray(teach,np.float16).reshape(-1,FLOW_DIM),teacher_labels=np.asarray(teach_labels,dtype='U64'),teacher_window=np.asarray(teach_win,int),video_sha256=sha,flow_implementation="opencv-4.11.0-farneback-spatial-temporal-v25",detector_sha256=DET_SHA,metadata=np.array(json.dumps(rows)))
  # Exact original cached alignment and label parity; reject mismatches instead of pairing by ordinal assumption.
  with np.load(s['cache_path'],allow_pickle=False) as old:
   assert c.sha(pathlib.Path(s['cache_path']))==s['index_sha256']
   assert np.array_equal(old['pts'],np.asarray(srcpts)) and np.array_equal(old['proposal_mask'],np.asarray(mask,bool))
   assert np.array_equal(old['teacher_labels'],np.asarray(teach_labels,dtype='U64')) and np.array_equal(old['teacher_window'],np.asarray(teach_win,int))
   assert json.loads(old['metadata'].item())==rows
  # Strip all teacher box geometry; no track IDs or raw crops stored.
  return dict(s,video_sha256=sha,geometry_sha256=geom_sha,events=[{k:e[k] for k in ['label','span','native_frames']} for e in ev],decoded_frames=len(native),sampled_frames=len(srcpts),source_pts=srcpts,max_pts_error_s=maxerr,missing_source_pts=int((~np.isfinite(native)).sum()),windows=len(rows),proposal_windows=int(sum(bool(np.any(m)) for m in mask)),proposal_count=int(np.asarray(mask).sum()),teacher_positive_features=len(teach),oracle_region_support=oracle_count,proposal_region_match=oracle_hit,download_s=dl,probe_s=probe_s,proposal_s=proposal_s,model_s=model_s,flow_s=flow_s,ingest_wall_s=wall,max_buffer_frames=maxbuf,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,index_bytes=out.stat().st_size,index_sha256=c.sha(out))
 finally:p.unlink(missing_ok=True)
def main():
 a=argparse.ArgumentParser();a.add_argument('--max-clips',type=int,default=9);args=a.parse_args();(R/'indices').mkdir(exist_ok=True);p=R/'flow-state.json';res=json.loads(p.read_text()) if p.exists() else [];done={r['clip'] for r in res}
 for r in res:assert c.sha(R/'indices'/(r['clip']+'.npz'))==r['index_sha256']
 det=Detector()
 for s in json.loads((R/'flow-plan.json').read_text())['sources']:
  if s['clip'] in done:continue
  if len(res)>=args.max_clips:break
  x=ingest_one(s,det);res.append(x);atomic_json(p,res);print(x['clip'],x['role'],x['sampled_frames'],x['windows'],x['proposal_count'],x['teacher_positive_features'],x['proposal_region_match'],x['oracle_region_support'],round(x['model_s'],1),round(x['ingest_wall_s'],1),flush=True)
if __name__=='__main__':main()
