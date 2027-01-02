# Bounded motion-adaptive source-PTS sampling research

This is an opt-in offline experiment, not an app/default change. Parent native ARM64 smoke verified the actual 4Hz sampler and separate prior coverage pilot. Here a bounded one-pass selector reads true source PTS at minimum .25s, keeps nearest observations to integer seconds inside each 2s block and uses up to two extra slots for pixel-motion score, max four selected embeddings per 2s block. Fixed motion floor 2/255 and 50/50 mean/90th percentile RGB-luminance difference, no label/query scores. Camera changes, moving background and lighting are confounders; short subtle actions can be missed. Unlike a synthetic frame counter, selected frames retain source PTS. No time gaps filled. Not a claimed action detector.

Private source acquisition: eight Perception publisher-train video members re-fetched by bounded selective range and all original/derived SHA256 exactly matched. 228,515,403 bytes transferred for restorations (three concurrent capped readers). Additionally three distinct original and explicitly licensed development clips downloaded, separate creators/scene types:
- [Eating black and white rabbit](https://commons.wikimedia.org/wiki/File:Eating_black_and_white_rabbit.webm), Fiver der Hellseher, CC BY-SA 4.0, 86.603s, 9,260,097 original bytes.
- [Derailleur](https://commons.wikimedia.org/wiki/File:Derailleur.ogv), Fanny Schertzer (Inisheer), CC BY 3.0, 90.416667s, 15,558,618 original bytes.
- [Rufous hummingbird feeding in slow motion](https://commons.wikimedia.org/wiki/File:Rufous_hummingbird_feeding_in_slow_motion.webm), HopefullyUsefulContribution, CC BY-SA 4.0, 61.299s playback, 30,775,243 original bytes.
Official file pages rechecked, source URL/hash, silent remux hash, credit/license and exact label provenance frozen in manifest before new model scores. Full-duration actual 1Hz source PTS contact sheets manually reviewed, approx ±1s boundaries; three positive queries and three visual sampled negatives each. These are not consensus benchmark ground truth or dense absence proof. All 11 sources/eight groups are development-only, Perception actor/session groups provisional (unavailable publisher metadata), Commons groups independent by original creator. Both reserved independent test candidates remain fully untouched. No footage/audio, thumbnails, vectors or model weights in Git.

## Evaluation
Sealed `adaptive-development-manifest.json` SHA256 75c2727bd77da56b62843a85c62c5ed90ee667979e24c4bd063f6cd57d2c8068. Track source-time coverage, frames selected, index bytes, CPU wall/peak RSS. Offline paired dense pass reuses dense vectors only for selection coverage (not adaptive runtime or semantic evaluation). Standalone adaptive on video_11430 produced exact selected PTS, but quantized CLIP max element difference .1053772 compared with paired vectors, due to batch composition. Thus independently encode actual adaptive batches for all semantic scoring. The evaluator requires exact selected PTS parity between paired and actual. Three modes fixed1, fixed4 and adaptive on same sources, group-held-out CV on same groups/threshold procedure and ordered/center/shuffle/V2/cosine. No independent test, no selection for production.

Reproduce using the private lab root and pinned model/deps from previous README. Restore exact verified silent hashes, no soundtrack. From this directory:
```sh
mkdir -p "$CAMX2_GATE_ROOT"/indices/{fixed1,fixed4,adaptive,actual-adaptive} "$CAMX2_GATE_ROOT"/metrics
for name in video_10993.mp4 video_2564.mp4 video_874.mp4 video_3501.mp4 video_11430.mp4 video_5461.mp4 video_8969.mp4 video_6677.mp4 rabbit.webm derailleur.ogv hummingbird.webm; do
 python adaptive_sampling.py "$CAMX2_GATE_ROOT/silent/$name" "$CAMX2_GATE_ROOT/indices/fixed1/$name.npz" "$CAMX2_GATE_ROOT/metrics/$name.fixed1.json" --mode fixed1
 python adaptive_batch.py "$CAMX2_GATE_ROOT/silent/$name" "$CAMX2_GATE_ROOT/indices/fixed4/$name.npz" "$CAMX2_GATE_ROOT/indices/adaptive/$name.npz" "$CAMX2_GATE_ROOT/metrics/$name.paired.json"
 python adaptive_sampling.py "$CAMX2_GATE_ROOT/silent/$name" "$CAMX2_GATE_ROOT/indices/actual-adaptive/$name.npz" "$CAMX2_GATE_ROOT/metrics/$name.standalone-adaptive.json" --mode adaptive
done
python adaptive_evaluate.py adaptive-development-manifest.json "$CAMX2_GATE_ROOT/indices" "$CAMX2_GATE_ROOT/adaptive-evaluation.json"
python -m unittest discover -p 'test_*.py'
```

Standalone adaptive runtime: `adaptive_sampling.py --mode adaptive` with separate output/report. Compare per-source actual PTS set against paired selection; floating point embedding arithmetic may differ with batch composition. Do not infer speedup from paired dense pass. Original main/v2 worktrees untouched.

## Completed measured result (11 source videos, 8 groups)

The exact independent standalone adaptive embeddings (not paired dense subset reuse) were used for semantic CV. All 1,008 selected PTS match paired scan exactly. Quantized float16 embedding differences: cosine min .9464 and median .9870, max component difference .12344; pairing is **not** valid semantic score reuse. 23 unit/regression tests passed. Full per-query candidate spans, scores and per-source measured ingest details in adjacent JSON (minified for distribution; no media/vectors).

| Sampling grid | Embeddings | Zero observations in interval | Fewer than two observations |
|---|---:|---:|---:|
| Fixed 1Hz | 504 | 8/89 | 39/89 |
| Fixed 4Hz | 1889 | 0/89 | 0/89 |
| Motion adaptive | 1008 | 2/89 | 14/89 |
| Equal per-block budget uniform on dense PTS (coverage only) | 1008 | 0/89 | 13/89 |

Motion adaptive uses 46.64% fewer embeddings than fixed4 but is inferior to uniform coverage at equal per-block budget. Uniform comparator retains adaptive **count allocation**, distributes those same counts evenly on the dense source grid; no embeddings scored for uniform. This isolates within-block motion choice, not a standalone optimal uniform cadence. The result rejects the motion heuristic as preferred default.

Group-held-out CV, fixed seed and hyperparameters, 53 positive query cases (89 event intervals), 33 manually sampled obvious negative cases. Each row reports positive hits at event IoU≥.30 / negative queries with candidate / mean best event IoU. Note source-diverse but still small development corpus, not independent test; Perception actor IDs remain unknown and Commons manual labels not consensus.

| Head | Fixed 1Hz | Fixed 4Hz | Actual standalone adaptive |
|---|---:|---:|---:|
| V4 ordered | 4 / 5 / .03368 | 7 / 7 / .06241 | 5 / 8 / .04983 |
| Center | 3 / 5 / .02761 | 4 / 5 / .05236 | 5 / 7 / .04987 |
| Shuffled | 4 / 4 / .05003 | 6 / 6 / .05875 | 9 / 7 / .05290 |
| V2 | 4 / 6 / .03337 | 5 / 9 / .04430 | 6 / 6 / .05149 |
| Cosine | 7 / 6 / .06861 | 7 / 9 / .06531 | 7 / 7 / .05943 |

Ordered on fixed4 improves development hit count vs same 1Hz head, but has more negative candidates and still loses to cosine on fixed4 macro-group IoU (.14048 vs .18812). Adaptive shuffled beats adaptive ordered hit count, and highest macro-group IoU is still fixed1 cosine (.20199). Nothing close to predeclared .50 test gate. No semantic or model promotion; candidate-only results, abstention still necessary. CV fit wall seconds 4.264/14.413/10.458 by grid respectively (text loading excluded).

Actual standalone adaptive wall 478.17s total across 501.66s source; six of eleven clips below clip duration, five above. Shared cloud contended, separate pass fixed1 305.06s, paired dense 538.52s (paired pass includes motion selection and dense embeddings); do not interpret as controlled speed comparison. Actual standalone adaptive peak process RSS max 213020KiB (~208MiB), maximum selected gap 1.351s, indices 974646 bytes vs fixed4 1814117 bytes. Source-time coverage gain is not semantic accuracy.

Next action: retain fixed4 time-range/short-video candidate sampling opt-in for observability. For long-video budget use evenly distributed coverage plus explicit user time-range and motion candidates, not motion-only prioritization. Obtain more diverse licensed labeled video rather than tune thresholds; train video-specific spatiotemporal representation instead of frozen single-frame CLIP residual alone. Prefer source/session-disjoint action classification and segment retrieval with matched negatives, calibrated presence and temporal intervals, and actual source PTS. Keep independent reserved test untouched until development protocol frozen. 
