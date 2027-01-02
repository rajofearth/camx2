"""Provisional script-group-disjoint development CV; not published dataset test."""
from __future__ import annotations
import argparse, json, pathlib, time
import numpy as np
import temporal_representation_v4 as v4
import temporal_gate as v1
import temporal_gate_v2 as v2
from perception_ablation import mode_windows

def summarize(folds,method):
    result=v4.aggregate(folds,method)
    result["macro_group_mean_iou"]=float(np.mean([f[method]["mean_best_event_iou"] for f in folds]))
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=pathlib.Path);p.add_argument("indices",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);a=p.parse_args()
    sources=json.loads(a.manifest.read_text())["sources"]
    if any(x["publisher_split"]!="train" or not x["group"] or not x["negative_review"] for x in sources):raise ValueError("unreviewed source")
    if len({x["source_sha256"] for x in sources})!=len(sources) or len({x["indexed_sha256"] for x in sources})!=len(sources):raise ValueError("duplicate original/transformed source")
    groups={x["file"]:x["group"] for x in sources}
    if len(set(groups.values()))<3:raise ValueError("requires >=3 reviewed script groups")
    proj=v4.projection();enc=v1.TextEncoder();rows=v4.build_rows(sources,a.indices,enc,proj)
    for x in rows:x["group"]=groups[x["file"]]
    modes=["ordered","center","shuffled"]
    by_mode={mode:[dict(x,windows=mode_windows(x["windows"],mode,20261231+i)) for i,x in enumerate(rows)] for mode in modes}
    folds=[];start=time.monotonic()
    for group in sorted(set(groups.values())):
        train=[r for r in rows if r["group"]!=group];valid=[r for r in rows if r["group"]==group]
        if {r["sha"] for r in train}&{r["sha"] for r in valid}:raise ValueError("source leak")
        f={"held_group":group,"train_source_count":len(set(x["file"] for x in train)),"valid_source_count":len(set(x["file"] for x in valid))}
        for mode in modes:
            tr=[r for r in by_mode[mode] if r["group"]!=group];va=[r for r in by_mode[mode] if r["group"]==group]
            m=v4.fit(tr,proj);f[mode]=v1.evaluation(va,lambda r:v4.predict(r,m))
        m=v2.fit(train);base=v1.fit(train)["baseline_threshold"]
        f["v2"]=v1.evaluation(valid,lambda r:v2.predict(r,m))
        f["cosine"]=v1.evaluation(valid,lambda r:r["scores"]>=base)
        folds.append(f)
    a.output.write_text(json.dumps(dict(status="provisional_script_group_disjoint_development_only",
        caveat="No publisher actor/session IDs. Visual grouping by distinct setting, wardrobe, script; not proven actor-disjoint. Source hashes separated. Independent reserved holdout untouched.",
        groups=groups,elapsed_train_cv_s=time.monotonic()-start,folds=folds,
        summary={m:summarize(folds,m) for m in modes+["v2","cosine"]}),indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
