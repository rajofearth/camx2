# V17 final 40-source result: scale alone did not transfer

This completes the frozen 40-source raw-media cohort from [stage5](SCALED_CORPUS_V17.md) and [stage20](STAGE20_V17.md) with no new model download and no production/default change. All 40 source videos publisher **Perception Test train, CC BY 4.0 (DeepMind Technologies Limited)**, [license](https://github.com/google-deepmind/perception_test#license-and-disclaimer); no test/validation accessed. Exact member range transfer 540,208,749 bytes, 538,937,128 original uncompressed member bytes; total incl full annotations and train-only TSP archive 652,175,167 bytes for V17. No soundtrack playback; each source silent-remuxed and temporary video removed immediately after indexing/audit. No raw media, images, embeddings, or model weights in repo. Provenance: 40 distinct original video SHA256, 40 distinct silent hash, exact selected decoded PTS verified against source frame output (maximum error 0s at reported precision), duration30.033333–35.060823s, total 1,343.880790s (22m23.88s), 2,638 actual 2Hz-ish samples, total individual ingest wall1,399.570354s (shared cloud, excludes range download and manual review). 426 publisher intervals, 15 no sampled PTS and 74 less than two; no invented frames. Exact source hashes/PTS/coverage per clip in `ingest-stage40.json`.

40 actual sources each manually reviewed from a contact sheet over the sampled visible scene, 5 possible scene-absence hypotheses recorded per source; never treat unlabeled event as absent or review as exhaustive. **190** learning windows met minimum actual-frame/annotation/weak non-overlap contrast criteria (not 200); all include sampled scene absence, 157 unique grounded action phrases. Source data family stays fully on train side; external dev groups are all non-Perception. Actor/session/script identity unknown. Review found repeated setups/scripts: video_557 and video_10690 (same drink table), video_1912 and video_6589 (hairdryer/book), video_4097 and video_4838 (lamp/plant table), video_3768 and video_1073 (salad). Broad grouping 7 conservative scene families across 40 (food prep13, lamp/electrical12, drink/container8, paper/shape4, door obstruction1, wallet1, tabletop objects1). **40 recordings ≠ 40 independent actor/session groups.** TSP teacher's 229 label-signature proxies likewise not actual actors. Group evidence in `scene-grouping.json` and detailed reviews.

## Frozen known-window ranking

Same ridge λ2.0 and residual mix .5 as stage1/5/10/20; no hyperparameter selection. External development same 5 non-Perception groups, 10 matched positive/absence pairs. Repeated external development, not independent final gate; actor/session identity unknown. Report all predefined stages; do not choose best intermediate.

| Raw sources | Actual train pairs | Raw CLIP ranks correct | Learned ranks correct | Raw / learned mean margin |
|---|---:|---:|---:|---:|
|1|5|7/10|5/10|.016237/.011566|
|5|25|7/10|8/10|.016237/.013787|
|10|48|7/10|7/10|.016237/.012021|
|20|92|7/10|7/10|.016237/.012579|
|40|190|7/10|6/10|.016237/.009089|

Stage40 prep16.473s, fit.208s, peak282,708KiB. More Perception-only data worsened cross-domain ranking and margin; no model promotion. The TSP offline action teacher stage reported in initial checkpoint was 409 source IDs/6,743 train windows, 249/1,274 ordered holdout class hits (19.54%, 46 classes, actor IDs unavailable), not enough to justify blind distillation. No teacher weights distributed.

## Actual full-video localization, same external 38 positive/27 sampled absence queries

Same V9 proposals and score-only V17 head (not full V9b learned geometry), raw and learned separately calibrated using OOF train source scores, .8 fixed gate. Additional sensitivity check uses union of exact action-signature and seven manually assigned broad scene families for conservative grouping; default exact-signature output unchanged. No threshold shopping, no challenge access. All predictions are unverified candidate windows.

| Method | Top1 positive IoU ≥.5 ungated | Gated positive hits | Gated sampled absence candidates | Mean top1 IoU |
|---|---:|---:|---:|---:|
| Raw cosine |0/38|0/38|0/27|.019984|
| Learned stage20 |0/38|0/38|0/27|.038040|
| Learned stage40 |2/38|0/38|0/27|.048292|
| Learned stage40 conservative 7-family OOF |2/38|0/38|0/27|.048292|

Stage40 exact-signature 40 calibration proxies,380 OOF scores, fit/cal 21.562s, external3.859s, peak349,148KiB. Conservative7 grouping: fit/cal18.523s, external3.614s, peak339,792KiB. Two actual ungated improvements both HABIT lab group, not independent diverse success: `habit_000000.mp4` “Human closes cardboard box and rotates it” GT26–30s, raw4.8–5.4s (0 IoU), learned27.6–29.7s (.525 IoU), learned calibrated .405, gate **abstains**; `habit_000025.mp4` “Robot gripper reaches down and grasps cable” GT18–27s, raw21.3–21.9s (.0667), learned21–29.1s (.5405), learned calibrated .352, gate **abstains**. These are the only two passing ungated examples, no cherry-picked claim of general performance. Report exact PTS in query JSON. No positive survives verification threshold, so negative rejection alone is meaningless. The V9b learned boundary geometry remains essential diagnostic (separate bounded experiment); no direct benchmark comparison to its differing splits.

**Decision:** do not consume V15/V16 challenge or independent reserve to test an already weak model. No further same-distribution scale as a substitute for diverse actual source-group data. Need distinct licensed source domains with atomic interval labels and conservative group IDs; source-family disjoint final gates. Research options documented in `DIVERSE_CORPUS_RESEARCH.md`. User-facing CamX2 runtime unchanged, no production accuracy claim. Six V17 invariant tests passed; no ARM/Docker/runtime claim.

## Reproduction

Use prior checkpoint steps and reviewed `review-stage40.json` and `ingest-stage40.json` in private lab (rename to `review.json`/`ingest.json`), exact selected original source hashes, and copy `scene-grouping.json` to private V17 root. 40 source feature caches retained privately if future approved experiments reuse them; raw media already removed. TSP and full annotation archives can be reacquired by published hashes from previous checkpoint. 

```sh
python train_scaled.py "$CAMX2_GATE_ROOT/v17" ../verifier-pairs.json stage40.json --count 40
python localize_scaled.py "$CAMX2_GATE_ROOT/v17" ../habit-expanded-manifest.json ../verifier-pairs.json localize40.json --count 40
python localize_scaled.py "$CAMX2_GATE_ROOT/v17" ../habit-expanded-manifest.json ../verifier-pairs.json localize40-scene.json --count 40 --scene-grouping "$CAMX2_GATE_ROOT/v17/scene-grouping.json"
python test_scaled_v17.py
python test_localize_v17.py
```
