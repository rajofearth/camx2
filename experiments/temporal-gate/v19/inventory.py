import pathlib,subprocess,urllib.parse,json,concurrent.futures,xml.etree.ElementTree as ET
root=pathlib.Path(__file__).parent
rev='421841a75577b697c314e952e585aecbb1b99e17'
base='https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo'
sub='annotation/DIVA-phase-2/MEVA/kitware-meva-training/'
hours=['2018-03-05/13','2018-03-07/10','2018-03-09/10','2018-03-11/11','2018-03-12/10','2018-03-14/10']
def get(url):
 return subprocess.check_output(['curl','-fsS','--retry','1','--max-time','45','--max-filesize','5000000',url])
def hour(h):
 a=json.loads(get(base+'/repository/tree?'+urllib.parse.urlencode(dict(path=sub+h,ref=rev,per_page=100))))
 s=ET.fromstring(get('https://mevadata-public-01.s3.amazonaws.com/?'+urllib.parse.urlencode({'list-type':2,'prefix':'drops-123-r13/'+h+'/','max-keys':1000})))
 ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
 b=[dict(key=x.findtext('s:Key',namespaces=ns),size=int(x.findtext('s:Size',namespaces=ns)),etag=x.findtext('s:ETag',namespaces=ns).strip('"')) for x in s.findall('s:Contents',ns)]
 return dict(hour=h,annotations=a,video_objects=b)
out=[]
with concurrent.futures.ThreadPoolExecutor(4) as ex:
 for h,f in zip(hours,[ex.submit(hour,h) for h in hours]):
  try:
   r=f.result();out.append(r);print(h,'annotations',len(r['annotations']),'objects',len(r['video_objects']),[(x['name'],x['type']) for x in r['annotations'][:5]],flush=True)
  except Exception as e: print(h,'unavailable',type(e).__name__,flush=True)
(root/'inventory.json').write_text(json.dumps(dict(revision=rev,records=out),indent=2)+'\n')
