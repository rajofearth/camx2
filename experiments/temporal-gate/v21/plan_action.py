import json,pathlib,collections,subprocess,hashlib,yaml,concurrent.futures
R=pathlib.Path(__file__).parent;B=pathlib.Path('/tmp/camx2-cctv');V=pathlib.Path('/tmp/camx2-cctv-region');man=json.loads((B/'full-inventory.json').read_text())['matched'];old=json.loads((B/'state.json').read_text());reg=json.loads((V/'region-state.json').read_text());seen={r['clip'] for r in old+reg};fit=[r for r in reg if r['role'].startswith('fit')];fit.append(next(r for r in old if r['camera']=='G419'));assert len(fit)==6 and all(r['date']!='2018-03-07' for r in fit)
fields=['clip','key','size','blob','etag','date','camera','building'];src=[dict(**{k:r[k] for k in fields},role='fit-existing') for r in fit];fit_labels=set(e['activity'] for r in fit for e in r['provider_events']);cams={r['camera'] for r in fit};reserve={'G326','G339','G341','G509','G330','G340','G421','G506','G508'};pool=[]
for cam in ['G420','G328','G300','G299','G336']:
 a=[r for r in man if r['date']=='2018-03-07' and r['camera']==cam and cam not in cams|reserve and r['clip'] not in seen];pool+=sorted(a,key=lambda x:x['size'])[:2]
def ann(r):
 p=B/(r['clip']+'.activities.yml');b=subprocess.check_output(['curl','-fsS','--max-time','45','--max-filesize','3000000','https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/blobs/'+r['blob']+'/raw']);assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==r['blob'];p.write_bytes(b);a=yaml.safe_load(b);lab=collections.Counter(k for v in a if 'act' in v and v['act'].get('src_status')=='good' for k in v['act']['act2']);return dict(**r,good_counts=dict(lab),good_total=sum(lab.values()),shared_count=sum(v for k,v in lab.items() if k in fit_labels))
with concurrent.futures.ThreadPoolExecutor(4) as ex:out=list(ex.map(ann,pool))
for r in out:print(r['clip'],r['good_total'],r['shared_count'],r['good_counts'],flush=True)
# Freeze two new sources with shared action support from different cameras, plus one provider-marked empty.
selected=[]
for r in sorted(out,key=lambda x:(-len(set(x['good_counts'])&fit_labels),-x['shared_count'],x['size'])):
 if r['shared_count']>0 and r['camera'] not in {q['camera'] for q in selected}:selected.append(r)
 if len(selected)==2:break
for r in sorted(out,key=lambda x:x['size']):
 if not r['good_total'] and r['camera'] not in {q['camera'] for q in selected}:selected.append(r);break
assert len(selected)>=2
src += [dict(**{k:r[k] for k in fields},role='new-dev-held-from-fit',provider_good_counts=r['good_counts']) for r in selected]
assert sum(r['size'] for r in src)<1_500_000_000
(R/'action-plan.json').write_text(json.dumps(dict(status='frozen from provider annotation supports before MoViNet scores, all official training-eligible; fresh dev date/camera held from V21 fit',sources=src,fit_label_vocabulary=sorted(fit_labels),total_bytes=sum(r['size'] for r in src),window_seconds=2,stride_seconds=1,sample_interval=.2,teacher_region_use='fit source only; dev inference no geometry'),indent=2)+'\n');print('selected',len(src),sum(r['size'] for r in src),flush=True)
