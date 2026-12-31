"""Bounded OTW prefix pilot; keep all prefix videos in one train group pending scene/actor review."""
import pathlib,json,time,resource,numpy as np
from PIL import Image,ImageDraw
import clip_index as c
from ingest import probe,atomic_json
R=pathlib.Path(__file__).parent
src=json.loads((R/'otw-prefix-members.json').read_text());ann=json.loads((R/'otw-activities.json').read_text());res=[]
state=R/'otw-state.json'
if state.exists():res=json.loads(state.read_text())
done={x['member'] for x in res};enc=c.model('vision_model_quantized.onnx',c.VISION_SHA)
for s in src:
 if s['member'] in done:continue
 id=s['member'].rsplit('/',1)[-1].split('.')[0];p=R/(id+'.mp4');assert c.sha(p)==s['sha256'];start=time.monotonic();native=probe(p);known=native[np.isfinite(native)];events=[]
 for q in ann['sources'][id]:
  lo,hi=q['frame_range']
  if 0<=lo<=hi<len(native) and np.isfinite(native[[lo,hi]]).all():events.append(dict(**q,source_pts=[float(native[lo]),float(native[hi])]))
 pts=[];vec=[];batch=[];thumbs=[]
 def flush():
  if batch:vec.extend(c.get_embedding(enc,'image',{'pixel_values':np.stack(batch)}));batch.clear()
 for sec,frame in c.frames(p,.5):
  pts.append(sec);square=Image.new('RGB',(320,320));square.paste(Image.fromarray(frame),(0,70));batch.append(c.pixels(np.asarray(square)))
  if len(batch)==8:flush()
  if len(pts)%30==1:thumbs.append((sec,Image.fromarray(frame).resize((160,90))))
 flush();pts=np.asarray(pts);vec=np.asarray(vec,np.float16);deltas=np.min(np.abs(known[:,None]-pts[None,:]),axis=0);keep=deltas<.002;assert len(pts)==len(vec) and keep.sum()>0;dropped=int((~keep).sum());assert dropped<=2,(id,dropped)
 pts=pts[keep];vec=vec[keep];out=R/'indices'/('otw-'+id+'.npz');np.savez_compressed(out,pts=pts,source_pts=pts,vec=vec,video_sha256=s['sha256'],encoder_sha256=c.VISION_SHA,preprocessing='CCTV-full-frame-letterbox-224-v1')
 sheet=Image.new('RGB',(800,110*((len(thumbs)+4)//5)),(30,30,30));d=ImageDraw.Draw(sheet)
 for i,(sec,im) in enumerate(thumbs):x=i%5*160;y=i//5*110;sheet.paste(im,(x,y));d.text((x+3,y+91),f'{sec:.2f}s',fill='white')
 sheet.save(R/'review'/('otw-'+id+'.jpg'))
 res.append(dict(**s,group='OTW-prefix-train-conservative-single-group',decoded_frames=len(native),sampled_frames=len(pts),sample_source_pts=pts.tolist(),first_pts=float(known[0]),last_pts=float(known[-1]),max_pts_error_s=float(np.max(deltas[keep])),missing_source_pts=int((~np.isfinite(native)).sum()),excluded_samples_without_pts=dropped,events=events,excluded_event_count=len(ann['sources'][id])-len(events),index_sha256=c.sha(out),index_bytes=out.stat().st_size,wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
 atomic_json(state,res);p.unlink();print('OTW',id,len(native),len(pts),len(events),round(time.monotonic()-start,1),flush=True)
