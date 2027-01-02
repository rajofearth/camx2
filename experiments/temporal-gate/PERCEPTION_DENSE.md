# Actual 4Hz CLIP sampling pilot — observability only

Parent PERCEPTION.md records that 39/78 action intervals across 8 train videos contained fewer than two actual 1Hz samples. This pilot uses three previously consumed publisher-train videos, with the greatest short-event coverage gaps. Same exact silent input bytes, pinned int8 CLIP vision model, actual source-Presentation Time Stamp (PTS) sampling at minimum 0.25s. No validation/test data consumed, no semantic evaluation, no model training or default change. Source timestamps round-trip to decoded source frame PTS with maximum error 0 on all three. Existing 1Hz PTS **and float16 embedding array** reproduced byte-for-byte after optional cadence parameter added.

| Train clip | Duration | 1Hz → 4Hz samples | Intervals <2 samples (1Hz → 4Hz) | Zero samples (1Hz → 4Hz) | 1Hz / 4Hz wall | 4Hz peak RSS |
|---|---:|---:|---:|---:|---:|---:|
| 11430 clapping/folding | 32.100s | 33 → 121 | 9/12 → 0/12 | 2 → 0 | 11.307 / 16.626s | 209876 KiB |
| 5461 appliance | 31.754s | 32 → 119 | 9/12 → 0/12 | 2 → 0 | 9.693 / 20.514s | 207480 KiB |
| 6677 juggling/tearing | 30.264s | 31 → 114 | 8/10 → 0/10 | 1 → 0 | 8.048 / 22.788s | 208832 KiB |

Total 34 annotated action intervals: 5 unseen at 1Hz, 26 with fewer than two samples; dense cadence yields at least two real samples for all 34. This is a **sampling observability improvement, not better prediction accuracy**. Dense selected count is less than 4 × clip duration because nearest actual PTS after minimum elapsed interval is selected, no fabricated CFR timestamps. Actual cold 4Hz total 59.927s / 94.118s footage, each clip under source duration on this shared CPU; comparison 1Hz 29.048s from separate pass under varying load. Do not claim controlled speedup, exact ratio portability, general accuracy or device performance. Peak process RSS (4Hz fresh process) 203–205 MiB. 1Hz rerun measured same-code parity in one process with later peak RSS cumulative; do not use 1Hz peak as isolated per-clip. 4Hz index 116681/114861/109976 bytes; no data itself committed. Separate prep, downloads excluded. 17 regression tests pass.

Reproduce from the private verified Perception work root:
```sh
for id in 11430 5461 6677; do
  python perception_dense_pilot.py "$CAMX2_GATE_ROOT" perception-development-manifest.json "$CAMX2_GATE_ROOT/dense-$id.json" --id "video_$id" --compare-baseline
done
```

Next: adapt cadence via motion cheap scan and explicit user-selected time range. Preserve actual PTS intervals and no synthetic observations. Compare fixed 1Hz, fixed 4Hz, adaptive time spent peak RSS, interval coverage, and downstream ordered/center/shuffled localization at matching grids on training/development only. Add independent source groups and explicit difficult negative cases; keep reserved independent test completely untouched. If high-frame coverage does not help the CLIP semantic bottleneck, change backbone or train a video-specific temporal representation with substantially more source-disjoint supervision, rather than overfit thresholds or claim accuracy on consumed data.
