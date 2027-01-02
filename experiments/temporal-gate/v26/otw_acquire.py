"""Bounded second-source acquisition; no full 48GB download or raw copies committed.
Stage byte ranges now, inspect/extract complete unseen members only after model freeze.
"""
import argparse,hashlib,json,pathlib,re,subprocess,tarfile,tempfile,shutil,time
ROOT=pathlib.Path('/tmp/camx2-v26-work');R=pathlib.Path(__file__).resolve().parent
URL='https://www.dropbox.com/s/7vqcmin1qqz17qf/otw.tar.gz?dl=1'
ETAG='1594043557087449d';TOTAL=48113762807
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def acquire(cap_mib):
 root=ROOT/'otw';root.mkdir(exist_ok=True);ranges=[]
 manifest=root/'ranges.json'
 if manifest.exists():
  ranges=json.loads(manifest.read_text());expected=0
  for row in ranges:
   p=root/f"part-{row['start']:012d}.bin";assert row['start']==expected and p.stat().st_size==row['bytes'] and sha(p)==row['sha256'];expected=row['end']+1
 else:expected=0
 for lo in range(expected,cap_mib*1024**2,120*1024**2):
  hi=min(lo+120*1024**2,cap_mib*1024**2)-1;n=hi-lo+1
  p=root/f'part-{lo:012d}.bin';h=root/f'part-{lo:012d}.header'
  if p.exists() and h.exists() and p.stat().st_size==n:
   pass
  else:
   try:subprocess.run(['curl','-fLsS','--retry','1','--max-time','600','--max-filesize',str(n),'-r',f'{lo}-{hi}','-D',str(h),'-o',str(p),URL],check=True)
   except Exception:p.unlink(missing_ok=True);h.unlink(missing_ok=True);raise
  headers=h.read_text(errors='replace')
  if p.stat().st_size!=n or not re.search(r'HTTP/[^\r\n]+ 206(?: |\r|$)',headers,re.I) or not re.search(rf'content-range:\s*bytes {lo}-{hi}/{TOTAL}\s*$',headers,re.I|re.M) or not re.search(rf'etag:\s*"?{ETAG}"?\s*$',headers,re.I|re.M):
   p.unlink(missing_ok=True);h.unlink(missing_ok=True);raise ValueError('range/etag mismatch')
  ranges.append(dict(start=lo,end=hi,bytes=n,sha256=sha(p)))
  (root/'ranges.json').write_text(json.dumps(ranges,indent=2)+'\n');print('verified range',lo,hi,flush=True)
def enumerate_new():
 # Reserve all previous OTW media and never use it as newly acquired fit.
 assert (ROOT/'model-frozen.json').exists(),'external holdout only after fit freeze'
 root=ROOT/'otw';ranges=json.loads((root/'ranges.json').read_text());prior={r['member'] for p in [pathlib.Path('/tmp/camx2-cctv/otw-prefix-members.json'),R.parent/'v25/otw-prefix-members.json'] for r in json.loads(p.read_text())}
 parts=[]
 for r in ranges:
  p=root/f"part-{r['start']:012d}.bin";assert sha(p)==r['sha256'];parts.append(str(p))
 proc=subprocess.Popen(['cat',*parts],stdout=subprocess.PIPE);rows=[]
 try:
  with tarfile.open(fileobj=proc.stdout,mode='r|gz') as tar:
   for m in tar:
    if not m.isfile() or not m.name.endswith('.mp4') or '/homes/video/' not in m.name or m.name in prior:continue
    if m.size>400*1024**2:continue
    f=tar.extractfile(m)
    with tempfile.NamedTemporaryFile(dir=root,suffix='.mp4',delete=False) as fd:tmp=pathlib.Path(fd.name)
    try:
     with tmp.open('wb') as out:shutil.copyfileobj(f,out,1024**2)
     if tmp.stat().st_size!=m.size:raise EOFError('partial member')
     duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(tmp)]))
     if duration>=30:rows.append(dict(member=m.name,size=m.size,sha256=sha(tmp),duration_s=duration,group='OTW-prefix-conservative-single-group',role='external-held-acquisition-only'))
    finally:tmp.unlink(missing_ok=True)
 except (tarfile.ReadError,EOFError):print('bounded prefix end; incomplete member excluded')
 finally:proc.stdout.close();proc.terminate();proc.wait()
 (root/'new-complete-members.json').write_text(json.dumps(rows,indent=2)+'\n');print('new exact complete members',len(rows))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--cap-mib',type=int,default=640);ap.add_argument('--enumerate',action='store_true');a=ap.parse_args();assert 120<=a.cap_mib<=850
 if a.enumerate:enumerate_new()
 else:acquire(a.cap_mib)
if __name__=='__main__':main()
