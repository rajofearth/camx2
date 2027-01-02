"""External staged-source evaluation with conservative label mapping.
Only provider-positive conversation and right-turn intervals. Missing labels not negatives.
"""
import csv,hashlib,json,pathlib,subprocess,tarfile,tempfile,shutil,time,resource
import numpy as np,torch
from torch.utils.data import DataLoader
from ingest import source_probe,spec,decode,match_pts
from dataset import WORK,PLAN,CLASSES,Windows
from model import SpatialActionNet
from evaluate import iou,nms
R=pathlib.Path(__file__).resolve().parent
REV='f2ee47547450045a3e80af59caac60d8be61017b';N=82693949;BLOB='e2db9265f1294e9f6d71178ccfea374779e2f313'
MAP={'conversation':'person_talks_to_person','vehicle turning right':'vehicle_turns_right'}
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def annotations(ids):
 u=f'https://raw.githubusercontent.com/stresearch/otw/{REV}/homes/annotations.csv'
 p=subprocess.Popen(['curl','-fLsS','--max-time','240','--max-filesize',str(N),u],stdout=subprocess.PIPE)
 h=hashlib.sha1();h.update(f'blob {N}\0'.encode());size=0;groups={}
 try:
  for raw in p.stdout:
   h.update(raw);size+=len(raw);fields=next(csv.reader([raw.decode('utf8')]))
   if len(fields)!=10 or fields[0] not in ids or fields[3] not in MAP:continue
   vid,event,_,label,frame,*rest=fields
   try:j=int(frame)
   except ValueError:continue
   k=(vid,event,MAP[label]);r=groups.setdefault(k,[j,j,0]);r[0]=min(r[0],j);r[1]=max(r[1],j);r[2]+=rest[-1].strip().lower()=='true'
  assert p.wait()==0 and size==N and h.hexdigest()==BLOB
 finally:
  if p.poll() is None:p.kill();p.wait()
 out={i:[] for i in ids}
 for (i,_,label),(a,b,n) in groups.items():
  if n>0:out[i].append(dict(label=label,frame_range=[a,b],human_labeled_rows=n))
 return out
def score(net,folder,meta,frozen):
 d=Windows([(folder,meta)],train=False);p={c:[] for c in CLASSES};t=time.monotonic()
 with torch.inference_mode():
  for x,_,_,_,_,ids in DataLoader(d,batch_size=8):
   z,off,_=net(x);prob=z.sigmoid().numpy();offsets=off.expm1().numpy()
   for i,r in enumerate(ids.tolist()):
    anchor=d.anchors[r][1]
    for k,c in enumerate(CLASSES):
     if prob[i,k]<frozen['threshold']:continue
     lo=max(meta['first_pts'],anchor-float(offsets[i,k,0]));hi=min(meta['last_pts'],anchor+float(offsets[i,k,1]))
     if hi>lo:p[c].append(dict(score=float(prob[i,k]),point=anchor,span=[lo,hi]))
 rows=[]
 for c in CLASSES:
  gt=[e['span'] for e in meta['events'] if e['label']==c]
  if not gt:continue
  preds=nms(p[c]);top=preds[0] if preds else None
  rows.append(dict(class_name=c,gt=gt,top=top,candidates=len(preds),top_iou=max([iou(top['span'],a) for a in gt],default=0) if top else 0.,top_point=bool(top and any(a[0]<=top['point']<=a[1] for a in gt))))
 return dict(windows=len(d),inference_wall_s=time.monotonic()-t,queries=rows)
def main():
 torch.set_num_threads(4);torch.set_num_interop_threads(1)
 frozen=json.loads((WORK/'model-frozen.json').read_text());weight=WORK/'spatial-full.pt';assert digest(weight)==frozen['weight_sha256']
 state=torch.load(weight,map_location='cpu',weights_only=True);net=SpatialActionNet(len(CLASSES));net.load_state_dict(state['state']);net.eval()
 root=WORK/'otw';fresh=json.loads((root/'new-complete-members.json').read_text())
 # Same site/actor separation unknown. Fresh acquisition and V25 previously ingested held
 # are distinct labels, neither used as V26 fit sources.
 prior=json.loads((R.parent/'v25/otw-prefix-members.json').read_text())
 chosen={s['member']:dict(s,fresh=src) for rows,src in [(fresh,True),(prior,False)] for s in rows}
 ann=annotations({m.rsplit('/',1)[-1].split('.')[0] for m in chosen})
 parts=[]
 for row in json.loads((root/'ranges.json').read_text()):
  p=root/f"part-{row['start']:012d}.bin";assert digest(p)==row['sha256'];parts.append(str(p))
 proc=subprocess.Popen(['cat',*parts],stdout=subprocess.PIPE);results=[]
 try:
  with tarfile.open(fileobj=proc.stdout,mode='r|gz') as tar:
   for m in tar:
    if m.name not in chosen:continue
    s=chosen[m.name];vid=m.name.rsplit('/',1)[-1].split('.')[0]
    # No decode of clips with unknown mapped ground truth, but confirm acquisition metadata.
    if not ann[vid]:results.append(dict(**s,reason='no unambiguous supported annotation',queries=[]));continue
    with tempfile.TemporaryDirectory(dir=root) as folder:
     folder=pathlib.Path(folder);video=folder/'temporary.mp4'
     with video.open('wb') as dest:shutil.copyfileobj(tar.extractfile(m),dest,1024**2)
     assert video.stat().st_size==m.size==s['size'] and digest(video)==s['sha256']
     native=source_probe(video);sampled,frames=decode(video,spec(video));inds,pts,error,keep=match_pts(native,sampled);frames=frames[keep]
     events=[]
     for e in ann[vid]:
      a,b=e['frame_range']
      if 0<=a<b<len(native) and np.isfinite(native[[a,b]]).all():events.append(dict(label=e['label'],span=[float(native[a]),float(native[b])]))
     meta=dict(clip=vid,events=events,sampled_frames=len(pts),first_pts=float(pts[0]),last_pts=float(pts[-1]))
     np.save(folder/'frames.npy',frames);np.save(folder/'pts.npy',pts);np.save(folder/'heat.npy',np.zeros((len(pts),len(CLASSES),14,24),np.uint8));video.unlink()
     results.append(dict(**s,frames=len(native),samples=len(pts),max_pts_error=error,events=events,**score(net,folder,meta,frozen)))
     print(vid,len(pts),len(events),flush=True)
    if len(results)==len(chosen):break
 except (tarfile.ReadError,EOFError):print('bounded prefix end')
 finally:proc.stdout.close();proc.terminate();proc.wait()
 (WORK/'otw-evaluation.json').write_text(json.dumps(dict(weight_sha256=frozen['weight_sha256'],annotation_git_blob=BLOB,group='OTW conservative single group; prior ingestion-only and new source separated',results=results,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2)+'\n')
if __name__=='__main__':main()
