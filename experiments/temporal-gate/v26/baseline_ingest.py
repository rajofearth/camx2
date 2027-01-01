"""Extract unchanged V22 baseline features on exact V26 held clips after freeze."""
import pathlib,sys,json,hashlib,subprocess
R=pathlib.Path(__file__).resolve().parent
# Import historical v19 ingest rather than V26 ingest; don't mutate historical cache roots.
for p in (R.parent,R.parent/'v19',R.parent/'v20',R.parent/'v22'):
 sys.path.insert(1,str(p))
sys.path.remove(str(R)) if str(R) in sys.path else None
import action_ingest as base
import region_ingest
PLAN=json.loads((R/'plan.json').read_text());WORK=pathlib.Path('/tmp/camx2-v26-work')
def main():
 assert (WORK/'model-frozen.json').exists()
 root=WORK/'baseline-held';root.mkdir(exist_ok=True);(root/'indices').mkdir(exist_ok=True);(root/'annotations').mkdir(exist_ok=True)
 region_ingest.R=pathlib.Path('/tmp/camx2-cctv-region');base.R=root;base.B=root/'annotations'
 det=region_ingest.Detector();model=base.Model('/tmp/camx2-cctv-action/movinet.tflite')
 state=root/'action-state.json';done=json.loads(state.read_text()) if state.exists() else []
 for s in PLAN['sources']:
  if s['role']!='held-new' or any(r['clip']==s['clip'] for r in done):continue
  held=json.loads((WORK/s['role']/s['clip']/'meta.json').read_text())
  p=base.B/(s['clip']+'.activities.yml')
  try:
   b=subprocess.check_output(['curl','-fLsS','--max-time','90','--max-filesize','3000000','https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/blobs/'+s['blob']+'/raw'])
   assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==s['blob'];p.write_bytes(b)
   r=base.ingest_one(s,det,model)
   assert r['video_sha256']==held['video_sha256'];assert r['geometry_sha256'] is None
   assert r['events']==held['events'];done.append(r);state.write_text(json.dumps(done,indent=2)+'\n')
   print(r['clip'],r['windows'],r['ingest_wall_s'],flush=True)
  finally:p.unlink(missing_ok=True)
if __name__=='__main__':main()
