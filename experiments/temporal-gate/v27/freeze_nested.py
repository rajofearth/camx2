"""Exact nested calibration split inside original V27A training days."""
import argparse,json,pathlib
from train_fit import verified_sources,tally,MANIFEST,EXPECTED,WORK,R
from cache_encoder import digest
def nested(sources):
    tr=[];cal=[];excluded=[]
    for x in sources:
        m=x[0];assert m['role']=='fit'
        day=m['group'].split('/')[0]
        if day in ('2018-03-05','2018-03-11'):tr.append(x)
        elif day=='2018-03-12':cal.append(x)
        elif day=='2018-03-09':excluded.append(x)
        else:raise ValueError('unknown date')
    if (len(tr),len(cal),len(excluded))!=(45,28,23):raise ValueError('wrong cohort')
    if {x[0]['group'] for x in tr}&{x[0]['group'] for x in cal}:raise ValueError('group overlap')
    if len({x[0]['source_sha256'] for x in sources})!=96:raise ValueError('source duplicate')
    return tr,cal
def freeze_nested(eligible,sources):
    assert len(eligible)==96
    tr,cal=nested(sources)
    new=R/'V27B_NEW_REVIEW.json';review=json.loads(new.read_text());m=next(x[0] for x in cal if x[0]['clip']==review['clip'])
    assert review['source_sha256']==m['source_sha256'] and review['group']==m['group'] and review['prior_v27_review_unchanged']
    def rec(xs):return [dict(clip=m['clip'],group=m['group'],source_sha256=m['source_sha256'],cache_sha256=m['cache_sha256']) for m,_,_ in xs]
    return dict(status='nested calibration only; held and March9 excluded from new training/scoring',manifest_sha256=MANIFEST,encoder_sha256=EXPECTED,prior_review_sha256=digest(WORK/'reviewed-absence.json'),new_review_sha256=digest(new),protocol_sha256=digest(R/'NESTED_CALIBRATION_PROTOCOL.md'),train=rec(tr),calibration=rec(cal),counts=dict(train=tally(tr),calibration=tally(cal)),excluded_march9_count=23,held_opened=0,epochs=8,seed=2702)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('no overwrite')
    f=freeze_nested(*verified_sources());a.output.write_text(json.dumps(f,indent=2)+'\n');print(digest(a.output));print(json.dumps(f['counts']))
