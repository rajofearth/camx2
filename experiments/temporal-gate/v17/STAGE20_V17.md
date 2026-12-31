# V17 checkpoint 20/40: actual staged training failed to improve transfer

Continues [V17 plan](SCALED_CORPUS_V17.md), exact same frozen λ=2 and residual .5 weighting, prior experimental branch only. All 20 clips publisher CC-BY train sources, distinct IDs but no proven actor/session independence. Exact sampled visual reviews and provenance published in `ingest-stage20.json` / `review-stage20.json`. No media or weights. 248,481,918 bytes bounded video archive range transfer. 1,316 actual source PTS over 672.967s video; sum of per-source ingest wall time854.093s. 206 publisher action intervals, 8 have no sampled PTS. No invented frames. No test/validation/challenge source touched. All 20 new sources manually reviewed through actual ~1 Hz contact sheets, five sampled scene absences authored per source (not exhaustive verified absence). Four or fewer distinct positive intervals from some clips, 92 usable paired events instead of nominal100.

| Stage | Actual source clips | Actual paired events | Cross-dataset known-window correct (raw/learned) | Mean score margin (raw/learned) |
|---|---:|---:|---:|---:|
| 1 |1|5|7/10,5/10|.016237/.011566|
|5|5|25|7/10,8/10|.016237/.013787|
|10|10|48|7/10,7/10|.016237/.012021|
|20|20|92|7/10,7/10|.016237/.012579|

All train pairs include a sampled visually reviewed absence and same-source nonoverlapping publisher action (weak temporal contrast). Stage20 includes87 unique grounded action phrases. Embed prep65.925s, fit.712s, peak282,232 KiB; stage10 prep16.539s, fit.294s. The tiny stage5 +1 ranking gain did not persist. No threshold tuning.

## Full-video localization (predeclared stages20 and40)

`localize_scaled.py` freezes V9's multi-scale proposal geometry, scores raw and residual learned embeddings over every proposal on exact indexed PTS, keeps single-sample raw fallback. Candidate calibration uses OOF predictions while entire exact action-signature proxy group held out; not proven actor-disjoint. Fixed 0.8 gate on train-only logistic calibration (no external fit/threshold tuning); raw and learned separately calibrated. All candidate outputs remain unverified; sampled-scene absence imperfect. Eval existing external non-Perception development sources only: 38 positive and 27 sampled absence queries in five groups. This is a **score-only baseline** without V9b's learned span geometry; not a fair direct comparison to V9b. The user-visible CamX2 runtime/default remains unchanged.

| Method | Always-rank positive top1 IoU≥.5 | Gated positive hits | Gated absent candidates | Mean top1 IoU |
|---|---:|---:|---:|---:|
| raw cosine |0/38|0/38|0/27|.019984|
| residual learned |0/38|0/38|0/27|.038040|

20 calibration signatures,184 OOF labeled scores; train and calibration46.845s, external wall10.198s, peak340,584KiB. **Failure**: no correct positive localization even if gate bypassed, all absences abstained. Preserving the earlier V9b proposal-boundary geometry and stronger visual-semantic representation is critical. One vectorized feature parity test passed; six total V17 tests. No claim of accurate absence or localization improvement. Exact per-query proposal and supporting PTS in `localize20.json`. Stage40 remains the fixed final planned fit, not picking an intermediate winner.

```sh
# Private lab with all source feature indexes and 20 reviewed sources
python train_scaled.py "$CAMX2_GATE_ROOT/v17" ../verifier-pairs.json stage20.json --count 20
python localize_scaled.py "$CAMX2_GATE_ROOT/v17" ../habit-expanded-manifest.json ../verifier-pairs.json localize20.json --count 20
python test_localize_v17.py
```
