import tarfile,pathlib,hashlib,json,subprocess,shutil
R=pathlib.Path('.');prior={r['member'] for r in json.load(open('/tmp/camx2-cctv/otw-prefix-members.json'))};rows=[]
p=subprocess.Popen(['cat','otw-prefix.tar.gz','otw-part2.bin'],stdout=subprocess.PIPE)
try:
 with tarfile.open(fileobj=p.stdout,mode='r|gz') as tar:
  for m in tar:
   if not m.isfile() or not m.name.endswith('.mp4') or '/homes/video/' not in m.name or m.name in prior:continue
   if m.size>350*1024*1024:break
   f=tar.extractfile(m);out=R/('otw-'+m.name.rsplit('/',1)[-1])
   try:
    with out.open('wb') as dest:shutil.copyfileobj(f,dest,1024*1024)
    assert out.stat().st_size==m.size
   except (tarfile.ReadError,EOFError,AssertionError):out.unlink(missing_ok=True);break
   d=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(out)]))
   if d<30:out.unlink();continue
   with out.open('rb') as fd:h=hashlib.file_digest(fd,'sha256').hexdigest()
   rows.append(dict(member=m.name,size=m.size,sha256=h,duration_s=d,split='new-family-ingestion-only',group='OTW-prefix-conservative-single-group'))
   print(m.name,m.size,d,flush=True)
   if len(rows)>=4:break
except (EOFError,tarfile.ReadError) as e:print('bounded archive prefix ended:',type(e).__name__)
finally:p.stdout.close();p.terminate();p.wait()
(R/'otw-prefix-members.json').write_text(json.dumps(rows,indent=2)+'\n')
print('retained',len(rows),sum(r['size'] for r in rows))
