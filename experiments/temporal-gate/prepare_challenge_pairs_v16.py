"""Seal fixed matched-window representation evaluation from prior new challenge
labels. This is a different task from full-video temporal localization."""
import argparse,pathlib,json,collections
import numpy as np
import clip_index as c
CH_SHA='e768e7686c17e03f719d45551fd4714cb5b1f379464725568dbbd70cbc4d6ea2'
def main():
    a=argparse.ArgumentParser()
    for k in ('manifest','index','videos','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.manifest)!=CH_SHA:raise ValueError('challenge seal')
    sources=json.load(a.manifest.open())['sources'];rows=[];by=collections.defaultdict(list)
    for s in sources:
        with np.load(a.index/(s['file']+'.npz'),allow_pickle=False) as z:
            pts=z['pts']
            if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError('source provenance')
        pos=[q for q in s['queries'] if q['intervals']];neg=[q for q in s['queries'] if not q['intervals']]
        if (len(pos),len(neg))!=(3,3):raise ValueError('challenge counts')
        for q,n in zip(pos,neg):
            lo,hi=max(q['intervals'],key=lambda v:v[1]-v[0]);ts=pts[(pts>=lo)&(pts<hi)]
            if len(ts)<4:raise ValueError('not four actual source samples')
            chosen=ts[np.linspace(0,len(ts)-1,4).round().astype(int)].tolist()
            r=dict(file=s['file'],group=s['group'],source_sha256=s['indexed_sha256'],split='fresh_challenge_pair_heldout',positive=q['text'],negative=n['text'],interval=[lo,hi],pts=chosen,index_encoder=c.VISION_SHA)
            by[s['file']].append((len(rows),r));rows.append(r)
    a.out.mkdir(parents=True,exist_ok=True);protocol=dict(status='sealed_challenge_pair_semantics_no_train',source_manifest_sha256=CH_SHA,selection='longest positive annotated interval, four equally spaced available actual indexed PTS, paired in manifest order to sampled whole-source absent queries; no model scoring during selection',rows=rows)
    f=a.out/'challenge-pairs.json';f.write_text(json.dumps(protocol,indent=2,ensure_ascii=False)+'\n');print('challenge pair seal',c.sha(f),flush=True)
    paths=[]
    for name,rr in by.items():
        video=a.videos/name;wanted={t for _,r in rr for t in r['pts']};got={}
        if any(c.sha(video)!=r['source_sha256'] for _,r in rr):raise ValueError('source hash')
        for pts,frame in c.frames(video,min_interval=.25):
            if pts in wanted:got[pts]=frame.copy()
        if set(got)!=wanted:raise ValueError('PTS match')
        for i,r in rr:
            p=a.out/(str(i)+'.rgb');p.write_bytes(np.stack([got[t] for t in r['pts']]).tobytes());paths.append((i,p))
    (a.out/'all.tsv').write_text(''.join(f'{i} {f} 320 180 4\n' for i,f in sorted(paths)))
if __name__=='__main__':main()
