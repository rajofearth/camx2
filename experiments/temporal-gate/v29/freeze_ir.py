"""Public training source metadata only for separate IR technical probe."""
import pathlib,sys,json,urllib.parse,urllib.request,xml.etree.ElementTree as ET,hashlib
R=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(R.parent/'v27'))
from plan_inventory import exclusions,gid,ORIGINAL_SEALED_CAMS
from cache_encoder import digest
BASE='https://mevadata-public-01.s3.amazonaws.com/'
# Fit only two different dates and separate cameras; March12 IR groups frozen metadata only.
REQUESTS=(('2018-03-05','G474','fit-ir'),('2018-03-11','G476','fit-ir'),('2018-03-12','G475','dev-ir-sealed'),('2018-03-12','G479','dev-ir-sealed'))
def main():
    m=R.parent/'v27'/'manifest.json';assert digest(m)=='b5ce6f62b9aafe3ba422cc39b697b3a3a2aba2e7457cdc230f0c7b9db2cb098e'
    original=json.loads(m.read_text())['sources'];old,dev=exclusions();blocked=ORIGINAL_SEALED_CAMS|{s['camera'] for s in original if s['role']=='held'}
    groups={gid(s) for s in original}|set(dev);ids={s['clip'] for s in original}|old
    selected=[]
    for day,cam,role in REQUESTS:
        assert day not in {'2018-03-07','2018-03-09','2018-03-13','2018-03-15'} and cam not in blocked and day+'/'+cam not in groups
        # Narrow daytime prefix: noon hour only. Metadata rows, no raw.
        prefix='drops-123-r13/'+day+'/11/'
        with urllib.request.urlopen(BASE+'?'+urllib.parse.urlencode({'list-type':2,'prefix':prefix}),timeout=40) as r:root=ET.fromstring(r.read())
        choices=[]
        for x in root.findall('.//{*}Contents'):
            key=x.find('{*}Key').text;size=int(x.find('{*}Size').text);etag=x.find('{*}ETag').text.strip('"')
            if not key.endswith('.'+cam+'.r13.avi') or not 100000<size<=20*1024**2:continue
            clip=key.rsplit('/',1)[-1][:-8];d,st,en,b,c=clip.split('.')
            if d!=day or c!=cam or clip in ids:continue
            # Full five minute metadata, not truncated fragments.
            sec=lambda s:sum(int(v)*m for v,m in zip(s.split('-'),(3600,60,1)))
            if not 295<=sec(en)-sec(st)<=305:continue
            choices.append(dict(clip=clip,key=key,size=size,etag=etag,date=day,camera=cam,group=day+'/'+cam,role=role,modality='IR',building=b))
        assert choices,(day,cam)
        selected.append(min(choices,key=lambda s:hashlib.sha256(('V29-ir-2902/'+s['clip']).encode()).hexdigest()))
    # Exact annotation lookup deliberately only training roles in official public training branch.
    api='https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/files/'
    for s in selected:
        if s['role']!='fit-ir':continue
        path=f"annotation/DIVA-phase-2/MEVA/kitware-meva-training/{s['date']}/11/{s['clip']}.activities.yml"
        url=api+urllib.parse.quote(path,safe='')+'?ref=421841a75577b697c314e952e585aecbb1b99e17'
        try:
            with urllib.request.urlopen(url,timeout=35) as r:data=json.load(r)
            s['annotation_metadata']={'status':'published training annotation metadata; not downloaded','blob_id':data['blob_id'],'path':path}
        except urllib.error.HTTPError as e:
            if e.code!=404:raise
            s['annotation_metadata']={'status':'not present in pinned public training path','path':path}
    out=dict(status='technical IR-only fit feasibility; no labeled event/absence support assumed; sealed IR dev metadata only',license='MEVA CC BY4, public drops-123-r13 training resource, not drop4',provider='https://mevadata.org/resources/README-meva-kf1-data.html',modality='provider clip table identifies all four cameras IR; primary paper thermal IR EO pairs',metadata_source='https://gitlab.kitware.com/meva/meva-data-repo/-/blob/master/metadata/meva-clip-camera-and-time-table.txt',selection='two distinct IR cameras and dates; daytime 11h, deterministic SHA ordering, 5min clip; 20MiB per source cap',fit=[s for s in selected if s['role']=='fit-ir'],dev_sealed=[s for s in selected if s['role']=='dev-ir-sealed'],no_scoring='No semantic labels, no identity tracking, no RGB mixing, no optimizer steps. Exact PTS + replicated gray/RGB compatibility and real-feature sensitivity only.')
    p=R/'ir-metadata-freeze.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print(digest(p),json.dumps(out,indent=2))
if __name__=='__main__':main()
