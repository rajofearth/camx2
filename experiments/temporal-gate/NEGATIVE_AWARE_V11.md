# V11: learned joint negative-aware saliency/presence seq head
Development-only. Same sealed 25 licensed source clips, 15 conservative source groups, 191 queries (116 positive, 75 sampled whole-source absent) as V9b. All 15 leave-one-group-out folds; no reserved independent test consulted, no threshold tuning. No downloaded checkpoint or borrowed code. [Moment of Untruth, WACV 2025](https://openaccess.thecvf.com/content/WACV2025/papers/Flanagan_Moment_of_Untruth_Dealing_with_Negative_Queries_in_Video_Moment_WACV_2025_paper.pdf) motivates joint foreground/local saliency and explicit reject training, with no boundary loss for negative statements. Their [repository](https://github.com/keflanagan/MomentOfUntruth) uses SlowFast+CLIP features and separately downloadable weights, with no visible root license; not fetched, incompatible with our pinned CLIP-only inputs. Their data/metrics are not comparable here. Negative categories here are mixed sampled visual absences, not a validated independently balanced in-domain/out-of-domain set.

## Architecture and training
Original NumPy network: 60 actual query-conditioned ordered features (frozen seeded random projection of image/text products, past/center/future local context, similarity stats and actual temporal positions), shared 32 tanh units, four frame heads (foreground, occupancy-based saliency proxy, begin/end) and query presence via shared sequence mean/max pooling. 2,149 total learned parameters, Adam-like 100 full-batch steps, seed11, fixed learning rate .004, per-group balanced training weights. Zero foreground and saliency for explicitly absent queries; boundary losses masked on every negative query. The proxy is label-derived local interval occupancy rather than human highlight annotations. Finite-difference tests verify shared parameter gradients plus boundary mask. Source groups exclusive to train/eval; standardization fit only training groups. Preparation 10.471s, 15-fold fit/score 59.061s, peak 266336 KiB, no GPU/laptop/NPU. Loss decreases in all folds, not evidence of semantic quality.

## Results (all development)
| Method/gate | Qualifying positive candidate (IoU >=.3) | Absent candidate | Macro group best-event IoU |
|---|---:|---:|---:|
| V9b rank, ungated | 77/116 |75/75|.43545|
| V9b nested presence .5 |51/116|34/75|.28250|
| V9b nested presence .8 |0/116|0/75|0|
| V11 own spans, ungated |19/116|30/75|.07722|
| V11 own spans, .5 |13/116|11/75|.05688|
| V11 own spans, .8 |11/116|5/75|.04843|
| V11 own spans, .95 |10/116|2/75|.03879|

The V11 explicit presence head passes 79/116 positive and 13/75 absent queries at .5; passes 62/116 positive and 5/75 absent at .8; 46/116 positive and 2/75 absent at .95. It produces poor own localization despite better rejection, top1 hit only 1/116. Neither presence scores nor candidates verify factual presence/absence. Do not promote.

## Posthoc exploration: V11 presence + V9b rank
Both component scores are generated out-of-fold on identical held-out source groups; no held-out query was used to fit that fold's components. Combining them was selected after inspecting V11 localization, therefore exploratory development, not a confirmatory model result. The original thresholds were used unchanged.

| Gate | Qualifying positive candidate | False absent candidates | Macro |
|---|---:|---:|---:|
| .5 |45/116|13/75|.29027|
| .8 |36/116|5/75|.24329|
| .95 |26/116|2/75|.15608|

This suggests a useful separation of presence/retrieval learning, but recall remains low and residual false candidates exist. Independent validation on new diverse licensed source groups, fixed strategy, verified in-domain difficult negative annotations and out-of-domain labels are needed before even considering a default. The previous fail-closed production behavior remains unchanged.

## Reproducibility
negative_saliency_v11.py takes manifest, old fixed4 index directory, expanded dense index directory, output JSON. negative_hybrid_v11.py takes that full JSON, original habit_proposal_trial full JSON, and output JSON. Summary and ungated per-query predictions saved so thresholds can be audited. The hybrid .8 score list and summaries preserve its exact result. Four new tests passed. No media, raw features or third-party checkpoints redistributed.
