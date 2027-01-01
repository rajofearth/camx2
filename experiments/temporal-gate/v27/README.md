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
