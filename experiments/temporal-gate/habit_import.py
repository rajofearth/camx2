"""First-party licensed HABIT source/PTS/subtask alignment, no automatic absence claims."""
from __future__ import annotations
import pathlib,argparse,json,subprocess,hashlib,itertools
import numpy as np
import pyarrow.parquet as pq
REV="bae97d251907743f8fb6db7e70c61d361df4dc1e"
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def jsonl(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
def intervals(steps,pts,duration,labels,agent):
    if len(steps)!=len(pts) or len(pts)==0:raise ValueError("wrong frame count")
    out=[]
    for i,j in itertools.groupby(enumerate(steps),key=lambda x:x[1]):
        indices=[k for k,_ in j];lo=pts[indices[0]];end=indices[-1]+1;hi=pts[end] if end<len(pts) else duration
        if not 0<=lo<hi<=duration or int(i) not in labels:raise ValueError("invalid source span")
        out.append(dict(agent=agent,label_index=int(i),description=labels[int(i)],start_s=float(lo),end_s=float(hi),review="publisher_active_subtask_pending_visual_check"))
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);p.add_argument('--episode',type=int,nargs='+',required=True);p.add_argument('--view-dir',choices=['samples','front'],default='samples');a=p.parse_args()
    if len(set(a.episode))!=len(a.episode) or len(a.episode)>8:raise ValueError("bounded distinct source groups")
    info=json.loads((a.root/'info.json').read_text())
    if info['splits']!={'train':'0:60'} or info['fps']!=10:raise ValueError("expected sample train split and fps")
    eps={x['episode_index']:x for x in jsonl(a.root/'episodes.jsonl')};robot={x['task_index']:x['task'] for x in jsonl(a.root/'subtasks.jsonl')};human={x['task_index']:x['task'] for x in jsonl(a.root/'human_subtasks.jsonl')}
    report=[]
    for ep in a.episode:
        s=eps[ep]
        if s['task_status']!='success' or not 0<=ep<60:raise ValueError("episode status/split")
        vp=a.root/a.view_dir/f'{ep:06d}.mp4';pp=a.root/'samples'/f'{ep:06d}.parquet'
        if vp.stat().st_size>30_000_000 or pp.stat().st_size>30_000_000:raise ValueError("bounded files")
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-show_frames','-select_streams','v:0','-show_entries','format=duration:stream=codec_type:frame=best_effort_timestamp_time','-of','json',str(vp)]))
        pts=np.asarray([float(x['best_effort_timestamp_time']) for x in meta['frames']])
        duration=float(meta['format']['duration'])
        if duration<30 or np.any(np.diff(pts)<=0):raise ValueError("unsupported duration/PTS")
        table=pq.read_table(pp,columns=['timestamp','frame_index','low_level_task_index','human_role_subtask_index'])
        ts=np.asarray(table['timestamp']);fi=np.asarray(table['frame_index'])
        if len(pts)!=len(ts) or len(ts)!=s['length'] or not np.array_equal(fi,np.arange(len(pts))):raise ValueError("frame count/indices mismatch")
        err=float(np.max(np.abs(pts-ts)))
        if err>.001:raise ValueError("source time mismatch")
        # Same task variants must be grouped, and different recording units are not evidence of different human operators.
        report.append(dict(episode_index=ep,camera_view='exo_view' if a.view_dir=='samples' else 'front_view',scenario=s['sid'],recording_unit=s['unit_name'],task=s['high_level_instruction'],publisher_split='train',media_sha256=sha(vp),annotation_sha256=sha(pp),bytes=vp.stat().st_size+pp.stat().st_size,duration_s=duration,frame_count=len(pts),max_timestamp_error_s=err,
          active_subtask_runs=intervals(np.asarray(table['low_level_task_index']),pts,duration,robot,'Robot')+intervals(np.asarray(table['human_role_subtask_index']),pts,duration,human,'Human'),review="publisher pedal-marked subtask active periods; exact visual onset/absence not independently verified"))
    out=dict(status="metadata_and_source_PTS_alignment_only",dataset="https://huggingface.co/datasets/configinc/HABIT",publisher_revision=REV,license="CC BY 4.0",sample_split=info['splits'],source_rows=report)
    a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
