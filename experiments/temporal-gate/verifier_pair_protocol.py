"""Generate source-disjoint, balanced identical-window semantic development pairs.
All inputs are V9b development; reserved test sources are never opened.
"""
import argparse,hashlib,json,pathlib
import numpy as np
import clip_index as c
from collections import defaultdict
MANIFEST_SHA='fcc8c069ed0c9da29e03fe5a7ccf8a6f59c3d867eca3f0745fe7ec5b3699401b'
def digest(*s):return hashlib.sha256('|'.join(map(str,s)).encode()).hexdigest()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('manifest',type=pathlib.Path)
    ap.add_argument('old',type=pathlib.Path)
    ap.add_argument('new',type=pathlib.Path)
    ap.add_argument('out',type=pathlib.Path)
    a=ap.parse_args()
    if c.sha(a.manifest)!=MANIFEST_SHA:raise ValueError('sealed manifest')
    groups=defaultdict(list)
    for s in json.loads(a.manifest.read_text())['sources']:
        groups[s['group']].append(s)
    # Deterministic group partition, no labels or scores to choose partitions.
    order=sorted(groups,key=lambda g:digest('camx2-v10-semantic-group-split-v1',g))
    held=set(order[:5]);rows=[]
    for g in order:
        candidates=[]
        for s in groups[g]:
            idx=a.new/(s['file']+'.npz')
            if not idx.exists():idx=a.old/(s['file']+'.npz')
            with np.load(idx,allow_pickle=False) as z:
                if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('index provenance')
                ts=z['pts']
            neg=[q['text'] for q in s['queries'] if not q['intervals']]
            if not neg:continue
            for q in s['queries']:
                for lo,hi in q['intervals']:
                    pts=ts[(ts>=lo)&(ts<hi)]
                    if len(pts)<4:continue
                    chosen=pts[np.linspace(0,len(pts)-1,4).round().astype(int)].tolist()
                    candidates.append(dict(group=g,file=s['file'],source_sha256=s['indexed_sha256'],split='heldout_development' if g in held else 'development_train',positive=q['text'],negative=sorted(neg,key=lambda n:digest(g,s['file'],q['text'],n))[0],interval=[lo,hi],pts=chosen,index_encoder=c.VISION_SHA))
        # Distinct positive text if available. Identical time windows for both queries
        # prevent window/label confounding. Group caps prevent overrepresented scripts.
        seen=set()
        for x in sorted(candidates,key=lambda x:digest('pair-v1',x['file'],x['positive'],x['interval'])):
            if x['positive'] in seen:continue
            seen.add(x['positive'])
            rows.append(x)
            if len(seen)>=2:break
    for row in rows:
        assert len(row['pts'])==len(set(row['pts']))==4
        assert row['interval'][0]<=row['pts'][0]<row['pts'][-1]<row['interval'][1]
    out=dict(status='sealed_development_pair_protocol_not_production_benchmark',manifest_sha256=MANIFEST_SHA,selection='label-confirmed positive span, same actual four PTS for positive and sampled whole-source absent query; deterministic hash; group-disjoint 10/5',model='HuggingFaceTB/SmolVLM2-256M-Video-Instruct',prompt='Do the supplied ordered frames visibly support this event? Answer only Yes if visible, otherwise No. Event: {query}',evaluation='balanced pair accuracy, positive and negative accuracy, pair consistency, calibrated abstention; compare CLIP mean cosine and frozen VLM before fitting only development_train; no threshold adjustment using heldout_development',rows=rows)
    a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print('groups',len(groups),'heldout',sorted(held),'rows',len(rows),'heldout rows',sum(r['split']=='heldout_development' for r in rows),'sha',c.sha(a.out))
if __name__=='__main__':main()
