# V27B nested calibration: narrow candidate budgets and boundary-aware peak proposals

**Exploratory calibration only, no selected production model.** March9 development and all original V27 held sources not scored. Fixed nested train March5/11 (45 clips, 22 camera/day groups), calibration March12 (28 clips, 12 groups) from previously studied original fit; source IDs/caches frozen before fitting. Seed2702, 360 steps each fresh A/B, same frozen V26 maps and optimizer. Exact freeze SHA 176b0e71e171739240481cc5011ae14e71b22ee586702bef0283d2d0b009acdd. Training CPU wall A 28.21s, B 54.76s (model and steps matched, wall not matched guaranteed load); both 26,271 trainable temporal head parameters, private weights 115,158 B each. No new learned decoder for B-peak-boundary.

Manual review: 150 actual sampled model-resolution observations in four separated windows on one previously unreviewed fit-only camera/day group. Visible indoor field unoccupied during reviewed windows; not exterior/occluded areas. Four local contexts are not four independent hard-negative events. Exact source SHA verified and raw/temporary sheets deleted. New review metadata remains separate from original V27 and V27A frozen records. Nine reviewed intervals in four nested calibration groups total 86.933 observed seconds per class. No certification of whole source or unsampled context.

## Fixed budget at threshold .50

Cells AP50 / recall50; caps are per clip/class. Entry (63 observed provider events) and conversation (139 observed events, one censored) measured on same 28 calibration sources; 96 registered profiles completed (3 methods ×4 thresholds ×4 caps ×2 classes). Results are in nested calibration, not independent held/generalization.

| Class | Method | cap5 | cap10 | cap25 | cap50 |
|---|---|---:|---:|---:|---:|
| entry | A-NMS | .0007/.016 | .0004/.016 | .0002/.016 | .0009/.048 |
| entry | B-NMS | .0019/.032 | .0095/.095 | .0285/.270 | .0387/.413 |
| entry | B-peak-boundary | .0215/.095 | .0214/.111 | .0249/.159 | .0261/.190 |
| conversation | A-NMS | .0820/.108 | .1143/.165 | .1503/.259 | .1839/.360 |
| conversation | B-NMS | .0217/.065 | .0444/.129 | .0917/.252 | .1371/.410 |
| conversation | B-peak-boundary | .0287/.079 | .0311/.122 | .0701/.245 | .0902/.331 |

At cap5 B-peak-boundary improves entry AP/recall compared to B-NMS and top query goes 0→1/10, but by cap25 recall falls .270→.159, and candidate count is still 530 vs 544. At conversation cap25 peak-boundary raises reviewed false-alarm duration 25.81→44.80s while AP falls .0917→.0701. A-NMS remains stronger for conversation. Peak heuristic isn't a general solution.

Calibration confirms class-specific score distributions shift with focal objective:
- Entry positive median A .8744, B .6546; reviewed negative median A .0526, B .4405.
- Conversation positive median A .9238, B .7329; reviewed negative median A .0840, B .5399.
Reviewed negative distribution is local sampled context, not all negative events. Unknown and weak scores not treated as certified absences.

Predeclared exploratory feasibility constraints (recall≥.25, reviewed negative time≤10%, cap≤25) select below only as calibration candidates, not authorization for use:
- Entry B-NMS threshold .65 cap25: AP50 .02849, recall .26984, top0/10, 301 candidates, 0/86.933 reviewed seconds flagged.
- Conversation A-NMS threshold .65 cap25: AP50 .15032, recall .25899, top3/15, 369 candidates, .877/86.933 reviewed seconds flagged.

Poor rank and coverage even in calibrated development prevent promotion. No additional same-dev threshold search. Next investigate better input representations and learned temporal proposals under newly versioned fit-only experiments. Preserve original V27 held seal.

Exact private A weight SHA 22b865c4b1b4448fceb11272f240bea4386cb0313876c9ad59d0f5fa4083d502, B SHA bc85575fa51955ab3dd58b91de813677a12a68483d7aa42090c27295b008862a. Exact report and source cache IDs in nested-calibration-report.json; no weights or footage in source.
