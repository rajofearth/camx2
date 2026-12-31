"""Compare actual sample coverage and all fixed-hyperparameter CV heads.
Only sealed development manifest, no independent test access. Uses same
source/script-group split per sampling grid. Do not claim production accuracy.
"""
from __future__ import annotations
import argparse,json,pathlib,subprocess,sys,time
import numpy as np
import clip_index as c
def coverage(pts,queries):
    counts=[int(((pts>=lo)&(pts<=hi)).sum()) for q in queries for lo,hi in q["intervals"]]
    return dict(samples=len(pts),intervals=len(counts),zero_samples=sum(n==0 for n in counts),less_than_two_samples=sum(n<2 for n in counts))
def uniform_equal_budget(dense,adaptive):
    """Same adaptive count per 2s block, but uniformly spaced times on dense PTS.
    Uses no labels; count allocation remains adaptive; isolates within-block motion choice.
    Coverage only: no embeddings or semantic scores.
    """
    dense=np.asarray(dense);adaptive=np.asarray(adaptive);out=[]
    for block in np.unique(np.floor(dense/2)):
        cand=dense[np.floor(dense/2)==block]
        n=int(np.sum(np.floor(adaptive/2)==block))
        if n>len(cand):raise ValueError("invalid per-block budget")
        if not n:continue
        chosen=[]
        for target in 2*block+np.arange(n)*2/n:
            chosen.append(next(int(i) for i in np.argsort(np.abs(cand-target),kind='stable') if int(i) not in chosen))
        out.extend(cand[sorted(chosen)])
    if len(out)!=len(adaptive):raise ValueError("uniform budget changed")
    return np.asarray(out)
def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=pathlib.Path);p.add_argument("indices",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    sources=json.loads(a.manifest.read_text())["sources"]
    if any(s["publisher_split"]!="train" for s in sources):raise ValueError("no heldout sources allowed")
    grids=['fixed1','fixed4','adaptive'];dirs={'fixed1':'fixed1','fixed4':'fixed4','adaptive':'actual-adaptive'};res={}; cov=[]
    for s in sources:
        item={"file":s["file"],"group":s["group"]};dense=None;adapt=None
        for g in grids:
            with np.load(a.indices/dirs[g]/(s["file"]+".npz"),allow_pickle=False) as z:
                if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("provenance mismatch")
                pts=z['pts']
            item[g]=coverage(pts,s['queries'])
            if g=='fixed4':dense=pts
            if g=='adaptive':adapt=pts
            if g=='adaptive':
                with np.load(a.indices/'adaptive'/(s["file"]+".npz"),allow_pickle=False) as paired:
                    if not np.array_equal(pts,paired['pts']):raise ValueError("standalone vs paired selected PTS differ")
                item[g]["exact_paired_pts_parity"]=True
        item["uniform_equal_budget_coverage_only"]=coverage(uniform_equal_budget(dense,adapt),s["queries"]); cov.append(item)
    for g in grids:
        output=a.out.parent/(g+"-group-cv.json")
        subprocess.run([sys.executable,"perception_group_cv.py",str(a.manifest),str(a.indices/dirs[g]),str(output)],check=True)
        res[g]=json.loads(output.read_text())['summary']
    report={"status":"development_cv_only_no_promotion","manifest_sha256":c.sha(a.manifest),"source_count":len(sources),"group_count":len({s['group'] for s in sources}),"coverage":cov,
            "coverage_total":{g:{k:sum(s[g][k] for s in cov) for k in ('samples','intervals','zero_samples','less_than_two_samples')} for g in grids+['uniform_equal_budget_coverage_only']},
            "group_cv":res,"note":"Perception script groups provisional; Commons distinct original creators; no actor/session guarantees on Perception. Metrics depend on changed sampling grid; not independent test."}
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k!="coverage"},indent=2))
if __name__=='__main__':main()
