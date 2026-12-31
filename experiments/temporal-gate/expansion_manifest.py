"""Seal expanded development manifest after source/PTS/visual checks; no independent test."""
from __future__ import annotations
import argparse,pathlib,json,hashlib,numpy as np
from atomic_supervision import normalize_source
import clip_index as c
from movinet_windows import groups,MODEL_SHA
def main():
    p=argparse.ArgumentParser()
    for arg in ("base","probe","reviews","root","output"):p.add_argument(arg,type=pathlib.Path)
    a=p.parse_args();source=json.loads(a.base.read_text());probe=json.loads(a.probe.read_text());review=json.loads(a.reviews.read_text());base=source['sources']
    def audit(name,sha):
        vid=a.root/'silent'/name
        if c.sha(vid)!=sha:raise ValueError("source hash")
        with np.load(a.root/'dense'/(name+'.npz'),allow_pickle=False) as z:
            pts=z['pts'];duration=float(z['duration'])
            if str(z['video_sha256'])!=sha or str(z['encoder_sha256'])!=c.VISION_SHA:raise ValueError("CLIP provenance")
        with np.load(a.root/'pooled'/(name+'.npz'),allow_pickle=False) as z:
            if not np.array_equal(pts,z['pts']) or str(z['video_sha256'])!=sha or str(z['model_sha256'])!=MODEL_SHA or not np.array_equal(z['spans'],np.array([s for _,s in groups(pts,duration)])):raise ValueError("pooled provenance")
        if not len(pts) or not np.isfinite(pts).all() or not np.all(np.diff(pts)>0) or pts[0]<0 or pts[-1]>duration:raise ValueError("invalid PTS")
        return duration,pts
    def add(name,source_sha,sha,r,attribution,events,origin):
        duration,pts=audit(name,sha)
        rec=dict(file=name,source_sha256=source_sha,indexed_sha256=sha,group=r['group'],publisher_split='train',duration_s=duration,attribution=attribution,license="CC BY 4.0",annotation_origin=origin,events=events,absent_queries=[dict(text=t,review='visual_review',scope='whole_source') for t in r['negative']])
        src=normalize_source(rec);src['visual_review']=r['observations'];src['negative_review']=review['review_method']
        counts=[int(np.sum((pts>=lo)&(pts<=hi))) for q in src['queries'] for lo,hi in q['intervals']]
        src['coverage']=dict(samples=len(pts),intervals=len(counts),zero=sum(i==0 for i in counts),less_than_two=sum(i<2 for i in counts))
        base.append(src)
    for s in probe['selected']:
        r=review['perception'][s['id']]
        events=[dict(text=q['text'],start_s=lo,end_s=hi,review='publisher_human') for q in s['queries'] if q['text'] not in r['exclude'] for lo,hi in q['intervals']]
        add(s['id']+'.mp4',s['train_member_sha256'],s['indexed_sha256'],r,"DeepMind Perception Test, https://github.com/google-deepmind/perception_test, CC BY 4.0",events,'publisher')
    for name,r in sorted(review['nvidia'].items()):
        events=[dict(text=t,start_s=lo,end_s=hi,review='visual_review') for t,lo,hi in r['events']]
        add(name+'.mp4',r['sha256'],r['sha256'],r,"NVIDIA PhysicalAI-Human-1M-100K, https://huggingface.co/datasets/nvidia/PhysicalAI-Human-1M-100K, pinned ccac06e17db1d704f6083313f4589452ba46af32, CC BY 4.0",events,'visual_review')
    if len({s['source_sha256'] for s in base})!=len(base):raise ValueError("duplicate source")
    a.output.write_text(json.dumps(dict(status='expanded_development_only_no_independent_test',base_manifest_sha256=c.sha(a.base),probe_sha256=c.sha(a.probe),reviews_sha256=c.sha(a.reviews),sources=base),indent=2,allow_nan=False)+'\n')
    print('sources',len(base),'groups',len({s['group'] for s in base}),'queries',sum(len(s['queries']) for s in base),'digest',c.sha(a.output))
if __name__=='__main__':main()
