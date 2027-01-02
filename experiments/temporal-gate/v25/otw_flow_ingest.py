"""OTW public staged source family: flow-only ingestion, never scored as held-out performance."""
import pathlib,json,hashlib,time,collections,resource,numpy as np
from flow_ingest import frames,video_spec,probe,gray,physical_flow,pooled,proposals,Detector,FLOW_DIM,atomic_json
R=pathlib.Path(__file__).parent;src=json.loads((R/'otw-prefix-members.json').read_text());ann=json.loads((R/'otw-activities.json').read_text())['sources'];state=R/'otw-flow-state.json'
out=json.loads(state.read_text()) if state.exists() else [];done={r['member'] for r in out};det=Detector()
for s in src:
 if s['member'] in done:continue
 id=s['member'].rsplit('/',1)[-1].split('.')[0];p=R/('otw-'+id+'.mp4')
 try:
  with p.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==s['sha256']
  t=time.monotonic();native=probe(p);known=native[np.isfinite(native)];spec=video_spec(p);probe_time=time.monotonic()-t;events=[]
  for q in ann[id]:
   lo,hi=q['frame_range']
   if 0<=lo<hi<len(native) and np.isfinite(native[[lo,hi]]).all():events.append(dict(q,source_pts=[float(native[lo]),float(native[hi])]))
  pts=[];rows=[];glob=[];loc=[];mask=[];buff=collections.deque();previous=None;previous_sec=None;start=float(np.floor(known[0]));end=start+2;t=time.monotonic();flow_s=0.;maxerr=0.;proposal_s=0.;skips=0
  def emit(start,end):
   global proposal_s
   seq=[v for v in buff if start<=v[0]<end]
   if len(seq)<3:return
   fs=[v[1] for v in seq];flow=[v[2] for v in seq[1:]];assert all(v is not None for v in flow)
   now=time.monotonic();reg=proposals(fs,det);proposal_s+=time.monotonic()-now
   gv=pooled(flow);a=np.zeros((2,FLOW_DIM),np.float16);m=np.zeros(2,bool)
   for j,b in enumerate(reg):a[j]=pooled(flow,b);m[j]=True
   glob.append(gv);loc.append(a);mask.append(m);rows.append([seq[0][0],min(float(known[-1]),seq[-1][0]+.2)])
  for sec,im in frames(p,spec):
   err=float(np.min(np.abs(known-sec)))
   if err>=.002:skips+=1;continue
   maxerr=max(maxerr,err);pts.append(sec)
   while sec>=end:
    emit(start,end);start+=1;end+=1
    while buff and buff[0][0]<start:buff.popleft()
   a=gray(im);now=time.monotonic();f=None if previous is None else physical_flow(previous,a,sec-previous_sec);flow_s+=time.monotonic()-now;previous=a;previous_sec=sec;buff.append((sec,im,f))
  while buff:
   emit(start,end);start+=1;end+=1
   while buff and buff[0][0]<start:buff.popleft()
  q=R/'indices'/('otw-'+id+'.npz');np.savez_compressed(q,pts=np.asarray(pts),windows=np.asarray(rows),global_vec=np.asarray(glob,np.float16),proposal_vec=np.asarray(loc,np.float16),proposal_mask=np.asarray(mask),source_sha256=s['sha256'])
  with q.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
  out.append(dict(s,events=events,decoded_frames=len(native),sampled_frames=len(pts),source_pts=pts,missing_source_pts=int((~np.isfinite(native)).sum()),excluded_samples_without_pts=skips,max_pts_error_s=maxerr,windows=len(rows),proposals=int(np.asarray(mask).sum()),probe_s=probe_time,flow_s=flow_s,proposal_s=proposal_s,ingest_wall_s=time.monotonic()-t,index_bytes=q.stat().st_size,index_sha256=h,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
  atomic_json(state,out);print(id,len(native),len(pts),len(rows),len(events),out[-1]['ingest_wall_s'],flush=True)
 finally:p.unlink(missing_ok=True)
