# V27 fit expansion to 61/96: reset recovery and corpus checkpoint

**Fit-only; no new learned weights, no held evaluation, no production promotion.** The original 96 fit and 20 sealed held sources are unchanged. No held video opened and no extension dataset admitted.

The cloud environment reset while processing the next batch after 42. The exact source checkout, frozen V26 weight hash and all five private anonymous cache archives were restored and revalidated, including all 42 individual cache digests and the exact previous tally. The first repeated new clip reproduced its identical source and cache hash after recovery. The new extraction runtime uses Python 3.12.16, Torch 2.5.1+cpu and NumPy 1.26.4. No laptop, paid compute, retained raw frames/footage, actor identifiers or public weight artifacts.

## Measured corpus progress

- **61/96 fit clips**, 45 camera/day groups, 12 camera IDs, 61 distinct source hashes. Total 549,185 decoded native records, 68,646 matched actual sampled PTS, 18,116 valid temporal anchors, 4,272 provider event intervals across all labels. Native frame records are not distinct training-event labels or separately encoded model inputs.
- 19 newly completed clips, 171,077 native records, 21,384 actual sampled PTS, 5,643 anchors. Source data 8,868,664,604 bytes total; compressed anonymous features 320,798,126 bytes total.
- Batch 9: 7/7, 801.28 s; batch 10: 6/6, 559.98 s; batch 11: 6/6, 836.51 s. Zero failures in completed batches, elapsed includes acquisition, exact source validation, decode, annotations and cache generation. The earlier interrupted attempt is not included as successful work. All 19 new caches were separately verified byte-for-byte and checkpointed in private incremental archives.

| Class | Observed positive intervals | Positive groups | Positive anchors | Reviewed negative anchors / groups | Provisional positive support |
|---|---:|---:|---:|---:|---|
| closes vehicle door | 18 | 8 | 37 | 95 / 10 | No |
| enters structure | 318 | 24 | 567 | 95 / 10 | Yes |
| enters vehicle | 16 | 6 | 85 | 95 / 10 | No |
| opens vehicle door | 18 | 8 | 40 | 95 / 10 | No |
| conversation | 468 | 28 | 4252 | 95 / 10 | Yes |
| vehicle turns right | 49 | 11 | 188 | 95 / 10 | No |

All remaining fit manifest rows have zero provider-good right-turn metadata intervals; actual positive coverage remains at 49 and is below the immutable 50 minimum. No threshold or group reinterpretation. Entry and conversation remain the intended two-class held gate; supported positive/negative counts are prerequisites, not accuracy evidence.

Continue the 35 remaining original fit sources and freeze the independent evaluation protocol before any held access. The previous 42-source pilot remains the last actual optimizer run; no redundant interim pilot was trained here. Exact source/cache provenance and elapsed batch reports are in `fit-61-report.json`.

```sh
python resume_fit.py --weights /path/to/exact-V26-checkpoint.pt --limit 8 --max-batch-mib 1000 --diversity --progress /new/progress.json
python train_fit.py --inspect-only --output-dir /unused/path
```
