"""Select next metadata-frozen, training-only MEVA batch; never touch sealed/quarantined rows."""
import pathlib,collections,csv,json,subprocess,hashlib,argparse
R=pathlib.Path(__file__).parent
p=argparse.ArgumentParser();p.add_argument('--max-bytes',type=int,default=600_000_000);p.add_argument('--max-clips',type=int,default=4);a=p.parse_args()
assert 0<a.max_bytes<=2_000_000_000 and 0<a.max_clips<=16
state=R/'state.json';done=json.loads(state.read_text()) if state.exists() else [];existing={x['clip'] for x in done};camera_counts=collections.Counter(x['camera'] for x in done);day_counts=collections.Counter(x['date'] for x in done)
rows=[]
for f in sorted(R.glob('meva-manifest-*.tsv')):
 with f.open() as io:
  for r in csv.DictReader(io,delimiter='\t'):
   if r['partition']!='training-eligible' or r['clip'] in existing:continue
   k=r['clip'].split('.')
   rows.append(dict(clip=r['clip'],key=r['s3_key'],size=int(r['bytes']),blob=r['annotation_blob'],etag=r['s3_etag'],date=k[0],building=k[-2],camera=k[-1],split='train-ingestion-only'))
out=[];remaining=a.max_bytes
while len(out)<a.max_clips:
 choices=[x for x in rows if x['size']<=remaining and x['camera'] not in {s['camera'] for s in out}]
 if not choices:break
 x=min(choices,key=lambda x:(camera_counts[x['camera']],day_counts[x['date']],x['size'],x['clip']));rows.remove(x);out.append(x);remaining-=x['size'];camera_counts[x['camera']]+=1;day_counts[x['date']]+=1
if not out:raise SystemExit('no eligible objects within limits')
for x in out:
 u='https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/blobs/'+x['blob']+'/raw'
 b=subprocess.check_output(['curl','-fsS','--max-time','60','--max-filesize','5_000_000'.replace('_',''),u]);assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==x['blob'];(R/(x['clip']+'.activities.yml')).write_bytes(b)
(R/'pilot-plan.json').write_text(json.dumps(dict(revision='421841a75577b697c314e952e585aecbb1b99e17',status='next train-only batch',sources=out),indent=2)+'\n')
print('batch clips',len(out),'bytes',sum(x['size'] for x in out),'run ingest.py --max-clips',len(done)+len(out),'--max-bytes',a.max_bytes)
