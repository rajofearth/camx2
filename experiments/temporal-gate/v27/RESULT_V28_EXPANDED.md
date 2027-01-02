# V28 expanded matched representation screen (73 original-fit clips)

**Complete, but mixed. Better pooled AP50 and short-entry localization; worse tight boundaries and reviewed absence errors. No independently established improvement or release.**

Exact immutable frozen expansion from the earlier 45/28 nested split, before additional ingestion. 45 train clips (22 camera/day groups), 28 March12 calibration clips (12 groups), previously studied fit, cameras may recur on different days. No March9 access/scoring or original held footage. Unique native decoded records 657,226, actual source sample PTS 82,152, exact common valid anchors 21,681. Anonymous global mean/max vector cache 30,505,957 bytes; no raw imagery, identities, tracks, stream state or class logits retained. Original 20 vectors reused at exact digests. Source hashes and old-cache identities match frozen records.

Accepted extraction-phase wall sums: resize+encoder 2210.58s, native PTS probe+decode 5750.10s, transfer 4335.77s. Phases overlap under bounded one-prefetch single-encoder pipeline, so do not add them into an end-to-end wall time or claim a controlled speedup. Peak 468876 KiB, typical compressed cache read median 7.03ms. Accepted encoder per source 7.41–90.42s. A real first cost-gate failure occurred on March12 G638 10:45: 162.976s >120s budget, p95 frame 681.17ms; same exact source and PTS on the single explicit retry ran in35.157s, p95 93.99ms, and produced **identical SHA256 62ef273c8044ec1dfdf1269979e8085ccfe9dd42c30627511e489e84df72e559**. Both attempts retained in extraction evidence; do not report all sources passed first attempt. Accepted phase sums exclude the failed timing attempt (reported separately). A transient S3 timeout was recovered using bounded partial transfer resumption; final size/hash verified, no raw retained. All final 73 caches pass fixed cost/integrity gate. 

Both matched arms same 45 source order, 8 epochs, seed 2702, 360 optimizer steps, AdamW .001, no new hyperparameter/threshold sweep. Head parameters old43,020, fresh100,364 (larger input projection, same common parameter initialization). Frozen MoViNet A0 3.75M parameters, separate from trainable temporal head. Old active encoder12,356 params. Old loss1.61075→.74349, fresh1.57421→.57363, not accuracy. Training runtime5.50s vs6.10s cloud CPU; cached calibration forward .1147s vs.1740s, fixed decoder .1028s vs.1084s; 28 clips, not encoder time. 

Fixed presence .65, NMS .5, cap25, 56 calibration queries, 25 positive query pairs and 202 observed provider intervals (63 entry,139 conversation; 1 censored truth). Provider annotations incomplete, no unlabeled predictions called definitively false. 

| Metric | Old | Fresh |
| --- | ---: | ---: |
| Micro AP50 | .07403 | .11026 |
| Micro recall50 | .23762 | .27228 |
| Micro AP70 | .02276 | .01483 |
| Top IoU≥.5 | 6/25 | 7/25 |
| Candidates | 357 | 472 |
| Reviewed absence time (class-sec) | 0/173.87 | 29.31/173.87 |
| Entry AP50 | .12135 | .14778 |
| Entry recall50 | .22222 | .31746 |
| Entry top IoU≥.5 | 1/10 | 4/10 |
| Conversation AP50 | .08635 | .11413 |
| Conversation recall50 | .24460 | .25180 |
| Conversation top IoU≥.5 | 5/15 | 3/15 |

Paired camera/day group mean AP50 difference **−.03034** across eight positive groups, bootstrap95% CI [−.18854,+.07793], includes zero. The positive micro AP gain is not a robust across-group result. Entry candidate count60→159, convo297→313. Entry median provider duration1.933s versus old 2.922s, fresh1.969s. Conversation provider duration p90 90.827s, old predictions26.624s, fresh24.891s. Fresh model's absence error is concentrated at G421 reviewed sampled contexts: 29.309s, conversation class only, within 86.93 reviewed class-seconds. No true verified negative generalization claim; sparse reviewed contexts are not independent event negatives. 

Exact training freeze SHA ae19cf8cd3c2fc9d5884a7c53622739a4b1c6c2a51b79914a8e15e73bbcca796, old private weights bfe9b7e35ea83608e3ffef6e92a8745600f49681e680d5942152be59d8a5f0c1, fresh4589e0de6c501071305a6d623418c1ce8e7882b45d73e86c1d409ca15bc4c5fc; no weights in source commit. Reproducible report and cache digest record are included. No original held or March9 access, production remains unchanged. 
