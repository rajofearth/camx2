"""Propose a compact foreground's motion phases for static-view scenes.
No object/semantic identity; no labels read by detector. Relative thresholds
follow scene noise and observed displacement scale, not event timestamps.
"""
import json,sys,math,time
import numpy as np
from scipy import ndimage as ndi

def propose(d):
  r=d['rows'];dt=1/d['fps'];duration=d['duration'];
  quality={'baseline_noise':d['noise'],'global_change_p90':d['fraction_quantiles'][2],'changed_area':d['spatial_activity']}
  if d['camera_or_global_activity_reject'] or d['noise']>255/8 or d['threshold']>255/4:
    return {'accepted':False,'reason':'moving/nonstable baseline or widespread changes','quality':quality}
  # Relative displacement from separated compact positive/negative residuals.
  vals=np.array([x['pair']['distance'] if x['pair'] and x['pair']['dominance']>=.65 else 0. for x in r]);dy=np.array([x['pair']['dy'] if x['pair'] and x['pair']['dominance']>=.65 else 0. for x in r]);times=np.array([x['time_s'] for x in r]);scale=float(np.quantile(vals,.9));quality.update({'displacement_p90_px':scale})
  if scale < max(8,3*d['noise']):return {'accepted':False,'reason':'no substantial compact displacement','quality':quality}
  # Relative high displacement and stability. Median 3-sample filter limits
  # single-frame segmentation glitches; derivative on filtered magnitude.
  dist=ndi.median_filter(vals,size=3,mode='nearest');velocity=np.abs(np.gradient(dist,dt));high=dist>=.70*scale;stable=velocity<=.05*scale;quality.update({'high_displacement_threshold_px':.70*scale,'stability_threshold_px_per_sec':.05*scale})
  def runs(mask,min_seconds):
    starts=[];i=0
    while i<len(mask):
      if not mask[i]:i+=1;continue
      j=i+1
      while j<len(mask) and mask[j]:j+=1
      if (j-i)*dt>=min_seconds:starts.append([max(0,float(times[i]-dt/2)),min(duration,float(times[j-1]+dt/2))]);i=j
      else:i=j
    return starts
  plateau=runs(high&stable,2.0)
  if not plateau:return {'accepted':False,'reason':'no sustained stable displacement','quality':quality}
  # Conservative: multiple separated plateaus reported separately, never join.
  final=runs((dist<=.12*scale)&stable,2.0)
  final=[x for x in final if x[0]>=plateau[-1][1] and x[1]>=duration-dt]
  return {'accepted':True,'kind':'fixed-view motion evidence only','quality':quality,'stable_displacement_intervals':plateau,'return_to_near_baseline_and_stay_intervals':final,'trace':[{'time_s':float(t),'displacement_px':float(v),'velocity_abs_px_s':float(speed),'vertical_shift_px':float(y)} for t,v,speed,y in zip(times,dist,velocity,dy)]}

if __name__=='__main__':
  tm=time.monotonic();d=json.load(open(sys.argv[1]));r=propose(d);r['compute_s']=time.monotonic()-tm;json.dump(r,open(sys.argv[2],'w'),indent=2);print({k:v for k,v in r.items() if k!='trace'})
