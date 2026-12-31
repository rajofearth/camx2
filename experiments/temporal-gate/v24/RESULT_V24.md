# V24 — bounded local motion-feature sequence adaptation

Reuse 30 fit-source V21/V22 cached 480D 2s MoViNet motion features. No new video downloads, no dev or official holdout data loaded. This is local appearance/motion-feature similarity, **not** spatial trajectory, tracked pose, identity association, or actual optical flow. Adjacent overlapping windows must start .75–1.25s apart; mutual cosine-nearest proposal embeddings above .75 associate only one neighbor on each side. No association across source or beyond adjacent windows. Teacher regions similarly matched without action label in matching. Ordered input includes center, signed next-minus-previous 480D embedding delta, average neighbor-minus-center 480D, two availability flags (1442D). Missing neighbor becomes center. Orderless control uses absolute delta and any/both available flags; same dimensions and same training. One second look-ahead: recorded-video diagnostic, not live mode. Keep V23b hard-negative fit, source balancing, regularization and label rules fixed.

Diagnostic on the identical 55 source/action queries from 20 camera/day groups, 2,133 positive, 5,134 other-labeled, 450 opposite-action windows. Regional opposite AUC uses the identical 33 queries. All are fit-only held-camera/day comparison, evaluated on matched annotated-region-covered windows, not full search, and weak negatives are not certified absence.

| Metric | Center V23b | Ordered V24 | Orderless V24 |
|---|---:|---:|---:|
| Actual proposal AP | .46513 | .47550 | .45583 |
| Actual proposal AUC | .63967 | .64791 | .63712 |
| Best point hit | 29/55 | 29/55 | 28/55 |
| Oracle regional AP | .55613 | .59408 | .59036 |
| Oracle regional AUC | .81093 | .84561 | .84296 |
| Oracle best point hit | 30/55 | 30/55 | 28/55 |
| Regional weak-other AUC | .79855 | .83129 | .82750 |
| Opposite regional AUC | .62115 | .70254 | .71359 |

Global baseline unchanged. The annotated-region oracle is diagnostic only; it takes max across all annotated teacher regions, never used at real inference. Actual proposal embeddings 10,796 total: 7,828 predecessor and 7,828 successor matches, 6,116 both (56.65%), 9,540 any (88.37%). Teacher 8,979 total: 7,382 predecessor/successor, 6,486 both (72.24%), 8,278 any (92.19%). This is only embedding-match coverage, not physical track accuracy or action localization recall.

Ordered actual proposal AP +.01037 and AUC +.00824 vs center, point hit unchanged. Descriptive grouped bootstrap (20 camera/day groups, resample groups with replacement 10,000 times, seed24, preserve within-group query multiplicity): AP change central95% [-.00254,.02527]; AUC [-.00340,.02249]. Ordered vs orderless AP +.01967 interval [.00632,.03365]; AUC +.01079 interval [-.00562,.02663]. These are exploratory intervals on a reused fit corpus, not independent confidence claims. Orderless opposite AUC beats ordered: context/variation improves class discrimination, not evidence that signed direction itself solves reverse action. Actual proposal gains small and uncertain; no new dev scoring or promotion. CPU diagnostic wall 106.88s ordered, 118.94s orderless, baseline 62.92s. No extra raw transfers.

Next bottleneck remains actual spatial support, stronger temporal action-specific backbone/region supervision, and true motion alignment. Use camera-domain source-diverse pose/optical-flow or spatially aligned region features measured on fit only, **not** another repeated pooled-vector variant. Obtain a different licensed fixed-camera source family for an independent external challenge before any claim of robustness. V21 dev and sealed holdout unchanged. No default changes.
