"""Experimental local-only video evidence validator, not default CamX2 pipeline.
Uniform 5 bin-center evidence snapshots. Strict tri-state structured output;
never allow model to invent time coordinates. Boundary estimate from bin edges.
A run is accepted only with two adjacent positive observations; isolated
positive gets a second predeclared interior check. Unknowns do not become yes.
"""
import argparse,base64,hashlib,json,math,os,pathlib,signal,socket,subprocess,time,urllib.request
P=pathlib.Path;ROOT=P(__file__).resolve().parent;L=P(os.environ.get('SAVER_LLAMA_BIN_DIR','./llama-build/bin')).resolve();M=ROOT/'saver-q4.gguf';V=ROOT/'saver-mmproj-f16.gguf';
p=argparse.ArgumentParser();p.add_argument('--suite',choices=['pairs','frames'],default='pairs');p.add_argument('--output',default='reliability-run.json');p.add_argument('--max-cases',type=int,default=5);args=p.parse_args()
# Programmatically fixed cases; truth isolated from prompt and selection.
CASES=[{'id':'hover','source':'nasa-original.mp4','duration':50.033058,'event':'The helicopter is airborne and remains hovering above the ground, rather than lifting or landing.','crop':'crop=400:400:440:300,','truth':[[18.0,37.75]]},{'id':'postflight','source':'nasa-original.mp4','duration':50.033058,'event':'The helicopter has landed and remains stationary on the surface at the end of the video.','crop':'crop=400:400:440:300,','truth':[[39.75,50.033058]]},{'id':'nasa-negative','source':'nasa-original.mp4','duration':50.033058,'event':'A second helicopter appears and flies alongside the first.','crop':'crop=400:400:440:300,','truth':[]},{'id':'dogs-still','source':'poodles.ogv','duration':30.964267,'event':'The two dogs stand close together facing one another, without jumping or running.','crop':'','truth':[[13,23]]},{'id':'dogs-negative','source':'poodles.ogv','duration':30.964267,'event':'A cat enters the scene and runs across the grass.','crop':'','truth':[]}]

def data_url(path,kind='image/jpeg'):return f'data:{kind};base64,'+base64.b64encode(P(path).read_bytes()).decode()
def schema(n):return {'type':'object','properties':{'states':{'type':'array','items':{'type':'string','enum':['yes','no','unclear']},'minItems':n,'maxItems':n}},'required':['states'],'additionalProperties':False}
def extraction(case,t,out):
    # Retain common original fixed crop for NASA, whole public dog frame otherwise.
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-threads','2','-ss',f'{t:.6f}','-i',str(ROOT/case['source']),'-an','-frames:v','1','-vf',case['crop']+'scale=320:320:force_original_aspect_ratio=decrease:flags=lanczos','-q:v','3',str(out)]
    subprocess.run(cmd,check=True,timeout=15)

def query(url,case,observations,paths=None):
    # Explicit state choices; no timestamp values generated, no examples that could suggest a pattern.
    names=[f'O{i+1}' for i in range(len(observations))]; stamps=', '.join(f'{name}={t:.2f}s' for name,t in zip(names,observations));n=len(names)
    text=(f'Find visible evidence of this event: {case["event"]}\n'
          f'Classify each chronologically ordered observation independently: {stamps}. '
          'A yes requires visible evidence supporting this particular event, not merely the named object. A no requires visible contradiction or a clearly absent event. Use unclear if too small, occluded, ambiguous, or a still image cannot establish the action. '
          'Do not infer events at unobserved times. Temporal context may distinguish changing phases. Return exactly one state per observation in the stated order. Use only yes, no, or unclear.')
    if paths:
        content=[{'type':'text','text':text}]
        for name,t,path in zip(names,observations,paths):content.extend([{'type':'text','text':f'{name}: {t:.2f} seconds'}, {'type':'image_url','image_url':{'url':data_url(path)}}])
    else:
        content=[{'type':'video_url','video_url':{'url':data_url(ROOT/'sparse-01.mp4','video/mp4')}},{'type':'text','text':text+f' There are exactly {n} video timestamp groups.'}]
    payload={'model':'saver-q4','messages':[{'role':'user','content':content}],'temperature':0,'max_tokens':128,'stream':False,'cache_prompt':False,'chat_template_kwargs':{'enable_thinking':False},'response_format':{'type':'json_schema','json_schema':{'name':'observation_states','strict':True,'schema':schema(n)}}}
    start=time.monotonic();req=urllib.request.Request(url+'/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'});
    try:
      with urllib.request.urlopen(req,timeout=100) as response:raw=json.load(response)
      answer=raw['choices'][0]['message']['content'];decoded=json.loads(answer);states=decoded['states'];assert len(states)==n and all(s in ('yes','no','unclear') for s in states)
      return {'states':states,'elapsed_s':time.monotonic()-start,'response':raw,'prompt':text}
    except Exception as e:return {'states':['unclear']*n,'elapsed_s':time.monotonic()-start,'error':str(e),'prompt':text}

def estimate(times,states,duration,verified=None):
    # Each observation's support cell is bounded by adjacent timestamp midpoints;
    # positive runs remain separate; explicitly show uncertain boundary bracket.
    boundaries=[0]+[(a+b)/2 for a,b in zip(times,times[1:])]+[duration];out=[];i=0
    while i<len(states):
      if states[i]!='yes':i+=1;continue
      j=i+1
      while j<len(states) and states[j]=='yes':j+=1
      confirmed=j-i>=2 or (verified is not None and i in verified)
      out.append({'estimate_s':[boundaries[i],boundaries[j]],'start_bracket_s':[0 if i==0 else times[i-1],times[i]],'end_bracket_s':[times[j-1],duration if j==len(times) else times[j]],'support_indices':list(range(i,j)),'accepted':confirmed});i=j
    return out

def iou(a,b):
  v=max(0,min(a[1],b[1])-max(a[0],b[0]));return v/(max(a[1],b[1])-min(a[0],b[0])) if a!=b else 1.

def score(result,truth):
  accepted=[x['estimate_s'] for x in result if x['accepted']]
  if not truth:return {'absent_target':True,'false_positive':bool(accepted)}
  if not accepted:return {'abstain':True,'iou':0}
  best=max((iou(x,t),x,t) for x in accepted for t in truth);return {'iou':best[0],'prediction':best[1],'boundary_mae_s':(abs(best[1][0]-best[2][0])+abs(best[1][1]-best[2][1]))/2}

def main():
  assert hashlib.sha256(M.read_bytes()).hexdigest()=='514ba4ccb2cc79a0de9959137946e645fa791adbf4251a0fe8b11ec4dce60642';assert hashlib.sha256(V.read_bytes()).hexdigest()=='71d4cba98a2ff97a625848cee24e6405ff4c130375ad3964fd24ab9bffeeafcf'
  with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
  url=f'http://127.0.0.1:{port}';env=os.environ.copy();env['LD_LIBRARY_PATH']=str(L);log=open(ROOT/(args.output+'.server.log'),'w');cold_start=time.monotonic();proc=subprocess.Popen([str(L/'llama-server'),'-m',str(M),'--mmproj',str(V),'--host','127.0.0.1','--port',str(port),'--image-max-tokens','128','-t','4','-tb','4','-c','4096','-ngl','0','--parallel','1','--no-warmup'],stdout=log,stderr=log,env=env,start_new_session=True)
  try:
    while time.monotonic()-cold_start<50:
      if proc.poll() is not None:raise RuntimeError('server stopped')
      try:
        with urllib.request.urlopen(url+'/health',timeout=1) as r:
          if r.status==200:break
      except OSError:pass
      time.sleep(.2)
    else:raise RuntimeError('startup timeout')
    startup=time.monotonic()-cold_start;results=[]
    for case in CASES[:args.max_cases]:
      if args.suite=='pairs' and not case['id'].startswith(('hover','postflight','nasa-negative')):continue
      begin=time.monotonic();paths=None
      if args.suite=='pairs':times=[5.,25.,40.]
      else:
        times=[(i+.5)*case['duration']/5 for i in range(5)];paths=[];folder=ROOT/'reliability-fixtures'/case['id'];folder.mkdir(exist_ok=True)
        for i,t in enumerate(times):
          path=folder/f'{i:02}.jpg';extraction(case,t,path);paths.append(path)
      prepared=time.monotonic()-begin;coarse=query(url,case,times,paths);est=estimate(times,coarse['states'],case['duration']);finer=[];verified=set()
      # Only for isolated yes, and only within remaining 50-second request budget. Test at the support cell interior toward later time. Never tune to ground truth.
      if args.suite=='frames':
        for run in est:
          if run['accepted'] or time.monotonic()-begin>35:continue
          idx=run['support_indices'][0];t=times[idx]+(run['estimate_s'][1]-times[idx])*.5
          if t>=case['duration']:continue
          f=folder/f'verify-{idx}.jpg';extraction(case,t,f);r=query(url,case,[t],[f]);finer.append({'time_s':t,'result':r})
          if r['states']==['yes']:verified.add(idx)
        est=estimate(times,coarse['states'],case['duration'],verified)
      elapsed=time.monotonic()-begin;peak=0
      try:
        for line in P(f'/proc/{proc.pid}/status').read_text().splitlines():
          if line.startswith('VmHWM:'):peak=int(line.split()[1])
      except FileNotFoundError:pass
      r={'case':case['id'],'event':case['event'],'actual_observation_times':times,'preprocessing_s':prepared,'coarse':coarse,'verification':finer,'estimates':est,'truth':case['truth'],'score':score(est,case['truth']),'warm_request_wall_s':elapsed,'cold_if_first_wall_s':elapsed+startup if not results else None,'peak_rss_kib':peak};results.append(r)
      print(case['id'],coarse['states'],r['score'],'wall',round(elapsed,3),'prep',round(prepared,3),flush=True)
      json.dump({'method':args.suite,'server_startup_s':startup,'results':results},open(ROOT/args.output,'w'),indent=2)
  finally:
    if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    log.close()
main()
