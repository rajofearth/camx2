# V27A: balanced focal, quality ranking, and contiguous-boundary development ablations

**Exploratory regression overall; no promotion and no V27 held access.** Exact preregistered day-disjoint split and all four arms executed. Original fit source group universe only; previously studied data, camera IDs recur across days, not independent venue/camera validation.

- Train 73 clips / 34 camera-day groups (March 5, 11, 12), dev 23 / 12 groups (March 9). Observed provider target intervals train entry218/conversation413; dev entry172/conversation174. Original 20 held clips untouched. Fixed split SHA `1273dd48a251e4d57232a7f13c6aa1b738b90e1ca96c068f7ac98f9216484478`.
- A/B/C all fresh seed2702, identical clip order, 8 epochs/584 optimizer steps each, same frozen anonymous visual features and four CPU threads. A and B 26,271 parameters, C 26,320 (+49). Actual CPU fit wall 53.07/50.32/56.51 s, process peak about 1,072,000 KiB; C has extra head and objective, so matched data/steps rather than exact FLOPs. D uses A's weights without training.
- Event-balanced target assignment audit: 703 assigned events across all six diagnostic classes, 726 observed events, 23 overlapping events without an assigned nearest-center anchor. No fabricated positive targets. Strong reviewed negatives only 15 distinct contexts in train and 4 in dev (2 dev camera/day groups); unknown/weak supervision remains separately marked. Negative review is insufficient for a release. New review contexts are not used retroactively in this frozen experiment.

## Fixed development evaluation

23 sources / 46 clip-class queries, 26 positives, 346 observed provider intervals. Same presence threshold .5, NMS IoU .5 and cap100 on A/B/C; C ranks with quality but preserves presence eligibility. D contiguous runs and cap100. Provider-label AP is based on annotation coverage, not definitive real-world precision.

| Arm | AP30 | AP50 | AP70 | Recall50 | Top IoU50 | Candidates | Reviewed FA seconds / 76.8 class-seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| A unchanged BCE | .2403 | .1230 | .0228 | .3671 | 6/26 | 1045 | 0 |
| B event-balanced focal | .1561 | .0915 | .0214 | .5434 | 4/26 | 3818 | 51.29 |
| C B + IoU quality rank | .1186 | .0708 | .0166 | .5145 | 4/26 | 3759 | 48.00 |
| D contiguous decoder on A | .0149 | .0048 | .0001 | .0173 | 3/26 | 63 | 0 |

Entry is a genuine development clue, not a net win: B raises entry AP50 .1202→.1619 and recall .3198→.6221, while conversation AP50 falls .1825→.0867, aggregate candidate count 3.65× A, and reviewed false alarm lasts 38.4/38.4 seconds conversation plus 12.89/38.4 entry. C does not fix ranking enough: entry AP50 .1014, recall .5930; conversation still 38.4/38.4 reviewed seconds flagged. D eliminates candidates but loses almost all event recall. Neither low candidate count nor higher recall alone is sufficient.

Paired camera-day group bootstrap on 11 positive groups: B-A AP50 group-mean difference +.0325, 95% interval [-.0422,.1184]; C-A +.0022 [-.0721,.1195]; D-A -.0393 [-.1947,.2039]. All cross zero. Micro AP50 regresses even though group-mean AP50 differs; no selective metric claim.

Cached forward 23 sources A/B/C/D: .755/.992/.765/1.041 s; candidate decoder .189/.419/.399/.025 s. CPU wall is measured in sequential runs, not controlled latency benchmark; D repeats A forward solely for measurement.

## Next nested calibration experiment

Do not repeatedly vary thresholds/objectives against March9. Reserve it untouched from further tuning. Predeclare nested calibration March12 (28 clips, 12 groups) and nested training March5/11 (45 clips, 22 groups), fresh temporal initialization for any fit. No held access, no claiming clean independent validation. The new nested training and calibration both are previously studied fit groups; threshold/decoder tuning metrics on calibration are development only. Use a fixed per-class score/quality threshold grid and candidate budgets (5/10/25/50) on nested calibration, with precision/recall, AP and verified negative time. Include high-precision supervision of quality from genuinely reviewed context and observed event coverage; do not treat unknown as negative. Selection must be predeclared and threshold comparison acknowledged as calibration, not generalizable gain. If independent negative context review is inadequate, retain abstention/no promotion rather than optimize only positives. No final held consumption.

Exact private arm state SHA256 A `dacc765116eb92af75526c000f705cd04f6bc4b7018119f8af3a9f75133b9b01`, B `1b8df3bcc005e1d425bfc4f80fe416e3d9abeb64f825025c615d1b5b75b68fb3`, C `8c9a33ec5d9f5fd374354a875b1cb407a8d05c22d0afb0b9a585b835fc0d0d4d`; no weights published. Detailed aggregate and grouped metrics, freeze and exact optimizer logs in `dev-ablation-report.json`.
