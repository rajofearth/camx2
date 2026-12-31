import json,pathlib,collections,subprocess,hashlib,yaml,concurrent.futures
R=pathlib.Path(__file__).parent;B=pathlib.Path('/tmp/camx2-cctv');man=json.loads((B/'full-inventory.json').read_text())['matched'];prev=json.loads((B/'state.json').read_text());done={r['clip'] for r in prev};dev=json.loads((B/'inner-dev-frozen.json').read_text());reserved={'G326','G339','G341','G509'}|set(dev['dev_cameras']);dates={'2018-03-15','2018-03-13'}
pool=[]
for cam in ['G423','G424','G331','G436']:
 a=[r for r in man if r['clip'] not in done and r['date'] not in dates and r['camera']==cam and r['camera'] not in reserved and r['size']<=170000000];pool.extend(sorted(a,key=lambda r:(r['size'],r['clip']))[:2])
def f(r):
 p=B/(r['clip']+'.activities.yml')
 if p.exists(): b=p.read_bytes()
 else:
  b=subprocess.check_output(['curl','-fsS','--max-time','45','--max-filesize','3000000','https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/blobs/'+r['blob']+'/raw']);p.write_bytes(b)
 assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==r['blob'];a=yaml.safe_load(b);lab=collections.Counter(k for v in a if 'act' in v and v['act'].get('src_status')=='good' for k in v['act']['act2']);return dict(**r,provider_good_label_counts=dict(lab),provider_good_count=sum(lab.values()))
with concurrent.futures.ThreadPoolExecutor(4) as ex:cands=list(ex.map(f,pool))
for r in cands:print(r['clip'],r['provider_good_count'],r['provider_good_label_counts'],flush=True)
out=[]
for cam in ['G423','G424','G331','G436']:
 a=[r for r in cands if r['camera']==cam];r=max(a,key=lambda r:(len(r['provider_good_label_counts']),r['provider_good_count'],-r['size']));r['role']='fit-new';out.append(r)
# Provider-empty training source from first batch, no identity or per-person tracks.
empty=next(x for x in prev if x['camera']=='G301');out.append(dict(**{k:empty[k] for k in ['clip','key','size','blob','etag','date','camera','building']},role='fit-empty-reprocess'))
# All five frozen inner-dev clips; no role changes, same development only.
for r in prev:
 if r['clip'] in dev['dev_clip_ids']:out.append(dict(**{k:r[k] for k in ['clip','key','size','blob','etag','date','camera','building']},role='inner-dev-reprocess'))
assert sum(r['size'] for r in out)<1_500_000_000
(R/'region-plan.json').write_text(json.dumps(dict(status='frozen before region scores; exact same inner-dev five; new fit clips selected on labels only',sources=out,previous_inner_dev_sha=hashlib.sha256((B/'inner-dev-frozen.json').read_bytes()).hexdigest(),total_bytes=sum(r['size'] for r in out)),indent=2)+'\n')
print('selected',len(out),'bytes',sum(r['size'] for r in out),flush=True)
