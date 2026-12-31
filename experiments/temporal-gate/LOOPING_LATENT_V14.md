# V14: actual tied latent-loop temporal refinement
**Development-only, not verified presence or production.** Inspired by [VLoop](https://arxiv.org/html/2611.40542v1) and [Recursive CLIP](https://arxiv.org/abs/2610.34563): reuse a core on latent memory and supervise multiple depths rather than repeatedly re-encoding video or relying on lengthy generated text. Original implementation, not a reproduction or use of their weights. VLoop's reported FLOPs/accuracy/runtime refer to their own backbone, not ours.

One actual cached query-conditioned 71D paired-PTS feature pass (V12/13 real source points, not video encoding during loops). Learnable 16D projection yields anchored slice tokens. Two fixed trainable latent memory slots initialized with the query-conditioned cached mean. At each loop the slots cross-attend cached slice tokens (softmax per source/query, never across source sequences); update with a core, then shared frame/presence readout. Cached video tokens never change and no media re-decoded. Only latent slots recur; output readout recalculated at each depth for foreground/occupancy-saliency/positive-only boundaries and query presence. All exits jointly supervised with same hard labels and group/class weights from V11. No adaptive exit choice, no tuning of gate/depth from observed results, no teacher or language generation. V14 intentionally isolates looping effect using hard labels only rather than mixing V13 teacher supervision. Finite difference, cache/parameter equality and no cross-group attention tests passed.

## Comparison
Fixed same 15 conservative held-out source groups (25 reviewed licensed development recordings); 116 positives and 75 sampled absent queries. 45 actual trained models, three variants per group, 40 fixed train epochs, same seed14, LR .004. Single-pass and four tied loops have exactly 2,341 parameters; untied same four iterations 3,925 parameters (40.36% more parameter saving for tied relative to untied). Shared token projection/readout in all variants; only latent update core changes tying. Preparation 9.846s, CV 312.502s, peak261068 KiB, CPU-only. No reserve consumed.

| Model/exit | Ungated positive matches / absent candidates | .8 primary pos matches | .8 absent candidates | .8 macro IoU |
|---|---:|---:|---:|---:|
| Single 1 |15 /16|15/116|10/75|.08161|
| Tied 1 |21 /23|19/116|8/75|.10023|
| Tied 2 |23 /20|23/116|10/75|.11094|
| Tied 4 |22 /18|22/116|12/75|.10864|
| Untied 1 |19 /21|16/116|9/75|.08862|
| Untied 2 |24 /21|23/116|10/75|.12474|
| Untied 4 |21 /16|21/116|12/75|.12533|

Qualifying candidate = overlap at least .3 IoU with one labeled event, not verification. Tied loop2 improves positive candidate hits vs same-parameter standalone single without increased absent count, and matches untied loop2 hit counts with materially fewer learned parameters; macro IoU remains worse than untied loop2. Additional loops do not monotonically improve quality, with tied4 adding two false candidates and one fewer hit than tied2. Absolute positive coverage still poor, residual absent matches and no independent test. All depths and fixed diagnostic .5/.95 thresholds are retained in metrics, rather than selecting best development exit. No promotion or change to original app default.

## Timing (cached numeric model only)
Held-out batch size varies 5–52 queries. Median full held-out query batch model forward including cached linear projection and each loop/readout: single1 1.057ms, tied4 4.054ms, untied4 3.975ms. Median cached projection: .156/.278/.256ms. Median tied steps .935/.749/1.108/.738ms. These are observed per-batch model operations, exclude actual video ingestion, CLIP preprocessing/text embedding, proposal NMS and app overhead, and are NOT end-to-end video latency. Maximum untied loop wall .310s due shared cloud variability; all per-fold timing values preserved. Fit totals single36.051s, tied118.771s, untied154.963s. No 1.2% claim or assumption about Snapdragon/NPU.

## Reproduce
looping_latent_v14.py sealed manifest, old fixed4 and expanded dense directories, output full JSON. Four tests; summary and all 7 per-query exit results preserved. No raw media, cached visual vectors, pretrained model files. Future adaptive exits need stopping rule learned on proper inner groups with explicit accuracy versus loop cost, then evaluated on independent sources; this trial does not select favorable depths posthoc.
