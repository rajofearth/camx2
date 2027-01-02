# V19 actual CCTV ingestion and training smoke

Two independently published licensed fixed-camera activity data families, MEVA (Kitware/IARPA, CC BY4) and OTW (STR, CC BY4), not the prior generic pilot. All eight clips training-only. The camera/date-disjoint MEVA holdout and earlier independent challenge remain sealed.

| Actual stage | MEVA | OTW | Total |
|---|---:|---:|---:|
| Complete clips | 4 | 4 | 8 |
| Original decoded visual frames | 36,018 | 5,868 | 41,886 |
| Verified timestamped CLIP samples (~2Hz) | 2,402 | 384 | 2,786 |
| Visual first-to-last extent | 1,200.200s | 196.011s | 1,396.211s |
| Retained annotated event intervals | 61 | 29 | 90 |
| Cache size | 2,294,999 B | 374,569 B | 2,669,568 B |

Training clips span 4 cameras/dates/building contexts from one MEVA facility and 4 visibly different OTW home/driveway viewpoints. Contact-sheet scene checks: MEVA bus-labelled indoor lounge, admin stairwell, hospital exterior parking/garage (explicit empty annotation), school stairwell; OTW vehicle/driveway, courtyard bicycle, yard carrying/cycling, road viewed in portrait video. Not eight independently verified actors/sites. OTW all one conservative training group, one source 28.5s (training only, never held evaluation). Original MEVA 399,998,460 bytes; OTW 49,709,268 bytes exact extracted members from 48MiB prefix. No bulk video fetch. Four MEVA AVIs each have two trailing decoded frames missing source timestamp, preserved as missing, no sampled frame manufactured or excluded in this batch. All sampled timestamps verified against available original decoder timestamps; maximum difference .0000003s MEVA, .001s OTW. MEVA source PTS starts .066667s; OTW starts 0 where present. Frame index annotation conversion retains both origin alternatives MEVA until independently resolved, and uses the overlapping portion for training positives. Good-status events only, not_good excluded; no blanket true absence inferred. See full per-clip metadata and per-event timestamp ranges (state.json, otw-state.json). All videos, partial archive prefixes and contact-sheet temporary files removed.

Measured MEVA encoding times by clip 47.79, 43.63, 96.76, 47.99 seconds (CPU only, one clip competed with OTW process), full source frame probe 24.08, 28.99, 19.65, 42.81s. Download first clip debug re-fetch not included in reported near-zero resumed-file time; remaining 21.32, 15.78, 100.75s. OTW audit+encode wall 22.13, 36.54, 8.52, 36.04s, per-source metrics in JSON. Total source count and sample count real; full 995 train manifest nominal 596,898 potential sampled points, **not acquired/decoded**.

## Actual train-only tiny shared temporal head

90 retained annotated event instances, 87 contained at least one sampled 2Hz frame. 10,133 query-frame training rows (912 positive, 9,221 weak temporal contrasts). No annotation-free class treated as a certified negative; inside label interval positive, ±2s exclusion, outside same activity interval weak contrast. Temporal query head 193 learned parameters, center-only 49; both trained 200 deterministic steps on the same rows; shared head over 10 features (raw query cosine, local pooled score, directional differences and local image change). Weighted train BCE center .69658→.49973, temporal .71020→.46540. Fits ~1.13s and ~1.08s. Bigger model can fit training better: this is **optimization smoke only**, not semantic improvement or external accuracy, and no learned weights promoted/published.

The source manifest, batch scheduler and exact cache schema enable additional free cloud batches. Preserve prior cache privately and do not train against sealed sources. Next stage: several hundred training clips stratified across camera/date and event support, 2Hz fixed + 4Hz event-window sampling where 2Hz misses short events, source-independent trial on new complete datasets/cameras, explicit audited hard absences and long clip localization. 600k unique actual encoded frames remains a multi-stage target; no fake count from nominal clip durations. Production unchanged.
