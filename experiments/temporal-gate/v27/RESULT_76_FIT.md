# V27 fit corpus: 600,000 decoded-frame milestone and 76-source checkpoint

**Fit-only progress; no held evaluation, new learned weights or promotion.** Immutable original manifest and encoder unchanged. All 20 held sources remain sealed. Each new verified anonymous cache was privately checkpointed; no raw media retained.

- 76/96 fit clips, 45 camera/day groups, 12 camera IDs, 76 distinct source hashes. **684,245 native decoded records**, 85,529 actual sampled PTS, 22,571 valid temporal anchors; 5,425 provider event intervals across all labels. The 600,000 native decoded milestone was crossed at clip 67 (603,210 records, 75,399 sampled PTS, 19,898 valid anchors). Neither these frame records nor sampled anchors constitute 600,000 independent labelled events.
- 15 new sources, 135,060 native records, 16,883 actual sampled PTS and 4,455 valid anchors. Both batches completed without failures (8/8 in 1114.83 s; 7/7 in 904.35 s).
- Source bytes 10,937,706,230; compressed anonymous feature bytes 404,527,980. Acquisition and administrative overhead dominate elapsed processing; these are not model inference speed numbers.

| Class | Observed positive intervals | Positive groups | Positive anchors | Reviewed negative anchors / groups | Provisional positive support |
|---|---:|---:|---:|---:|---|
| closes vehicle door | 21 | 8 | 43 | 95 / 10 | No |
| enters structure | 389 | 26 | 702 | 95 / 10 | Yes |
| enters vehicle | 16 | 6 | 85 | 95 / 10 | No |
| opens vehicle door | 24 | 8 | 56 | 95 / 10 | No |
| conversation | 576 | 29 | 5319 | 95 / 10 | Yes |
| vehicle turns right | 49 | 11 | 188 | 95 / 10 | No |

The original fit cohort has zero remaining provider-good right-turn metadata intervals; unsupported class remains diagnostic without threshold relaxation. The 20 remaining original fit clips must complete verified source/hash checks and an independently frozen evaluation protocol before held access. No intermediate pilot optimizer run was performed. Exact batch and cache hashes are recorded in `fit-76-report.json`.
