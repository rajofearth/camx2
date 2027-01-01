# V26: spatial action map and boundary head (review experiment)

Status: **prototype trained on real fit footage; no accuracy claim, no promotion.** V25 pooled/flow approach failed to materially improve temporal localization. This experiment learns a spatial map per action, jointly estimates presence and onset/offset in seconds, and predicts via actual frames rather than annotation geometry at runtime. Six fixed event labels, no open-ended language, no tracking, face recognition, individual identities, or private footage. Tiny 12,830-parameter pilot is deliberately not a claimed replacement for a 2B-parameter foundation model.

## Design

- References: [SlowFast, ICCV 2019](https://openaccess.thecvf.com/content_ICCV_2019/papers/Feichtenhofer_SlowFast_Networks_for_Video_Recognition_ICCV_2019_paper.pdf), [R-C3D](https://arxiv.org/abs/1703.07814), [ActionFormer, ECCV 2022](https://www.ecva.net/papers/eccv_2022/papers_ECCV/html/7278_ECCV_2022_paper.php) for spatiotemporal features, supervised region/proposal learning and direct boundaries, respectively. No copied model weights.
- Exact staged [MEVA data](https://mevadata.org/) source, CC BY 4.0 from provider. Frozen manifest has 12 previously unseen fit clips and 9 reprocessed fit clips (17 camera/day groups in 9 cameras on 3 dates), 5 untouched held clips in 3 separate camera/day groups. Original V21 dev and reserved dates/cameras excluded. Same facility; recurrent actors possible. This is not independent venue evaluation.
- Original pinned provider annotation/source object IDs and SHA verification; source frame PTS matched within 2 ms, unmatched samples dropped explicitly; reject if >5% unmatched rather than silently invent timestamps. Geometry only used in fit as anonymous spatial action cells. Provider-empty and other label negatives weak. Reviewed empty frame runs are limited to fully context-contained anchors; not guaranteed continuous absence or exhaustive annotation.
- CPU-only 192×112 RGB real samples with ≥0.25 s sampling gap, 8 actual frames spaced ~0.5s, stride 1s. Spatial map 24×14, class-specific attention, direct log(1+seconds) onset/offset head, BCE presence + Huber boundary + spatial distribution supervision. AdamW lr .0015, batch 8, fixed seed 2601, 8 epochs final, per-source cap 160. Final candidate threshold .5 and NMS IoU .5 predeclared. Held source decode blocked until full-fitted weights freeze. No threshold tuning after holdout.
- V22 prior baseline exact fit and leave-camera/day OOF gate functions reused, prior 30 fit clips. Evaluate same held sources only after learned model freeze. Old fits may overlap camera/day, making comparison unmatched training-set control. Exact historical V22 weights/caches are temporary from earlier project runs; never load previous dev media.
- Separate [Out the Window (OTW)](https://stresearch.github.io/otw/) staged outdoor data, CC BY 4.0. Bounded range acquisition verifies archive size/ETag HTTP206 and SHA256. No full 48GB transfer, ignore incomplete members, no raw content committed. Held external media not enumerated until model freeze; only verified unambiguous class mapping permissible. One conservative group until independent camera/site metadata is demonstrated. No external accuracy claim yet.

## Reproduce (CPU cloud)
```sh
# Python 3.11, torch 2.5.1+cpu, numpy, scipy, scikit-learn, pillow, pyyaml; ffmpeg/ffprobe + curl.
cd experiments/temporal-gate/v26
python test_v26.py
python ingest.py --role fit-new --workers 2
python ingest.py --role fit-reprocessed --workers 1
# Review conservative empty sampled-frame windows; save only anonymous interval labels
# in /tmp/camx2-v26-work/reviewed-absence.json (empty if no verified windows).
cp reviewed-absence.json /tmp/camx2-v26-work/reviewed-absence.json
python train.py --smoke --epochs 2 --max-per-source 60
python train.py
python ingest.py --role held-new --workers 2
python evaluate.py
# Historic exact dependencies / cached weights from V22:
PYTHONPATH=/tmp/camx2-diverse/deps python baseline_ingest.py
python baseline.py
# Optional independent source staging/pinned archive range acquisition:
python otw_acquire.py --cap-mib 640
python otw_acquire.py --enumerate
```

Temporary data under /tmp/camx2-v26-work. Delete raw footage and frame arrays on completion; checkpoint retains source hashes, anonymous aggregate event statistics, training/log/evaluation evidence. No model artifact in Git. Held evaluation test is not official challenge test.

## First actual result

One newly ingested five-minute staged CCTV clip (G299, 9,007 native frame records, 1,126 exact sampled PTS, 65 labeled events). Fit-only smoke ran on 60 real temporal windows (42 conversation positives, one enters structure positive, 2 opposite-action weighted negatives, 315 weak other-label negatives). Loss 2.63884 → 2.24377 across 2 epochs (1.633s on 4 CPU threads), presence .68773 → .48098, boundary 2.33015 → 1.87418, spatial 5.67777 → 5.53410. **Optimization smoke, not recognition accuracy, zero held data accessed.** Exact report included. Unit suite checks PTS drop/rejection, differentiable model, conservative full-context absence, and NMS. No promotion before actual held metrics.

Expanded smoke after six clips: 4 previously unseen + 2 reprocessed; 54,027 native frame records, 6,753 actual samples, 188 provider action intervals. 269 supervised windows from fixed per-source cap 60; 52 structure entry, 137 conversation, 4 right-turn positive rows. 41 weighted opposite-action negatives and 1,380 weak other-label rows. Two epochs CPU 20.95s, loss 2.133 → 1.656. Still no holdout evaluation; not an accuracy claim.

Explicit sampled-frame absence review: inspected 151 actual model-resolution RGB frames (four fixed ~10s sections at ~10s, 60s, 120s, 220s of staged room camera G331, 2018-03-05 clip 14:10:01). The visible room is empty of people and vehicles throughout all inspected frames; provider activities list is also empty. Only those inspected intervals are included in reviewed-absence.json, and an anchor receives a strong negative only when its entire temporal context is within them. These are model-resolution, sampled observations, not claims about unseen timestamps, occluded spaces, or all camera days. This is just one camera/day; not yet a diversity goal. Retain audited anchors preferentially before weak negative subsampling. The raw review contact sheets were deleted.

OTW acquisition: 6 range responses exactly verified, 671,088,640 bytes (640 MiB) of archived source, pinned archive ETag and explicit Content-Range, per-part SHA256 in manifest. No new complete member count or label counts claimed before model freeze.

Before full fit and any held decode, fix expected rare-class imbalance using solely fit-window weighted negative/positive ratio clamped to [1,8] for presence positives (same boundary & spatial supervision); smoke reports remain unweighted. The full model records actual per-class weights and source support. No gates selected from held performance.
Additional fit-only reviewed negatives: G301 outdoor parking area, 2018-03-09.10:20:01, 76 actual samples across two 10s ranges. Two parked vehicles remain stationary and no visible person/action in these sampled frames. Labels cover observable candidate actions only at model resolution; not proof of occluded actions or unseen timestamps. Together 227 inspected samples in 6 bounded ranges across 2 camera/day groups, indoor and outdoor.
Third reviewed fit group: G329 admin stairwell, new clip 2018-03-09.10:20:01, 75 actual sampled frames from 30–40s and 180–190s. No visible action/person/vehicle across inspected samples; provider-empty. Combined 302 inspected samples, eight reviewed ranges, three camera/day groups. Contact sheets deleted.
Fourth/fifth review groups: two new provider-empty clips, G331 2018-03-09 room and G301 2018-03-11 courtyard, both 150.2–159.8s (37 actual inspected samples per source). No visible person or vehicle action. Combined 376 sampled frames, ten reviewed ranges across five camera/day groups (three physical cameras); no raw contact sheets kept.

Full fit run complete: 21 clips, 17 camera/day groups, 189,069 native decoded frame records, 23,633 actual sampled PTS, 450 provider events, 2,635,862,054 source bytes, 6 unmatched decoder sample positions excluded, no raw AVI retained. Fit source manifest records actual support and exact hashes. Positive group support: close-door 2, enter-structure 6, enter-vehicle 1, open-door 2, conversation 7, right-turn 4. This is far below a deployment corpus, especially rare vehicle events. Actual 1,807 supervised windows; 300 inspected absence class rows, 131 weighted opposite rows, 5,231 weak other-label and 4,500 weak provider-empty class rows. Eight fixed epochs in 133.57s, 59,484-byte saved checkpoint, peak training-process RSS 1,201,224KiB (PyTorch CPU host, not deployed footprint). Fit loss 1.7931→0.8686; presence .4978→.1374, boundary 1.0039→.4371, spatial 4.7196→2.8913. Frozen weight digest a80dc024028d5c89d8bcf5582476c8c744a63b44606cd5a1a293ff57ec170856; no later fit/tuning.

Independent OTW: 850MiB exact bounded archive prefix after append, 1 previously unseen complete member 00397 (175.07s, SHA pinned) absent unambiguous supported six-class labels, no score/absence claim. Two V25 previously ingested clips not used to fit V26; 00398 contains unsupported annotations, and 00150 contains supported conversation interval 5.973–102.569s. Frozen V26 top point 101s falls inside true interval, but predicted top span 98.48–103.81s IoU .04179 (FAIL); 29 candidate fragments. 101 actual inference windows, 392 sampled PTS/3,136 native frames; cached CPU inference 0.353s excludes source transfer and decode. This is one query/one conservative source group, not an independent benchmark performance guarantee. Long-duration events require explicit multi-scale temporal context or sequence refinement, rather than treating 4s context as sufficient.

### Frozen MEVA evaluation (no promotion)

Five never-ingested held clips, three camera/day groups on 2018-03-12, both date and camera disjoint from V26 fit. 8 supported positive clip/action queries, 26 event instances. Top interval IoU≥.5 **0/8**, mean top IoU .10408, top point matches 3/8. Lower-ranked proposals touch 11/26 event instances at IoU≥.5, but 444 total candidate proposals across the eight positive queries make this unusable as a detection result. One provider-empty clip, 1/6 weak absent label queries produced any candidate (5 conversation fragments). Reviewed 74 model-resolution frames in this held outdoor car park; distant people/vehicles were indistinct, so no strong-negative interval certification was made and explicit held absence metric is N/A, not zero. No tuning after viewing held evidence.

Cached inference 1,485 windows in 5.677s across 5 clips (0.957–1.385s each); cold weights load .00843s; inference process peak RSS 399,636KiB. Timing includes cached frame array/normalization/loading and CPU model, excludes acquisition/decode, not an on-device benchmark. V22 exact historical fit/calibration same held comparison still pending. Detailed source, metrics, grouped camera results in JSON.
