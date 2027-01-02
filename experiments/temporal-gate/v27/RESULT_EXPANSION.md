# V27 fit expansion 13 → 28 clips (Jan 2 2027)

**Not a quality benchmark or release:** the frozen manifest and V26 encoder remain unchanged; all 20 held clips unopened. Two bounded fit-only batches completed 7/7 and 8/8. Public staged MEVA only, same facility and potentially recurring actors; camera-day groups are **not** independent venues or individuals. No identity linkage, raw footage or contact sheets retained.

- **15 new unique fit clips** for a total of **28/96** fit clips and 28 camera-day groups, 12 distinct camera IDs, all 28 source SHA-256 values distinct. 68 fit clips remain. The model-cache corpus now records 252,062 decoded native frame records, 31,507 exact sampled PTS, 8,315 valid anchors; 1,545 provider-good annotation intervals across all classes. The incremental 15 clips account for 135,033 decoded records, 16,879 sampled PTS and 4,454 valid anchors. A decoded frame record is not automatically a separate model example; the actual cached sample count is the smaller number.
- Processed 1,883,059,296 additional original object bytes, 3,729,604,276 total, 148,496,002 compressed anonymous cache bytes total. Two batches elapsed 877.6s + 1058.8s; summed new ingest wall 1865.3s (transfer, probe, annotations and decode included; not model inference latency). One large AWS object timed out at 207,705,640/212,029,678 bytes, retried within existing bound, then verified; no partial transfer counted.
- Assistant visual review of 370 actual model-resolution samples from five provider-empty source clips, both ranges accepted in each. Only local sampled-context visible absence (not whole-clip absence, not human review). All temporary review images discarded. Now 65 reviewed negative anchor rows per class across seven camera-day groups, not yet the ≥10-group gate. Groups may reuse cameras across days, and empty view is not equivalent to every hard negative.

| Diagnostic class | Observed intervals | Positive camera-day groups | Positive anchors | Reviewed negative anchors / groups | Provisional positive eligibility ≥50/10 |
|---|---:|---:|---:|---:|---|
| closes vehicle door | 17 | 7 | 35 | 65 / 7 | No |
| enters structure | 227 | 13 | 387 | 65 / 7 | Yes |
| enters vehicle | 15 | 6 | 80 | 65 / 7 | No |
| opens vehicle door | 16 | 7 | 35 | 65 / 7 | No |
| conversation | 225 | 16 | 1663 | 65 / 7 | Yes |
| vehicle turns right | 21 | 10 | 85 | 65 / 7 | No |

Entry and conversation meet the provisional positive-coverage threshold, not a validation metric. Right turns have ≥10 groups but fewer than 50 observed intervals. The remaining three classes are unsupported. Nothing has met the full fit/frozen held evaluation gate.

## Diagnostic training (fit-only)

Two fresh deterministic runs using the actual verified expanded anonymous sequences and the same 26,271 trainable parameter temporal head; prior frozen feature encoder unchanged. Each run initialized from seed 2702 and performed eight CPU epochs. These are not directly comparable accuracy or controlled speed tests because the corpus size/composition changed.

| Corpus | Optimizer steps | Mean epoch 1 → 8 fit loss | CPU fit wall | Peak RSS |
|---|---:|---:|---:|---:|
| 20 clips | 160 | 2.849319 → 2.226320 | 15.894s | 528,476 KiB |
| 28 clips | 224 | 2.642034 → 1.983834 | 17.170s | 580,596 KiB |

Final pilot weights are 114,798 B, SHA256 `ee107156ae1bff830971f4b774f07e8bc84a5823b263f7341d55e21056f10497`. Reloaded state dict strictly (`weights_only=True` CPU) and verified finite outputs on **all 28 fit cache sequences**. The pilot is private and not a release artifact. Loss decrease only establishes fit optimization. No interval accuracy, absence calibration or held benchmark is claimed. The source-only JSON contains audit hashes, actual counts, loss components and exact reviewed sampled ranges but no weights, feature arrays or footage.

## Resumable ingestion update

`resume_fit.py --review-empty-count 4` reserves up to four distinct not-yet-reviewed provider-empty fit groups for immediate separate visual review, even where another non-empty clip from that camera-day is already cached. Selection tracks the exact review request per source; do not convert provider-empty labels to strong negatives without sampled-context verification. Repeated group reviews are not counted as independent coverage. If priority positive data is exhausted, the selector can finish other remaining frozen fit sources rather than strand the full-fit gate. Twelve synthetic tests passed, including negative-group selection, budget, completion fallback and held-source rejection.

```sh
python resume_fit.py --weights /path/to/exact-V26-checkpoint.pt --limit 8 --max-batch-mib 1000 --diversity --review-empty-count 3 --progress /new/progress.json
python train_fit.py --inspect-only --output-dir /unused/path
```

Continue bounded real fit sources and ≥3 more independently reviewed camera-day groups. Prioritize remaining right-turn-positive sources where possible. At present only two diagnostic classes meet the provisional positive support; all frozen fit clips and the required camera-day reviewed negatives must be complete before held footage is accessed. No promotion, raw video or private weights in source.
