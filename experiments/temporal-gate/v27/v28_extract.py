"""Verified whole-frame MoViNet A0 fit-only features. No raw persistence."""
from __future__ import annotations
import argparse, importlib.util,json,pathlib,resource,subprocess,tempfile,time,re,signal
import numpy as np
from PIL import Image
from ai_edge_litert.interpreter import Interpreter
from cache_encoder import digest,anchor_indices
R=pathlib.Path(__file__).resolve().parent
WORK=pathlib.Path('/tmp/camx2-v27-work')
ARTIFACT='0565d6e2173caf3e144e6a0a6461edfef9dc5cccacf9a093f311f8a8f05434c8'
MANIFEST='b5ce6f62b9aafe3ba422cc39b697b3a3a2aba2e7457cdc230f0c7b9db2cb098e'
sp=importlib.util.spec_from_file_location('v26_ingest',R.parent/'v26'/'ingest.py'); ing=importlib.util.module_from_spec(sp);sp.loader.exec_module(ing)
GROUPS=(2,2,2,4,2,2,4,2,2,2,4)

def cohort():
    text=(R/'V28_FEASIBILITY_PROTOCOL.md').read_text()
    tr,ca=text.split('Training:\n',1)[1].split('Calibration:\n',1)
    parse=lambda s:re.findall(r'^- (2018-\d\d-\d\d\.[^\s]+)$',s,re.M)
    a,b=parse(tr),parse(ca)
    assert len(a)==12 and len(b)==8 and len(set(a+b))==20
    return a,b

class Stream:
    def __init__(self,weight):
        if digest(weight)!=ARTIFACT:raise ValueError('artifact digest')
        self.i=Interpreter(model_path=str(weight),num_threads=4);self.i.allocate_tensors()
        self.ins=self.i.get_input_details();self.out=self.i.get_output_details()
        assert len(self.ins)==47 and len(self.out)==28
        assert [r['name'] for r in self.ins]==[f'serving_default_args_{k}' for k in range(47)]
        assert [r['name'] for r in self.out]==[f'serving_default_output_{k}_output' for k in range(28)]
        assert tuple(self.out[27]['shape'])==(1,480,1,1)
        j=1
        for k,n in enumerate(GROUPS,1):
            assert all(np.array_equal(self.ins[l]['shape'],self.out[k]['shape']) for l in range(j,j+n));j+=n
        assert j==29
        assert all(np.array_equal(self.ins[k+29]['shape'],self.out[k+12]['shape']) for k in range(16))
        self.reset()
    def reset(self):
        self.state=[np.zeros(x['shape'],np.float32) for x in self.ins]
        self.state[46].fill(1);self.count=0
    def step(self,frame):
        self.count+=1
        self.state[0]=frame
        self.state[45].fill(1/self.count)
        for d,v in zip(self.ins,self.state):self.i.set_tensor(d['index'],v)
        self.i.invoke()
        dest=1
        for k,n in enumerate(GROUPS,1):
            v=self.i.get_tensor(self.out[k]['index'])
            self.state[dest:dest+n]=self.state[dest+1:dest+n]+[v];dest+=n
        for k in range(16):
            v=self.i.get_tensor(self.out[12+k]['index'])
            self.state[29+k]+=v
        return self.i.get_tensor(self.out[27]['index']).reshape(480).copy()

def prep(frame):
    im=Image.fromarray(frame);w,h=im.size
    s=172/max(w,h);nw,nh=round(w*s),round(h*s)
    out=np.zeros((172,172,3),np.uint8);arr=np.asarray(im.resize((nw,nh),Image.Resampling.BILINEAR))
    y,x=(172-nh)//2,(172-nw)//2;out[y:y+nh,x:x+nw]=arr
    return np.ascontiguousarray(out.transpose(2,0,1)[None],dtype=np.float32)/255.

def download(s,prev,tmp):
    video=tmp/'temporary.avi';headers=tmp/'headers.txt';start=time.monotonic()
    # Preserve partial bytes only inside this active temporary source; resume
    # bounded transfers after transient timeout instead of discarding progress.
    for attempt in range(4):
        resume=video.stat().st_size if video.exists() else 0
        if resume==s['size']:break
        if resume>s['size']:raise ValueError('source size cap exceeded')
        cmd=['curl','-fLsS','--max-time','240','--max-filesize',str(s['size']),'-D',str(headers),'-o',str(video)]
        if resume:cmd+=['-C',str(resume)]
        result=subprocess.run(cmd+[ing.URL+s['key']])
        current=video.stat().st_size if video.exists() else 0
        if current>s['size']:raise ValueError('source size cap exceeded')
        if result.returncode==0 and current==s['size']:break
        print(f'bounded transfer retry {attempt+1}: {current}/{s["size"]} bytes',flush=True)
        if result.returncode not in (0,18,28,56):raise ValueError(f'source transfer error {result.returncode}')
    if video.stat().st_size!=s['size'] or digest(video)!=prev['source_sha256']:raise ValueError('source changed or incomplete')
    return time.monotonic()-start

def stage(s,prev,old,stream,tmp,prefetched_transfer=None):
    video=tmp/'temporary.avi';headers=tmp/'headers.txt'
    transfer=download(s,prev,tmp) if prefetched_transfer is None else prefetched_transfer
    if video.stat().st_size!=s['size'] or digest(video)!=prev['source_sha256']:raise ValueError('staged source changed')
    t=time.monotonic();native=ing.source_probe(video);sp=ing.spec(video);probe=time.monotonic()-t
    t=time.monotonic();sampled,frames=ing.decode(video,sp);ids,pts,error,keep=ing.match_pts(native,sampled);frames=frames[keep];decode=time.monotonic()-t
    video.unlink();headers.unlink()
    assert len(native)==prev['decoded_native_frames'] and len(pts)==prev['actual_sample_pts']
    stream.reset();resets=1;vec=[];times=[];prep_s=0.;start=time.monotonic()
    for n,(p,frame) in enumerate(zip(pts,frames)):
        if n and p-pts[n-1]>1:stream.reset();resets+=1
        t=time.monotonic();x=prep(frame);prep_s+=time.monotonic()-t
        t=time.monotonic();vec.append(stream.step(x));times.append(time.monotonic()-t)
    enc_s=time.monotonic()-start;del frames
    vec=np.stack(vec);assert np.isfinite(vec).all() and np.std(vec)>1e-5
    valid=old['valid'];grid=old['grid_s'];actual=old['anchor_pts'];out=np.zeros((len(grid),960),np.float32);re_valid=np.zeros_like(valid)
    for j,g in enumerate(grid):
        ix=anchor_indices(pts,g)
        if ix is None:continue
        k=int(np.argmin(np.abs(pts-g)))
        if abs(pts[k]-g)>.24:continue
        assert actual[j]==pts[k]
        re_valid[j]=True
        z=vec[ix];out[j]=np.r_[z.mean(0),z.max(0)]
    assert np.array_equal(re_valid,valid)
    del vec
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(features=out.astype(np.float16),valid=valid,anchor_pts=actual,grid_s=grid),dict(transfer_s=transfer,probe_s=probe,decode_s=decode,encoder_total_s=enc_s,prep_s=prep_s,encoder_invocation_s=sum(times),encoder_frame_p50_ms=float(np.median(times)*1000),encoder_frame_p95_ms=float(np.percentile(times,95)*1000),native_frames=len(native),actual_sample_pts=len(pts),valid_anchors=int(valid.sum()),max_pts_error_s=error,reset_count=resets,peak_rss_kib=rss,gate=bool(enc_s<=120 and rss<=2*1024*1024),embedding_std=float(np.std(out[valid])))

def main():
    p=argparse.ArgumentParser();p.add_argument('--weight',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--stage',choices=['feasibility','cohort'],required=True);p.add_argument('--limit',type=int,default=20);a=p.parse_args()
    tr,ca=cohort();names=tr[:2] if a.stage=='feasibility' else tr+ca
    manifest=R/'manifest.json';assert digest(manifest)==MANIFEST
    eligible={s['clip']:s for s in json.loads(manifest.read_text())['sources'] if s['role']=='fit' and s['date']!='2018-03-09'}
    assert set(names)<=eligible.keys()
    assert len({(eligible[x]['date'],eligible[x]['camera']) for x in tr})==12
    assert len({(eligible[x]['date'],eligible[x]['camera']) for x in ca})==8
    if a.stage=='cohort':
        for n in tr[:2]:
            assert json.loads((a.out/n/'report.json').read_text())['gate']
    a.out.mkdir(parents=True,exist_ok=True);stream=Stream(a.weight)
    count=0
    for n in names:
        if count>=a.limit:break
        s=eligible[n];assert s['size']<=250*1024**2
        old_dir=WORK/'fit-cache'/n;prev=json.loads((old_dir/'cache-report.json').read_text());assert prev['role']=='fit' and prev['clip']==n and prev['group']==s['date']+'/'+s['camera']
        old_file=old_dir/'anonymous-spatial-cache.npz';assert digest(old_file)==prev['cache_sha256']
        folder=a.out/n;rep=folder/'report.json';arr=folder/'vectors.npz'
        if rep.exists():
            oldrep=json.loads(rep.read_text())
            assert oldrep['source_sha256']==prev['source_sha256'] and oldrep['cache_sha256']==digest(arr) and oldrep['model_sha256']==ARTIFACT
            continue
        folder.mkdir(exist_ok=True)
        with np.load(old_file,allow_pickle=False) as before,tempfile.TemporaryDirectory(prefix='camx2-v28-fit-') as tmp:
            arrays,stats=stage(s,prev,before,stream,pathlib.Path(tmp))
        np.savez_compressed(arr,**arrays);t=time.monotonic()
        with np.load(arr,allow_pickle=False) as zz: assert np.array_equal(zz['features'],arrays['features'])
        stats.update(clip=n,role='fit',group=prev['group'],source_sha256=prev['source_sha256'],old_cache_sha256=prev['cache_sha256'],model_sha256=ARTIFACT,cache_sha256=digest(arr),cache_bytes=arr.stat().st_size,cache_read_s=time.monotonic()-t)
        rep.write_text(json.dumps(stats,indent=2)+'\n');print(json.dumps(stats),flush=True);count+=1
        if not stats['gate']:raise ValueError('feasibility cost gate failed')
def stop(signum,frame):raise SystemExit(128+signum)
if __name__=='__main__':
    signal.signal(signal.SIGTERM,stop);main()
