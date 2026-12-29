"""Experimental only. Full raw video -> 0.1fps sparse SAVER coarse interval ->
static-view compact motion proposal. No semantic identity claims. Explicit
intent selects a supported visual motion pattern; mismatch abstains.
"""
import argparse,json,pathlib,subprocess,time,os,signal,re,sys,resource,hashlib
P=pathlib.Path;R=P(__file__).resolve().parent;L=P(os.environ.get('SAVER_LLAMA_BIN_DIR','./llama-build/bin')).resolve();p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--duration',type=float,required=True);p.add_argument('--crop',default='');p.add_argument('--query',required=True);p.add_argument('--motion',choices=['stable-displacement','return-to-baseline'],required=True);p.add_argument('--tag',default='hybrid');a=p.parse_args();src=P(a.source).resolve();d=R/f'{a.tag}-inputs';d.mkdir(exist_ok=True);t0=time.monotonic();crop=a.crop+',' if a.crop else '';dur=a.duration
# Fixed 0.1fps cadence and full clip coverage; do not choose frames from labels.
# For this explicit experimentation, duration is source playback time and frame
# timestamp step is 10s. No private sources or external requests used.
count=int(dur/10);times=[i*10 for i in range(count)];assert count>=3
for i,t in enumerate(times):subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-threads','2','-ss',str(t),'-i',str(src),'-an','-frames:v','1','-vf',crop+'scale=320:320:flags=lanczos',str(d/f'{i:03}.png')],check=True,timeout=15)
sparse=d/'sparse.mp4';subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-threads','2','-framerate','1/10','-i',str(d/'%03d.png'),'-an','-c:v','libx264','-preset','fast','-crf','14','-pix_fmt','yuv420p','-video_track_timescale','1000','-movflags','+faststart',str(sparse)],check=True,timeout=15)
probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=duration,nb_frames,r_frame_rate:frame=pts_time','-of','json',str(sparse)]));assert [float(x['pts_time']) for x in probe['frames']]==times;prep=time.monotonic()-t0
signal_path=R/f'{a.tag}-signals.json';proposal_path=R/f'{a.tag}-proposals.json';m0=time.monotonic();subprocess.run([sys.executable,str(R/'motion-signals.py'),str(src),'--crop',a.crop,'--duration',str(dur),'--out',str(signal_path)],check=True,timeout=40);subprocess.run([sys.executable,str(R/'motion-proposals.py'),str(signal_path),str(proposal_path)],check=True,timeout=10);motion=time.monotonic()-m0;proposal=json.load(open(proposal_path))
prompt='Locate the start and end timestamps of the video segment corresponding to the description: '+a.query+r'. Please provide the start and end timestamps (in seconds, precise to one decimal places) in the format \boxed{[start, end]}.'
cmd=[str(L/'llama-mtmd-cli'),'-m',str(R/'saver-q4.gguf'),'--mmproj',str(R/'saver-mmproj-f16.gguf'),'--video',str(sparse),'--video-fps','0.1','--video-timestamp-interval','10000','--image-max-tokens','128','-t','4','-tb','4','-c','4096','-n','96','-ngl','0','--temp','0','--seed','42','--no-warmup','-p',prompt];env=os.environ.copy();env['LD_LIBRARY_PATH']=str(L);mstart=time.monotonic();peak=0
with open(R/f'{a.tag}-model-output.txt','w') as out,open(R/f'{a.tag}-model-log.txt','w') as err:
 proc=subprocess.Popen(cmd,stdout=out,stderr=err,env=env,start_new_session=True)
 while proc.poll() is None and time.monotonic()-mstart<100:
  try:
   for line in P(f'/proc/{proc.pid}/status').read_text().splitlines():
    if line.startswith('VmRSS:'):peak=max(peak,int(line.split()[1]))
  except FileNotFoundError:pass
  time.sleep(.1)
 if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
 try:code=proc.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);code=proc.wait()
modeltime=time.monotonic()-mstart;raw=(R/f'{a.tag}-model-output.txt').read_text();match=re.search(r'boxed\{\s*\[([0-9.]+)\s*,\s*([0-9.]+)\]',raw);coarse=[float(match[1]),float(match[2])] if code==0 and match else None
key='stable_displacement_intervals' if a.motion=='stable-displacement' else 'return_to_near_baseline_and_stay_intervals';candidates=proposal.get(key,[])
# Accept a *candidate refinement* only if independent mechanical evidence
# lies mostly in model coarse interval. Not semantic verification.
accepted=[]
if coarse and 0<=coarse[0]<coarse[1]<=dur and proposal['accepted']:
 for interval in candidates:
  ratio=max(0,min(coarse[1],interval[1])-max(coarse[0],interval[0]))/(interval[1]-interval[0]);
  if ratio>=.5:accepted.append({'motion_candidate_s':interval,'fraction_within_model_coarse':ratio,'label':'motion-supported candidate; semantic identity unverified'})
report={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'duration_s':dur,'sparse_source_times':times,'sparse_probe':probe,'sparse_sha256':hashlib.sha256(sparse.read_bytes()).hexdigest(),'sparse_preprocessing_wall_s':prep,'motion_scan_wall_s':motion,'model_cold_wall_s':modeltime,'total_wall_s':time.monotonic()-t0,'model_peak_rss_kib':peak,'model_exit':code,'model_raw':raw,'model_coarse_s':coarse,'motion_quality':proposal['quality'],'motion_candidates':candidates,'accepted_motion_supported_candidates':accepted,'abstain':not bool(accepted),'query':a.query,'motion_mode':a.motion};json.dump(report,open(R/f'{a.tag}-report.json','w'),indent=2);print(json.dumps({k:v for k,v in report.items() if k!='sparse_probe'},indent=2))
