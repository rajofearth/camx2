"""Resumable train-only MEVA ingestion. No actor identities/geometry/audio retained."""
import argparse,pathlib,json,time,hashlib,subprocess,urllib.parse,resource,os
import numpy as np,yaml
from PIL import Image,ImageDraw
import clip_index as c
R=pathlib.Path(__file__).parent
def atomic_json(p,x):
 q=p.with_suffix('.tmp');q.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n');q.replace(p)
def probe(p):
 a=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(p)]))
 t=np.array([float(f.get('best_effort_timestamp_time','nan')) for f in a['frames']]);valid=t[np.isfinite(t)];assert len(valid)>0 and np.all(np.diff(valid)>0);return t
def events(p,arr):
 src=yaml.safe_load(p.read_text());out=[];counts={}
 for v in src:
  if 'act' not in v:continue
  a=v['act'];status=a.get('src_status','unspecified');counts[status]=counts.get(status,0)+1
  if status!='good': continue
  for ts in a['timespan']:
   if 'tsr0' not in ts:continue
   start,end=map(int,ts['tsr0']);assert 0<=start<=end<len(arr),(start,end,len(arr))
   # Publisher KPF says frame numbers; r13 recombined original extracted frames.
   # Record both candidate index origins if convention is not separately verified.
   if not np.isfinite(arr[[start,end,max(0,start-1),max(0,end-1)]]).all():continue
   for label,conf in a['act2'].items():
    out.append(dict(activity=label,provider_confidence=conf,frame_range=[start,end],pts_zero_based=[float(arr[start]),float(arr[end])],pts_one_based=[float(arr[max(0,start-1)]),float(arr[max(0,end-1)])],status=status))
 return out,counts,len(src)
def main():
 p=argparse.ArgumentParser();p.add_argument('--max-bytes',type=int,default=410000000);p.add_argument('--max-clips',type=int,default=4);a=p.parse_args()
 plan=json.loads((R/'pilot-plan.json').read_text());state=R/'state.json';results=json.loads(state.read_text()) if state.exists() else []
 existing={s['clip'] for s in results}
 for s in results:
  cached=R/'indices'/(s['clip']+'.npz');assert cached.exists() and c.sha(cached)==s['index_sha256'],s['clip']
 enc=c.model('vision_model_quantized.onnx',c.VISION_SHA)
 (R/'indices').mkdir(exist_ok=True);(R/'review').mkdir(exist_ok=True)
 total=0
 for s in plan['sources']:
  if s['clip'] in existing:continue
  if len(results)>=a.max_clips or total+s['size']>a.max_bytes:break
  assert s['split']=='train-ingestion-only' and s['key'].startswith('drops-123-r13/')
  start=time.monotonic();video=R/'temporary.avi';video.unlink(missing_ok=True)
  url='https://mevadata-public-01.s3.amazonaws.com/'+urllib.parse.quote(s['key'],safe='/')
  try:
   if (R/'first-debug.avi').exists() and s['clip'].endswith('bus.G331'): (R/'first-debug.avi').replace(video)
   else: subprocess.run(['curl','-fLsS','--retry','1','--max-time','180','--max-filesize',str(s['size']),'-o',str(video),url],check=True)
   assert video.stat().st_size==s['size'];total+=s['size'];sha=c.sha(video);download_s=time.monotonic()-start
   t=time.monotonic();native=probe(video);probe_s=time.monotonic()-t;ev,counts,ann_count=events(R/(s['clip']+'.activities.yml'),native);pts=[];vectors=[];batch=[];sample_pts=[];thumbs=[]
   # Same pinned CLIP; fixed full-scene letterbox to avoid discarding edges of CCTV field of view.
   def flush():
    if batch:vectors.extend(c.get_embedding(enc,'image',{'pixel_values':np.stack(batch)}));batch.clear()
   t=time.monotonic()
   for sec,frame in c.frames(video,.5):
    pts.append(sec);square=Image.new('RGB',(320,320));square.paste(Image.fromarray(frame),(0,70));batch.append(c.pixels(np.asarray(square)))
    if len(batch)==8:flush()
    if len(pts)%60==1: thumbs.append((sec,Image.fromarray(frame).resize((160,90))))
   flush();encode_s=time.monotonic()-t;pts=np.asarray(pts);vec=np.asarray(vectors,np.float16);assert len(pts)==len(vec)>0
   known=native[np.isfinite(native)];deltas=np.min(np.abs(known[:,None]-pts[None,:]),axis=0);keep=deltas<.002; dropped=int((~keep).sum());pts=pts[keep];vec=vec[keep];delta=float(np.max(deltas[keep]));assert len(pts)>0 and dropped<=2,(s['clip'],dropped)
   outfile=R/'indices'/(s['clip']+'.npz');tmp=outfile.with_suffix('.partial.npz');np.savez_compressed(tmp,pts=pts,source_pts=pts,vec=vec,video_sha256=sha,encoder_sha256=c.VISION_SHA,preprocessing='CCTV-full-frame-letterbox-224-v1');tmp.replace(outfile)
   sheet=Image.new('RGB',(800,110*((len(thumbs)+4)//5)),(30,30,30));d=ImageDraw.Draw(sheet)
   for i,(sec,im) in enumerate(thumbs): x=(i%5)*160;y=(i//5)*110;sheet.paste(im,(x,y));d.text((x+3,y+91),f'{sec:.2f}s',fill='white')
   sheet.save(R/'review'/(s['clip']+'.jpg'))
   result=dict(**s,video_sha256=sha,annotation_sha256=c.sha(R/(s['clip']+'.activities.yml')),decoded_frames=len(native),sampled_frames=len(pts),sample_source_pts=pts.tolist(),first_pts=float(known[0]),last_pts=float(known[-1]),missing_source_pts=int((~np.isfinite(native)).sum()),excluded_samples_without_pts=dropped,max_pts_error_s=float(delta),max_sample_gap_s=float(np.max(np.diff(pts))),provider_events=ev,annotation_status_counts=counts,annotation_records=ann_count,index_sha256=c.sha(outfile),index_bytes=outfile.stat().st_size,download_wall_s=download_s,probe_wall_s=probe_s,encode_wall_s=encode_s,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
   results.append(result);atomic_json(state,results);print(s['clip'],len(native),len(pts),len(ev),counts,round(download_s,1),round(encode_s,1),flush=True)
  except Exception as exc:
   fail=R/'ingest-failures.json';failures=json.loads(fail.read_text()) if fail.exists() else [];failures.append(dict(clip=s['clip'],error=type(exc).__name__,detail=str(exc),wall_s=time.monotonic()-start));atomic_json(fail,failures);print('FAILED CLOSED',s['clip'],type(exc).__name__,str(exc),flush=True)
  finally:video.unlink(missing_ok=True)
if __name__=='__main__':main()
