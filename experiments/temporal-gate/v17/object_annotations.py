"""Extract only selected train metadata + action/object labels from CC BY publisher archive.
Streaming top-level decoder avoids materializing all tracking boxes.
"""
import argparse,json,pathlib,zipfile,hashlib

def select(path,ids):
    with zipfile.ZipFile(path) as z:
        text=z.read('all_train.json').decode('utf-8')
    decoder=json.JSONDecoder();p=1;out={};n=len(text)
    while p<n:
        while p<n and text[p] in ' \r\n\t,':p+=1
        if p==n or text[p]=='}':break
        key,p=decoder.raw_decode(text,p)
        while text[p] in ' \t\r\n:':p+=1
        value,p=decoder.raw_decode(text,p)
        if key not in ids:continue
        if value['metadata']['split']!='train':raise ValueError('not train')
        names={obj['id']:obj['label'] for obj in value['object_tracking']}
        events=[]
        for a in value['action_localisation']:
            objs=list(dict.fromkeys(names[i] for i in a['parent_objects'] if i in names and i!=-1))
            # Parent-object list is undirected; don't invent subject/object roles.
            events.append(dict(id=a['id'],label=a['label'],objects=objs,span=[x/1e6 for x in a['timestamps']],frame_ids=a['frame_ids']))
        out[key]=dict(metadata=value['metadata'],events=events)
        if len(out)==len(ids):break
    if len(out)!=len(ids):raise ValueError('missing requested train source')
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('zip',type=pathlib.Path);p.add_argument('plan',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);a=p.parse_args();ids={r['id'] for r in json.load(a.plan.open())['selected']};res=select(a.zip,ids);a.out.write_text(json.dumps(dict(annotation_zip_sha256=hashlib.sha256(a.zip.read_bytes()).hexdigest(),records=res),indent=2)+'\n');print(len(res),'records',sum(len(r['events']) for r in res.values()),'events')
