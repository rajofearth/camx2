"""Produce reviewed group manifest, requires explicit visual-review record for each extra source."""
from __future__ import annotations
import argparse,json,pathlib
import numpy as np
import perception_import as imp
from perception_ablation import verify_pts
import temporal_gate as v1

def main():
    p=argparse.ArgumentParser();p.add_argument("root",type=pathlib.Path);p.add_argument("reviews",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    r=a.root;sources=json.loads((r/"ablation.json").read_text())["sources"];reviews=json.loads(a.reviews.read_text())
    d=imp.load_annotations(r/"train_actions.zip");extra=json.loads((r/"extra-probe.json").read_text())
    for s in extra["selected"]:
        id=s["id"]
        if id not in reviews:raise ValueError("missing visual review")
        review=reviews[id];name=id+".mp4";vid=r/"silent"/name;idx=r/"indices"/(name+".npz")
        if len(review["negatives"])<3:raise ValueError("need reviewed negatives")
        q=s["queries"]+[dict(text=t,intervals=[]) for t in review["negatives"]]
        sources.append(dict(file=name,publisher_split="train",group=review["group"],
            source_sha256=s["train_member_sha256"],indexed_sha256=v1.clip.sha(vid),attribution="DeepMind Perception Test, CC BY 4.0",
            queries=q,pts_audit=verify_pts(s,d[id],vid,idx),negative_review=review["review"]))
    for src in sources:
        with np.load(r/"indices"/(src["file"]+".npz"),allow_pickle=False) as z:pts=z["pts"]
        counts=[int(np.sum((pts>=lo)&(pts<=hi))) for q in src["queries"] for lo,hi in q["intervals"]]
        src["sampling_coverage"]={"intervals":len(counts),"zero_samples":sum(n==0 for n in counts),"less_than_two_samples":sum(n<2 for n in counts)}
    a.out.write_text(json.dumps(dict(status="development_only",sources=sources),indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
