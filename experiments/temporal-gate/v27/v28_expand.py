"""Bounded two-source pipeline: only exact original nested fit; one encoder."""
import argparse,concurrent.futures,json,pathlib,signal,tempfile,time
import numpy as np
from v28_extract import R,WORK,ARTIFACT,MANIFEST,Stream,download,stage
from cache_encoder import digest,EXPECTED
FROZEN='3337cecf795b8eb8a57f1f51ef682652ee9d8e32102da616b9de3434a76efb32'
def registered_freeze():
    p=R/'V28_EXPANDED_FREEZE.json';assert digest(p)==FROZEN
    f=json.loads(p.read_text());assert f['manifest_sha256']==MANIFEST and f['model_sha256']==ARTIFACT and f['epochs']==8 and f['seed']==2702 and f['optimizer_steps_per_arm']==360 and f['threshold']==.65 and f['cap']==25
    assert len(f['train'])==45 and len(f['calibration'])==28
    assert all(x['group'].startswith(('2018-03-05/','2018-03-11/')) for x in f['train'])
    assert all(x['group'].startswith('2018-03-12/') for x in f['calibration'])
    assert len({x['source_sha256'] for x in f['train']+f['calibration']})==73
    return f

def run(weight,out,limit):
    f=registered_freeze();m=R/'manifest.json';assert digest(m)==MANIFEST
    eligible={s['clip']:s for s in json.loads(m.read_text())['sources'] if s['role']=='fit' and s['date']!='2018-03-09'}
    reg=f['train']+f['calibration'];assert set(eligible)=={x['clip'] for x in reg}
    pending=[];count=0
    for x in reg:
        n=x['clip'];s=eligible[n];assert s['size']<=250*1024**2
        old_dir=WORK/'fit-cache'/n;prev=json.loads((old_dir/'cache-report.json').read_text());old_file=old_dir/'anonymous-spatial-cache.npz'
        assert prev['role']=='fit' and prev['manifest_sha256']==MANIFEST and prev['encoder_sha256']==EXPECTED and prev['clip']==n and prev['group']==s['date']+'/'+s['camera']
        assert all(prev[k]==x[k] for k in ('source_sha256','cache_sha256','group')) and digest(old_file)==prev['cache_sha256']
        folder=out/n;rep=folder/'report.json';arr=folder/'vectors.npz'
        if rep.exists():
            r=json.loads(rep.read_text());assert r['source_sha256']==x['source_sha256'] and r['old_cache_sha256']==x['cache_sha256'] and r['cache_sha256']==digest(arr) and r['model_sha256']==ARTIFACT and r['gate']
            count+=1;continue
        pending.append((n,s,prev,old_file,folder))
    assert set(f['reuse_existing_20'])<={r['clip'] for r in reg if (out/r['clip']/'report.json').exists()}
    jobs=pending[:limit];print('verified prior',count,'new batch',len(jobs),flush=True)
    if not jobs:return
    stream=Stream(weight);start=time.monotonic()
    # A single temporary root cleans both source directories on normal or exceptional exits.
    with tempfile.TemporaryDirectory(prefix='camx2-v28-expanded-') as tmp,concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        tmp=pathlib.Path(tmp)
        def schedule(j):
            n,s,prev,*_=jobs[j];d=tmp/str(j);d.mkdir();return d,ex.submit(download,s,prev,d)
        staged=schedule(0)
        for j,(n,s,prev,old_file,folder) in enumerate(jobs):
            d,future=staged;transfer=future.result()
            # Only one next download may exist, plus the current source. No overlap between encoders.
            staged=schedule(j+1) if j+1<len(jobs) else None
            folder.mkdir(exist_ok=True);arr=folder/'vectors.npz';rep=folder/'report.json'
            with np.load(old_file,allow_pickle=False) as old:
                arrays,stats=stage(s,prev,old,stream,d,prefetched_transfer=transfer)
            d.rmdir()
            np.savez_compressed(arr,**arrays);t=time.monotonic()
            with np.load(arr,allow_pickle=False) as z:assert np.array_equal(z['features'],arrays['features'])
            stats.update(clip=n,role='fit',group=prev['group'],source_sha256=prev['source_sha256'],old_cache_sha256=prev['cache_sha256'],model_sha256=ARTIFACT,cache_sha256=digest(arr),cache_bytes=arr.stat().st_size,cache_read_s=time.monotonic()-t,pipeline='one prefetch, single encoder')
            rep.write_text(json.dumps(stats,indent=2)+'\n');print(json.dumps(stats),flush=True)
            if not stats['gate']:raise ValueError('source budget gate failure')
    print('batch overlap wall_s',time.monotonic()-start,flush=True)
def stop(signum,frame):raise SystemExit(128+signum)
if __name__=='__main__':
    signal.signal(signal.SIGTERM,stop)
    p=argparse.ArgumentParser();p.add_argument('--weight',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--limit',type=int,default=4);a=p.parse_args();assert 1<=a.limit<=12
    run(a.weight,a.out,a.limit)
