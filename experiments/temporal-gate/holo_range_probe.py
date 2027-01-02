"""Read HoloAssist TAR headers only, classify publisher split before any media read."""
from __future__ import annotations
import argparse, pathlib,tarfile,zipfile,json,hashlib
from perception_import import RangeZip
URL="https://hl2data.z5.web.core.windows.net/holoassist-data-release/video_compress.tar"
def main():
    p=argparse.ArgumentParser();p.add_argument("splits",type=pathlib.Path);p.add_argument("report",type=pathlib.Path);p.add_argument("--max-headers",type=int,default=12);a=p.parse_args()
    if not 1<=a.max_headers<=32:raise ValueError("header cap")
    splits={}
    with zipfile.ZipFile(a.splits) as z:
        for s in ('train','val','test'):
            names=[n for n in z.namelist() if pathlib.PurePosixPath(n).name==s+'-v1_2.txt']
            if len(names)!=1:raise ValueError("official split missing")
            ids=z.read(names[0]).decode().splitlines()
            splits[s]=set(x.strip() for x in ids if x.strip())
    if any(splits[a]&splits[b] for a,b in (('train','val'),('train','test'),('val','test'))):raise ValueError("split overlap")
    r=RangeZip(url=URL,cap=2_000_000)
    rows=[]
    with tarfile.open(fileobj=r,mode='r:') as z:
        for i,m in enumerate(z):
            parts=pathlib.PurePosixPath(m.name).parts
            matches=[s for s,ids in splits.items() if any(k in ids for k in parts)]
            if len(matches)>1:raise ValueError("split ambiguity")
            rows.append(dict(path=m.name,member_size=m.size,member_data_offset=m.offset_data,header_offset=m.offset,split=matches[0] if matches else "not_classified",is_file=m.isfile()))
            if i+1>=a.max_headers:break
    report=dict(status="metadata_probe_only_no_media_extracted",archive_url=URL,archive_size=r.size,validator=r.validator,range_bytes=r.transferred,split_sha256=hashlib.sha256(a.splits.read_bytes()).hexdigest(),split_counts={s:len(ids) for s,ids in splits.items()},members=rows,license="CDLA-Permissive-2.0",terms="https://cdla.dev/permissive-2-0/")
    a.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
