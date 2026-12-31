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
