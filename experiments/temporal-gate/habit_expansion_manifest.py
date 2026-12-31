"""Extend prior licensed development source manifest with one reviewed camera per HABIT episode."""
import argparse,pathlib,json,numpy as np
import clip_index as c
from atomic_supervision import normalize_source
def main():
    p=argparse.ArgumentParser()
    for k in ("base","probe","reviews","root","out"):p.add_argument(k,type=pathlib.Path)
    a=p.parse_args();base=json.loads(a.base.read_text())['sources'];probe=json.loads(a.probe.read_text());rev=json.loads(a.reviews.read_text())
    seen=set()
    for row in probe['source_rows']:
        ep=row['episode_index'];name=f'habit_{ep:06d}.mp4';review=rev['episodes'][str(ep)]
        if row['publisher_split']!='train' or row['camera_view']!='front_view' or ep in seen or row['max_timestamp_error_s']>.001:raise ValueError("invalid single-camera source")
        seen.add(ep);sha=row['media_sha256'];video=a.root/'silent'/name
        if c.sha(video)!=sha:raise ValueError("source bytes mismatch")
        with np.load(a.root/'habit'/'dense'/(name+'.npz'),allow_pickle=False) as z:
            pts=z['pts'];dur=float(z['duration'])
            if str(z['video_sha256'])!=sha or str(z['encoder_sha256'])!=c.VISION_SHA or np.any(np.diff(pts)<=0) or pts[0]<0 or pts[-1]>=dur or abs(dur-row['duration_s'])>.01:raise ValueError("feature provenance")
        events=[dict(text=t,start_s=lo,end_s=hi,review='visual_review') for t,lo,hi in review['events']]
        s=normalize_source(dict(file=name,source_sha256=sha,indexed_sha256=sha,group=rev['group'],publisher_split='train',duration_s=dur,attribution="HABIT by Config/KAIST, https://huggingface.co/datasets/configinc/HABIT, https://arxiv.org/abs/2606.31682, CC BY 4.0",license="CC BY 4.0",annotation_origin="visual_review",events=events,absent_queries=[dict(text=t,review='visual_review',scope='whole_source') for t in review['negative']]))
        s.update(camera_view=row['camera_view'],scenario=row['scenario'],recording_unit=row['recording_unit'],publisher_annotation_sha256=row['annotation_sha256'],native_frame_count=row['frame_count'],max_timestamp_error_s=row['max_timestamp_error_s'],visual_review=review['note'],negative_review=rev['review_method'])
        counts=[int(np.sum((pts>=lo)&(pts<=hi))) for q in s['queries'] for lo,hi in q['intervals']]
        s['coverage']=dict(samples=len(pts),intervals=len(counts),zero=sum(x==0 for x in counts),less_than_two=sum(x<2 for x in counts))
        base.append(s)
    if len({x['source_sha256'] for x in base})!=len(base):raise ValueError("duplicate source")
    out=dict(status="expanded_habit_development_only",base_manifest_sha256=c.sha(a.base),probe_sha256=c.sha(a.probe),reviews_sha256=c.sha(a.reviews),sources=base)
    a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print("sources",len(base),"groups",len({x['group'] for x in base}),"queries",sum(len(x['queries']) for x in base),"digest",c.sha(a.out))
if __name__=='__main__':main()
