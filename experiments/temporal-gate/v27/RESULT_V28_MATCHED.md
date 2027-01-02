# V28 matched input representation experiment

**A promising but mixed fit-only exploratory finding, not an independently established improvement. Keep production and original held seal unchanged.**

The exact preregistered twelve training and eight calibration fit clips span 20 distinct camera/day groups. Cameras may recur across days; the footage was used in earlier fit studies. Reacquired exact licensed source bytes one at a time, checked SHA-256, decoded 180,083 native frame records and 22,510 actual source PTS, and aligned 5,940 old valid anchors. No March9 scoring or original held reads. Retained only 8,380,260 bytes of anonymous compressed anchor vectors, no raw imagery, state buffers, identities, tracks or class logits.

All 20 per-source feasibility budgets passed. Four-thread cloud CPU resize/encoder wall sum 567.83s (7.41–65.97s per source), probe+decode 1,551.04s, transfer 1,273.56s including a recovered timeout. Peak 466,420 KiB; median compressed vector cache read 6.97ms. These are heterogeneous observed cloud run timings, not controlled device benchmarking. Full 20-source native decoding and transfer were the major runtime cost.

Comparison: old V26 maps pooled spatial mean/max (64 dims) versus MoViNet A0 fresh frame-pool mean/max at exactly the same observed windows (960 dims). Both use identical initial common parameters and the same masked width64 temporal pyramid, 8 epochs ×12 clips, seed2702, 96 optimizer steps; normalize with training-only moments. The input projection is necessarily larger for 960 dims, so this is schedule-matched, not parameter/FLOP-matched. The frozen MoViNet encoder is about 3.75M parameters, separate from the 100,364 trainable V28 head; old active encoder 12,356 plus old head43,020. Loss dropped 2.0464→.8023 old and 1.9710→.7772 fresh. Training wall 4.19s vs7.66s. Cached calibration forward 0.194s vs0.414s (8 clips), decoder .077s vs.058s.

Fixed threshold .65, temporal NMS .5, cap25 per clip/class. Exactly 16 calibration queries (10 positive), 119 observed provider events, 51 entry and 68 conversation, zero censored provider truths. Unlabeled queries are censored; only previously reviewed absence windows count as verified negative time. 

| Metric | Old features | MoViNet features |
| --- | ---: | ---: |
| Micro AP50 | .10606 | .13554 |
| Micro recall50 | .26891 | .34454 |
| Micro AP70 | .02744 | .02476 |
| Top IoU≥.5 | 2/10 | 3/10 |
| Candidates | 179 | 212 |
| Reviewed absence false alarm (class-seconds) | 26.57 / 154.67 | 0 / 154.67 |
| Entry AP50 | .18502 | .15156 |
| Entry top IoU≥.5 | 0/5 | 2/5 |
| Entry recall50 | .31373 | .33333 |
| Conversation AP50 | .12116 | .15276 |
| Conversation top IoU≥.5 | 2/5 | 1/5 |
| Conversation recall50 | .23529 | .35294 |

Paired group mean AP50 change +.06737 across five groups with positive truth, bootstrap 95% CI [−.00366, +.17546], includes zero. The fresh representation reduced observed absence alarms in these sparse reviewed contexts but cannot establish operational false-alarm rate (77.33s per class, only three reviewed group sources). Entry candidate count tripled (40→120); conversation count decreased (139→92). Tight boundary localization did not improve: conversation truth duration p90 147.83s, predictions old 33.20s and fresh 25.39s. Entry duration median truth 2.13s, predictions old 2.39s and fresh 2.02s. More capacity alone will not solve long-conversation boundaries.

Freeze SHA256 3fb2315cecc0bd57cdf22ccc2d964dd27ff73a92fa2d2d869ce4c0bfc0bfecf3. State SHA old 1de33744ae453ce3ea30231d7d4079ed59a983652853bcd6ac741e8f6d39a5a8, fresh 6be8ee42c79e1b6f4968f29f5b6d11568f81817463c7fc606cfac0f2c8c6ddd2; private only. Exact source/cache identifiers and report are included without weights. All 5 new regression tests pass. Current limitations: Kinetics/action domain mismatch, 3.75 sampled fps vs recommended 5, global whole-frame pooling loses spatial context, incomplete provider labels and sparse reviewed negative durations, only 12 training clips, differing input dimensions, and already studied calibration. Don't tune more thresholds on this cohort. Next independent development direction: predeclare new licensed fit-only site/group footage and compare short-event onset/offset and long-duration proposal decoder (segment boundary distribution or span aggregation) against incumbent; preserve original held seal. 
