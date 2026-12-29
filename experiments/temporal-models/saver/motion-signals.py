"""Fixed-view compact foreground displacement evidence. Not semantic identification.
Uniform 2fps low-res scan, robust initial baseline, no labeled event times used.
Conservative abstention if widespread scene/camera motion or multiple disjoint changes.
"""
import argparse,json,pathlib,subprocess,time,math
import numpy as np
from scipy import ndimage as ndi
p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--crop',default='');p.add_argument('--duration',type=float,required=True);p.add_argument('--out',required=True);a=p.parse_args();t0=time.monotonic();w=h=192;fps=2
# Low-res uniform stream without preselected event windows or annotations.
filter=(a.crop+',' if a.crop else '')+f'fps={fps},scale={w}:{h}:flags=area,format=gray'
raw=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-i',a.source,'-an','-vf',filter,'-f','rawvideo','-pix_fmt','gray','-'],timeout=30)
frames=np.frombuffer(raw,np.uint8).reshape(-1,h,w).astype(np.float32);times=np.arange(len(frames))/fps
# Baseline: first four observations, not selected using target labels.
base=np.median(frames[:4],axis=0);base=ndi.gaussian_filter(base,.7);smooth=np.array([ndi.gaussian_filter(f,.7) for f in frames]);diff=smooth-base
noise=np.quantile(np.abs(diff[:4]),.98);threshold=max(9.,4.*noise);activity=np.abs(diff)>threshold;fraction=activity.mean(axis=(1,2));spatial_activity=activity.any(axis=0);camera_bad=bool(np.quantile(fraction,.9)>.17 or spatial_activity.mean()>.60)
# Determine strongest positive and negative compact-change groups by connected components. Both polarities required to reduce illumination-only false positives.
def comp(d,sign):
    m=sign*d>threshold;m=ndi.binary_opening(m,structure=np.ones((2,2)));m=ndi.binary_closing(m,structure=np.ones((3,3)));lbl,n=ndi.label(m);out=[]
    for i in range(1,n+1):
      coords=np.argwhere(lbl==i);size=len(coords)
      if size<4 or size>w*h*.08:continue
      yy,xx=coords.T;weights=np.maximum(0,sign*d[yy,xx]-threshold);weight=weights.sum()
      if weight<=0: continue
      center=np.average(coords,axis=0,weights=weights);out.append({'x':float(center[1]),'y':float(center[0]),'mass':float(weight),'pixels':int(size),'bbox':[int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max())]})
    return sorted(out,key=lambda x:x['mass'],reverse=True)
rows=[]
for t,d,f in zip(times,diff,fraction):
    plus=comp(d,1);minus=comp(d,-1);pair=None
    if plus and minus:
      u,v=plus[0],minus[0];dist=math.hypot(u['x']-v['x'],u['y']-v['y']);dominance=min(u['mass']/sum(c['mass'] for c in plus),v['mass']/sum(c['mass'] for c in minus));pair={'p':u,'n':v,'distance':dist,'dominance':dominance,'dx':v['x']-u['x'],'dy':v['y']-u['y']}
    rows.append({'time_s':float(t),'change_fraction':float(f),'pair':pair})
# This report returns numerical motion evidence and quality gate only. Separate logic can form broad displacement/stability proposals, never infer arbitrary semantics.
r={'frames':len(frames),'fps':fps,'duration':a.duration,'noise':float(noise),'threshold':float(threshold),'fraction_quantiles':np.quantile(fraction,[.1,.5,.9,.99]).tolist(),'spatial_activity':float(spatial_activity.mean()),'camera_or_global_activity_reject':camera_bad,'rows':rows,'preprocessing_wall_s':time.monotonic()-t0};json.dump(r,open(a.out,'w'),indent=2);print({k:v for k,v in r.items() if k!='rows'})
