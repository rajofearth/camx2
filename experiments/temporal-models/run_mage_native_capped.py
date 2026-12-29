import subprocess,time,os,resource,json,hashlib,signal
from pathlib import Path
root=Path(__file__).resolve().parent
files={"Mage-VL-Q4_K_M.gguf":"186ae3e71af456c39a95abaaa9ead94344171d4b0b77c81c1aec199d051c2fdc","mmproj-Mage-VL-Q8_0.gguf":"4469605229013ccdb7b899096a99d873f5e78e6591d38e2b526126b12a11cc7f","nasa-50s-full-detail.mp4":"4261630f6329cd83f38053fb2bca36e0e3a184c64d060b7105c131c852e094c9"}
for f,h in files.items():
    with (root/f).open('rb') as inp: assert hashlib.file_digest(inp,"sha256").hexdigest()==h
binpath=root.parent/'camx2-gate-ai/llama/llama-mtmd-cli'
env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","HOME":str(root),"LD_LIBRARY_PATH":str(binpath.parent)}
cmd=[str(binpath),"-m",str(root/"Mage-VL-Q4_K_M.gguf"),"--mmproj",str(root/"mmproj-Mage-VL-Q8_0.gguf"),"--video",str(root/"nasa-50s-full-detail.mp4"),"--video-fps","0.5","--video-timestamp-interval","1000","--image-min-tokens","64","--image-max-tokens","128","--video-ffmpeg-dir","/usr/bin","-c","8192","-t","4","-ngl","0","--no-mmproj-offload","--temp","0","--jinja","-n","256","-p","Describe visible events chronologically in this recorded video, with approximate start/end video playback seconds. Mention uncertainty if a phase cannot be established from the images. Do not invent unseen events."]
start=time.monotonic();timeout=False
with (root/'mage-capped-output.txt').open('wb') as stdout,(root/'mage-capped-stderr.log').open('wb') as stderr:
    proc=subprocess.Popen(cmd,env=env,stdout=stdout,stderr=stderr,stdin=subprocess.DEVNULL,start_new_session=True)
    try: code=proc.wait(timeout=360)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);proc.wait();code=124;timeout=True
ru=resource.getrusage(resource.RUSAGE_CHILDREN)
report={"exit_code":code,"timeout":timeout,"elapsed_s":round(time.monotonic()-start,3),"peak_child_rss_kib":ru.ru_maxrss,"child_user_s":round(ru.ru_utime,3),"child_system_s":round(ru.ru_stime,3),"clip_sha256":files["nasa-50s-full-detail.mp4"],"mode":"base_mage_community_q4_q8_frame_sampling_capped_128_image_tokens","target_fps":0.5,"timestamp_interval_ms":1000,"image_min_tokens":64,"image_max_tokens":128}
(root/"mage-capped-metrics.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report))
