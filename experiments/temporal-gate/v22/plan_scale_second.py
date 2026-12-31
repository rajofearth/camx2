import json,pathlib,collections,subprocess,hashlib,concurrent.futures
R=pathlib.Path(__file__).parent;B=pathlib.Path('/tmp/camx2-cctv');V=R.parent/'camx2-cctv-action'
p=json.loads((R/'action-plan.json').read_text()); q=json.loads((R/'candidate-inventory.json').read_text()); chosen={r['clip'] for r in p['sources']}
g={(r['date'],r['camera']) for r in p['sources']};old=[r for r in json.loads((V/'action-state.json').read_text()) if r['role'].startswith('fit')]
oldgroups={(r['date'],r['camera']) for r in old};g|=oldgroups;selected=[]
coverage=collections.defaultdict(set)
for r in old:
 for e in r['events']:coverage[e['label']].add((r['date'],r['camera']))
for r in p['sources']:
 for k in r['good_counts']:coverage[k].add((r['date'],r['camera']))
def secs(x):h,m,s=map(int,x.split('-'));return h*3600+m*60+s
def times(r):return [secs(x) for x in r['clip'].split('.')[1:3]]
def overlap(a,b):
 x,y=times(a);u,v=times(b);return a['date']==b['date'] and min(y,v)-max(x,u)>20
def available(r):
 return r['clip'] not in chosen and r not in selected and (r['date'],r['camera']) not in g and not any(overlap(r,x) for x in selected+p['sources']+old) and sum(x['size'] for x in selected)+r['size']<1_500_000_000
def choose(r):
 selected.append(r);g.add((r['date'],r['camera']))
 for k in r['good_counts']:coverage[k].add((r['date'],r['camera']))
for _ in range(3):
 n=[r for r in q if available(r) and r['explicit_empty'] and not r['good_counts'] and r['camera'] not in {s['camera'] for s in selected}]
 if n:choose(min(n,key=lambda x:x['size']))
six={'person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right'}
def score(r):
 return (sum((3 if k in six else 1)/(1+len(coverage[k])) for k in r['good_counts'])+.6*(r['building'] not in {x['building'] for x in selected})+.15*min(12,sum(r['good_counts'].values())),-r['size'])
while len(selected)<10:
 n=[r for r in q if available(r) and r['good_counts']]
 if not n:break
 choose(max(n,key=score))
out=dict(p,sources=[dict(r,role='fit-new') for r in selected],total_bytes=sum(r['size'] for r in selected),status='stage two fit-only additional camera/day groups, excludes synchronised intervals >20 seconds with prior and new; frozen before dev scoring',group_support={k:len(v) for k,v in sorted(coverage.items())})
(R/'action-plan-second.json').write_text(json.dumps(out,indent=2)+'\n')
print('frozen',len(selected),out['total_bytes'],collections.Counter(r['building'] for r in selected),sum(sum(r['good_counts'].values()) for r in selected),flush=True)
