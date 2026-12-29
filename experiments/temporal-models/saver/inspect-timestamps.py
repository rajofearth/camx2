import subprocess,os,sys,time,pathlib,signal,json,re
llama=pathlib.Path(os.environ.get('SAVER_LLAMA_BIN_DIR', './llama-build/bin')).resolve();env=os.environ.copy();env['LD_LIBRARY_PATH']=str(llama)
for tag,expected in [('01',[5.0,25.0,40.0]),('02',[2.5,12.5,22.5,32.5,42.5])]:
 logpath=pathlib.Path(f'timestamp-{tag}-debug.log');start=time.monotonic();cmd=[str(llama/'llama-mtmd-cli'),'-m','saver-q4.gguf','--mmproj','saver-mmproj-f16.gguf','--video',f'sparse-{tag}.mp4','--video-fps',str(.1 if tag=='01' else .2),'--image-max-tokens','128','-t','4','-tb','4','-c','4096','-n','1','-ngl','0','--temp','0','--no-warmup','-lv','5','-p','Locate the helicopter hovering.'];actual=[]
 with open(logpath,'w') as log,open(os.devnull,'w') as out:
  p=subprocess.Popen(cmd,stderr=log,stdout=out,env=env,start_new_session=True)
  try:
   while p.poll() is None and time.monotonic()-start<35:
    s=logpath.read_text(errors='replace');actual=[float(x) for x in re.findall(r'lazy callback returned text: <([0-9.]+) seconds>',s)]
    if len(actual)>=len(expected):break
    time.sleep(.1)
  finally:
   if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
   try:p.wait(timeout=4)
   except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
 s=logpath.read_text(errors='replace');actual=[float(x) for x in re.findall(r'lazy callback returned text: <([0-9.]+) seconds>',s)]
 bitmap_count=s.count('lazy callback returned bitmap with dimensions');print(tag,'expected source pair midpoint',expected,'actual runtime logged',actual,'bitmaps',bitmap_count)
 json.dump({'expected_pair_midpoints_s':expected,'runtime_lazy_callback_text_timestamps_s':actual,'bitmap_count_before_stop':bitmap_count,'matched':actual==expected,'note':'Debug tokenization probe only; terminated after timestamp expansion, no inference metrics.'},open(f'timestamp-{tag}-proof.json','w'),indent=2)
 if actual!=expected:print('\n'.join(x for x in s.splitlines() if 'timestamp' in x or 'configure:' in x or 'lazy callback' in x)[-2000:]);sys.exit(1)
