#!/usr/bin/env python3
"""Opt-in offline model benchmark. No remote downloads, tokens or Space calls.
Run only inside an isolated environment with pinned, reviewed local model code.
Actual CUDA/model runtime not tested in current CPU-only cloud.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

PINS={
 "mage":{"revision":"d88b153285f1633a61b2f693c59c8576693af185","files":{"model-00001-of-00002.safetensors":"98fa203652a843650343732d2597f08c9b491cf4e310cd269eed34ca27ebce58","model-00002-of-00002.safetensors":"719360069004f6b7b59303bd21bc1111bcd353bb0ccdebe1fe3971b87cd7b30f"}},
 "marlin":{"revision":"fd111fca4fc7897876fb0d7e9df22ca5ac8ab965","files":{"model-00001-of-00002.safetensors":"5d78fa4dbd856dc89c01b99ffa92072fe31b8a1e6b31e87893734c80304983b7","model-00002-of-00002.safetensors":"01d40ec9ccf4c2ad8e755604468dd6ee4a5c6551553e5739a03beb4c0673d0db"}}}
CLIP_SHA="4261630f6329cd83f38053fb2bca36e0e3a184c64d060b7105c131c852e094c9"
QUESTION="When does the helicopter hover above the ground after lifting off, before descending?"
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument("model",choices=PINS);p.add_argument("--snapshot",required=True,type=Path);p.add_argument("--video",required=True,type=Path);p.add_argument("--mode",choices=["caption","find"],default="caption");p.add_argument("--output",required=True,type=Path);p.add_argument("--reviewed-code",action="store_true",help="Only after independently reviewing the pinned official model repository code.")
    a=p.parse_args()
    if not a.reviewed_code: p.error("explicit --reviewed-code required; remote custom model code is executable")
    snapshot=a.snapshot.resolve(); video=a.video.resolve()
    if sha(video)!=CLIP_SHA: p.error("not the pinned 50.033s public benchmark fixture")
    if not snapshot.is_dir(): p.error("local snapshot directory missing")
    for name,digest in PINS[a.model]["files"].items():
        if sha(snapshot/name)!=digest: p.error(f"weight checksum failed: {name}")
    if a.output.exists(): p.error("refusing overwrite")
    env=os.environ.copy()
    env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",TOKENIZERS_PARALLELISM="false")
    for key in list(env):
        if key in {"HF_TOKEN","HUGGING_FACE_HUB_TOKEN","OPENAI_API_KEY"}: env.pop(key)
    # Local pinned code only: offline flags prevent ordinary Transformers downloads,
    # not a sandbox for arbitrary Python. Run reviewed code with OS egress blocked.
    start=time.monotonic()
    if a.model=="mage":
        prompt=("Describe visible phases with approximate start/end video-playback seconds in JSON. Do not invent hidden events; uncertain descriptions must say so." if a.mode=="caption" else QUESTION+" Return a start/end span in playback seconds or explicitly abstain.")
        command=[sys.executable,str(snapshot/"inference.py"),"--mode","offline","--video",str(video),"--model",str(snapshot),"--video-backend","codec","--codec-engine","traditional","--num-frames","32","--max-new-tokens","768" if a.mode=="caption" else "96","--question",prompt]
    else:
        command=[sys.executable,str(Path(__file__).resolve()),"--internal-marlin",str(snapshot),str(video),a.mode]
    result={"model":a.model,"revision":PINS[a.model]["revision"],"video_sha256":CLIP_SHA,"mode":a.mode}
    try:
        # No shell or arbitrary URL. Bound wall time and preserve exact raw stdout/stderr.
        r=subprocess.run(command,env=env,capture_output=True,text=True,timeout=600,check=False)
        result.update(status="completed" if r.returncode==0 else "error",exit_code=r.returncode,raw=r.stdout[-65536:],stderr=r.stderr[-8192:])
    except subprocess.TimeoutExpired:
        result.update(status="timeout")
    result["elapsed_s"]=time.monotonic()-start
    with a.output.open("x") as f: json.dump(result,f,indent=2)
def marlin():
    import torch
    from transformers import AutoModelForCausalLM
    if not torch.cuda.is_available(): raise RuntimeError("CUDA benchmark required; CPU/ARM performance not assumed")
    snapshot,video,mode=sys.argv[2:]
    m=AutoModelForCausalLM.from_pretrained(snapshot,trust_remote_code=True,local_files_only=True,device_map="auto").eval()
    out=(m.caption(video,max_new_tokens=768,do_sample=False) if mode=="caption" else m.find(video,event=QUESTION,max_new_tokens=64,do_sample=False))
    print(json.dumps(out,default=str,ensure_ascii=False))
    print(json.dumps({"cuda_peak_bytes":torch.cuda.max_memory_allocated()}),file=sys.stderr)
if __name__=="__main__":
    if len(sys.argv)==5 and sys.argv[1]=="--internal-marlin":marlin()
    else:main()
