"""Exact original fit cohort freeze, exclusively anonymous fit caches."""
from __future__ import annotations
import argparse,json,pathlib
from cache_encoder import digest,EXPECTED
from train_fit import MANIFEST,WORK,R,verified_sources,tally,CLASSES
from eval_primitives import SUPPORTED,union

def records(sources):
    return [dict(clip=m['clip'],source_sha256=m['source_sha256'],cache_sha256=m['cache_sha256']) for m,a,t in sources]

def make_freeze(eligible,sources):
    if len(sources)!=len(eligible) or len(eligible)!=96:raise ValueError('requires exactly 96 frozen fit caches')
    if {m['clip'] for m,a,t in sources}!=set(eligible):raise ValueError('fit membership mismatch')
    if len({m['source_sha256'] for m,a,t in sources})!=96:raise ValueError('duplicate source hash')
    counts=tally(sources); supported=[c for c in CLASSES if counts['per_class'][c]['provisional_support']]
    if set(supported)!=set(SUPPORTED):raise ValueError('unexpected class support')
    review_file=WORK/'reviewed-absence.json'
    review=json.loads(review_file.read_text()); source_map={m['clip']:m for m,a,t in sources}
    if not set(review)<=set(source_map):raise ValueError('unverified negative review source')
    event_count=sum(len(union(v)) for v in review.values());groups=len({source_map[name]['group'] for name,spans in review.items() if spans})
    if event_count>=50:raise ValueError('event-count protocol changed; re-review separate version')
    if not all(counts['per_class'][c]['reviewed_negative_anchors']>=50 and counts['per_class'][c]['reviewed_negative_groups']>=10 for c in supported):
        raise ValueError('insufficient reviewed local anchors')
    return dict(status='exploratory fit freeze only; not held authorized nor promotable',manifest_sha256=MANIFEST,encoder_sha256=EXPECTED,protocol_sha256=digest(R/'V27_EXPLORATORY_PROTOCOL.md'),evaluator_primitives_sha256=digest(R/'eval_primitives.py'),reviewed_absence_sha256=digest(review_file),fit_count=96,held_count=20,held_opened=0,supported_classes=supported,negative_reviewed_intervals=event_count,negative_groups=groups,negative_event_gate_met=False,counts=counts,source_cache_ids=records(sources),training=dict(seed=2702,epochs=8,lr=.001,weight_decay=.01,clip_gradient_norm=1.0))

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('refusing to overwrite freeze record')
    eligible,sources=verified_sources()
    f=make_freeze(eligible,sources)
    a.output.write_text(json.dumps(f,indent=2)+'\n')
    print(json.dumps({k:v for k,v in f.items() if k not in ('source_cache_ids','counts')}));print('freeze_sha256',digest(a.output))
if __name__=='__main__':main()
