"""V26: deterministic predeclared small CPU corpus; no old dev/official holdout."""
import json, pathlib, hashlib, collections
R=pathlib.Path(__file__).resolve().parent
old=[]
for root in ('/tmp/camx2-cctv-action','/tmp/camx2-cctv-action-scale'):
 for row in json.loads((pathlib.Path(root)/'action-state.json').read_text()):
  if row['role'].startswith('fit'):
   old.append({k:row[k] for k in ('clip','key','size','blob','etag','date','camera','building','video_sha256')})
oldmap={r['clip']:r for r in old}
candidates={r['clip']:r for r in json.loads((R.parent/'v22/candidate-inventory.json').read_text())}
# Fixed source list chosen from existing verified annotation inventory, before any V26 decode or model scores.
old_ids=[
 '2018-03-11.11-25-00.11-30-00.school.G419',
 '2018-03-05.13-15-01.13-20-01.bus.G331',
 '2018-03-11.14-05-00.14-10-00.school.G299',
 '2018-03-11.17-25-00.17-30-00.school.G639',
 '2018-03-09.10-30-00.10-35-00.school.G299',
 '2018-03-09.10-20-01.10-25-01.school.G638',
 '2018-03-11.14-15-04.14-20-04.school.G300',
 '2018-03-05.14-10-01.14-15-01.bus.G331',
 '2018-03-09.10-20-01.10-25-01.hospital.G301',
]
new_ids=[
 '2018-03-11.13-50-00.13-55-00.school.G299',
 '2018-03-09.10-15-00.10-20-00.school.G639',
 '2018-03-11.17-20-01.17-25-01.school.G419',
 '2018-03-11.17-20-01.17-25-01.school.G638',
 '2018-03-11.16-20-00.16-25-00.school.G639',
 '2018-03-05.13-10-01.13-15-01.school.G419',
 '2018-03-05.14-05-00.14-10-00.bus.G505',
 '2018-03-11.17-25-00.17-30-00.bus.G505',
 '2018-03-05.14-00-00.14-05-00.school.G300',
 '2018-03-09.10-20-01.10-25-01.admin.G329',
 '2018-03-11.11-45-08.11-50-08.hospital.G301',
 '2018-03-09.10-15-00.10-20-00.bus.G331',
]
held_ids=[
 '2018-03-12.10-15-01.10-20-01.school.G423',
 '2018-03-12.11-10-01.11-15-01.school.G423',
 '2018-03-12.10-20-00.10-25-00.hospital.G436',
 '2018-03-12.11-05-00.11-10-00.hospital.G436',
 '2018-03-12.10-20-04.10-25-04.school.G424',
]
classes=['person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right']
def mark(rows,role):return [{**r,'role':role} for r in rows]
sources=mark([candidates[i] for i in new_ids],'fit-new')+mark([oldmap[i] for i in old_ids],'fit-reprocessed')+mark([candidates[i] for i in held_ids],'held-new')
assert not (set(new_ids+held_ids)&set(oldmap))
assert len({r['clip'] for r in sources})==len(sources)
fit=[r for r in sources if r['role'].startswith('fit')];held=[r for r in sources if r['role']=='held-new']
assert not ({r['date'] for r in fit}&{r['date'] for r in held})
assert not ({r['camera'] for r in fit}&{r['camera'] for r in held})
policy=dict(version='V26-pilot-1',status='frozen before decoding, no prior development/official held media used',classes=classes,source_revision='421841a75577b697c314e952e585aecbb1b99e17',geometry_fit_only=True,frame_sampling_min_interval_s=.25,window_samples=8,frame_spacing_s=.5,anchor_stride_s=1.0,frame_size=[192,112],spatial_stride=8,epochs=8,seed=2601,model_threshold=.5,nms_iou=.5,minimum_real_sample_gap_max_s=.30,weak_empty_weight=.25,weak_other_weight=.12,opposite_weight=.75,fit_dates=sorted({r['date'] for r in fit}),held_dates=sorted({r['date'] for r in held}),fit_cameras=sorted({r['camera'] for r in fit}),held_cameras=sorted({r['camera'] for r in held}),selection_note='Held clips new to CamX2 ingestion, day/camera-disjoint from V26 fit; same facility, actors may recur. Original V22 baseline fit may share camera/day and therefore not a fully fair independent comparison. Official reserved dates/cameras and V21 dev untouched. Other-label/provider-empty are weak, not certified negatives; explicitly reviewed empty sampled-frame windows planned separately.',sources=sources)
(R/'plan.json').write_text(json.dumps(policy,indent=2)+'\n')
for role in ('fit-new','fit-reprocessed','held-new'):
 a=[r for r in sources if r['role']==role];print(role,len(a),len({(r['date'],r['camera']) for r in a}),sum(r['size'] for r in a))
print('plan sha',hashlib.sha256((R/'plan.json').read_bytes()).hexdigest())
