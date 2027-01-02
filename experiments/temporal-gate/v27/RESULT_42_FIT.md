# V27 fit expansion 28 → 42 sources, coverage gate audit

**No held evaluation or product promotion.** Exact frozen V27 manifest and encoder unchanged. All 20 evaluation clips unopened, all 14 newly processed fit clips succeeded (7/7 + 7/7). Source group remains camera-day, not clip, actor or independent venue. Public staged MEVA only; no raw data, personal identification or temporary review images retained.

- **42/96 fit clips**, 38 camera-day groups, 12 camera IDs, all 42 distinct source hashes. 378,108 decoded records, 47,262 exact sampled PTS and 12,473 valid anchors total. 2,325 provider-good event intervals across all labels. New 14 clips add 126,046 decoded records, 15,755 sampled PTS and 4,158 temporal anchors. Decoded native records are not all separately encoded model inputs.
- 5,782,912,224 B total source objects, 219,147,894 B compressed anonymous features; new sources 2,053,307,948 B. Two sequential batches 661.5s and 858.8s elapsed, summed actual ingest wall 1457.9s (network/probe/decode/annotations included, not model inference timing).
- Three additional distinct camera-day provider-empty sources: 222 actual model-resolution sampled frames reviewed by assistant, six ranges accepted only for visible local negative context. **95 negative anchor rows/class across 10 camera-day groups** now meets the frozen cross-group reviewed-negative count. It does not prove absence accuracy or independent venue coverage.

| Class | Observed positive intervals | Positive groups | Positive anchors | Reviewed negative anchors / groups | Provisional positive support |
|---|---:|---:|---:|---:|---|
| closes vehicle door | 17 | 7 | 35 | 95 / 10 | No |
| enters structure | 264 | 20 | 461 | 95 / 10 | Yes |
| enters vehicle | 15 | 6 | 80 | 95 / 10 | No |
| opens vehicle door | 16 | 7 | 35 | 95 / 10 | No |
| conversation | 308 | 23 | 2761 | 95 / 10 | Yes |
| vehicle turns right | 38 | 10 | 146 | 95 / 10 | No |

Right-turn coverage cannot meet the frozen >=50 observed-interval threshold: 38 actual valid-anchor intervals and 11 remaining provider metadata intervals imply an upper bound of 49. The dense G505 clip contributed only 10 of its 11 provider intervals with actual valid temporal anchors. Do not adjust threshold, relabel or silently change source groups. The original 96 fit clips still must all be prepared for the intended entry/conversation evaluation; unsupported labels remain diagnostic. Held data stays sealed.

## Updated fit-only training

42-clip deterministic seed2702 run, 26,271 trainable head parameters, frozen V26 spatial encoder, eight epochs / 336 optimizer steps, mean fit loss 2.664019 → 1.982854; lowest epoch-7 loss 1.891487, then a small rebound. Measured CPU fit wall 51.845s, peak 694,436 KiB (not a controlled speed comparison). Saved private checkpoint 114,798 B, SHA256 `16b3daee83feaa6195a3dc8c8cb679d74d220761700c8a9e9420645f26095172`; strict reload verified, finite forward outputs on all 42 exact fit sequences. Fit loss reflects optimization on changing coverage, not accuracy or validation. No weights in source bundle.

## Extension decision

The exact remaining MEVA inventory was screened on metadata only. Among 260 additional non-overlapping clip IDs excluding all current held dates/cameras, historical development and previously ingested clip IDs, verified 260/260 annotation blobs; 13 positive candidate clips offer 25 right-turn provider intervals across **four existing fit camera-days**, zero new groups. Thus not accepted for a genuinely independent V27b extension. No new manifest is admitted and zero extension footage was downloaded.

[US DOT Lankershim raw videos](https://catalog.data.gov/dataset/next-generation-simulation-ngsim-program-lankershim-boulevard-videos) and [Peachtree raw videos](https://catalog.data.gov/dataset/next-generation-simulation-ngsim-program-peachtree-street-videos) are promising separate fixed-camera family; 5+8 camera views over two site dates. [Official trajectory metadata](https://data.transportation.gov/api/views/8ect-6jqj) and [FHWA dictionary](https://ops.fhwa.dot.gov/publications/fhwahop08054/sect7.htm) define right turn as Movement=3; actual aggregate query found labelled rows at 9 intersections, not distinct events. Raw license CC BY-SA 4.0, trajectories CC BY-SA 3.0; archive HEAD calls redirected to HTTP403, no bypass or video access. Camera visibility/overlap/timestamp alignment and license compatibility must be verified before using. Other [OTW](https://github.com/stresearch/otw), [Zenodo Lisbon traffic](https://zenodo.org/records/14041920), [US DOT Minnesota](https://rosap.ntl.bts.gov/view/dot/94151) candidates lack the required verified camera/day and annotated span criteria; see `V27B_EXTENSION_SCREEN.json` for exact candidate facts and exclusions. No independent extension claimed.

A future extension must be fit-only with immutable manifest, explicit usable data license, exact video and annotation provenance, five validated distinct camera-day groups from the new domain (avoid same synchronized traffic event overlap), ≥15 provider-defined right-turn intervals with actual supported decoded anchors, no persistent identity-linked data, all historical dev/held excluded, before accessing any held V27 samples. Separate compare for any changed training cohort. Group count cannot be inferred from unique video IDs.

`--priority-class` now allows rare-class metadata ranking without lowering budget, group or held rules (13 tests pass). Continue original V27 diversity-first, 54 fit clips remain, exact frozen manifest unchanged:

```sh
python resume_fit.py --weights /path/to/exact-V26-checkpoint.pt --limit 8 --max-batch-mib 1000 --diversity --progress /new/progress.json
python train_fit.py --inspect-only --output-dir /unused/path
```
