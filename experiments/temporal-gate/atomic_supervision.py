"""Teacher-agnostic source-time annotation contract. Model predictions require review."""
from __future__ import annotations
import math
import re
from collections import defaultdict
SHA=re.compile(r"^[0-9a-f]{64}$")
ALLOWED_REVIEW={"publisher_human", "visual_review", "human_review"}
def normalize_source(record):
    required=("source_sha256","indexed_sha256","file","group","publisher_split","duration_s","attribution","license","annotation_origin","events","absent_queries")
    if any(k not in record for k in required): raise ValueError("missing provenance")
    for k in ("source_sha256","indexed_sha256"):
        if not isinstance(record[k],str) or not SHA.fullmatch(record[k]):raise ValueError("invalid digest")
    if record["publisher_split"]!="train" or not record["group"] or not record["attribution"] or not record["license"]:raise ValueError("training scope or rights missing")
    duration=float(record["duration_s"])
    if not math.isfinite(duration) or duration<30:raise ValueError("invalid/short source")
    if record["annotation_origin"]=="model":
        teacher=record.get("teacher",{})
        if not all(teacher.get(k) for k in ("model_id","revision","license")):raise ValueError("missing teacher attribution")
    if record["annotation_origin"] not in ("model","publisher","visual_review"):raise ValueError("annotation provenance")
    by=defaultdict(list);reviewed_absent=set()
    def query(label):
        if not isinstance(label,str) or not label.strip() or len(label)>250:raise ValueError("invalid atomic query")
        return label.strip()
    for e in record["events"]:
        if e.get("review") not in ALLOWED_REVIEW:raise ValueError("unreviewed event")
        if record["annotation_origin"]=="model" and e["review"]=="publisher_human":raise ValueError("teacher output requires specific review")
        label=query(e["text"]);lo,hi=float(e["start_s"]),float(e["end_s"])
        if not math.isfinite(lo) or not math.isfinite(hi) or not 0<=lo<hi<=duration:raise ValueError("span outside original PTS bounds")
        by[label].append([lo,hi])
    for item in record["absent_queries"]:
        if item.get("review") not in ("visual_review","human_review") or item.get("scope")!="whole_source":raise ValueError("absence requires whole-source review")
        label=query(item["text"])
        if label in by or label in reviewed_absent:raise ValueError("contradictory or duplicate absence")
        reviewed_absent.add(label)
    for label, spans in by.items():
        spans.sort()
        if len({tuple(x) for x in spans})!=len(spans):raise ValueError("duplicated atomic claim")
    return {k:record[k] for k in required if k not in ("events","absent_queries")}|{"queries":[dict(text=t,intervals=v) for t,v in sorted(by.items())]+[dict(text=t,intervals=[]) for t in sorted(reviewed_absent)]}
def teacher_candidate(query,start,end):
    """Convert any teacher's output into explicitly unreviewed candidate, never train as-is."""
    return dict(text=query,start_s=start,end_s=end,review="pending_visual_review")
def marlin_candidates(caption_result,find_results,chunk_start_s,chunk_end_s,source_duration_s):
    """Adapt publisher's typed caption/find outputs, with explicit chunk-to-source arithmetic.
    A missing or malformed find prediction supplies no negative training label.
    """
    start,end,duration=map(float,(chunk_start_s,chunk_end_s,source_duration_s))
    if not all(map(math.isfinite,(start,end,duration))) or not 0<=start<end<=duration:raise ValueError("invalid source chunk")
    def convert(label,local_start,local_end):
        lo,hi=map(float,(local_start,local_end))
        if not math.isfinite(lo) or not math.isfinite(hi) or not 0<=lo<hi<=end-start:raise ValueError("invalid teacher chunk span")
        return teacher_candidate(label,start+lo,start+hi)
    events=[]
    for e in caption_result.get("events",[]):
        events.append(convert(e["description"],e["start"],e["end"]))
    for query,result in find_results.items():
        span=result.get("span")
        if result.get("format_ok") is not True or span is None:continue
        if len(span)!=2:raise ValueError("invalid teacher span")
        events.append(convert(query,*span))
    return events
