"""Select up to 16 additional train-only cameras using annotation support, not scores."""
import pathlib,json,csv,collections,subprocess,hashlib,concurrent.futures,argparse
import yaml
R=pathlib.Path(__file__).parent
p=argparse.ArgumentParser();p.add_argument('--max-clips',type=int,default=16);p.add_argument('--max-bytes',type=int,default=1800000000);a=p.parse_args();assert 1<=a.max_clips<=16 and 0<a.max_bytes<=2_000_000_000
done=json.loads((R/'state.json').read_text());existing={r['clip'] for r in done};seen=collections.Counter(r['camera'] for r in done);days=collections.Counter(r['date'] for r in done);actions=collections.Counter(q['activity'] for r in done for q in r['provider_events'])
candidates=collections.defaultdict(list)
for f in sorted(R.glob('meva-manifest-*.tsv')):
 for r in csv.DictReader(f.open(),delimiter='\t'):
  if r['partition']!='training-eligible' or r['clip'] in existing:continue
  k=r['clip'].split('.');x=dict(clip=r['clip'],key=r['s3_key'],size=int(r['bytes']),blob=r['annotation_blob'],etag=r['s3_etag'],date=k[0],building=k[-2],camera=k[-1],split='train-ingestion-only')
  if x['size']<=180000000:candidates[x['camera']].append(x)
cams=sorted(candidates,key=lambda v:(seen[v],v))[:a.max_clips]
# two smallest candidates from distinct dates per camera, to diversify without massive annotation search
pool=[]
for cam in cams:
 for r in sorted(candidates[cam],key=lambda r:(days[r['date']],r['size'],r['clip'])):
  if r['date'] not in {i['date'] for i in pool if i['camera']==cam}:pool.append(r)
  if sum(x['camera']==cam for x in pool)>=2:break
def inspect(x):
 path=R/(x['clip']+'.activities.yml')
 if path.exists():b=path.read_bytes()
 else:
  u='https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/blobs/'+x['blob']+'/raw'
  b=subprocess.check_output(['curl','-fsS','--retry','1','--max-time','45','--max-filesize','5000000',u]);path.write_bytes(b)
 assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==x['blob']
 y=yaml.safe_load(b);labels=collections.Counter(k for v in y if 'act' in v and v['act'].get('src_status')=='good' for k in v['act']['act2'])
 return dict(**x,provider_good_label_counts=dict(labels),provider_good_count=sum(labels.values()))
pool2=[]
with concurrent.futures.ThreadPoolExecutor(4) as ex:
 for x,f in zip(pool,[ex.submit(inspect,x) for x in pool]):
  try:
   r=f.result();pool2.append(r);print('candidate',r['clip'],r['provider_good_count'],flush=True)
  except Exception as e:print('annotation unavailable',x['clip'],type(e).__name__,flush=True)
out=[];remaining=a.max_bytes
for cam in cams:
 choices=[r for r in pool2 if r['camera']==cam and r['size']<=remaining]
 if not choices:continue
 # Avoid repeated empty clips. Favor distinct observed actions and clip fit within budget.
 def rank(r):return (sum(1/(1+actions[k]) for k in r['provider_good_label_counts'])+min(10,r['provider_good_count'])*.1,-days[r['date']],-r['size'],r['clip'])
 x=max(choices,key=rank);out.append(x);remaining-=x['size'];days[x['date']]+=1;actions.update(x['provider_good_label_counts'])
assert len(out)>0
(R/'pilot-plan.json').write_text(json.dumps(dict(revision='421841a75577b697c314e952e585aecbb1b99e17',status='stratified train-only batch, ranked provider annotation support before decoding',sources=out),indent=2)+'\n')
print('selected',len(out),'bytes',sum(x['size'] for x in out),'days',len({x['date'] for x in out}),'cameras',len({x['camera'] for x in out}),'good provider events',sum(x['provider_good_count'] for x in out),flush=True)
print('ingest --max-clips',len(done)+len(out),'--max-bytes',a.max_bytes)
