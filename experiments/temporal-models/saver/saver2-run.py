import subprocess,os,sys,time,resource,json,pathlib,signal
fps=float(sys.argv[1]);tag=sys.argv[2];maxt=int(sys.argv[3]) if len(sys.argv)>3 else 128
llama=pathlib.Path(os.environ.get('SAVER_LLAMA_BIN_DIR','./llama-build/bin')).resolve();video=pathlib.Path('sparse-01.mp4' if fps==.1 else 'sparse-02.mp4').resolve()
assert fps in (.1,.2,.5);assert 64<=maxt<=512
prompt=r'Locate the start and end timestamps of the video segment corresponding to the description: the small helicopter remains airborne and hovering above the ground after lifting off, before descending. Please provide the start and end timestamps (in seconds, precise to one decimal places) in the format \boxed{[start, end]}.'
cmd=[str(llama/'llama-mtmd-cli'),'-m','saver2/saver2-q4.gguf','--mmproj','saver2/saver2-mmproj-f16.gguf','--video',str(video),'--video-fps',str(fps),'--video-timestamp-interval',str(round(1000/fps)),'--image-max-tokens',str(maxt),'-t','4','-tb','4','-c','4096','-n','96','-ngl','0','--temp','0','--seed','42','--no-warmup','-p',prompt]
env=os.environ.copy();env['LD_LIBRARY_PATH']=str(llama);start=time.monotonic();peak=0;timeout=False
with open(f'{tag}-output.txt','w') as out,open(f'{tag}-log.txt','w') as err:
 p=subprocess.Popen(cmd,stdout=out,stderr=err,env=env,start_new_session=True)
 while p.poll() is None:
  try:
   for ln in pathlib.Path(f'/proc/{p.pid}/status').read_text().splitlines():
    if ln.startswith('VmRSS:'):peak=max(peak,int(ln.split()[1]))
  except FileNotFoundError:pass
  if time.monotonic()-start>120 or peak>8*1024**2:
   timeout=True;os.killpg(p.pid,signal.SIGTERM);time.sleep(.5)
   if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
   break
  time.sleep(.1)
 code=p.wait()
r={'command':cmd,'exit':code,'wall_seconds':time.monotonic()-start,'sampled_peak_rss_kib':peak,'ru_maxrss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'timeout':timeout};json.dump(r,open(f'{tag}-metrics.json','w'),indent=2);print(json.dumps(r,indent=2));print(open(f'{tag}-output.txt').read()[-3000:]);print(open(f'{tag}-log.txt').read()[-2000:]);sys.exit(0 if code==0 else 1)
