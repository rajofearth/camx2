# Expanded licensed atomic-event experiment V8b
**Development only; failures preserved.** No reserved test footage or existing app code changed. Pre-scoring protocol unchanged (SHA `c6806fd80bd0a2a935cb1130287fb37cca7c9b819fc643a306d8343bfbd8b98f`). Expanded manifest sealed before fit, SHA `de8f9e0b2ec6a0f4c0b3cf66b9ba4087e69d9a3704a080422b6eae2b8bef1c8c`.

## Data and measured ingest
Ten new ≥30s licensed source recordings (8 official DeepMind Perception Test train clips, 2 NVIDIA PhysicalAI-Human-1M-100K publisher sample clips). Three NVIDIA archive transfers total about 454MB, flower sample 27.868s excluded; two accepted video paths exact publisher checksum, no audio, same vendor grouped together despite distinct collector+scene. NVIDIA samples desk and repair lack the subtask dictionary and have only a constant subtask index; our approximate 1-Hz visual event cores are **not publisher T2 labels**, not human-reviewed GT, and cannot show second-level exactness. Perception source intervals remain publisher human annotations after visually excluding generic Other and two out-of-view drink cases. Same-script/writing and similar drink props grouped conservatively; actor identifiers unavailable for Perception. Absences span the full sampled duration (1 Hz assistant visual review) but brief occurrences might be missed; call them sampled absence diagnostics, not independently confirmed absence. Exact reviews, boundaries, exclusion reasons, attribution and checksums in accompanying manifest.

New source footage totals 366.1585s. 1,375 fixed4 source PTS, 187 windows, 75 new annotated intervals, none unseen and four only one sample. All begin/end PTS/window spans and pooled-vs-prior logits match exactly. Pooled extraction wall sum 256.53s (separate processes, multiple directions, decode and contention, not isolated latency), max pooled RSS 82,804 KiB, max eight buffered frames. Ingest reports include separate CLIP and bridge timings. No new model weights or media committed. 

Expanded total 21 sources, 14 groups, 160 queries (97 positive & 63 sampled absence), 3,242 labeled windows, 1,218 hard pairs. Cloud CPU preparation 8.63s; 14-fold fit/scoring 54.25s.

| Head | Top1/97 | Top3/97 | Merged hits/97 | Event mean IoU | Group macro IoU | Negative candidates/63 |
|---|---:|---:|---:|---:|---:|---:|
| CLIP | 14 | 27 | 12 | .05248 | .09921 | 44 |
| Forward pointwise | 10 | 26 | 21 | .11694 | .11457 | 26 |
| Forward preference | 11 | 24 | 17 | .10060 | .08214 | 30 |
| Reverse pointwise | 13 | 25 | 23 | .12019 | .09733 | 31 |
| Reverse preference | 13 | 31 | 23 | .11642 | .09215 | 28 |

Forward pointwise on newly added cases generates 8/30 negative candidates versus CLIP 27/30, but same original case subset becomes worse (old pointwise 15/33 versus expanded 18/33 negatives; original group macro .17280 vs .14565 recalculated on old cases). New cases are not an independent holdout; their group folds were scored once on this frozen protocol. The expanded data is harder and the prior preference loss still reduced forward localization. No claim of production quality or Marlin parity; no default change. Next compare a pretrained cross-frame vision/text backbone and larger source/group-diverse atomic labels, preserve independent gate. 

Reproduce: `expansion_manifest.py` validates both caches and source checksums; its arguments are base manifest, selective Perception probe, visual review JSON, lab root, output manifest. Run `preference_training.py` with the same sealed protocol and corresponding fixed4/pool directories. Exact output per query and fold provided. 

HoloAssist header-only follow-up: official split counts 1,466 train / 207 validation / 438 test, no overlap. Its 155,285,145,600-byte archive accepted exact ranges with stable ETag. Six TAR member headers parsed using only 9,220 bytes; first sessions are validation/test, so no payload was read. `holo_range_probe.py` and report demonstrate bounded metadata seeking only. Any future media fetch must find classified train-only video member and validate its size, offset, source checksum, duration, and annotations. No HoloAssist media extracted.
