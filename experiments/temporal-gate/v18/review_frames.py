import pathlib,json,subprocess,re,math,hashlib,numpy as np,time
from PIL import Image,ImageDraw
root=pathlib.Path(__file__).parent; (root/'sheets').mkdir(exist_ok=True);(root/'visual').mkdir(exist_ok=True)
s=json.load((root/'acquired.json').open());out=[]
for x in s:
 p=root/(x['id']+'.original');assert hashlib.sha256(p.read_bytes()).hexdigest()==x['sha256'];start=time.monotonic()
 # decode video only, never process audio. Keep native container time base:
 # exact sampled PTS are emitted by showinfo, not frame count * cadence.
 cmd=['ffmpeg','-nostdin','-v','info','-threads','2','-copyts','-i',str(p),'-map','0:v:0','-an','-vf',"select='isnan(prev_selected_t)+gte(t-prev_selected_t,0.5)',scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2,setsar=1,format=rgb24,showinfo",'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','pipe:1'];r=subprocess.run(cmd,capture_output=True,check=True);raw=np.frombuffer(r.stdout,np.uint8).reshape(-1,180,320,3);pts=np.array([float(v) for v in re.findall(r'\bn:\s*\d+.*?\bpts_time:\s*([-+0-9.eE]+)',r.stderr.decode('utf-8','replace'))]);assert len(raw)==len(pts) and len(raw)>0 and np.all(np.diff(pts)>0)
 probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(p)]));actual=np.asarray([float(v['best_effort_timestamp_time']) for v in probe['frames'] if 'best_effort_timestamp_time' in v]);err=max(float(np.min(np.abs(actual-q))) for q in pts);assert err<.002,(x['id'],err)
 # Playback offset: use first decoded frame as zero explicitly and retain original PTS.
 playback=pts-float(actual[0]);np.savez_compressed(root/'visual'/(x['id']+'.npz'),source_pts=pts,pts=playback,frames=raw,video_sha256=x['sha256']);review=np.arange(0,len(pts),2);cols=5;limit=50
 for n,k in enumerate(range(0,len(review),limit)):
  sel=review[k:k+limit]; sheet=Image.new('RGB',(cols*160,110*math.ceil(len(sel)/cols)),(30,30,30));dr=ImageDraw.Draw(sheet)
  for i,j in enumerate(sel):
   u=i%cols*160;v=i//cols*110;sheet.paste(Image.fromarray(raw[j]).resize((160,90)),(u,v));dr.text((u+4,v+91),f'{playback[j]:.2f}s',fill='white')
  sheet.save(root/'sheets'/f"{x['id']}-{n}.jpg",quality=85)
 m=dict(**x,decoded_frame_count=len(actual),sample_count=len(pts),source_pts=pts.tolist(),playback_pts=playback.tolist(),source_first_pts=float(actual[0]),source_last_pts=float(actual[-1]),sample_pts_audit_max_error_s=err,reviewed_sheet_pts=playback[review].tolist(),decode_wall_s=time.monotonic()-start);out.append(m);(root/'decoded.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(x['id'],len(pts),err,round(m['decode_wall_s'],2),flush=True)
