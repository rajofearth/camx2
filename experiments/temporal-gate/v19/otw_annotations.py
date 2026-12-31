"""Read official annotation stream only, discard actor IDs and box coordinates for CamX2."""
import pathlib,json,subprocess,hashlib,csv,collections
R=pathlib.Path(__file__).parent
rev='f2ee47547450045a3e80af59caac60d8be61017b';expected_size=82693949;expected_git_blob='e2db9265f1294e9f6d71178ccfea374779e2f313'
sources=json.loads((R/'otw-prefix-members.json').read_text());ids={x['member'].rsplit('/',1)[-1].split('.')[0] for x in sources}
actions={'carrying (large)','carrying (small)','closing door','closing trunk','conversation','dismounting bike','entering','exiting','loading vehicle','mounting bike','opening door','opening trunk','pushing cart','riding bike','talking on phone','texting on phone','unloading vehicle','vehicle turning left','vehicle turning right','vehicle u-turn'}
u=f'https://raw.githubusercontent.com/stresearch/otw/{rev}/homes/annotations.csv';p=subprocess.Popen(['curl','-fsS','--max-time','180','--max-filesize',str(expected_size),u],stdout=subprocess.PIPE)
h=hashlib.sha1();h.update(f'blob {expected_size}\0'.encode());size=0;groups={}
for raw in p.stdout:
 h.update(raw);size+=len(raw)
 fields=next(csv.reader([raw.decode('utf8')]))
 if len(fields)!=10 or fields[0] not in ids or fields[3] not in actions:continue
 vid,event,_,label,frame,*rest=fields
 try:i=int(frame)
 except ValueError:continue
 k=(vid,event,label);r=groups.setdefault(k,dict(lo=i,hi=i,labeled=0,total=0));r['lo']=min(r['lo'],i);r['hi']=max(r['hi'],i);r['labeled']+=rest[-1].strip().lower()=='true';r['total']+=1
assert p.wait()==0 and size==expected_size and h.hexdigest()==expected_git_blob,(size,h.hexdigest())
out={id:[] for id in ids}
for (id,_,label),r in groups.items():out[id].append(dict(activity=label,frame_range=[r['lo'],r['hi']],human_labeled_rows=r['labeled'],total_rows=r['total']))
(R/'otw-activities.json').write_text(json.dumps(dict(revision=rev,annotation_git_blob=expected_git_blob,annotation_bytes=size,sources=out,frame_index_origin=0),indent=2)+'\n')
print({k:len(v) for k,v in out.items()})
