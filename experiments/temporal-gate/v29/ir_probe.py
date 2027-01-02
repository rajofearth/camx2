"""Separate technical IR-only inference probe; zero semantic supervision/training."""
import argparse,hashlib,json,pathlib,re,resource,subprocess,sys,tempfile,time
import numpy as np,torch
R=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(R.parent/'v27'))
from v28_extract import Stream,prep,ing,ARTIFACT
from cache_encoder import digest,anchor_indices
from duration_head import DurationHead
FREEZE='96b876bcd2d39367e3b8c2ec01db47474c90c35a68058bc9e308aaf5193c068d'
def gray(frame):
    # An actual decoded luminance transform. No synthesized color or scene.
    if np.array_equal(frame[:,:,0],frame[:,:,1]) and np.array_equal(frame[:,:,1],frame[:,:,2]):return frame
    a=frame.astype(np.float32);g=np.rint(a[:,:,0]*.299+a[:,:,1]*.587+a[:,:,2]*.114).astype(np.uint8)
    return np.repeat(g[:,:,None],3,axis=2)
def encode(stream,frames,pts,replicate=False):
    stream.reset();vec=[];times=[];start=time.monotonic();resets=1
    for j,(p,frame) in enumerate(zip(pts,frames)):
        if j and p-pts[j-1]>1:stream.reset();resets+=1
        t=time.monotonic();vec.append(stream.step(prep(gray(frame) if replicate else frame)));times.append(time.monotonic()-t)
    return np.stack(vec),dict(wall_s=time.monotonic()-start,p50_ms=float(np.median(times)*1000),p95_ms=float(np.percentile(times,95)*1000),resets=resets)
def windows(vec,pts):
    grid=np.arange(np.ceil(pts[0]),np.floor(pts[-1])+1,1.);v=np.zeros(len(grid),bool);p=np.full(len(grid),np.nan,np.float64);out=np.zeros((len(grid),960),np.float32)
    for j,t in enumerate(grid):
        ix=anchor_indices(pts,t)
        if ix is None:continue
        k=int(np.argmin(np.abs(pts-t)))
        if abs(pts[k]-t)>.24:continue
        v[j]=True;p[j]=pts[k];z=vec[ix];out[j]=np.r_[z.mean(0),z.max(0)]
    return out,v,p
def head_check(x,v,p):
    torch.manual_seed(2902);net=DurationHead();before={k:a.detach().clone() for k,a in net.state_dict().items()}
    ys=net(torch.from_numpy(x)[None],torch.from_numpy(v)[None],torch.from_numpy(p)[None]);terms=[]
    for o in ys:
        m=o['valid'][:,None,:]
        # Connectivity only: scalar mathematical outputs, not labels or training objective.
        terms.append((o['presence'].masked_fill(~m,0).square().sum()+o['foreground'].masked_fill(~m,0).square().sum()+o['quality'].masked_fill(~m,0).square().sum()+(o['boundary']*m[...,None,None]).square().sum())/m.sum().clamp_min(1))
    val=sum(terms);val.backward()
    assert torch.isfinite(val) and all(a.grad is not None and torch.isfinite(a.grad).all() for a in net.parameters())
    assert all(torch.equal(a,net.state_dict()[k]) for k,a in before.items())
    return dict(parameters=sum(a.numel() for a in net.parameters()),valid_levels=[int(o['valid'].sum()) for o in ys],finite_gradient=True,weights_unchanged=True,optimizer_steps=0)
def main():
    p=argparse.ArgumentParser();p.add_argument('--weight',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();assert not a.out.exists()
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    manifest=R/'ir-metadata-freeze.json';assert digest(manifest)==FREEZE;f=json.loads(manifest.read_text());assert len(f['fit'])==2 and len(f['dev_sealed'])==2
    stream=Stream(a.weight);rows=[]
    for s in f['fit']:
        assert s['role']=='fit-ir' and s['modality']=='IR' and s['key'].startswith('drops-123-r13/') and s['size']<20*1024**2
        with tempfile.TemporaryDirectory(prefix='camx2-v29-ir-') as tmp:
            path=pathlib.Path(tmp);video=path/'clip.avi';headers=path/'headers.txt';t=time.monotonic()
            subprocess.run(['curl','-fLsS','--max-time','120','--max-filesize',str(s['size']),'-D',str(headers),'-o',str(video),ing.URL+s['key']],check=True)
            transfer=time.monotonic()-t;etags=re.findall(r'^etag:\s*"?([^"\r\n]+)"?',headers.read_text(errors='replace'),flags=re.I|re.M)
            assert video.stat().st_size==s['size'] and etags and etags[-1].strip()==s['etag']
            with video.open('rb') as ff:md5=hashlib.file_digest(ff,'md5').hexdigest()
            assert md5==s['etag'];sha=digest(video)
            t=time.monotonic();native=ing.source_probe(video);spec=ing.spec(video);probe=time.monotonic()-t
            t=time.monotonic();sampled,frames=ing.decode(video,spec);idx,pts,error,keep=ing.match_pts(native,sampled);frames=frames[keep];decode=time.monotonic()-t
            video.unlink();headers.unlink()
        assert len(frames)==len(pts)
        # Entire decoded sample channel difference, bounded metrics only, no images.
        diffs=np.abs(frames[:,:,:,0].astype(np.int16)-frames[:,:,:,1].astype(np.int16))+np.abs(frames[:,:,:,1].astype(np.int16)-frames[:,:,:,2].astype(np.int16))
        same=bool(not np.any(diffs));diff_mean=float(np.mean(diffs));diff_max=int(diffs.max());del diffs
        vec,rt=encode(stream,frames,pts);assert np.isfinite(vec).all()
        if same:
            gvec=vec;gt=dict(status='identical decoded channels; grayscale replica exactly same model input, no duplicate pass')
        else:gvec,gt=encode(stream,frames,pts,replicate=True)
        assert np.isfinite(gvec).all()
        # Real deterministic reset check and exact input sensitivity.
        stream.reset();first=stream.step(prep(gray(frames[0])));stream.reset();repeat=stream.step(prep(gray(frames[0])));assert np.array_equal(first,repeat)
        del frames
        x,v,p=windows(gvec,pts);coverage=float(v.mean());eligible=int(v.sum())>=30 and coverage>=.8
        row=dict(clip=s['clip'],group=s['group'],modality='IR',source_sha256=sha,source_md5=md5,source_bytes=s['size'],native_frames=len(native),missing_native_pts=int((~np.isfinite(native)).sum()),actual_sample_pts=len(pts),actual_pts_first=float(pts[0]),actual_pts_last=float(pts[-1]),native_sample_p50_delta_s=float(np.median(np.diff(pts))),native_resolution=[spec[0],spec[1]],max_pts_error_s=error,transfer_s=transfer,probe_s=probe,decode_s=decode,decoded_channels_equal=same,channel_difference_mean=diff_mean,channel_difference_max=diff_max,rgb_encoding=rt,gray_encoding=gt,rgb_gray_feature_max_abs_diff=float(np.max(np.abs(vec-gvec))),gray_temporal_variation=float(np.mean(np.std(gvec,axis=0))),gray_adjacent_median_l2=float(np.median(np.linalg.norm(np.diff(gvec,axis=0),axis=1))),deterministic_reset=True,all_anchors=len(v),valid_anchors=int(v.sum()),coverage=coverage,head_eligible=eligible,head=head_check(x,v,p) if eligible else None,semantic_events_verified=0,reviewed_absence_events=0,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        rows.append(row);print(json.dumps(row),flush=True)
    a.out.write_text(json.dumps(dict(status='IR technical modality feasibility only; no supervised performance, no optimizer steps, no mixed RGB, no held or IR sealed dev',freeze_sha256=FREEZE,artifact_sha256=ARTIFACT,rows=rows),indent=2)+'\n')
if __name__=='__main__':main()
