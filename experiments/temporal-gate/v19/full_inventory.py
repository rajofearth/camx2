"""Inventory licensed training clip IDs from pinned GitLab KPF annotations and public S3 object listings; no videos."""
import json,subprocess,urllib.parse,pathlib,xml.etree.ElementTree as ET,concurrent.futures,hashlib
R=pathlib.Path(__file__).parent;rev='421841a75577b697c314e952e585aecbb1b99e17';base='https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/tree';sub='annotation/DIVA-phase-2/MEVA/kitware-meva-training'
def get(u): return subprocess.check_output(['curl','-fsS','--retry','1','--max-time','60','--max-filesize','5000000',u])
def listing(page):return json.loads(get(base+'?'+urllib.parse.urlencode(dict(path=sub,ref=rev,recursive='true',per_page=100,page=page))))
ann=[]
for start in range(1,61,5):
 with concurrent.futures.ThreadPoolExecutor(5) as ex:
  rows=list(ex.map(listing,range(start,start+5)))
 for r in rows:ann+=r
 print('pages',start,min(start+4,60),'entries',len(ann),flush=True)
 if any(len(r)<100 for r in rows):break
else:raise RuntimeError('annotation pagination cap')
activity={x['name'].replace('.activities.yml',''):x['id'] for x in ann if x['name'].endswith('.activities.yml')}
ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'};objects=[];token=None
for page in range(8):
 p={'list-type':2,'prefix':'drops-123-r13/','max-keys':1000}
 if token:p['continuation-token']=token
 s=ET.fromstring(get('https://mevadata-public-01.s3.amazonaws.com/?'+urllib.parse.urlencode(p)))
 objects.extend(dict(key=x.findtext('s:Key',namespaces=ns),size=int(x.findtext('s:Size',namespaces=ns)),etag=x.findtext('s:ETag',namespaces=ns).strip('"')) for x in s.findall('s:Contents',ns))
 token=s.findtext('s:NextContinuationToken',namespaces=ns)
 if not token:break
else:raise RuntimeError('S3 pagination cap')
out=[]
for v in objects:
 k=v['key'].rsplit('/',1)[1].replace('.r13.avi','')
 if k in activity: out.append(dict(**v,clip=k,blob=activity[k],date=k.split('.')[0],building=k.split('.')[-2],camera=k.split('.')[-1],split='unassigned-training-eligible'))
print('activity annotations',len(activity),'ground objects',len(objects),'matched',len(out),'cameras',len({x['camera'] for x in out}),'days',len({x['date'] for x in out}),'camera-day groups',len({(x['camera'],x['date']) for x in out}),'bytes',sum(x['size'] for x in out),flush=True)
(R/'full-inventory.json').write_text(json.dumps(dict(revision=rev,annotation_count=len(activity),ground_objects=len(objects),matched=out,unmatched_annotation_ids=sorted(set(activity)-{x['clip'] for x in out})),indent=1)+'\n')
