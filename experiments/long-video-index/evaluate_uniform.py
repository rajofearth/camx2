"""Post-hoc cached regular-frame subset ablation; not independent ingest timing."""
import argparse,json,numpy as np,resource
from long_index import Search,score
p=argparse.ArgumentParser();p.add_argument('index');p.add_argument('labels');a=p.parse_args()
s=Search(a.index);labels=json.load(open(a.labels))
if labels['video_sha256']!=s.meta['video_sha256']:raise ValueError('annotation/video mismatch')
rows=s.meta['rows'];sel=[i for i,r in enumerate(rows) if r['reason']=='uniform']
s.meta['rows']=[rows[i] for i in sel];s.vec=s.vec[sel];s.meta['max_sample_gap_s']=max(np.diff([x['pts_s'] for x in s.meta['rows']]),default=0.)
out=[]
for q in labels['queries']:
 pred=s.query(q['text'],5);pred['metrics_top1']=score(pred,q['intervals'],1);pred['metrics_top5']=score(pred,q['intervals'],5);out.append(pred)
print(json.dumps({'note':'post-hoc ablation: cached regular-only subset, not independent ingest timing','rows':len(sel),'query_process_peak_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'results':out},indent=2))
