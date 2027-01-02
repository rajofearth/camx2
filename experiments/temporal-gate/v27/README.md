# V27 cached temporal sequence foundation

**Research prototype, not trained or evaluated yet.** V26 short-window head failed top interval IoU50 (0/8); the issue is fragmented long events and inadequate rare-event data. The new architecture is implemented and synthetic correctness-tested; no accuracy improvement claim.

## Architecture
A frozen V26 spatial encoder (exact 59,484-byte checkpoint SHA a80dc024028d5c89d8bcf5582476c8c744a63b44606cd5a1a293ff57ec170856) produces each unique actual sampled-frame feature once. Eight observed source frame features supply a local action context, reused rather than re-encoded across temporal windows. Anonymous 32×14×24 local maps are cached at 1-second anchor-grid positions; actual observation timestamps and validity masks accompany the nominal grid. Invalid/missing anchors are masked, not generated. Fit geometry produces anonymous spatial target cells only; no identity linkage, face embeddings, actor tracks, camera IDs fed to the model, private sources or surveillance target identification.

The learned sequence head (26,271 trainable parameters, default six diagnostic classes) uses class-specific spatial attention, learned fusion of 4/16/64-second masked temporal pooling, clip-wide coarse sequence-bin attention, per-anchor presence, onset/end logits, direct log1p offsets with IoU loss, auxiliary spatial-map supervision, clip-level presence. It can represent events longer than 64s; whether it actually learns them is unverified. Synthetic 300-anchor raw FP16 cache shape is 6,451,200 bytes before compression (not a measured production storage claim). A synthetic CPU forward pass was 0.0575s on four threads, not an end-to-end or held recognition benchmark.

Primary design references: ActionFormer [ECCV 2022](https://www.ecva.net/papers/eccv_2022/papers_ECCV/html/7278_ECCV_2022_paper.php), R-C3D [ICCV 2017](https://arxiv.org/abs/1703.07814), SlowFast [ICCV 2019](https://openaccess.thecvf.com/content_ICCV_2019/papers/Feichtenhofer_SlowFast_Networks_for_Video_Recognition_ICCV_2019_paper.pdf). See V26 V27_PLAN.md for broader accuracy/false-alarm criteria and data rights.

## Frozen corpus manifest
Provider [MEVA](https://mevadata.org/) staged ground KF1, CC BY 4.0, exact annotation Git revision 421841a75577b697c314e952e585aecbb1b99e17. Reconstructed prior published 995 training-eligible rows (exclude V19 quarantined and sealed March 15/cameras G326/G339/G341/G509), data objects identified by exact S3 key/size/ETag and annotation Git blob. 364 bounded candidate activity blobs fetched and verified, **metadata only**. Initial metadata plan 80 fit/34 groups, SHA f0383a54ddda844ef73bf2f88656a9b9cb9edebb32cda9dbb247b2806e7f77ae was inadequate for rare actions. Expanded fit-only March12 eligible cameras before any media acquisition, kept initial 20 held rows byte-for-byte equivalent, never inspected held video or scores. V26 held camera IDs G423/G424/G436 not in V27 fit. Prior V19/V21/V26 observed dev camera/day groups excluded from new held; original sealed date and camera IDs untouched. Fit dates March5/9/11/12, held March7/13, disjoint camera IDs. Same facility and possible actor recurrence, not a fresh venue split. No prior held models tuned on these new held sources.

**Final frozen manifest SHA b5ce6f62b9aafe3ba422cc39b697b3a3a2aba2e7457cdc230f0c7b9db2cb098e**:
- Fit 96 clips, 46 camera-day groups, 88 never previously ingested, 13,430,100,500 source bytes (nominal 8h, not decoded yet).
- Held 20 clips, 11 camera-day groups, all 20 new to CamX2, 2,929,194,198 source bytes (nominal 1h40m). No held decode or tuning before full fit-only freeze and explicit reviewed negative protocol.
- 18 fit provider-empty annotations are weak contrasts, not proof of absence; two held provider-empty clips similarly weak.

Provider-good interval counts / positive camera-day groups (not independent verified decoded event counts):
| Action | Fit metadata | Groups | Provisional eligibility ≥50/10 |
|---|---:|---:|---|
| enters structure | 394 | 26 | Yes |
| conversation | 679 | 31 | Yes |
| vehicle turns right | 51 | 11 | Yes |
| closes vehicle door | 31 | 10 | No |
| enters vehicle | 16 | 6 | No |
| opens vehicle door | 35 | 10 | No |

The latter three remain diagnostic/unsupported until new lawful fit coverage meets the threshold. Do not call all six eligible. Strong negative coverage remains incomplete; no performance claims until actual fit samples, manually vetted observed-context negative evidence, matched evaluation and independent external venue/family data where possible.

## Storage/compute control
No paid resources, no user device. Raw total cannot fit in tmpfs (13.43GB > 4.9GiB available capacity); stream one clip at a time in a temporary folder, transfer/disk cap and exact S3 size/ETag/SHA checks, derive anonymous cache, delete raw and frame arrays before the next clip. At 300 anchors ×6.45MB per source, 96 nominal uncompressed FP16 map caches ≈619MB plus targets and metadata; measure actual compressed bytes. First acquisition deliberately bounded to two fit-only sources/400MiB total, max single 250MiB. No full training job started, no held acquisition path. Additional sources require bounded stages, license/provenance and actual sample reports.

## Reproduction
```sh
# CPU Python 3.11 torch 2.5.1+cpu numpy pyyaml Pillow + ffmpeg/ffprobe, curl.
cd experiments/temporal-gate/v27
python test_model.py
python test_cache.py
python test_targets.py
python plan_inventory.py --workers 8   # metadata only, historical split pinned
# verify exact manifest before any data decode; source revision fixed
python acquire_fit_batch.py --weights /path/to/exact-V26-checkpoint.pt --limit 2 --max-source-mib 250 --max-batch-mib 400 --review-empty
```
Manual sampled-context reviews retain only anonymous interval timestamps and counts, never contact sheets. Cache encoder temporary source footage & frame arrays removed per source. Synthetic tests cover 90s event gradients, exact shapes, valid-mask/padding invariance, 64s context, all-invalid masks, PTS rejection, unique-frame reuse/FP16 parity, target onset/end/long-span and strong/weak-negative distinctions. These tests do not establish action recognition accuracy.

## Actual bounded batch 1 result (no training)
Two fit clips, 222,060,292 source bytes, one genuinely new source G639 (March11 16:35–16:40, 55 labeled intervals including all six diagnostic labels) and one prior exact empty G331 clip reprocessed. Combined 18,010 native decoded records, 2,251 matched actual sampled PTS, 594 valid temporal anchors, 1,200 unique frame encoder calls for 4,752 window-frame references (shared encoding removes 74.75% duplicate frame calls on this configured workload; not a wall-time speed ratio). Measured frame encoder 1.588s and local temporal encoder .684s across both clips, total ingest 347.9s incl transfer/probe/annotation/decode, 8,649,101 bytes actual compressed feature caches, process peak RSS recorded in batch report. No raw video, frame arrays or contact sheets remain. Feature caches are derived anonymous maps only, retained outside Git for follow-on fit.

Reviewed all 74 actual model-resolution samples in two new 10s ranges of the reprocessed empty room; exact previous source SHA checked and contact sheets deleted. Only anchor-local observed context strong-negative label, not whole-clip absence. Actual target builder produced 60 reviewed class rows across 10 anchors in this one group; provider-empty other anchors remain weak.

Actual integration forward/backward on both verified fit-only cached sequences: 594 anchors total, positive rows by six diagnostic classes 3/52/6/3/70/6 on new clip, all parameter gradients finite, 0.217s CPU check, peak process RSS 314,516KiB. **No optimizer step, new learned weights, evaluation or accuracy claim.** Eight synthetic function/shape/target tests also pass. No training of the full 96-source manifest yet. Next bounded fit batches must grow rare event supervision and reviewed cross-camera absence; do not promote until matched new held metrics. Current strong-negative coverage is a start, not the 50/event/class deployment gate.

## Resumable fit batches and training entry point
The bounded sequential wrapper `resume_fit.py` verifies the immutable manifest and V26 encoder, validates each existing cache digest, selects no held sources, writes an atomic progress file before/after every fit source, and skips all already verified sources on resume. It limits batch count/transfer and max single source. Progress records are actual cache observations, not claims that the whole batch completed. Example on the existing CPU environment (paths may differ):

```sh
python resume_fit.py --weights /path/to/exact-V26-checkpoint.pt --limit 5 --max-batch-mib 900 --progress /path/to/fit-progress.json
# inspect actual interval/anchor counts by class, counting only positives with observed anchors
python train_fit.py --inspect-only --output-dir /unused/path
# explicitly partial fit-only diagnostic; minimum six verified clips / four groups
python train_fit.py --pilot --epochs 8 --output-dir /new/fit-only-pilot-dir
```

The training entry point verifies cache and source metadata, checks finite gradients, records deterministic optimizer steps and exact cache digests, refuses to overwrite a checkpoint, and keeps a state_dict/report. Neither lower fit loss nor a partial pilot qualifies for held evaluation or a release. Full-fit mode refuses a partial manifest or inadequate cross-group strong absence support. The additional synthetic coverage test distinguishes annotated but unsampled intervals from observed positive anchors. No held clip acquisition path was added. Detached background shell execution on this cloud did not survive initialization, so use the managed command session or resume sequentially from verified reports after it ends; never run concurrent copies in the same cache directory.
