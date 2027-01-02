"""Freeze fit-only whole-day development split and exact caches before training."""
import argparse,json,pathlib
from train_fit import verified_sources,tally,MANIFEST,EXPECTED,WORK,R
from cache_encoder import digest
def split(sources):
    tr=[];dev=[]
    for x in sources:
        m=x[0]
        if m['role']!='fit':raise ValueError('not fit source')
        date=m['group'].split('/')[0]
        if date=='2018-03-09':dev.append(x)
        elif date in ('2018-03-05','2018-03-11','2018-03-12'):tr.append(x)
        else:raise ValueError('unknown fit recording day')
    if {x[0]['group'] for x in tr}&{x[0]['group'] for x in dev}:raise ValueError('group overlap')
    if len(tr)!=73 or len(dev)!=23:raise ValueError('unexpected fixed split')
    if len({x[0]['source_sha256'] for x in sources})!=96:raise ValueError('duplicate source')
    return tr,dev
def freeze(eligible,sources):
    if len(eligible)!=96 or len(sources)!=96:raise ValueError('incomplete fit')
    tr,dev=split(sources)
    def rec(xs):
        return [dict(clip=m['clip'],group=m['group'],source_sha256=m['source_sha256'],cache_sha256=m['cache_sha256']) for m,_,_ in xs]
    return dict(status='studied fit-only development split, no held authorization',manifest_sha256=MANIFEST,encoder_sha256=EXPECTED,review_sha256=digest(WORK/'reviewed-absence.json'),protocol_sha256=digest(R/'DEV_ABLATION_PROTOCOL.md'),seed=2702,epochs=8,train=rec(tr),dev=rec(dev),counts=dict(train=tally(tr),dev=tally(dev)),held_opened=0)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('no overwrite')
    f=freeze(*verified_sources());a.output.write_text(json.dumps(f,indent=2)+'\n');print(digest(a.output));print(json.dumps(f['counts']))
