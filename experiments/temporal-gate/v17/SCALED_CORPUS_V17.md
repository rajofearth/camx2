# V17 staged object-grounded temporal training — checkpoint 5/40

Research only. No production/default change, no app accuracy claim. All new clips are **Perception Test publisher train**, explicitly CC BY 4.0 (DeepMind Technologies Limited 2022; [dataset and licensing](https://github.com/google-deepmind/perception_test#license-and-disclaimer), [NeurIPS paper](https://proceedings.neurips.cc/paper_files/paper/2023/hash/8540fba4abdc7f9f7a7b1cc6cd60e409-Abstract.html)). Dataset attribution retained for adapted labels. Silent visual remux only, no audio, raw videos/images/embeddings/private model weights published. This is a checkpoint, not completion of the 40-source cohort or 100-source-group goal. Actor and actual script identifiers are not exposed: source IDs distinct, no claim of 40 independent actors or scripts. Keep all Perception Test data as one publisher family relative to external development evaluation. V15/V16 challenge untouched in V17.

## Fixed acquisition plan and actual first stage

Official action train annotation ZIP 222,956 bytes, SHA `5b27beaa97df0a1ea258437b179ed17092981a93501a22a572d64dd46fb12575`, 2,135 train sources of which 531 ≥30 seconds. Official all-train annotations ZIP from `https://storage.googleapis.com/dm-perception-test/zip_data/train_annotations.zip` 26,247,728 bytes SHA `9eaa6aad3fabdf4cde4955f333cfddf3b9e6839c5abcb271afa410870f640d78`; selected 40 object-track/action records with 426 publisher event intervals. Object labels attached to action as undirected involved objects; no invented subject/object relations. No test/validation rows.

`plan.json` deterministic max 40 *new* source IDs (exclude prior manifest, cup games, >24MB compressed, fewer than 4 supported action types), diversity selection using inverse label frequency, Jaccard separation, class counts and compressed size tie breaker. Exact compressed bytes 540,035,509; cap 950MB, official archive 28,404,087,974 bytes, exact ETag and Range/CRC checks. Acquisition and extraction stage is ongoing, not all 40 retrieved. First five exact clips `video_4838`, `video_10690`, `video_3835`, `video_6633`, `video_6589`: 321 genuine 2Hz-ish source PTS, observed ingest wall 103.12/84.52/59.14/45.58/46.07s (shared load, not Snapdragon inference), 71,678,192 bytes video range transfer + 26,247,728 bytes annotations. Silent MP4 SHA and source SHA, actual PTS, coverage, review and source interval provenance in checkpoint. Screen content not read. Source review labels sampled approximately 1Hz, not exhaustive scene absence. Five absence prompts per source (contextual plausible alternatives plus broad contrasts); review details retained. Exact video source packets never published.

## Actual learned visual adapter: 5 vs 25 pairs

Pinned baseline CLIP vision/text/tokenizer from existing CamX2 temporal gate. At most five distinct action windows per source with ≥2 genuine PTS and tracked objects, sampled up to four actual frames. Feature is normalized mean and signed second-half minus first-half embedding, normalized concat (1024 dimensions). Ridge target is normalized positive-minus-other-action CLIP text embeddings with 0.7 within-source nonoverlapping publisher temporal contrast and 0.3 sampled-scene absence where reviewed. Nonoverlap label is *weak temporal contrast*, not proof that action is absent across entire recording. λ=2.0 and residual raw/adapted mix 50:50 frozen in script before evaluation, no threshold fitting or shopping. Fit 1024→512 map, compare on sealed V10 external non-Perception pairs exclusively: five groups (HABIT, Human1M, three Wikimedia sources), 10 matched positive/absence known-window query pairs. These are reused external development fixtures, not independent quality gate; source data family differs from V17 training. No heldout scores used to change primary method.

| Newly decoded sources | actual train pairs | sampled-reviewed absence pairs | raw CLIP rank | residual learned rank | raw/mixed mean margin |
|---|---:|---:|---:|---:|---:|
| 1 | 5 | 5 | 7/10 | 5/10 | .016237 / .011566 |
| 5 | 25 | 25 | 7/10 | 8/10 | .016237 / .013787 |

Stage 5 prep 8.294s, ridge fit .243s, peak 282,388KiB; stage 1 prep1.459s fit.156s. Stage5 improves rank by one example but **decreases margin**; tiny external scope, no localization or absence rejection claims. Preplanned cohort sizes are 1 (plumbing), 5 (checkpoint), 10, 20, 40; report all rather than choose best. Whole challenge not accessed. Full independent gate remains unconsumed.

## Larger actual offline teacher (NOT a CamX2 app model)

Publisher explicitly releases TSP train features `https://storage.googleapis.com/dm-perception-test/zip_data/action_localisation_train_video_features.zip`, 85,718,690 bytes SHA `4b52b3be25a236bb0ad2cc19cce1346ead7c67ba11333a3d787d2fa8e676815e`. Exactly 2,135 float32 NPY feature matrices matching train annotations, read `allow_pickle=False`. Paper [supplement](https://openreview.net/attachment?id=HYEGXFnPoq&name=supplementary_material#page=4) states 512D pretrained R(2+1)D-34, every other frame input, effective stride 32 native frames. Verified matrix shape floor(num_frames/32) for retained rows; feature index support 32i…32i+31 (publisher stride-derived, not exact decoded PTS). Only unambiguous publisher-labeled support windows (one annotated class with ≥16 frame overlap, no other class in window); outside or ambiguous frames omitted, not labeled absent. Exclude every planned 40 raw CLIP source and prior manifest. 409 retained ≥30s source IDs, 229 exact unordered action-class-signature proxy groups; 339 train /70 holdout,179/50 signatures, 6,743/1,274 labeled windows and 46 train classes. Fixed hash split groups exact signature; actor/session/script identity unavailable; no claim actor-disjoint. 1,604 shorter sources, 56 previously used/planned CLIP source IDs, 66 with no eligible unambiguous support/shape reject. No V15/V16 challenge access. This is a distinct feature model, not substituted for CLIP.

Equal-shape center, ordered, and shuffled descriptors; weighted 20-pass fixed SGD log-loss, alpha .001, seed2026, inverse sqrt class frequency and source-frequency weighting; equal train split. Heldout top-1 class rank and balanced known class accuracy (1259 of1274 belong to train vocabulary; novel labels counted wrong in whole set). Majority 36/1274, no external benchmark comparison.

| Teacher action classification | Heldout top1 | macro source | balanced known-class | CPU fit |
|---|---:|---:|---:|---:|
| center | 240/1274 (18.84%) |16.69%|11.72%|85.10s|
| ordered |249/1274 (19.54%)|17.43%|12.51%|97.67s|
| shuffled |246/1274 (19.31%)|17.16%|12.24%|86.33s|

Preparation1.325s; peak299,436KiB. Actual scaling of action teacher data, modest 9 additional correct vs center and 3 vs shuffle, **not good enough for reliable teacher distillation**. No model/weight promotion; no arbitrary natural-language localization, presence, or exact PTS performance claim. Preserve all 40 actual clips as distinct from teacher training. The public report includes exact heldout per-window labels and predicted classes, no TSP vectors or learned weights. Optional future teacher distillation requires sufficient teacher reliability and actual frame-bound support matching—do not blindly merge representations.

## Reproduce

Within private lab `CAMX2_GATE_ROOT`, existing pinned CLIP dependencies/models from earlier README. Copy this directory code onto Python path alongside `experiments/temporal-gate`. Prior manifest `habit-expanded-manifest.json`; `verifier-pairs.json` pinned SHA `d2d61c8557c1d5769ac67526b0328457a2503a225ab65e29fbf3e902b38ba918`. Download publisher train annotation archives only, check hashes. `scale_corpus.py` retrieves only exact selected train media members, strips audio, emits two-Hz actual PTS features/contact sheets, deletes each temporary silent MP4 after successful ingest; do not run over existing outputs without reviewing. Copy `review-stage5.json` to private `v17/review.json`; complete later sources with sampled visual review before stage training. 

```sh
export PYTHONPATH=/path/to/experiments/temporal-gate:/path/to/private/deps
export CAMX2_GATE_ROOT=/path/to/private/lab
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python scale_corpus.py ../habit-expanded-manifest.json
python object_annotations.py "$CAMX2_GATE_ROOT/v17/train_annotations.zip" "$CAMX2_GATE_ROOT/v17/plan.json" "$CAMX2_GATE_ROOT/v17/object-annotations.json"
python train_scaled.py "$CAMX2_GATE_ROOT/v17" ../verifier-pairs.json stage5.json --count 5
python train_tsp_teacher.py "$CAMX2_GATE_ROOT/v17" ../habit-expanded-manifest.json tsp-teacher-results.json
python test_scaled_v17.py
```

Five plumbing tests pass. No Docker, ARM runtime, foundation-model fine-tuning, release or user-visible feature claimed. Acquisition still underway at this checkpoint. Need diverse attributable source families, at least 100 actual script/session group clusters with 5 reviewed positive/absence pairs each. Independently test ≥30/30 across ≥10 source groups with at least 3 positive and 3 sampled reviewed absence per group, frozen method before evaluation. No model default change.
