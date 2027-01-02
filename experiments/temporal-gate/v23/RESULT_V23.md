# V23 — diagnose and cheaply improve action discrimination on fit-only groups

No V21 development cache was loaded and no official holdout was accessed. Use the 30 existing fit clips, group by camera/day; train V22 teacher head on all other groups, evaluate only query/source pairs having both a positive and another labeled activity in windows with at least one annotated region. The regional oracle takes the maximum score across **all** available annotated teacher regions, not the matching ground-truth region. This is diagnostic only; teacher regions are never available at real inference. Actual proposals and global use same matched windows to isolate representation coverage. Weak other labeled regions are not certified negatives; opposite-labelled regions exclude windows containing the queried action. No new data, no threshold change.

55 evaluable queries, 2,133 positive and 5,134 other-label windows, 450 opposite-label windows. Mean per-query metrics:

| Method | Baseline V22 | Add opposite teacher as hard negative |
|---|---:|---:|
| Actual proposal AP | .46243 | .46513 |
| Actual proposal ROC-AUC | .63535 | .63967 |
| Actual proposal best point hit | 27/55 | 29/55 |
| Annotated-region oracle AP | .54737 | .55613 |
| Annotated-region oracle ROC-AUC | .81118 | .81093 |
| Annotated-region oracle best point hit | 28/55 | 30/55 |
| Global AP | .34119 | .34119 |
| Global ROC-AUC | .52762 | .52762 |
| Global point hit | 12/55 | 12/55 |
| Regional weak-other AUC (55 queries) | .80035 | .79855 |
| Regional explicit opposite AUC (33 queries) | .59432 | .62115 |

Original code trained on actual proposal labels and positive teacher regions, but did not directly learn negative teacher regions. Single predeclared variant adds teacher regions whose action label is the explicit opposite of the query, and only if the query isn't simultaneously annotated. Classifier, source balancing, geometry support and dataset fixed; no inference geometry and no new fit threshold. Fit-only diagnostics around 58 and 63s cloud CPU.

Interpretation: 17.6-point absolute ROC-AUC gap between actual proposals and oracle implies substantial spatial support loss; teacher coverage itself remains modest (41.24% loose fit region support V22). Opposite hard negatives improve teacher discrimination 2.68 AUC points, with barely 0.43-point actual proposal AUC gain and +2/55 point hits. This is weak developmental evidence, **not** a production improvement or independent test. Oracle still fails roughly half of best-point hits and opposite directional class separation remains poor. The next meaningful alternative should use actual low-cost motion-aligned region sequences, or better spatial proposal coverage measured in fit only, and explicitly encode temporal direction. More same pooled MoViNet features alone are not a solution. No default changes.
