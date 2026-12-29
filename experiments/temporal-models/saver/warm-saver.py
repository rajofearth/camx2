import base64,json,os,pathlib,signal,subprocess,time,urllib.request,urllib.error,socket
llama=pathlib.Path(os.environ.get('SAVER_LLAMA_BIN_DIR', './llama-build/bin')).resolve();env=os.environ.copy();env['LD_LIBRARY_PATH']=str(llama)
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
url=f'http://127.0.0.1:{port}';cmd=[str(llama/'llama-server'),'-m','saver-q4.gguf','--mmproj','saver-mmproj-f16.gguf','--host','127.0.0.1','--port',str(port),'--image-max-tokens','128','-t','4','-tb','4','-c','4096','-ngl','0','--parallel','1','--no-warmup']
start=time.monotonic();peak=0;records=[]
with open('warm-server.log','w') as log:
 p=subprocess.Popen(cmd,stdout=log,stderr=log,env=env,start_new_session=True)
 try:
  while time.monotonic()-start<45:
   if p.poll() is not None:raise RuntimeError('server stopped')
   try:
    with urllib.request.urlopen(url+'/health',timeout=1) as r:
     if r.status==200:break
   except (OSError,urllib.error.URLError):pass
   time.sleep(.2)
  else:raise RuntimeError('server startup timeout')
  startup=time.monotonic()-start
  video='data:video/mp4;base64,'+base64.b64encode(pathlib.Path('sparse-01.mp4').read_bytes()).decode()
  for target in ['the small helicopter remains airborne and hovering above the ground after lifting off, before descending','the small helicopter has landed and remains stationary on the ground at the end of the clip']:
   prompt='Locate the start and end timestamps of the video segment corresponding to the description: '+target+r'. Please provide the start and end timestamps (in seconds, precise to one decimal places) in the format \boxed{[start, end]}.'
   req={'model':'saver-q4','messages':[{'role':'user','content':[{'type':'video_url','video_url':{'url':video}},{'type':'text','text':prompt}]}],'temperature':0,'max_tokens':96,'stream':False,'cache_prompt':False,'chat_template_kwargs':{'enable_thinking':False}}
   t=time.monotonic();request=urllib.request.Request(url+'/v1/chat/completions',data=json.dumps(req).encode(),headers={'Content-Type':'application/json'})
   try:
    with urllib.request.urlopen(request,timeout=100) as response:d=json.load(response)
    records.append({'query':target,'wall_seconds':time.monotonic()-t,'response':d})
   except Exception as e:records.append({'query':target,'error':str(e),'wall_seconds':time.monotonic()-t});break
   try:
    for ln in pathlib.Path(f'/proc/{p.pid}/status').read_text().splitlines():
     if ln.startswith('VmHWM:'):peak=max(peak,int(ln.split()[1]))
   except FileNotFoundError:pass
  report={'startup_seconds':startup,'peak_rss_kib':peak,'records':records};json.dump(report,open('warm-server-results.json','w'),indent=2);print(json.dumps(report,indent=2));
 finally:
  if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
