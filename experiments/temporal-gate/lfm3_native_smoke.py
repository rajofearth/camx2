"""Research-only direct native-video smoke on two fixed already-used V10 windows.
No protected soundtrack, no teacher training/redistribution, no model claims.
"""
import argparse,pathlib,json,time,re,subprocess,resource,os
import numpy as np
import clip_index as c
from smolvlm_verifier_v10 import PAIR_SHA
MODEL='621c455376cb96a20891697deb9975c6fb47dd5ea98ed3ad1f3b7e8f24f0b1e6'
PROJ='c5c5b58d544a18da919172d2d0368090ea1a4a351b6feb7f8a326a264a5918ab'
def clip(video,out,pts,sha):
    if c.sha(video)!=sha:raise ValueError('source digest')
    lo,hi=pts[0],pts[-1]
    # Preserve native timing of every actual frame in the exact source window.
    # The publisher runtime then independently samples at fixed 2FPS, unlike V10.
    cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','info','-threads','2','-i',str(video),'-map','0:v:0','-an','-vf',f"select='between(t,{lo-.00002},{hi+.00002})',showinfo,setpts=PTS-STARTPTS,scale='min(384,iw)':-2",'-fps_mode','passthrough','-c:v','libx264','-preset','ultrafast','-crf','20','-pix_fmt','yuv420p','-y',str(out)]
    t=time.monotonic();r=subprocess.run(cmd,capture_output=True,check=True);wall=time.monotonic()-t
    source_pts=[float(x) for x in re.findall(rb'\bn:\s*\d+.*?\bpts_time:\s*([-+0-9.eE]+)',r.stderr)]
    if not source_pts or abs(source_pts[0]-lo)>.00002 or abs(source_pts[-1]-hi)>.00002 or np.any(np.diff(source_pts)<=0):raise ValueError('native source window failed')
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type:frame=best_effort_timestamp_time','-show_frames','-of','json',str(out)]))
    if any(x.get('codec_type')!='video' for x in probe['streams']):raise ValueError('unexpected non-video stream')
    op=[float(x['best_effort_timestamp_time']) for x in probe['frames'] if 'best_effort_timestamp_time' in x]
    if len(op)!=len(source_pts) or not np.allclose(np.array(source_pts)-lo,op,atol=.001,rtol=0):raise ValueError('subclip timestamp mapping mismatch')
    return dict(source_bounds=[lo,hi],source_pts=source_pts,subclip_pts=op,subclip_sha256=c.sha(out),clip_wall_s=wall)
def run(binary,weights,projector,video,query):
    prompt='Do the supplied ordered frames visibly support this event? Answer only Yes if visible, otherwise No. Event: '+query
    cmd=[str(binary),'-m',str(weights),'--mmproj',str(projector),'--video',str(video),'-p',prompt,'-t','2','-tb','2','-c','8192','-n','64','--temp','0.1','--top-p','1.0','--top-k','50','--min-p','0.0','--repeat-penalty','1.1','--reasoning','off','--reasoning-budget','0','--no-reasoning-preserve','--no-display-prompt','--single-turn','--no-mmproj-offload','-ngl','0']
    t=time.monotonic()
    r=subprocess.run(cmd,input='',capture_output=True,text=True,errors='replace',timeout=300,env={**os.environ,'NO_COLOR':'1'})
    wall=time.monotonic()-t
    # Do not publish model reasoning or lengthy narrative; only validate a literal
    # final yes/no or report unparseable. Retain terminal metadata needed for timings.
    stdout=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',r.stdout)
    candidates=[s.strip() for s in stdout.splitlines() if re.fullmatch(r'\s*(?:Yes|No)\.?\s*',s,re.I)]
    answer=candidates[-1].rstrip('.').lower() if len(candidates)==1 else None
    stderr=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',r.stderr)
    diagnostics=[s.strip() for s in stderr.splitlines() if any(k in s.lower() for k in ['video','encoded','encode','eval time','prompt eval','error','frames','tokens per second'])][-35:]
    return dict(returncode=r.returncode,answer=answer,wall_s=wall,diagnostics=diagnostics,native_video_arg=True,stdout_length=len(stdout),strict_parse_status='literal_yes_no' if answer else 'unparsed_or_failed')
def main():
    p=argparse.ArgumentParser()
    for k in ('pairs','binary','weights','projector','old','new','scratch','out'):p.add_argument(k,type=pathlib.Path)
    a=p.parse_args()
    if (c.sha(a.pairs),c.sha(a.weights),c.sha(a.projector))!=(PAIR_SHA,MODEL,PROJ):raise ValueError('provenance')
    rows=json.load(a.pairs.open())['rows'];chosen=[];seen=set()
    for r in rows:
        if r['split']!='heldout_development' or r['group'] in seen:continue
        chosen.append(r);seen.add(r['group'])
        if len(chosen)==2:break
    out=[]
    for i,r in enumerate(chosen):
        video=a.new/r['file']
        if not video.exists():video=a.old/r['file']
        derived=a.scratch/f'native-pair-{i}.mkv';meta=clip(video,derived,r['pts'],r['source_sha256'])
        outputs=[]
        for key in ('positive','negative'):
            rr=run(a.binary,a.weights,a.projector,derived,r[key]);outputs.append(rr);print(r['group'],key,rr['returncode'],rr['answer'],rr['wall_s'],rr['diagnostics'][-4:],flush=True)
        out.append(dict(**r,**meta,outputs=outputs))
        a.out.write_text(json.dumps(dict(status='development_timing_native_video_smoke_not_comparable_frame_sampling',rows=out),indent=2)+'\n')
    print('native pairs',len(out),flush=True)
if __name__=='__main__':main()
