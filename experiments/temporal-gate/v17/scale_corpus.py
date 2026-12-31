"""Perception Test train-only bounded corpus acquisition. No actor ID claims."""
import pathlib, sys, json, hashlib, zipfile, tempfile, subprocess, time, collections, math
import numpy as np
from PIL import Image,ImageDraw
from perception_import import RangeZip,load_annotations,source_labels,selected_member,TRAIN
import clip_index as clip
from perception_dense_pilot import audit_pts,coverage
ROOT=clip.ROOT; OUT=ROOT/'v17'; AN=ROOT/'train_actions.zip'
OLD=pathlib.Path(__file__).resolve().parent # old manifest passed explicit
CAP=950_000_000; N=40

def choose(d,z,excluded):
    candidates=[]; counts=collections.Counter()
    ban={'Other','Holding something in a state','Moving object(s) around'}
    for k,v in d.items():
        if k in excluded:continue
        try:s=source_labels(v);i=selected_member(z,k)
        except ValueError:continue
        if v['metadata']['is_cup_game'] or i.compress_size>24_000_000:continue
        labels={q['text'] for q in s['queries'] if q['text'] not in ban and any(b-a>=1.0 for a,b in q['intervals'])}
        if len(labels)<4:continue
        counts.update(labels);candidates.append((s,i,labels))
    used=collections.Counter(); chosen=[]
    while candidates and len(chosen)<N:
        def priority(row):
            s,i,l=row
            div=min((1-len(l&k)/len(l|k) for _,_,k in chosen),default=1.)
            score=sum((1+used[x])**-.8/(counts[x]**.25) for x in l)
            return (div+.28*score+.025*len(l),-i.compress_size,s['id'])
        row=max(candidates,key=priority);candidates.remove(row);chosen.append(row);used.update(row[2])
    return chosen

def ingest(video,encoder,id):
    pts=[];vs=[];batch=[];t=time.monotonic(); pics=[]
    def flush():
        if batch:vs.extend(clip.get_embedding(encoder,'image',{'pixel_values':np.stack(batch)}));batch.clear()
    for p,f in clip.frames(video,.5):
        pts.append(p);batch.append(clip.pixels(f))
        if len(pics)==0 or p-pics[-1][0]>=.95:pics.append((p,Image.fromarray(f.copy()).resize((160,90))))
        if len(batch)==8:flush()
    flush();pts=np.asarray(pts);vs=np.asarray(vs,np.float16)
    if len(pts)!=len(vs) or len(pts)<50:raise ValueError('missing PTS')
    sh=Image.new('RGB',(800,110*math.ceil(len(pics)/5)),(30,30,30));draw=ImageDraw.Draw(sh)
    for i,(p,pic) in enumerate(pics):
        x=(i%5)*160;y=(i//5)*110;sh.paste(pic,(x,y));draw.text((x+4,y+91),f'{p:.2f}s',fill='white')
    sh.save(OUT/'sheets'/(id+'.jpg'),quality=84)
    sha=clip.sha(video);d=clip.duration(video);err=audit_pts(video,pts)
    np.savez_compressed(OUT/'indices'/(id+'.mp4.npz'),pts=pts,vec=vs,duration=d,video_sha256=sha,encoder_sha256=clip.VISION_SHA)
    return dict(indexed_sha256=sha,samples=len(pts),actual_duration=d,source_pts_max_error_s=err,wall_s=time.monotonic()-t,pts=pts.tolist())

def main():
    old=json.load(open(sys.argv[1]));excluded={pathlib.Path(s['file']).stem for s in old['sources']}
    for p in ['silent','indices','sheets']: (OUT/p).mkdir(exist_ok=True)
    d=load_annotations(AN);r=RangeZip(cap=CAP);enc=clip.model('vision_model_quantized.onnx',clip.VISION_SHA)
    with zipfile.ZipFile(r) as z:
        chosen=choose(d,z,excluded); plan=dict(status='train_candidate_only',dataset='https://github.com/google-deepmind/perception_test',license='CC BY 4.0 https://creativecommons.org/licenses/by/4.0/',annotation_sha=clip.sha(AN),archive_size=r.size,etag=r.validator,cap=CAP,selected=[dict(**s,member=i.filename,compressed_size=i.compress_size,eligible_labels=sorted(l)) for s,i,l in chosen])
        (OUT/'plan.json').write_text(json.dumps(plan,indent=2)+'\n');print('planned',len(chosen),'compressed',sum(i.compress_size for _,i,_ in chosen),flush=True)
        rows=[]
        for s,i,l in chosen:
            id=s['id'];data=z.read(i);sh=hashlib.sha256(data).hexdigest();video=OUT/'silent'/(id+'.mp4')
            with tempfile.TemporaryDirectory(dir=OUT) as td:
                p=pathlib.Path(td)/'original.mp4';p.write_bytes(data);del data
                subprocess.run(['ffmpeg','-v','error','-nostdin','-n','-i',str(p),'-map','0:v:0','-c:v','copy','-an',str(video)],check=True)
            a=ingest(video,enc,id);video.unlink();rows.append(dict(**s,member=i.filename,source_sha256=sh,source_size=i.file_size,**a,coverage=coverage(s,np.asarray(a['pts'])),cumulative_transfer_bytes=r.transferred))
            (OUT/'ingest.json').write_text(json.dumps(dict(status='training_candidates_only',sources=rows,transferred=r.transferred),indent=2)+'\n');print(id,len(rows),a['samples'],round(a['wall_s'],2),r.transferred,flush=True)
if __name__=='__main__':main()
