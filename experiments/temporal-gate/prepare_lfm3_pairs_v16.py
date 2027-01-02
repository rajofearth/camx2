"""Exact previously sealed development pairs, RGB temporary frames only; no audio."""
import argparse,pathlib,json,collections
import numpy as np
import clip_index as c
from smolvlm_verifier_v10 import PAIR_SHA
def main():
    a=argparse.ArgumentParser()
    for k in ('pairs','old','new','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.pairs)!=PAIR_SHA:raise ValueError('sealed pairs')
    rows=json.load(a.pairs.open())['rows'];by=collections.defaultdict(list)
    for i,r in enumerate(rows):by[r['file']].append((i,r))
    a.out.mkdir(parents=True,exist_ok=True);out=[]
    for f,rr in by.items():
        video=a.new/f
        if not video.exists():video=a.old/f
        wanted={t for _,r in rr for t in r['pts']};got={}
        if any(c.sha(video)!=r['source_sha256'] for _,r in rr):raise ValueError('source mismatch')
        for pts,frame in c.frames(video,min_interval=.25):
            if pts in wanted:got[pts]=frame.copy()
        if set(got)!=wanted:raise ValueError('missing exact frames')
        for i,r in rr:
            dest=a.out/(str(i)+'.rgb');data=np.stack([got[t] for t in r['pts']])
            if data.shape!=(4,180,320,3):raise ValueError('bad raw')
            dest.write_bytes(data.tobytes());out.append((i,dest))
    out.sort()
    (a.out/'all.tsv').write_text(''.join(f'{i} {f} 320 180 4\n' for i,f in out))
    train=[i for i,r in enumerate(rows) if r['split']=='development_train'][0]
    (a.out/'smoke.tsv').write_text(''.join(f'{i} {f} 320 180 4\n' for i,f in out if i==train))
    print('pairs',len(out),'bytes',sum(f.stat().st_size for _,f in out),'smoke train row',train)
if __name__=='__main__':main()
