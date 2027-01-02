# V27 real fit-only pilot — not accuracy evaluation

Frozen V27 manifest SHA256 `b5ce6f62b9aafe3ba422cc39b697b3a3a2aba2e7457cdc230f0c7b9db2cb098e`. Eight of 96 fit clips completed across eight distinct camera/day groups. All 20 held clips remain unopened. No production promotion, threshold tuning or accuracy/interval comparison. Licenses/provenance unchanged; public staged MEVA only, no private footage, identities or tracks retained.

Five resumed sources all succeeded, no failures. Prior three caches passed digest verification and were not reprocessed. Measured eight-source totals: 1,123,564,288 raw source bytes processed, 72,015 native decoded frame records, 9,001 matched actual sampled PTS, 2,376 valid temporal anchors, 201 actual provider-good event intervals (141 eligible class intervals with observed anchor support), 41,873,103 bytes anonymous spatial feature caches. No raw video, frame arrays or contact sheets remain.

Training: actual 26,271 trainable parameters (V26 spatial encoder frozen), eight CPU epochs, 64 optimizer updates, 6.044 seconds fit wall after feature extraction, peak process RSS 433,476 KiB. Mean fit objective 2.947763 → 2.397988, ~18.65% reduction. This is fit-only optimization, **not an accuracy gain**. Checkpoint loaded via `weights_only=True`, strict state_dict, finite outputs from real cached fit input verified after training. Exact checkpoint SHA256 `0d598cad4b41137fc9921add36ce3f8d52a7e7ea6c6f5192ebe460c2fcbeab9c` (114,798 bytes). Weights are not distributed in source bundle.

| Class | Observed intervals | Positive groups | Positive anchors |
|---|---:|---:|---:|
| closes vehicle door | 17 | 7 | 35 |
| enters structure | 67 | 4 | 95 |
| enters vehicle | 15 | 6 | 80 |
| opens vehicle door | 16 | 7 | 35 |
| conversation | 22 | 6 | 274 |
| vehicle turns right | 4 | 3 | 19 |

None meets the frozen ≥50 observed intervals / ≥10 groups provisional eligibility. Reviewed anchor-local absence remains only 10 anchors/class across one camera-day group. The 96-source fit manifest is still incomplete; more groups with actual decoded and observed action coverage plus manually reviewed cross-group absence are required before any held evaluation. Remaining 88 planned fit clips have not been processed in V27, and the pilot is not used as a release candidate. No held data was acquired or accessed.

Nine synthetic tests pass (model/target/cache and coverage test). `fit-pilot-report.json` preserves full exact source/cache digest provenance and epoch loss breakdown.

## Next bounded diversity batch, no new optimizer

Completed all five newly selected fit-only camera/day groups with five previously unseen cameras, 722,980,692 additional source bytes. Total **13/96 fit clips, 13 camera/day groups, 10 distinct cameras**, 117,029 native decoded frame records, 14,628 actual sampled PTS, 3,861 valid temporal anchors, 838 provider-good event annotation intervals (all labels), 1,846,544,980 source bytes, and 69,957,944 compressed cache bytes. No transient raw AVI, frame arrays, or review sheets remain. All 20 held remain sealed, no new optimizer run beyond the eight-source pilot.

Latest actual observed-interval/positive-group support: entry 81/6, conversation 153/9, right-turn 11/5. Conversation is close to the group threshold; entry needs four more positive groups, right-turn still needs substantial coverage. All six classes remain below the frozen eligibility gate. One additional provider-empty staged stairwell reviewed: 74 sampled images, 37 ambiguous early samples rejected as strong absence, 37 later samples accepted only for local observed context; combined reviewed negatives now 15 anchor rows/class across two groups. `batch3-reviewed-absence.json` gives exact accepted/rejected interval provenance; `diversity-fit-batch-report.json` gives immutable cache hash records and actual counts. The next stage should keep growing distinct-camera positives and independently reviewed absence; all 83 unprocessed fit clips remain in the original frozen manifest.

Resume only when previous managed session has ended, with a new progress path (verify existing caches first):

```sh
python resume_fit.py --weights /path/to/exact-V26-checkpoint.pt --limit 5 --max-batch-mib 900 --diversity --review-empty --progress /path/to/new-batch-progress.json
python train_fit.py --inspect-only --output-dir /unused/path
```

Diversity selection prefers previously unseen cameras, then camera/day groups, right-turn and multi-class metadata, bounded event richness. The optional provider-empty is only staged for immediate manual context review, never automatically certified; remove any review sheets afterward and keep only exact reviewed interval metadata. If interrupted, verified reports automatically skip completed sources; stale active raw staging should be cleaned only after process termination is confirmed. No held acquisition path or threshold tuning.
