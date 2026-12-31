"""Unverified next V9b geometry transfer recipe, no media/challenge access.
Reuses V17 actual cached CLIP features and V9b proposal/presence heads.
The previous cloud run was started but its outputs were lost in a reset.
"""
import argparse,collections,json,pathlib,time,resource
import numpy as np
import clip_index as c
import span_proposals as p
import presence_gate as g
from train_scaled import wording,BAN

def manifest(root):
    s=json.load((root/'ingest.json').open())['sources'];obj=json.load((root/'object-annotations.json').open())['records'];review=json.load((root/'review.json').open());scenes=json.load((root/'scene-grouping.json').open())
    if len(s)!=40 or len(review)!=40 or set(scenes)!=set(review):raise ValueError('40 reviewed train-only sources required')
    out=[]
    for r in s:
        id=r['id'];by=collections.defaultdict(list)
        for e in obj[id]['events']:
            if e['label'] in BAN or not e['objects'] or e['span'][1]-e['span'][0]<.5:continue
            by[wording(e)].append(e['span'])
        pts=np.asarray(r['pts']);queries=[dict(text=k,intervals=sorted(v)) for k,v in sorted(by.items()) if any(np.any((pts>=a)&(pts<=b)) for a,b in v)]
        queries.extend(dict(text=q,intervals=[]) for q in review[id]['absent'])
        if not queries or any(q['text']==x['text'] for i,q in enumerate(queries) for x in queries[i+1:]):raise ValueError('duplicate/missing query')
        out.append(dict(file=id+'.mp4',group=scenes[id],publisher_split='train',indexed_sha256=r['indexed_sha256'],source_sha256=r['source_sha256'],queries=queries))
    return out

def rank_results(rows,span,gate):
    sm,sd,m=span;gm,gs,gh=gate;out=[]
    for r in rows:
        gt=r['query']['intervals'];probs=m.predict_proba((r['x']-sm)/sd)[:,1];i=int(probs.argmax());raw=int(r['x'][:,0].argmax());s=float(gh.predict_proba(((g.query_features(r,span)-gm)/gs)[None])[0,1]);passed=s>=.8 and probs[i]>=.5
        out.append(dict(group=r['group'],file=r['file'],query=r['query']['text'],expected=gt,raw_top1=r['spans'][raw].tolist(),raw_iou=float(r['overlap'][raw]),learned_top1=r['spans'][i].tolist(),learned_iou=float(r['overlap'][i]),span_probability=float(probs[i]),presence_score=s,candidate=bool(passed),status='candidate_requires_visual_verification' if passed else 'insufficient_query_evidence'))
    return out

def main():
    a=argparse.ArgumentParser();a.add_argument('root',type=pathlib.Path);a.add_argument('external_manifest',type=pathlib.Path);a.add_argument('out',type=pathlib.Path);x=a.parse_args();t=time.monotonic();src=manifest(x.root);external=[r for r in json.load(x.external_manifest.open())['sources'] if not r['group'].startswith('perception-')]
    if {r['source_sha256'] for r in src}&{r['source_sha256'] for r in external}:raise ValueError('source leakage')
    rows,stats=p.build(src,x.root/'indices',x.root/'indices');held,hs=p.build(external,c.ROOT/'indices'/'fixed4',c.ROOT/'marlin-lab'/'dense');prep=time.monotonic()-t;groups=sorted({r['group'] for r in rows});oof={};t=time.monotonic();folds=[]
    for group in groups:
        tr=[r for r in rows if r['group']!=group];va=[r for r in rows if r['group']==group];ph=p.fit(tr,g.COLS)
        for r in va:oof[g.key(r)]=g.query_features(r,ph)
        folds.append(dict(group=group,train_queries=len(tr),held_queries=len(va)))
    if len(oof)!=len(rows):raise ValueError('OOF incomplete')
    gate=g.headfit(rows,oof);span=p.fit(rows,g.COLS);fit=time.monotonic()-t;t=time.monotonic();res=rank_results(held,span,gate);pos=[r for r in res if r['expected']];neg=[r for r in res if not r['expected']];summary=dict(positive_queries=len(pos),negative_queries=len(neg),raw_top1_iou_ge_0_5=sum(r['raw_iou']>=.5 for r in pos),learned_top1_iou_ge_0_5=sum(r['learned_iou']>=.5 for r in pos),gated_learned_top1_iou_ge_0_5=sum(r['learned_iou']>=.5 and r['candidate'] for r in pos),gated_absent_candidates=sum(r['candidate'] for r in neg),raw_mean_top1_iou=float(np.mean([r['raw_iou'] for r in pos])),learned_mean_top1_iou=float(np.mean([r['learned_iou'] for r in pos])))
    report=dict(status='candidate_only_cross_family_V9b_geometry_transfer',train_source_count=len(src),train_scene_proxy_groups=len(groups),train_queries=len(rows),train_positives=sum(bool(r['query']['intervals']) for r in rows),train_sampled_absences=sum(not r['query']['intervals'] for r in rows),train_proposals=sum(len(r['x']) for r in rows),thresholds={'span':.5,'presence':.8},external_manifest_sha=c.sha(x.external_manifest),prepare_s=prep,fit_s=fit,external_wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary=summary,folds=folds,train_manifest=src,per_query=res,note='V9b architecture trained entirely on V17 new Perception clips; external development reused five non-Perception groups. No exact actor IDs, no sealed challenge access. No LFM verifier due previous poor transfer/large redownload. No production change.')
    x.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['train_manifest','per_query','folds']},indent=2),flush=True)
if __name__=='__main__':main()
