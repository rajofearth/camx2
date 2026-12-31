# Perception Test corpus feasibility / V4 diagnostic (development only)

No production integration, no default changes, no model promotion. Publisher [Perception Test](https://github.com/google-deepmind/perception_test), [paper](https://proceedings.neurips.cc/paper_files/paper/2023/hash/8540fba4abdc7f9f7a7b1cc6cd60e409-Abstract.html), dataset materials CC BY 4.0; code Apache 2.0. Action annotations are publisher labels; not independently exhaustive event truth. Visual-only silent remux, no soundtrack playback or media published. Both reserved Commons independent test candidates remain untouched.

## Bounded selective acquisition

Official sample archive 225,370,639 bytes, SHA256 `68e5cca8c3064859f273ec7a52c15d5eb4a337032d12e6d2f379079825a72537`; sample annotation ZIP 2,305,618 bytes, SHA256 `2d919a4b7154bf66a71ea3964be4b413c1995e6c90de54d3da9422f3ebfdfaea`; action localisation train annotation ZIP 222,956 bytes, SHA256 `5b27beaa97df0a1ea258437b179ed17092981a93501a22a572d64dd46fb12575`. Sample metadata: 4 train, 4 valid, 0 test; only train clips extracted/indexed. All 4 sample train clips are a shared hot drink script; never split them across folds. One exact train member `video_10993` matched sample SHA256, proving exact selective access to 2,184-member, 28,404,087,974-byte official train ZIP. 91,630,726 bytes for probe, 74,622,492 bytes for four additional members, plus initial 1,024-byte suffix probe. Total dataset transfer 394,153,455 bytes, well below 2GB. Exact HTTP 206/Content-Range and ETag checked each request, bounded member size and transfer; ZIP CRC checked by ZipFile. No TSP features used.

Additional train clips each ≥30s: 11430 clapping/paper folding; 5461 seated appliance handling; 8969 paper writing/showing; 6677 orange juggling and paper tearing. Visual settings and script differ; metadata does not expose actor/session IDs, so **five provisional script groups**, not proven actor-disjoint or independent benchmark. Source and silent hashes disjoint. Negatives are manually reviewed 1Hz contact sheet scene-level obvious absences (three per clip), not inferred from missing publisher labels and not dense absence proof. Source 8969 final subsecond working-on-computer annotation not independently visually confirmed. All publisher intervals retained, repeated same-class intervals preserved separately. No independent heldout from this corpus.

## Real pinned CLIP / PTS

Eight silent clips: 33.707/31.754/35.059/34.956/32.100/31.754/33.749/30.264s. Actual single-CPU ingest wall seconds respectively 29.048/11.957/4.788/14.465/6.850/8.822/16.823/14.487. These exclude transfer, include model load and source decode; shared CPU, no performance claims on ARM. 264 actual source PTS samples (all matched decoded frame timestamps), pinned quantized CLIP vision/text/tokenizer SHA as README. Microsecond action annotation converted to seconds, endpoint compared to decoded source frames; max discrepancy 0.000507s. 78 positive intervals, 8 have zero actual 1Hz samples, 39 have <2. V4 grouping requires 2 samples, placing a substantial sampling-resolution limit on short action localization. No filling missing evidence.

## Measured ablation

Train-only first four (one script; no independent score): ordered 17/26 positive query hits IoU≥.30, .4663 mean best event IoU; center 13/26 .3526; shuffled 15/26 .5001. Each 2/12 absent candidate errors. Training objective decrease only demonstrates optimization.

Five provisional script groups, held-group-out development CV; identical train fold, fixed hyperparameters/seed, no selection based on independent test. Center-only repeats the center vector and zero signed delta (equal parameter shape); shuffled preserves center, swaps before/after on seeded 50% windows and reverses signed delta. Cosine threshold is train-fold-calibrated. All results candidate-only. 

| Method | Positive hits IoU≥.30 | Absent candidates | Event mean IoU | Macro group IoU |
|---|---:|---:|---:|---:|
| Ordered | 2/44 | 4/24 | .0407 | .0677 |
| Center only | 2/44 | 3/24 | .0445 | .0682 |
| Shuffled | 4/44 | 3/24 | .0536 | .0866 |
| V2 | 5/44 | 4/24 | .0848 | .0627 |
| Cosine | 3/44 | 14/24 | .0634 | .0920 |

CV fits 1.714s; 17 tests passed. Ordered fails; not evidence of useful temporal generalization. No checkpoint promoted. Even macro-group baseline far below production gate.

## Reproduce (private lab; no media redistribution)

Use prior pinned encoder, Python 3.12 dependencies from README (this run NumPy 2.6.0 / scikit-learn 1.10.0). Fetch official sample, sample annotations, action localisation train annotation zips documented by publisher into a private root; verify SHA. Commands from this directory:
```sh
python perception_import.py "$CAMX2_GATE_ROOT/sample_annotations.zip" --sample-zip "$CAMX2_GATE_ROOT/sample_videos.zip" --probe-train --id video_10993 --id video_2564 --id video_874 --id video_3501 --out "$CAMX2_GATE_ROOT/probe.json"
python perception_import.py "$CAMX2_GATE_ROOT/train_actions.zip" --extract-train "$CAMX2_GATE_ROOT/silent" --id video_11430 --id video_5461 --id video_8969 --id video_6677 --out "$CAMX2_GATE_ROOT/extra-probe.json"
# From sample zip only extract the four named train member MP4s to a private
# temporary directory, verify originals, ffmpeg -map 0:v:0 -c:v copy -an
# remux to silent/video_ID.mp4, then delete originals.
for id in 10993 2564 874 3501 11430 5461 8969 6677; do
  python temporal_gate.py ingest "$CAMX2_GATE_ROOT/silent/video_$id.mp4" "$CAMX2_GATE_ROOT/indices/video_$id.mp4.npz"
done
python perception_ablation.py "$CAMX2_GATE_ROOT" "$CAMX2_GATE_ROOT/ablation.json"
python perception_manifest.py "$CAMX2_GATE_ROOT" perception-extra-reviews.json "$CAMX2_GATE_ROOT/development-manifest.json"
python perception_group_cv.py "$CAMX2_GATE_ROOT/development-manifest.json" "$CAMX2_GATE_ROOT/indices" "$CAMX2_GATE_ROOT/group-cv.json"
python -m unittest discover -p 'test_*.py'
```
Published manifests include hash checks and explicit uncertainty, all exact per-query candidates and scores in result JSON, no clips, frames, embeddings or model weights. `perception_import.py --extract-train` is a reusable bounded retrieval interface (experiment used identical RangeZip and manual silent remux). Never use validation or test members for development. Need independently diverse licensed sources, source/uploader/session grouping, denser or adaptive actual-PTS sampling (4Hz action segments, compare same exact labels at 1Hz), and harder verified negative queries. Correct V4 final gate: 10 untouched groups need average ≥3 positive and ≥3 absent queries each to meet ≥30/30; no test access until development gates fixed. Report uncertainty and candidate status, not production accuracy.
