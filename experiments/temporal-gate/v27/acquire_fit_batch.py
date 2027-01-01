"""Bounded fit-only source acquisition/encoding. No held acquisition path.
Stream one source at a time; preserve exact provenance and remove raw/frames.
"""
import pathlib,json,hashlib,argparse,time,resource,tempfile,sys,importlib.util
import numpy as np, torch
from cache_encoder import load_encoder,encode,digest
R=pathlib.Path(__file__).resolve().parent;WORK=pathlib.Path('/tmp/camx2-v27-work')
sp=importlib.util.spec_from_file_location('v26_ingest',R.parent/'v26'/'ingest.py');ing=importlib.util.module_from_spec(sp);sp.loader.exec_module(ing)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--weights',required=True);ap.add_argument('--limit',type=int,default=2);ap.add_argument('--max-source-mib',type=int,default=350);ap.add_argument('--max-batch-mib',type=int,default=500);args=ap.parse_args()
 assert 1<=args.limit<=8 and 0<args.max_source_mib<=400 and 0<args.max_batch_mib<=1000
 torch.set_num_threads(4);torch.set_num_interop_threads(1)
 m=R/'manifest.json';manifest=json.loads(m.read_text());root=WORK/'fit-cache';root.mkdir(parents=True,exist_ok=True);net=load_encoder(args.weights);manifest_sha=digest(m)
 fit=[s for s in manifest['sources'] if s['role']=='fit']
 # Acquisition priority rare class coverage, positive supervision; choose weak
 # provider-empty separately when manual review is possible, never as certified.
 fit.sort(key=lambda s:(not bool(s['good_counts']),-sum(c in s['good_counts'] for c in manifest['classes'] if c!='person_talks_to_person'),s['size']))
 selected=[];budget=0
 for s in fit:
  if (root/s['clip']/'cache-report.json').exists():continue
  if s['size']>args.max_source_mib*1024**2 or budget+s['size']>args.max_batch_mib*1024**2:continue
  selected.append(s);budget+=s['size']
  if len(selected)>=args.limit:break
 print('batch',len(selected),budget,'bytes',flush=True)
 for s in selected:
  assert s['role']=='fit'
  folder=root/s['clip'];folder.mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=WORK,prefix='fit-decode-') as tmp:
   ing.WORK=pathlib.Path(tmp);ing.PLAN=ing.PLAN # same V26 frame selection and annotation format
   meta=ing.run(s);p=ing.WORK/s['role']/s['clip']
   frames=np.load(p/'frames.npy',mmap_mode='r');pts=np.load(p/'pts.npy',mmap_mode='r');heat=np.load(p/'heat.npy',mmap_mode='r')
   arrays,stat=encode(net,frames,pts,heat)
   artifact=folder/'anonymous-spatial-cache.npz';np.savez_compressed(artifact,**arrays)
   report=dict(manifest_sha256=manifest_sha,encoder_sha256=digest(args.weights),source_sha256=meta['video_sha256'],geometry_sha256=meta['geometry_sha256'],source_bytes=s['size'],clip=s['clip'],role='fit',group=s['date']+'/'+s['camera'],decoded_native_frames=meta['decoded_native_frames'],actual_sample_pts=meta['sampled_frames'],unmatched_sampled_frames=meta['unmatched_sampled_frames'],events=meta['events'],provider_empty=not bool(meta['events']),**stat,cache_sha256=digest(artifact),cache_bytes=artifact.stat().st_size,ingest_wall_s=meta['wall_s'],peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
   (folder/'cache-report.json').write_text(json.dumps(report,indent=2)+'\n')
   print('verified cached fit',report['clip'],stat,'bytes',report['cache_bytes'],flush=True)
if __name__=='__main__':main()
