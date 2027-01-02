"""Replay V22 exact fit/calibration/scoring functions on a newly frozen holdout.
Old fit may share cameras with V26 holdout; never claim matched-training control.
"""
import pathlib,json,hashlib,sys,time,resource,collections,ast
import numpy as np
from sklearn.linear_model import LogisticRegression
from dataset import WORK,PLAN,CLASSES,source_rows
R=pathlib.Path(__file__).resolve().parent
# Reuse exact historical functions without running historical dev evaluation.
src=R.parent/'v22/action_compare_scale.py'
tree=ast.parse(src.read_text())
functions={'opposite','samples','train','score','summary','best_span','iou'}
exec(compile(ast.Module(body=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in functions],type_ignores=[]),str(src),'exec'))
def load(root,s):
 f=root/'indices'/(s['clip']+'.npz')
 assert hashlib.sha256(f.read_bytes()).hexdigest()==s['index_sha256']
 with np.load(f,allow_pickle=False) as z:
  assert str(z['model_sha256'])=='6125b36e2485eeb5cc1fd6206cf5e5d70235593fbc84610d1dce97fe3aa9c2ac'
  return dict(id=s['clip'],group=s['date']+'/'+s['camera'],role=s['role'],events=s['events'],g=z['global_vec'].astype(np.float32),p=z['proposal_vec'].astype(np.float32),mask=z['proposal_mask'],tv=z['teacher_vec'].astype(np.float32),tl=z['teacher_labels'],tw=z['teacher_window'],rows=json.loads(z['metadata'].item()))
def main():
 assert (WORK/'model-frozen.json').exists()
 fit=[]
 for root in [pathlib.Path('/tmp/camx2-cctv-action'),pathlib.Path('/tmp/camx2-cctv-action-scale')]:
  fit.extend(load(root,s) for s in json.loads((root/'action-state.json').read_text()) if s['role'].startswith('fit'))
 assert len(fit)==30
 root=WORK/'baseline-held'
 held=[load(root,s) for s in json.loads((root/'action-state.json').read_text())]
 assert {s['id'] for s in held}=={s['clip'] for s in PLAN['sources'] if s['role']=='held-new'}
 methods={};start=time.monotonic()
 for kind in ['global','proposal','teacher']:
  xx=[];yy=[];models={}
  for q in CLASSES:
   models[q]=h=train(fit,q,kind)
   if h is None:continue
   for s in fit:
    positive=any(e['label']==q for e in s['events']);empty=not bool(s['events'])
    if not positive and not empty:continue
    f=train([r for r in fit if r['group']!=s['group']],q,kind)
    if f is not None:xx.append(summary(score(s,f,kind)));yy.append(int(positive))
  x=np.asarray(xx);mu=x.mean(0);sd=np.maximum(x.std(0),1e-5)
  gate=LogisticRegression(C=.1,class_weight='balanced',random_state=21).fit((x-mu)/sd,yy)
  methods[kind]=dict(models=models,mu=mu,sd=sd,gate=gate)
 out=[];t=time.monotonic()
 for s in held:
  observed={e['label'] for e in s['events']};empty=not observed
  for q in CLASSES:
   gt=[e['span'] for e in s['events'] if e['label']==q]
   if not gt and not empty:continue
   r=dict(clip=s['id'],label=q,actual=gt,weak_empty=empty)
   for k,m in methods.items():
    h=m['models'][q]
    if h is None:continue
    p=score(s,h,k);i=int(p.argmax());span=best_span(s['rows'],p);point=float(np.mean(s['rows'][i]['span']))
    prob=float(m['gate'].predict_proba((summary(p)[None]-m['mu'])/m['sd'])[0,1])
    r[k]=dict(point=point,point_hit=any(a<=point<=b for a,b in gt),segment=span,ungated_iou=max([iou(span,b) for b in gt] or [0.]),presence_probability=prob,candidate=span is not None and prob>=.8)
   out.append(r)
 pos=[r for r in out if r['actual']];neg=[r for r in out if r['weak_empty']]
 metrics={k:dict(positive_queries=len(pos),positive_top1_points=sum(r[k]['point_hit'] for r in pos),gated_iou50=sum(r[k]['ungated_iou']>=.5 and r[k]['candidate'] for r in pos),provider_empty_queries=len(neg),provider_empty_candidates=sum(r[k]['candidate'] for r in neg)) for k in methods}
 result=dict(fit_count=len(fit),held_count=len(held),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),fit_camera_day_overlap=sorted(set(s['group'] for s in fit)&set(s['group'] for s in held)),fit_camera_overlap=sorted({s['group'].split('/')[1] for s in fit}&{s['group'].split('/')[1] for s in held}),fit_day_overlap=sorted({s['group'].split('/')[0] for s in fit}&{s['group'].split('/')[0] for s in held}),metrics=metrics,fit_wall_s=t-start,scoring_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,per_query=out)
 (WORK/'baseline-eval.json').write_text(json.dumps(result,indent=2)+'\n');print(metrics)
if __name__=='__main__':main()
