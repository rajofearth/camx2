import subprocess,time,os,resource,json,hashlib,argparse,signal,re
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("--tokenizer",type=Path,required=True);p.add_argument("--mode",choices=["find","caption"],default="find");p.add_argument("--max-frames",type=int,choices=[16,24,32],default=16);p.add_argument("--timeout",type=int,default=600);a=p.parse_args()
root=Path(__file__).resolve().parent
binpath=root/'skyvision-src/build-historical/vqa-cli'
files={root/'marlin-2b-q8_0.gguf':"f4b749013e2047cdbace4cacea65fbe15dd5c8f29e91c1646a9c7effee461810",root/'nasa-50s-full-detail.mp4':"4261630f6329cd83f38053fb2bca36e0e3a184c64d060b7105c131c852e094c9",a.tokenizer.resolve():"06b9509352d2af50381ab2247e083b80d32d5c0aba91c272ca9ff729b6a0e523",binpath:"e5c49c3234caea68d23e128bf77a7334dbd3ea160d72a53216bc09c34eb6fa08"}
for f,h in files.items():
    with f.open('rb') as inp:
        if hashlib.file_digest(inp,"sha256").hexdigest()!=h: raise SystemExit("checksum mismatch: "+f.name)
# The historical runtime shells out to ffmpeg; only the fixed known-safe absolute fixture path is used.
if not re.fullmatch(r'[a-zA-Z0-9_./-]+',str(root/'nasa-50s-full-detail.mp4')):raise SystemExit("unsafe fixture path")
ask="The helicopter hovering above the ground after lifting off, before descending" if a.mode=="find" else "x"
cmd=[str(binpath),"--cpu","--threads","4","--model",str(root/'marlin-2b-q8_0.gguf'),"--tokenizer",str(a.tokenizer.resolve()),"--video",str(root/'nasa-50s-full-detail.mp4'),"--fps","2","--max-frames",str(a.max_frames),"--ask",ask,"--mode",a.mode,"--max-tokens","64" if a.mode=="find" else "256","--n-ctx","8192","--temp","0","--quiet"]
start=time.monotonic();run_timeout=False;rss_abort=False;last_peak_kib=0
env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','HOME':str(root),'FFMPEG':'/usr/bin/ffmpeg'}
stem=f"marlin-timestamp-fixed-{a.mode}-{a.max_frames}"
with (root/(stem+'-output.txt')).open('xb') as stdout,(root/(stem+'-stderr.log')).open('xb') as stderr:
    proc=subprocess.Popen(cmd,env=env,stdout=stdout,stderr=stderr,stdin=subprocess.DEVNULL,start_new_session=True)
    while proc.poll() is None:
        try:
            status=Path(f"/proc/{proc.pid}/status").read_text()
            m=re.search(r"^VmRSS:\s+(\d+) kB",status,re.M)
            if m: last_peak_kib=max(last_peak_kib,int(m.group(1)))
        except (FileNotFoundError,ProcessLookupError): pass
        if last_peak_kib>8*1024*1024 or time.monotonic()-start>a.timeout:
            rss_abort=last_peak_kib>8*1024*1024
            run_timeout=not rss_abort
            os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            break
        time.sleep(.5)
    code=125 if rss_abort else 124 if run_timeout else proc.returncode
ru=resource.getrusage(resource.RUSAGE_CHILDREN)
report={"exit_code":code,"timeout":run_timeout,"rss_abort":rss_abort,"rss_limit_kib":8388608,"sampled_peak_child_rss_kib":last_peak_kib,"elapsed_s":round(time.monotonic()-start,3),"peak_child_rss_kib":ru.ru_maxrss,"child_user_s":round(ru.ru_utime,3),"child_system_s":round(ru.ru_stime,3),"clip_sha256":files[root/'nasa-50s-full-detail.mp4'],"mode":a.mode,"target_fps":2,"max_frames":a.max_frames,"model_sha256":files[root/'marlin-2b-q8_0.gguf'],"tokenizer_sha256":files[a.tokenizer.resolve()],"engine_sha256":files[binpath]}
(root/(stem+'-metrics.json')).write_text(json.dumps(report,indent=2))
print(json.dumps(report))
