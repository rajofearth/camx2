"""Freeze disjoint camera IDs AND days; same facility actors may overlap, so never claim external independence."""
import json,pathlib,collections,hashlib,datetime
R=pathlib.Path(__file__).parent;data=json.loads((R/'full-inventory.json').read_text());reserved={'G326','G341','G339','G509'};date='2018-03-15'
cnt=collections.Counter();bytes_=collections.Counter();sec=collections.Counter()
for s in data['matched']:
 if s['date']==date and s['camera'] in reserved: split='sealed-meva-internal'
 elif s['date']!=date and s['camera'] not in reserved:split='training-eligible'
 else:split='quarantine-overlap'
 s['split']=split;cnt[split]+=1;bytes_[split]+=s['size']
 parts=s['clip'].split('.');a,b=[datetime.datetime.strptime(parts[i],'%H-%M-%S') for i in (1,2)];sec[split]+=(b-a).total_seconds()
train=[s for s in data['matched'] if s['split']=='training-eligible'];held=[s for s in data['matched'] if s['split']=='sealed-meva-internal']
assert {x['date'] for x in train}.isdisjoint({x['date'] for x in held}) and {x['camera'] for x in train}.isdisjoint({x['camera'] for x in held})
assert {x['clip'] for x in json.loads((R/'pilot-plan.json').read_text())['sources']}<={x['clip'] for x in train}
meta=dict(revision=data['revision'],reserved_date=date,reserved_cameras=sorted(reserved),split_counts=dict(cnt),split_bytes=dict(bytes_),nominal_seconds=dict(sec),nominal_2Hz_frames={k:2*v for k,v in sec.items()},warning='nominal filename durations only; actual PTS and decoded/encoded samples counted separately. Camera/day disjoint, same facility and actors may overlap. No external generalization claim.')
(R/'split-summary.json').write_text(json.dumps(meta,indent=2)+'\n')
# Compact source manifest, one row per exact clip and pinned annotation blob.
with (R/'meva-training-manifest.tsv').open('w') as f:
 f.write('partition\tclip\tbytes\tannotation_blob\ts3_etag\ts3_key\n')
 for x in sorted(data['matched'],key=lambda x:x['clip']):f.write('\t'.join([x['split'],x['clip'],str(x['size']),x['blob'],x['etag'],x['key']])+'\n')
print(json.dumps(meta,indent=2))
