# V13: cross-fitted distillation into original unified paired-slice model
**No default promotion; development-only.** Same sealed V9b development corpus, 25 sources / 15 conservative groups, 116 positive plus 75 sampled absent queries. Reserved independent test not used. Actual original shared causal V12 student, widened pair features to 71 (explicit 16D absolute intra-pair delta plus 16D mean × delta interaction) feeding trainable first paired-slice projection and shared causal encoder. 5,405 parameters, width24, 100 epochs, same fixed loss/threshold and exact native slice timings. No external LFM or Marlin weights/output training. External LFM3 native smoke is separately documented.

For every outer held-out group, remaining 14 groups deterministically divided into two 7-group sets; train V9b span quality rank and V11 negative-aware foreground/saliency/presence on one, generate targets on the opposite, then swap. Both the outer evaluation group and each individual target's group are excluded from each teacher's training. 30 actual pairs of teacher fits (60 component models), 15 student fits. Cross-fit audit lists exact teacher and target groups/query counts in result JSON. No in-sample teacher targets. V9b top3 geometry targets on paired native source frame ranges, blended with V11 exact aligned foreground/saliency, hard label weight .75, teacher .25 on positive frame labels; hard negative foreground/saliency remain zero and boundary mask remains zero. Presence hard labels .8, teacher .2 both classes. No new thresholds selected on the held-out groups. Three additional tests cover partition, pair features, and rejecting nonzero negative soft span targets.

## Actual development diagnostics
Preparation 81.268s, total crossfit and student CV 560.216s, CPU peak 298156 KiB, no laptop/GPU/NPU. The training losses are not a semantic benchmark.

| Model/gate | Positive qualifying candidates IoU>=.3 | False absent candidates | macro group best event IoU |
|---|---:|---:|---:|
| V11 own spans .8 |11/116|5/75|.04843|
| V12 own spans .8 |14/116|9/75|.05731|
| V13 ungated |13/116|18/75|.05532|
| V13 .5 diagnostic |13/116|14/75|.05532|
| V13 .8 primary |13/116|8/75|.04690|
| V13 .95 diagnostic |12/116|0/75|.03210|

At .8, query presence scores pass 62/116 positive and 8/75 absent; at .95 pass 42/116 positive and zero absences. The fused model's low recall does not justify selecting a stricter threshold after observing development data. Top1 0/116, top3 2/116. The distilled student does not recover the teacher's useful span geometry, and further weakens macro recall. Exact source PTS preserved. This failure reinforces the need for visual representation training/data, not deletion of negative guardrails or claims of presence.

## Reproduce
distill_unified_v13.py takes sealed manifest, old fixed4 and new dense directories, output JSON, using V9b/V11/V12 scripts and existing pinned local CLIP. Summary, inner group audit and ungated per-query evidence preserved. No media or raw embeddings/weights distributed.
