"""CPU first-token semantic verification on pre-sealed matching windows; never assert presence."""
import argparse, pathlib, json, time,resource,subprocess,re
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import clip_index as c
PAIR_SHA='d2d61c8557c1d5769ac67526b0328457a2503a225ab65e29fbf3e902b38ba918'
MODEL_SHA={'vision_encoder_q4.onnx':'253d225bf96b6203118d16e57bb2890c2dc542dd989d484cb9541dc4d4ae719b','embed_tokens_int8.onnx':'e2cdc3690af5719c7463254f96c3b665a9e24add2a1fa6f594347d67a422710a','decoder_model_merged_int8.onnx':'03304ea9501d2d72c3858d668a56f54fc42fc54132759c389e54ff706f3d37c1','tokenizer.json':'5ece781dc8d2b2f3e2f289ca0ae50b17cfc27dd27bfe7971bb8241e0b964331a'}
def source_frames(video,expected_sha,pts):
    if c.sha(video)!=expected_sha:raise ValueError('video provenance')
    if len(pts)!=4 or len(set(pts))!=4 or not np.isfinite(pts).all():raise ValueError('exact 4 unique source PTS required')
    select='+'.join(f'lt(abs(t-{p:.9f}),0.00002)' for p in pts)
    cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','info','-threads','2','-i',str(video),'-map','0:v:0','-an','-vf',f"select='{select}',scale=512:512:flags=lanczos,format=rgb24,showinfo",'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','pipe:1']
    m=subprocess.run(cmd,capture_output=True,check=True)
    got=[float(v) for v in re.findall(rb'\bn:\s*\d+.*?\bpts_time:\s*([-+0-9.eE]+)',m.stderr)]
    if len(got)!=4 or not np.allclose(got,pts,atol=.00002,rtol=0) or len(m.stdout)!=4*512*512*3:raise ValueError(f'PTS mismatch {got} != {pts}')
    return (np.frombuffer(m.stdout,np.uint8).reshape(4,512,512,3).astype(np.float32)/255*2-1).transpose(0,3,1,2),got
class Model:
    def __init__(self,d):
        for name,sha in MODEL_SHA.items():
            if c.sha(d/name)!=sha:raise ValueError('pinned model digest '+name)
        opt=ort.SessionOptions();opt.intra_op_num_threads=2;opt.inter_op_num_threads=1
        self.v=ort.InferenceSession(str(d/'vision_encoder_q4.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
        self.e=ort.InferenceSession(str(d/'embed_tokens_int8.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
        self.d=ort.InferenceSession(str(d/'decoder_model_merged_int8.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
        self.tok=Tokenizer.from_file(str(d/'tokenizer.json'))
        self.ids={x:self.tok.encode(' '+x,add_special_tokens=False).ids for x in ['Yes','No']}
        if any(len(x)!=1 for x in self.ids.values()):raise ValueError(self.ids)
    def vision(self,pix):
        vs={}
        for x in self.v.get_inputs():
            if x.name=='pixel_values':vs[x.name]=pix[None] if len(x.shape)==5 else pix
            elif x.name=='pixel_attention_mask':vs[x.name]=np.ones((1,4,512,512) if len(x.shape)==4 else (4,512,512),dtype=np.bool_ if x.type=='tensor(bool)' else np.int64)
            else:raise ValueError('unknown vision input '+x.name)
        out=self.v.run(None,vs)[0].reshape(-1,576)
        if out.shape!=(256,576) or not np.isfinite(out).all():raise ValueError(f'visual token shape {out.shape}')
        return out
    def score(self,vision,query,pts):
        # Publisher template for four ordered global images; exact source PTS printed
        # separately, not rounded timestamps or claims of continuous playback.
        token='<fake_token_around_image><global-img>'+'<image>'*64+'<fake_token_around_image>'
        media=''.join(f'\nFrame at source {t:.6f}s:{token}' for t in pts)
        text='<|im_start|>User:'+media+'\n\nDo the supplied ordered frames visibly support this event? Answer only Yes if visible, otherwise No. Event: '+query+'<end_of_utterance>\nAssistant:'
        ids=np.asarray([self.tok.encode(text,add_special_tokens=False).ids],dtype=np.int64)
        if (ids==49190).sum()!=256:raise ValueError('visual token count')
        emb=self.e.run(None,{'input_ids':ids})[0]
        emb[ids==49190]=vision
        n=ids.shape[1];feed={'inputs_embeds':emb,'attention_mask':np.ones((1,n),np.int64),'position_ids':np.arange(n,dtype=np.int64)[None]}
        for k in self.d.get_inputs():
            if k.name.startswith('past_key_values.'):feed[k.name]=np.zeros((1,3,0,64),dtype=np.float32)
            elif k.name not in feed:raise ValueError('unknown decoder input '+k.name)
        a=self.d.run(['logits'],feed)[0][0,-1]
        yes,no=(float(a[self.ids[k][0]]) for k in ['Yes','No'])
        # Raw greedy output token must agree with a literal Yes or No for a
        # direct decision. Pair ranking or fitted margins are diagnostics only.
        greedy=self.tok.decode([int(np.argmax(a))],skip_special_tokens=False)
        return dict(margin=yes-no,greedy=greedy,yes_logit=yes,no_logit=no,input_tokens=n)
def metrics(rows,field,threshold=.5):
    p=np.asarray([r[field][0] for r in rows]);n=np.asarray([r[field][1] for r in rows])
    return dict(pairs=len(rows),pair_consistency=int((p>n).sum()),pos_correct=int((p>=threshold).sum()),neg_correct=int((n<threshold).sum()))
def main():
    ap=argparse.ArgumentParser()
    for k in ('pairs','baseline','model','old','new','out'):ap.add_argument(k,type=pathlib.Path)
    ap.add_argument('--smoke',action='store_true')
    a=ap.parse_args()
    if c.sha(a.pairs)!=PAIR_SHA:raise ValueError('sealed pair protocol')
    p=json.load(a.pairs.open());b=json.load(a.baseline.open())
    if b['protocol_sha256']!=PAIR_SHA:raise ValueError('baseline protocol')
    rows=[];t=time.monotonic();m=Model(a.model);init=time.monotonic()-t;print('init',init,'ids',m.ids,flush=True)
    for r,q in zip(p['rows'],b['rows']):
        if any(q.get(k)!=v for k,v in r.items()):raise ValueError('matched baseline rows')
        video=a.new/r['file']
        if not video.exists():video=a.old/r['file']
        start=time.monotonic();pix,pts=source_frames(video,r['source_sha256'],r['pts']);decode=time.monotonic()-start
        start=time.monotonic();vis=m.vision(pix);vision_s=time.monotonic()-start
        z=[];lat=[]
        for query in (r['positive'],r['negative']):
            start=time.monotonic();z.append(m.score(vis,query,pts));lat.append(time.monotonic()-start)
        rows.append(dict(**r,pts_verified=pts,clip=[q['score_positive'],q['score_negative']],raw=[i['margin'] for i in z],scores=z,decode_s=decode,vision_s=vision_s,decoder_s=lat))
        print(r['file'],r['split'],[i['margin'] for i in z],[i['greedy'] for i in z],decode,vision_s,lat,flush=True)
        a.out.write_text(json.dumps(dict(status='partial_diagnostic_no_fit',rows=rows,model_init_s=init),indent=2,allow_nan=False)+'\n')
        if a.smoke:return
    # Fixed train-only two-feature standard scaler and logistic; no test thresholds.
    tr=[r for r in rows if r['split']=='development_train'];te=[r for r in rows if r['split']=='heldout_development']
    X=np.array([[r['clip'][i],r['raw'][i]] for r in tr for i in range(2)]);y=np.tile([1,0],len(tr))
    sc=StandardScaler().fit(X);model=LogisticRegression(C=1).fit(sc.transform(X),y)
    for r in rows:
        r['fusion']=model.predict_proba(sc.transform(np.column_stack([r['clip'],r['raw']])))[:,1].tolist()
    summary={}
    for k,rr in [('development_train',tr),('heldout_development',te)]:
        summary[k]=dict(raw_margin=metrics(rr,'raw',0.),fusion=metrics(rr,'fusion',.5),raw_greedy=dict(positive_yes=sum(r['scores'][0]['greedy'].strip()=='Yes' for r in rr),negative_no=sum(r['scores'][1]['greedy'].strip()=='No' for r in rr),other_tokens=sum(s['greedy'].strip() not in ['Yes','No'] for r in rr for s in r['scores'])))
    report=dict(status='development_only_not_production_gate',pair_protocol_sha256=PAIR_SHA,model_sha256=MODEL_SHA,model_init_s=init,wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,summary=summary,train_only_fusion=dict(coef=model.coef_.tolist(),intercept=model.intercept_.tolist(),mean=sc.mean_.tolist(),scale=sc.scale_.tolist()),rows=rows)
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
