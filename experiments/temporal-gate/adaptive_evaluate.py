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
def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=pathlib.Path);p.add_argument("indices",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    sources=json.loads(a.manifest.read_text())["sources"]
    if any(s["publisher_split"]!="train" for s in sources):raise ValueError("no heldout sources allowed")
    grids=['fixed1','fixed4','adaptive'];dirs={'fixed1':'fixed1','fixed4':'fixed4','adaptive':'actual-adaptive'};res={}; cov=[]
    for s in sources:
        item={"file":s["file"],"group":s["group"]}
        for g in grids:
            with np.load(a.indices/dirs[g]/(s["file"]+".npz"),allow_pickle=False) as z:
                if str(z['video_sha256'])!=s['indexed_sha256'] or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("provenance mismatch")
                pts=z['pts']
            item[g]=coverage(pts,s['queries'])
            if g=='adaptive':
                with np.load(a.indices/'adaptive'/(s["file"]+".npz"),allow_pickle=False) as paired:
                    if not np.array_equal(pts,paired['pts']):raise ValueError("standalone vs paired selected PTS differ")
                item[g]["exact_paired_pts_parity"]=True
        cov.append(item)
    for g in grids:
        output=a.out.parent/(g+"-group-cv.json")
        subprocess.run([sys.executable,"perception_group_cv.py",str(a.manifest),str(a.indices/dirs[g]),str(output)],check=True)
        res[g]=json.loads(output.read_text())['summary']
    report={"status":"development_cv_only_no_promotion","manifest_sha256":c.sha(a.manifest),"source_count":len(sources),"group_count":len({s['group'] for s in sources}),"coverage":cov,
            "coverage_total":{g:{k:sum(s[g][k] for s in cov) for k in ('samples','intervals','zero_samples','less_than_two_samples')} for g in grids},
            "group_cv":res,"note":"Perception script groups provisional; Commons distinct original creators; no actor/session guarantees on Perception. Metrics depend on changed sampling grid; not independent test."}
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k!="coverage"},indent=2))
if __name__=='__main__':main()
