import base64,json,os,pathlib,signal,subprocess,time,urllib.request,urllib.error,socket,hashlib,re
R=pathlib.Path.cwd(); L=pathlib.Path(os.environ.get('SAVER_LLAMA_BIN_DIR','./llama-build/bin')).resolve();env=os.environ.copy();env['LD_LIBRARY_PATH']=str(L)
def prep(name,source,crop,duration):
 t=time.monotonic();out=R/'saver2'/f'{name}-singlepass.mp4'
 # Fixed grid, no target annotations. Pad instead of stretch non-square frames.
 vf=(crop+',' if crop else '')+"fps=2,select='not(mod(n,20))',scale=320:320:force_original_aspect_ratio=decrease,pad=320:320:(ow-iw)/2:(oh-ih)/2,setpts=N*10/TB"
 subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-threads','2','-i',source,'-an','-vf',vf,'-r','1/10','-c:v','libx264','-threads','2','-preset','fast','-crf','14','-pix_fmt','yuv420p','-video_track_timescale','1000',str(out)],check=True,timeout=45)
 probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','frame=pts_time:stream=duration,nb_frames','-of','json',str(out)]))
 times=[float(x['pts_time']) for x in probe['frames']]
 assert times==[10*i for i in range(len(times))],times
 return {'name':name,'source_duration':duration,'file':str(out),'source_grid_s':times,'probe':probe,'preprocessing_s':time.monotonic()-t,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
fixtures=[prep('nasa','nasa-original.mp4','crop=400:400:440:300',50.033058),prep('dogs','poodles.ogv','',30.964267)]
# Annotation sealed before model run. Second event uses prior NASA pre-model annotation.
gt={'nasa_hover':[18,37.75],'nasa_postflight':[39.75,50.033058],'dogs_facing':[13,23],'dogs_helicopter':None}
json.dump({'fixtures':fixtures,'gt':gt,'dogs_annotation':'1fps contact sheet manually inspected before inference: poodles pause rough play, stand facing each other about 13–23s; play resumes at24s. No helicopter visible anywhere. Approx ±1s. Source Wikimedia Commons A.W. Living in Monrovia, CC BY-SA2.0.'},open('saver2/warm-pre-model.json','w'),indent=2)
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
url=f'http://127.0.0.1:{port}'
cmd=[str(L/'llama-server'),'-m','saver2/saver2-q4.gguf','--mmproj','saver2/saver2-mmproj-f16.gguf','--host','127.0.0.1','--port',str(port),'--video-fps','0.1','--video-timestamp-interval','10000','--image-max-tokens','128','-t','4','-tb','4','-c','4096','-ngl','0','--parallel','1','--no-warmup']
start=time.monotonic();peak=0;records=[]
with open('saver2/warm-server.log','w') as log:
 p=subprocess.Popen(cmd,stdout=log,stderr=log,env=env,start_new_session=True)
 try:
  while time.monotonic()-start<45:
   if p.poll() is not None:raise RuntimeError('server stopped')
   try:
    if urllib.request.urlopen(url+'/health',timeout=1).status==200:break
   except Exception:pass
   time.sleep(.2)
  else:raise RuntimeError('startup timeout')
  startup=time.monotonic()-start
  queries=[('nasa_postflight',fixtures[0],'the small helicopter has landed and remains stationary on the ground at the end of the clip'),('dogs_facing',fixtures[1],'the two poodles pause their rough play and stand quietly facing each other'),('dogs_helicopter',fixtures[1],'a helicopter hovers above the ground')]
  for key,f,target in queries:
   video='data:video/mp4;base64,'+base64.b64encode(pathlib.Path(f['file']).read_bytes()).decode()
   prompt='Locate the start and end timestamps of the video segment corresponding to the description: '+target+f'. Actual video duration is {f["source_duration"]:.2f} seconds. If the described event is absent, answer NOT_PRESENT only. Otherwise provide the start and end timestamps (in seconds, precise to one decimal places) in the format '+r'\boxed{[start, end]}.'
   req={'model':'saver2-q4','messages':[{'role':'user','content':[{'type':'video_url','video_url':{'url':video}},{'type':'text','text':prompt}]}],'temperature':0,'max_tokens':96,'stream':False,'cache_prompt':False,'chat_template_kwargs':{'enable_thinking':False}}
   t=time.monotonic()
   try:
    with urllib.request.urlopen(urllib.request.Request(url+'/v1/chat/completions',data=json.dumps(req).encode(),headers={'Content-Type':'application/json'}),timeout=85) as resp:d=json.load(resp)
    r={'key':key,'query':target,'warm_s':time.monotonic()-t,'preprocessing_s':f['preprocessing_s'],'gt':gt[key],'response':d}
    r['warm_e2e_s']=r['warm_s']+r['preprocessing_s']
    content=d['choices'][0]['message']['content'];m=re.search(r'boxed\{\s*\[([0-9.]+)\s*,\s*([0-9.]+)\]',content)
    interval=[float(m[1]),float(m[2])] if m else None;r['interval']=interval
    if gt[key] is not None and interval and 0<=interval[0]<interval[1]<=f['source_duration']:
     g=gt[key];r['iou']=max(0,min(g[1],interval[1])-max(g[0],interval[0]))/(max(g[1],interval[1])-min(g[0],interval[0]))
    else:r['iou']=0 if gt[key] else None
    if gt[key] is None:r['correct_absence']=content.strip()=='NOT_PRESENT'
    records.append(r)
   except Exception as e:records.append({'key':key,'error':str(e),'wall_seconds':time.monotonic()-t});break
   try:
    for ln in pathlib.Path(f'/proc/{p.pid}/status').read_text().splitlines():
     if ln.startswith('VmHWM:'):peak=max(peak,int(ln.split()[1]))
   except FileNotFoundError:pass
   json.dump({'startup_seconds':startup,'peak_rss_kib':peak,'records':records,'fixtures':fixtures},open('saver2/warm-eval-results.json','w'),indent=2);print(key,r['warm_e2e_s'],r.get('interval'),r.get('iou'),r.get('correct_absence'),flush=True)
 finally:
  if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
