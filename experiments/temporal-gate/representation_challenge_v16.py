"""Final same-window semantic challenge for frozen representation adapter.
Challenge never enters head or calibration fitting."""
import argparse,pathlib,json,time,resource
import clip_index as c
import representation_adapter_v16 as m
CHALLENGE_PAIR_SHA='9e55072ddc5de34a27124c5551a8847f1d45f9674f71f582c490cf02b7cfc42e'
def main():
    p=argparse.ArgumentParser()
    for k in ('pairs','old','new','projected','challenge_pairs','challenge_index','challenge_projected','out'):p.add_argument(k,type=pathlib.Path)
    a=p.parse_args();t=time.monotonic()
    train=m.load_pairs(a.pairs,a.old,a.new,a.projected)
    if c.sha(a.challenge_pairs)!=CHALLENGE_PAIR_SHA:raise ValueError('challenge seal')
    ch=json.load(a.challenge_pairs.open())['rows']
    if {r['meta']['group'] for r in train}&{r['group'] for r in ch} or {r['meta']['source_sha256'] for r in train}&{r['source_sha256'] for r in ch}:raise ValueError('challenge contamination')
    # Fit on all 15 old development groups; projections/labels from challenge
    # used solely to calculate final matched-window diagnostics.
    held=m.load_pairs(a.challenge_pairs,a.challenge_index,a.challenge_index,a.challenge_projected,expected_sha=CHALLENGE_PAIR_SHA)
    if len(train)!=30 or len(held)!=9:raise ValueError('frozen pair counts')
    prep=time.monotonic()-t;t=time.monotonic()
    res,models,oof=m.train_and_score(train,held);fit=time.monotonic()-t
    report=dict(status='small_challenge_same_window_semantics_not_temporal_localization',development_sha256=m.PAIR_SHA,challenge_pair_sha256=CHALLENGE_PAIR_SHA,development_pairs=len(train),challenge_pairs=len(held),development_groups=len({r['meta']['group'] for r in train}),challenge_groups=len({r['group'] for r in ch}),prep_s=prep,fit_s=fit,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary=m.metrics(res),rows=res,notes='No challenge samples fit ridge or OOF calibration. Positive source interval supplied to all methods; not a timestamp retrieval test. 3 source groups, 9 matched pairs only, sampled absences approximate.')
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2),flush=True)
if __name__=='__main__':main()
