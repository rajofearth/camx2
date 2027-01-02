# V27: full frozen fit cohort, actual optimization, and failure diagnosis

**Exploratory only. Held seal remains intact; do not promote or claim independent recognition accuracy.** All 96 original fit sources completed, including the final 20 since the 76-source evidence report. Neither provider labels nor correlated temporal anchors are independent events.

## Verified corpus and optimization

- 96/96 distinct fit source hashes, 46 camera/day groups, 12 camera IDs; 864,278 decoded native frame records, 108,034 matched actual PTS, 28,511 valid anchors (28,739 grid positions; 99.21% valid). 5,534 provider event intervals across all labels. Source bytes 13,430,100,500; compressed anonymous cache bytes 514,756,888. No retained raw imagery, no paid compute, no user device.
- Batches 14–16 completed 8/8, 8/8, 4/4 with zero failures, elapsed 1055.79, 1102.35 and 658.56 s including transfer and source checks. All 35 new sources since 61 added 315,093 decoded records. All 96 anonymous caches checkpointed privately.
- Exact freeze SHA256 `0a9d68051af1e85dd37a01f9bff87181da5c55d22d0feed580c82cb5a90a88d2`, includes exact fit-only source/cache hashes, protocol and encoder manifest, reviewed negative deficit and fixed optimizer schedule.
- Actual full fit: 8 epochs, 768 optimizer steps, 26,271 trainable temporal parameters. Mean fit loss 2.41893 → 1.76021, 97.921 s CPU optimizer wall, peak RSS 1,072,268 KiB. Exact private state_dict 114,862 B SHA `e9d4d470743b0bdbc57ffa038dfe864dda39c2e77251c9a0d8398f9880b0a1f3`; not published with source. No claim that reduced loss equals improved independent recognition.

| Class | Observed positive intervals | Positive groups | Positive anchors | Eligible |
|---|---:|---:|---:|---|
| closes vehicle door | 31 | 10 | 60 | No |
| enters structure | 390 | 26 | 703 | Yes |
| enters vehicle | 16 | 6 | 85 | No |
| opens vehicle door | 35 | 10 | 87 | No |
| conversation | 587 | 30 | 5428 | Yes |
| vehicle turns right | 49 | 11 | 188 | No |

Reviewed negative coverage remains **19 distinct reviewed sampled-context intervals in 10 groups**, yielding 95 correlated anchors/class. It does not satisfy 50 independent event-level contrasts. The held metadata has only 29 positive clip-class pairs across two selected classes, and their actual observable coverage is unknown. No held video acquired. Preserve this split for future stronger checkpoints.

## Exact studied-fit localization result

Strict weight reload succeeded; all 96 fit sequences produced finite outputs and 192 clip/class scoring queries. 26 synthetic/unit tests passed, covering source freeze rejection, exact timestamp/cache tests, NMS, one-to-one matching, observed/censored truth, false alarm duration and group-bootstrap primitive. Evaluation code SHA `92c4aa1914cdf4008d840469bbf7c1641bbd77cecd3f7988cc4f7c8e2bfed80d`, primitives SHA `03710aaf573d7c05100b8b579406dc93c6a0462a5759fc32dbb3e0592dfb3a15`.

Frozen scoring on already studied fit data: 24/101 positive clip/class pairs achieve top IoU≥.5, 3,232 retained candidates. Provider label AP50 .1157, recall .3327; 325 one-to-one matches across 977 observed target intervals. Cached forward across 96 sequences took 7.877 s (not cold decode/encoder wall); 0 observed reviewed false-alarm seconds in 182.4 seconds/class is an **in-sample** result, not external false-alarm evidence. A trivial scoring threshold should not be tuned on held.

## What limits localization

| Diagnostic on same frozen fit weights | Entry | Conversation |
|---|---:|---:|
| Positive anchors >=.5 | 260/703 (37.0%) | 5324/5428 (98.1%) |
| Mean positive-anchor BCE | 1.3907 | .1016 |
| Mean reviewed-negative-anchor BCE | .0249 | .1398 |
| Mean weak-negative BCE (not certified negatives) | .1221 | .7170 |
| Median provider event duration | 2.03 s | 12.37 s |
| Median observed anchor rows/event | 2 | 13 |
| Positive queries with no candidate | 25/45 | 0/56 |
| Any raw fixed-threshold candidate IoU≥.5 (oracle, not model output) | 13/45 | 51/56 |
| Any retained NMS candidate IoU≥.5 (oracle) | 13/45 | 49/56 |
| Actual top IoU≥.5 | 3/45 | 21/56 |
| Median first matching raw rank (among queries with any raw match) | 2 | 2 |
| p90 first matching raw rank | 7.2 | 33 |
| Median score margin top vs first matching NMS candidate | .0059 | .00038 |
| Median top start / end absolute error vs best-overlap provider event, among queries with candidates | 1.97/2.80 s | 5.57/6.57 s |

Entry suffers from lower positive support (703 vs 5,428 positive anchors), a two-anchor median event and positive classification suppression. Duration magnitude is approximately correct for the entry queries with predictions (median top span 2.24 s vs best-overlap truth 2.20 s), but placement misses and low confidence dominate. Conversation has very high positive scores yet poor ranking: 51/56 queries have a raw matching candidate, only 21/56 top matches. Median score difference to the first matching retained candidate is nearly zero; raw matching rank p90 is 33. Event durations vary widely (p90 71.49 s), while top predicted spans tend to be narrower (p90 24.24 s among candidates). Unknown/unannotated anchors are not negatives: conversation scores exceed .5 at 13,017/15,187 unknown anchors and 2,526/7,801 weak-negative anchors; this supports a calibration concern, not measured false-positive rate. Actual grid validity is high; rare source observations are not the main explanation. Two common causes are weak positive confidence for brief events and an uncalibrated ranking objective for long events.

Full numeric diagnostics, exact hashes and aggregate evidence are in `fit-96-report.json`; no individual identity or retained raw event imagery.

## Next two experiments, fit-only

1. **Review and balance the negative context.** Freeze a development split from the original fit cohort by whole camera/day plus source/scenario period, purposefully disjoint recording/camera groups where feasible. Before any new fitting, preselect additional class-specific hard-negative contexts from eligible fit-only footage, minimum 31 genuinely distinct reviewed intervals/class (goal ≥50 total). Review actual observed context blind to scores for test subset; keep interval, group, source hash and rubric only; distinguish unknown/weak labels from reviewed absence. Refuse ambiguity and duplicated synchronized views. Compare current objective to class/event-balanced focal classification (normalize positive contribution per event; controlled strong negative sampling). Measure grouped development candidate recall, top IoU50, reviewed absence time and event false alarms under same fixed candidate rule; no held changes.

2. **Rank localization quality, not merely action presence.** On the same frozen anonymous encoder and development split, implement a lightweight IoU-quality score with target from predicted/ground-truth temporal overlap, explicit onset/end supervision, and quality-balanced ranking loss (compare against unmodified current head and a simple contiguous-presence + boundary baseline). Use one-to-one event AP, short/long duration strata, raw candidate oracle-to-top gap, candidate counts and identical event-group bootstrap. If brief-entry recall remains deficient, evaluate separately preregistered half-second cache anchors (2 Hz) on the same eligible source subset with actual PTS, measure feature/compute overhead; do not conflate this change with rank head improvement. Use no new held data; only freeze a stronger checkpoint for held review after development metrics justify consuming the sealed test.

No held evaluation recommended for this checkpoint. It is weak even on studied data, and independent event-level negatives are still insufficient.
