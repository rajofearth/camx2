#!/usr/bin/env python3
"""Score human-reviewed event mappings; never infer semantic matches automatically.

Predictions: {"status":"completed","events":[{"match":"hover"|null,
 "start_s":18,"end_s":38,"claim":"exact model text"}]}.
Reviewer assigns match only after inspecting actual returned model text and video.
Quota/error/unrun status is not zero model recall and cannot be scored.
"""
import argparse
import json
import math
from pathlib import Path

def score(truth, prediction):
    if prediction.get("status") != "completed":
        return {"scored":False,"status":prediction.get("status","unknown")}
    duration = float(truth["benchmark_duration_s"])
    gt = {e["id"]:e for e in truth["events"]}
    if not math.isfinite(duration) or duration < 30:
        raise ValueError("30+ second benchmark required")
    if len(gt) != len(truth["events"]):
        raise ValueError("duplicate truth id")
    for e in gt.values():
        if not 0 <= e["start_s"] < e["end_s"] <= duration:
            raise ValueError("invalid reference span")
    by_key, unmatched, invalid, duplicate = {}, [], [], []
    for index, event in enumerate(prediction["events"]):
        key=event.get("match")
        # No auto-fuzzy matching or guessing start/end.
        if key is None or key not in gt:
            unmatched.append(index); continue
        try:
            s,e=float(event["start_s"]),float(event["end_s"])
            if not (math.isfinite(s) and math.isfinite(e) and 0<=s<e<=duration):
                raise ValueError()
        except (ValueError,TypeError,KeyError):
            invalid.append(index); continue
        ref=gt[key]; a,b=ref["start_s"],ref["end_s"]
        i=max(0,min(e,b)-max(s,a)); u=max(e,b)-min(s,a)
        result={"key":key,"prediction_index":index,"iou":i/u,"start_error_s":abs(s-a),"end_error_s":abs(e-b)}
        # Human matching is one-to-one; duplicate labels are separately counted,
        # and only best temporal overlap kept for each annotated phase.
        if key in by_key:
            old=by_key[key]
            if result["iou"]>old["iou"]:
                duplicate.append(old["prediction_index"]);by_key[key]=result
            else: duplicate.append(index)
        else: by_key[key]=result
    matched=list(by_key.values()); n=len(gt)
    return {"scored":True,"ground_truth_events":n,"semantic_matched":len(matched),
            "semantic_recall":len(matched)/n if n else None,
            "temporal_recall_iou_0_3":sum(x["iou"]>=.3 for x in matched)/n if n else None,
            "temporal_recall_iou_0_5":sum(x["iou"]>=.5 for x in matched)/n if n else None,
            "mean_iou_matched_only":sum(x["iou"] for x in matched)/len(matched) if matched else None,
            "mean_absolute_boundary_error_s":sum(x["start_error_s"]+x["end_error_s"] for x in matched)/(2*len(matched)) if matched else None,
            "unmatched_prediction_indices":unmatched,"invalid_span_indices":invalid,
            "duplicate_prediction_indices":duplicate,
            "missing_reference_ids":[x for x in gt if x not in by_key],"matches":matched}

def main():
    p=argparse.ArgumentParser(); p.add_argument("truth",type=Path);p.add_argument("reviewed_predictions",type=Path);a=p.parse_args()
    print(json.dumps(score(json.loads(a.truth.read_text()),json.loads(a.reviewed_predictions.read_text())),indent=2))
if __name__=="__main__":main()
