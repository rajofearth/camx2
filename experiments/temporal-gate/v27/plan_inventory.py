"""Bounded metadata-only acquisition, pinned reviewed public MEVA sources.

No media downloaded. Preserve V19 sealed date/cameras. V20/V21/V26 previously
observed dev camera-days excluded from new held. Separate current fit/held
camera IDs and dates. Freeze before any V27 media decode.
"""
import pathlib,json,hashlib,collections,subprocess,concurrent.futures,argparse,random,yaml
R=pathlib.Path(__file__).resolve().parent;P=R.parent
REV='421841a75577b697c314e952e585aecbb1b99e17'
CLASSES=['person_closes_vehicle_door','person_enters_scene_through_structure','person_enters_vehicle','person_opens_vehicle_door','person_talks_to_person','vehicle_turns_right']
ORIGINAL_SEALED_CAMS={'G326','G339','G341','G509'};ORIGINAL_SEALED_DATE='2018-03-15'
FIT_DATES={'2018-03-05','2018-03-09','2018-03-11','2018-03-12'}
HELD_DATES={'2018-03-07','2018-03-13'}
# Fit cameras chosen from past action annotation coverage + additional environments.
FIT_CAMS={'G299','G300','G301','G329','G331','G419','G505','G638','G639','G330','G340','G421'}
WORK=pathlib.Path('/tmp/camx2-v27-work')
def gid(s):return s['date']+'/'+s['camera']
def period(s):return s['clip'].split('.')[:3]
def load_inventory():
    # Reconstruct from committed exact TSVs rather than requiring prior private cache.
    import csv
    rows=[]
    for p in sorted((P/'v19').glob('meva-manifest-*.tsv')):
        for s in csv.DictReader(p.open(),delimiter='\t'):
            if s['partition']!='training-eligible':continue
            d,st,en,b,c=s['clip'].split('.')
            rows.append(dict(clip=s['clip'],date=d,camera=c,building=b,size=int(s['bytes']),etag=s['s3_etag'],key=s['s3_key'],blob=s['annotation_blob']))
    assert len(rows)==995 and len({s['clip'] for s in rows})==len(rows)
    return rows
def exclusions():
    old_ids=set();old_dev_groups=set()
    d=json.loads((P/'v19'/'inner-dev-frozen.json').read_text())
    for c in d['dev_clip_ids']:
        old_ids.add(c);old_dev_groups.add(c.split('.')[0]+'/'+c.split('.')[-1])
    for p in [P/'v21'/'action-plan.json',P/'v22'/'action-plan.json',P/'v26'/'plan.json']:
        for s in json.loads(p.read_text())['sources']:
            old_ids.add(s['clip'])
            if not s['role'].startswith('fit'):old_dev_groups.add(gid(s))
    # Earlier V19/V20 existing source caches are metadata, never media.
    for p in [pathlib.Path('/tmp/camx2-cctv/state.json'),pathlib.Path('/tmp/camx2-cctv-region/region-state.json'),pathlib.Path('/tmp/camx2-cctv-action/action-state.json'),pathlib.Path('/tmp/camx2-cctv-action-scale/action-state.json')]:
        if not p.exists():continue
        for s in json.loads(p.read_text()):
            old_ids.add(s['clip'])
            if 'dev' in str(s.get('role','')) or 'held' in str(s.get('role','')):old_dev_groups.add(gid(s))
    return old_ids,old_dev_groups
def priority(s):
    # deterministic diverse ordering per group, independent of model scores
    return hashlib.sha256(('V27-2701/'+s['clip']).encode()).hexdigest()
def candidates():
    old,dev=exclusions();rows=load_inventory();fit=[];held=[];groups=collections.defaultdict(list)
    for s in rows:
        if s['date'] in FIT_DATES and s['camera'] in FIT_CAMS:role='fit'
        elif s['date'] in HELD_DATES and s['camera'] not in FIT_CAMS and gid(s) not in dev and s['clip'] not in old:role='held'
        else:continue
        groups[role,gid(s)].append(dict(s,role=role,previously_ingested=s['clip'] in old))
    # Up to 10 fit and 4 held candidate annotations per group. Bounded ~400 fetches.
    for (role,g),a in sorted(groups.items()):
        # Prefer unseen recordings and diversify start-time hours by ordering round robin.
        a.sort(key=lambda s:(s['previously_ingested'],priority(s)))
        hourly=collections.defaultdict(list)
        for s in a:hourly[s['clip'].split('.')[1][:2]].append(s)
        seq=[]
        while hourly:
            for h in sorted(list(hourly)):
                seq.append(hourly[h].pop(0))
                if not hourly[h]:del hourly[h]
        (fit if role=='fit' else held).extend(seq[:10 if role=='fit' else 4])
    return fit+held,sorted(dev)
def annotate(s):
    root=WORK/'annotation-meta';root.mkdir(parents=True,exist_ok=True);p=root/(s['blob']+'.json')
    if p.exists():return dict(s,**json.loads(p.read_text()))
    raw=pathlib.Path('/tmp/camx2-cctv')/(s['clip']+'.activities.yml')
    try:
        b=raw.read_bytes() if raw.exists() else subprocess.check_output(['curl','-fLsS','--retry','1','--max-time','35','--max-filesize','3000000','https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/blobs/'+s['blob']+'/raw'])
        assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==s['blob']
        rows=yaml.safe_load(b);counts=collections.Counter();empty=False
        for r in rows:
            empty|='empty' in str(r.get('meta','')).lower()
            a=r.get('act')
            if a and a.get('src_status')=='good':
                for t in a.get('timespan',[]):
                    if 'tsr0' in t and t['tsr0'][1]>t['tsr0'][0]:
                        counts.update(a['act2'].keys())
        out=dict(good_counts=dict(counts),explicit_empty=bool(empty and not counts))
        p.write_text(json.dumps(out));return dict(s,**out)
    except Exception as e:print('metadata unavailable',s['clip'],type(e).__name__,flush=True);return None
def select(rows,role,target,min_groups):
    pool=[r for r in rows if r['role']==role];selected=[];groups=collections.Counter();counts=collections.Counter();support=collections.defaultdict(set);used_periods=collections.Counter()
    def add(x):
        selected.append(x);groups[gid(x)]+=1;counts.update(x['good_counts']);used_periods[tuple(period(x))]+=1
        for c in x['good_counts']:support[c].add(gid(x))
    # Group coverage first, then rare-event and explicit weak-empty contrasts.
    for g in sorted({gid(s) for s in pool}):
        a=[s for s in pool if gid(s)==g]
        if not a:continue
        x=max(a,key=lambda s:(sum((1+int(c in CLASSES)*4)*n/(1+counts[c]) for c,n in s['good_counts'].items()),not s['previously_ingested'],-s['size']))
        add(x)
    # Provider-empty weak contrasts: review actual context later, never certify solely from metadata.
    while sum(s['explicit_empty'] for s in selected)<(12 if role=='fit' else 4):
        a=[s for s in pool if s not in selected and s['explicit_empty'] and groups[gid(s)]<5]
        if not a:break
        add(min(a,key=lambda s:(groups[gid(s)],s['size'],priority(s))))
    def score(s):
        # Prioritize support gaps and positive event counts in eligible six labels,
        # avoid repeated synchronized periods from multi-cam scenes where practical.
        v=sum(min(n,12)*(3 if counts[c]<50 else .2)/(1+len(support[c])) for c,n in s['good_counts'].items() if c in CLASSES)
        v+=sum(1.5 for c in CLASSES if c in s['good_counts'] and gid(s) not in support[c] and len(support[c])<10)
        return (v + .25*(not s['previously_ingested']) - .20*used_periods[tuple(period(s))]-.08*groups[gid(s)],-s['size'])
    while len(selected)<target:
        a=[s for s in pool if s not in selected and groups[gid(s)]<6]
        if not a:break
        add(max(a,key=score))
    assert len(selected)>=min(target,len(pool)) or not pool
    return selected,dict(clips=len(selected),groups=len(groups),bytes=sum(s['size'] for s in selected),new=sum(not s['previously_ingested'] for s in selected),provider_empty=sum(s['explicit_empty'] for s in selected),positive_event_counts={c:counts[c] for c in CLASSES},positive_group_support={c:len(support[c]) for c in CLASSES},group_goal_met=len(groups)>=min_groups)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=8);args=ap.parse_args()
    pool,excluded=candidates();print('bounded annotation candidates',collections.Counter(s['role'] for s in pool),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:rows=[r for r in ex.map(annotate,pool) if r]
    fit,fstats=select(rows,'fit',96,30);held,hstats=select(rows,'held',20,10)
    assert not ({s['date'] for s in fit}&{s['date'] for s in held}) and not ({s['camera'] for s in fit}&{s['camera'] for s in held})
    assert not ({gid(s) for s in held}&set(excluded)) and not any(s['previously_ingested'] for s in held)
    assert all(s['date']!=ORIGINAL_SEALED_DATE and s['camera'] not in ORIGINAL_SEALED_CAMS for s in fit+held)
    out=dict(status='metadata manifest frozen; no V27 video acquired in this plan step',license='MEVA provider CC BY 4.0 staged KF1 ground',source='https://mevadata.org/',annotation_revision=REV,classes=CLASSES,fit=fstats,held=hstats,source_family='MEVA same facility; camera and day disjoint, no fresh venue guarantee',held_excluded_prior_dev_groups=excluded,original_sealed_date=ORIGINAL_SEALED_DATE,original_sealed_cameras=sorted(ORIGINAL_SEALED_CAMS),candidate_count=len(pool),verified_annotations=len(rows),sources=fit+held,gate='Metadata counts, not decoded/reviewed actual data. Strong negatives require sampled-context inspection. No held decode or model selection until fit-only training freeze; independent external family still required for venue claim.')
    (R/'manifest.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='sources'},indent=2),flush=True)
if __name__=='__main__':main()
