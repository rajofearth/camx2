"""Bounded CC BY Perception Test ingestion; research only, no training side effects."""
from __future__ import annotations
import argparse, hashlib, io, json, pathlib, re, subprocess, tempfile, zipfile

TRAIN = "https://storage.googleapis.com/dm-perception-test/zip_data/train_videos.zip"
CAP=2_000_000_000
MAX_MEMBER=160_000_000
class RangeZip(io.RawIOBase):
    """Seekable HTTP range reader, refuses full body responses and caps total bytes."""
    def __init__(self,url=TRAIN,cap=CAP):
        self.url=url;self.cap=cap;self.transferred=0;self.pos=0
        self.size=None;self.validator=None
        self._request(0,0)
    def _request(self,start,end):
        count=end-start+1
        if count<=0 or self.transferred+count>self.cap:raise ValueError("transfer budget exceeded")
        with tempfile.TemporaryDirectory() as d:
            header=pathlib.Path(d)/"headers";body=pathlib.Path(d)/"body"
            args=["curl","-fsS","--max-time","120","--max-filesize",str(count),
                  "-H",f"Range: bytes={start}-{end}","-D",str(header),"-o",str(body)]
            if self.validator:args += ["-H",f"If-Match: {self.validator}"]
            subprocess.run(args+[self.url],check=True)
            h=header.read_text();ranges=re.findall(r"(?im)^content-range:\s*bytes (\d+)-(\d+)/(\d+)",h)
            tags=re.findall(r"(?im)^etag:\s*([^\r\n]+)",h)
            if not ranges or not tags or tuple(map(int,ranges[-1][:2]))!=(start,end):raise ValueError("no exact range")
            size=int(ranges[-1][2]);tag=tags[-1].strip()
            if not re.search(r"(?im)^HTTP/\S+ 206\b",h) or (self.size is not None and (size!=self.size or tag!=self.validator)):raise ValueError("archive changed or range refused")
            data=body.read_bytes()
            if len(data)!=count:raise ValueError("short response")
            self.size=size;self.validator=tag;self.transferred+=len(data);return data
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        if whence==1:offset+=self.pos
        elif whence==2:offset+=self.size
        elif whence!=0:raise ValueError("invalid seek")
        if offset<0:raise ValueError("negative seek")
        self.pos=offset;return offset
    def read(self,n=-1):
        if self.pos>=self.size:return b""
        n=self.size-self.pos if n is None or n<0 else min(n,self.size-self.pos)
        if not n:return b""
        out=self._request(self.pos,self.pos+n-1);self.pos+=n;return out
def load_annotations(path):
    with zipfile.ZipFile(path) as z:
        names=[n for n in z.namelist() if n.endswith(".json")]
        if len(names)!=1:raise ValueError("expected one annotation file")
        return json.loads(z.read(names[0]))
def source_labels(record):
    m=record["metadata"];
    if not re.fullmatch(r"video_[0-9]+",m["video_id"]):raise ValueError("unsafe video id")
    duration=m["num_frames"]/m["frame_rate"]
    if m["split"]!="train" or duration<30:raise ValueError("not eligible training source")
    by={}
    for a in record["action_localisation"]:
        lo,hi=(float(x)/1_000_000 for x in a["timestamps"])
        if not 0<=lo<hi<=duration+0.25:raise ValueError("invalid action timestamps")
        # Frame timestamps may differ slightly from average frame rate for VFR.
        by.setdefault(a["label"],[]).append([lo,hi])
    return {"id":m["video_id"],"publisher_split":m["split"],"nominal_duration":duration,
            "queries":[{"text":k,"intervals":sorted(v)} for k,v in sorted(by.items())],
            "negative_review":"not reviewed: missing annotation is not absence"}
def selected_member(z,id):
    matches=[i for i in z.infolist() if pathlib.PurePosixPath(i.filename).name==id+".mp4"]
    if len(matches)!=1:raise ValueError("missing/duplicate video member")
    i=matches[0]
    if i.file_size>MAX_MEMBER or i.compress_size>MAX_MEMBER:raise ValueError("member exceeds cap")
    return i
def main():
    p=argparse.ArgumentParser();p.add_argument("annotations",type=pathlib.Path);p.add_argument("--sample-zip",type=pathlib.Path);p.add_argument("--probe-train",action="store_true");p.add_argument("--extract-train",type=pathlib.Path);p.add_argument("--out",type=pathlib.Path,required=True);p.add_argument("--id",action="append",default=[]);a=p.parse_args()
    d=load_annotations(a.annotations)
    selection=[source_labels(d[i]) for i in a.id]
    if len(selection)>12 or len(a.id)!=len(set(a.id)):raise ValueError("too many/duplicate sources")
    report={"status":"loader_only_no_train","source":"https://github.com/google-deepmind/perception_test","license":"CC BY 4.0","split_counts":{s:sum(v["metadata"]["split"]==s for v in d.values()) for s in ("train","valid","test")},"selected":selection}
    if a.sample_zip:
        with zipfile.ZipFile(a.sample_zip) as z:
            for s in selection:
                i=selected_member(z,s["id"]);data=z.read(i);s["sample_member_sha256"]=hashlib.sha256(data).hexdigest();s["sample_member_size"]=len(data)
    if a.probe_train or a.extract_train:
        remote=RangeZip(cap=800_000_000 if a.extract_train else 200_000_000)
        with zipfile.ZipFile(remote) as z:
            report["train_zip_size"]=remote.size;report["train_zip_member_count"]=len(z.infolist())
            for s in (selection if a.extract_train else selection[:1]):
                i=selected_member(z,s["id"]);data=z.read(i);s["train_member_sha256"]=hashlib.sha256(data).hexdigest();s["train_member_size"]=len(data)
                if s.get("sample_member_sha256") and s["sample_member_sha256"]!=s["train_member_sha256"]:raise ValueError("sample/train member mismatch")
                if a.extract_train:
                    a.extract_train.mkdir(parents=True,exist_ok=True)
                    with tempfile.TemporaryDirectory() as d:
                        inp=pathlib.Path(d)/"original.mp4";inp.write_bytes(data)
                        out=a.extract_train/(s["id"]+".mp4")
                        subprocess.run(["ffmpeg","-v","error","-n","-i",str(inp),"-map","0:v:0","-c:v","copy","-an",str(out)],check=True)
                        s["indexed_sha256"]=hashlib.sha256(out.read_bytes()).hexdigest()
        report["train_range_bytes"]=remote.transferred
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
