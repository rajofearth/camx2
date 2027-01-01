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
