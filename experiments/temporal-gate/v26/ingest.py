"""Licensed MEVA source ingestion for V26. No identity linkage or raw media in repo."""
from __future__ import annotations
import argparse, ast, collections, concurrent.futures, fractions, hashlib, json, pathlib, queue, re, resource, subprocess, threading, time, urllib.parse
import numpy as np
import yaml

R=pathlib.Path(__file__).resolve().parent
PLAN=json.loads((R/'plan.json').read_text())
CLASSES=PLAN['classes']; W,H=PLAN['frame_size']; STRIDE=PLAN['spatial_stride']; GW,GH=W//STRIDE,H//STRIDE
REV=PLAN['source_revision']; URL='https://mevadata-public-01.s3.amazonaws.com/'
API='https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/'
WORK=pathlib.Path('/tmp/camx2-v26-work')

def sha(p):
 with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def get(url,**kw):
 return subprocess.check_output(['curl','-fLsS','--retry','1','--max-time','180','--max-filesize',str(kw.get('cap',40_000_000)),url])
def source_probe(video):
 native=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(video)]))
 arr=np.array([float(f.get('best_effort_timestamp_time','nan')) for f in native['frames']],np.float64)
 known=arr[np.isfinite(arr)]
 if len(known)==0 or np.any(np.diff(known)<=0):raise ValueError('invalid source PTS')
 return arr
def spec(video):
 s=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,display_aspect_ratio','-of','json',str(video)]))['streams'][0]
 try: ratio=float(fractions.Fraction(s['display_aspect_ratio'].replace(':','/')))
 except Exception: ratio=s['width']/s['height']
 sw=max(2,round(min(W,H*ratio)/2)*2);sh=max(2,round(min(H,W/ratio)/2)*2)
 return (int(s['width']),int(s['height']),sw,sh)
def decode(video,sp):
 _,_,sw,sh=sp
 filt=f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{PLAN['frame_sampling_min_interval_s']})',scale={sw}:{sh},setsar=1,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,format=rgb24,showinfo"
 proc=subprocess.Popen(['ffmpeg','-nostdin','-hide_banner','-loglevel','info','-threads','2','-filter_threads','1','-i',str(video),'-map','0:v:0','-an','-vf',filt,'-fps_mode','passthrough','-threads','1','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
 q=queue.Queue()
 def drain():
  for line in proc.stderr:
   m=re.search(rb'\bn:\s*(\d+).*?\bpts_time:\s*([-+0-9.eE]+)',line)
   if m:q.put((int(m.group(1)),float(m.group(2))))
  q.put(None)
 th=threading.Thread(target=drain,daemon=True);th.start()
 frames=[];pts=[]
 try:
  n=W*H*3
  while True:
   raw=bytearray()
   while len(raw)<n:
    b=proc.stdout.read(n-len(raw))
    if not b:break
    raw.extend(b)
   if not raw:break
   if len(raw)!=n:raise ValueError('truncated decoded frame')
   v=q.get(timeout=60)
   if v is None or v[0]!=len(pts):raise ValueError('frame PTS mismatch')
   pts.append(v[1]);frames.append(np.frombuffer(raw,np.uint8).reshape(H,W,3).copy())
  if proc.wait()!=0 or q.get(timeout=30) is not None:raise ValueError('decoder failure')
 finally:
  if proc.poll() is None:proc.kill();proc.wait()
  th.join(5)
 if not frames:raise ValueError('no decoded frames')
 return np.asarray(pts),np.stack(frames)
def match_pts(native,sampled):
 idx=np.flatnonzero(np.isfinite(native));known=native[idx]
 j=np.searchsorted(known,sampled);a=np.clip(j-1,0,len(known)-1);b=np.clip(j,0,len(known)-1)
 choose=np.where(np.abs(known[a]-sampled)<=np.abs(known[b]-sampled),a,b)
 errors=np.abs(known[choose]-sampled)
 keep=(errors<=.002);keep[1:] &= np.diff(idx[choose])>0
 if not keep.any() or (~keep).mean()>.05:raise ValueError(f'PTS mismatch {int((~keep).sum())}/{len(keep)}; inspect source timing')
 return idx[choose[keep]],known[choose[keep]],float(errors[keep].max()),keep
def annotations(s,native,inds,sp,fit):
 p=pathlib.Path('/tmp/camx2-cctv')/(s['clip']+'.activities.yml')
 raw=p.read_bytes() if p.exists() else get(API+'repository/blobs/'+s['blob']+'/raw',cap=3_000_000)
 if hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()!=s['blob']:raise ValueError('activity Git blob mismatch')
 acts=yaml.safe_load(raw);events=[];links=collections.defaultdict(list)
 for r in acts:
  a=r.get('act')
  if not a or a.get('src_status')!='good':continue
  for t in a.get('timespan',[]):
   if 'tsr0' not in t:continue
   st,en=map(int,t['tsr0'])
   if not (0<=st<=en<len(native) and np.isfinite(native[[st,en,max(0,st-1),max(0,en-1)]]).all()):continue
   lo=max(float(native[st]),float(native[max(0,st-1)]));hi=min(float(native[en]),float(native[max(0,en-1)]))
   if hi<=lo:continue
   for name in a['act2']:
    events.append({'label':name,'span':[lo,hi],'native_frames':[st,en]})
    if fit and name in CLASSES:
     for obj in a.get('actors',[]):
      for span in obj.get('timespan',[]):
       if 'tsr0' in span:
        x,y=map(int,span['tsr0']);links[obj['id1']].append((CLASSES.index(name),max(st,x),min(en,y)))
 heat=np.zeros((len(inds),len(CLASSES),GH,GW),dtype=np.uint8);geom_sha=None
 if fit and links:
  hour=s['key'].split('/')[-2];path=f"annotation/DIVA-phase-2/MEVA/kitware-meva-training/{s['date']}/{hour}/{s['clip']}.geom.yml"
  b=get(API+'repository/files/'+urllib.parse.quote(path,safe='')+'/raw?ref='+REV)
  geom_sha=hashlib.sha256(b).hexdigest()
  # Clip-local provider annotation links are used only to make anonymous action-cell targets.
  pos={int(n):i for i,n in enumerate(inds)};iw,ih,sw,sh=sp
  for line in b.splitlines():
   if not line.startswith(b'- '):continue
   try:g=ast.literal_eval(line[2:].decode('utf8')).get('geom')
   except (ValueError,SyntaxError):continue
   if not g or g.get('id1') not in links or g.get('ts0') is None:continue
   ts=int(g['ts0'])
   loc=[pos[k] for k in (ts,ts-1) if k in pos]
   if not loc:continue
   try:x,y,z,t=map(float,g['g0'].split())
   except Exception:continue
   x,z=x*sw/iw+(W-sw)/2,z*sw/iw+(W-sw)/2; y,t=y*sh/ih+(H-sh)/2,t*sh/ih+(H-sh)/2
   if z<=x or t<=y:continue
   x0,x1=max(0,int(np.floor(x/STRIDE))),min(GW,int(np.ceil(z/STRIDE)));y0,y1=max(0,int(np.floor(y/STRIDE))),min(GH,int(np.ceil(t/STRIDE)))
   if x0>=x1 or y0>=y1:continue
   for cls,lo,hi in links[g['id1']]:
    if lo<=ts<=hi:
     for j in loc:heat[j,cls,y0:y1,x0:x1]=1
  del b,links
 return events,heat,geom_sha

def run(s):
 folder=WORK/s['role']/s['clip'];folder.mkdir(parents=True,exist_ok=True)
 if (folder/'meta.json').exists():
  m=json.loads((folder/'meta.json').read_text())
  if all(sha(folder/n)==h for n,h in m['cache_hashes'].items()):return m
  raise ValueError('existing frame cache digest mismatch')
 video=folder/'temporary.avi';headers=folder/'headers.txt';start=time.monotonic()
 try:
  subprocess.run(['curl','-fLsS','--retry','1','--max-time','240','--max-filesize',str(s['size']),'-D',str(headers),'-o',str(video),URL+s['key']],check=True)
  if video.stat().st_size!=s['size']:raise ValueError('S3 length mismatch')
  etag=re.findall(r'^etag:\s*"?([^"\r\n]+)"?',headers.read_text(errors='replace'),flags=re.M|re.I)
  if not etag or etag[-1].strip()!=s['etag']:raise ValueError('S3 ETag mismatch')
  h=sha(video)
  if s.get('video_sha256') and h!=s['video_sha256']:raise ValueError('prior video hash changed')
  transfer=time.monotonic()-start;t=time.monotonic();np_native=source_probe(video);sp=spec(video);probe=time.monotonic()-t;t=time.monotonic()
  sampled,frames=decode(video,sp);inds,pts,error,keep=match_pts(np_native,sampled);frames=frames[keep];decode_s=time.monotonic()-t
  t=time.monotonic();events,heat,geom=annotations(s,np_native,inds,sp,s['role'].startswith('fit'));annot=time.monotonic()-t
  for name,v in [('frames.npy',frames),('pts.npy',pts),('heat.npy',heat)]:np.save(folder/name,v,allow_pickle=False)
  counts={c:int(heat[:,k].any(axis=(1,2)).sum()) for k,c in enumerate(CLASSES)};hashes={n:sha(folder/n) for n in ('frames.npy','pts.npy','heat.npy')}
  row={**s,'video_sha256':h,'geometry_sha256':geom,'events':events,'decoded_native_frames':len(np_native),'missing_native_pts':int((~np.isfinite(np_native)).sum()),'sampled_frames':len(pts),'first_pts':float(pts[0]),'last_pts':float(pts[-1]),'max_pts_error_s':error,'unmatched_sampled_frames':int((~keep).sum()),'fit_spatial_positive_frames':counts,'transfer_s':transfer,'probe_s':probe,'decode_s':decode_s,'annotation_s':annot,'wall_s':time.monotonic()-start,'peak_process_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'cache_hashes':hashes}
  (folder/'meta.tmp').write_text(json.dumps(row,indent=2,allow_nan=False));(folder/'meta.tmp').replace(folder/'meta.json')
  print(s['role'],s['clip'],len(np_native),len(pts),len(events),counts,round(row['wall_s'],1),flush=True)
  return row
 finally:
  video.unlink(missing_ok=True);headers.unlink(missing_ok=True)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--role',choices=['fit-new','fit-reprocessed','held-new'],required=True);ap.add_argument('--limit',type=int,default=99);ap.add_argument('--workers',type=int,default=2);a=ap.parse_args()
 if a.role=='held-new' and not (WORK/'model-frozen.json').exists():raise ValueError('held source decode only after model and thresholds frozen')
 sources=[r for r in PLAN['sources'] if r['role']==a.role][:a.limit]
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
  jobs={ex.submit(run,r):r for r in sources}
  for f in concurrent.futures.as_completed(jobs):
   try:f.result()
   except Exception as e:print('FAILED',jobs[f]['clip'],type(e).__name__,str(e)[:160],flush=True)
if __name__=='__main__':main()
