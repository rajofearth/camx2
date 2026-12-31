import json,pathlib,collections,subprocess,hashlib,yaml,concurrent.futures
R=pathlib.Path(__file__).parent;B=pathlib.Path('/tmp/camx2-cctv');V=pathlib.Path('/tmp/camx2-cctv-action')
man=json.loads((B/'full-inventory.json').read_text())['matched']
old=sum([json.loads(p.read_text()) for p in (B/'state.json',pathlib.Path('/tmp/camx2-cctv-region/region-state.json'),V/'action-state.json')],[])
seen={r['clip'] for r in old};dates={'2018-03-15','2018-03-13','2018-03-07'};cams={'G326','G339','G341','G509','G330','G340','G421','G506','G508','G336','G328','G420'}
elig=[r for r in man if r['date'] not in dates and r['camera'] not in cams and r['clip'] not in seen]
groups=collections.defaultdict(list)
for r in elig:groups[r['date'],r['camera']].append(r)
candidates=[]
for g,rs in sorted(groups.items()):
 rs=sorted(rs,key=lambda x:x['size']);candidates.append(rs[0])
 diff=[r for r in rs[1:] if r['clip'].split('.')[1][:2]!=rs[0]['clip'].split('.')[1][:2]]
 if diff:candidates.append(diff[0])
def ann(r):
 p=B/(r['clip']+'.activities.yml')
 for _ in range(2):
  try:
   b=p.read_bytes() if p.exists() else subprocess.check_output(['curl','-fsS','--max-time','35','--max-filesize','3000000','https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/blobs/'+r['blob']+'/raw'])
   assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==r['blob']
   a=yaml.safe_load(b);counts=collections.Counter(k for v in a if 'act' in v and v['act'].get('src_status')=='good' for k in v['act']['act2'])
   return dict(r,good_counts=dict(counts),explicit_empty=any('empty' in str(v.get('meta','')).lower() for v in a)),b
  except Exception:continue
 return None,None
print('eligible',len(elig),'groups',len(groups),'candidates',len(candidates),flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as ex:out=[x for x in ex.map(ann,candidates) if x[0]]
raw={r['clip']:b for r,b in out};pool=[r for r,b in out]
(R/'candidate-inventory.json').write_text(json.dumps(pool,indent=2)+'\n')
six={'person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right'}
coverage=collections.defaultdict(set);selected=[];used=set();budget=1_900_000_000
for r in json.loads((V/'action-state.json').read_text()):
 if r['role'].startswith('fit'):
  for e in r['events']:coverage[e['label']].add((r['date'],r['camera']))
def period(r):return tuple(r['clip'].split('.')[:3])
def score(r):
 g=(r['date'],r['camera']);labels=set(r['good_counts'])
 rare=sum((3 if k in six else 1)/(1+len(coverage[k])) for k in labels if g not in coverage[k])
 return (rare+0.55*(g not in used)+0.15*min(12,sum(r['good_counts'].values())), -r['size'])
def choose(r):
 selected.append(r);used.add((r['date'],r['camera']))
 for k in r['good_counts']:coverage[k].add((r['date'],r['camera']))
for _ in range(3):
 avail=[r for r in pool if r['explicit_empty'] and not r['good_counts'] and r not in selected and (r['date'],r['camera']) not in used and period(r) not in {period(q) for q in selected}]
 if avail:choose(min(avail,key=lambda r:r['size']))
while len(selected)<28:
 avail=[r for r in pool if r['good_counts'] and r not in selected and period(r) not in {period(q) for q in selected} and sum(q['size'] for q in selected)+r['size']<=budget]
 if not avail:break
 choose(max(avail,key=score))
for r in selected:(B/(r['clip']+'.activities.yml')).write_bytes(raw[r['clip']])
plan=dict(status='frozen fit-only from provider good annotation support, no reserved dates/cameras or prior clips',sources=[dict(r,role='fit-new') for r in selected],total_bytes=sum(r['size'] for r in selected),window_seconds=2,stride_seconds=1,sample_interval=.2,teacher_region_use='fit source only; dev inference no geometry',eligible_sources=len(elig),candidate_annotations=len(pool),reserved_dates=sorted(dates),reserved_cameras=sorted(cams),group_support={k:len(v) for k,v in sorted(coverage.items())})
(R/'action-plan.json').write_text(json.dumps(plan,indent=2)+'\n')
print('frozen',len(selected),plan['total_bytes'],'groups',len(used),'six',{k:len(coverage[k]) for k in sorted(six)},flush=True)
