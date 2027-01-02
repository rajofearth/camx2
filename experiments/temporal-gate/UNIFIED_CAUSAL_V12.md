# V12: original unified paired-slice causal prototype
An actual compact temporal model, not an LFM derivative, VLM or production release. The [Liquid LFM3 technical report](https://arxiv.org/abs/2612.00514) and [LFM3-VL-2B model card](https://huggingface.co/LiquidAI/LFM3-VL-2B) describe 1.92B parameters, including 164M vision encoder and 25M projector; 24 LM layers mixing 13 gated convolutions, five sliding-window attention and six global attention layers; 14 vision layers, mixing eight gated depthwise convolutions and six bidirectional attention layers. Native video uses temporal paired slices and text timestamps; default 2 FPS. LFM3-VL license [LFM Open License v1.0](https://www.liquid.ai/lfm-license) permits research and conditioned commercial use, not Apache. This independent experiment copies no code or weights from Liquid. Its short conv, local causal mean and global prefix mean are inspired-by components, not faithful attention or a claim of LFM architecture equivalence.

## Architecture
Actual fixed4 CLIP PTS paired sequentially, no fake duplicate when odd frame remains. Each slice's 39 query-conditioned features include frozen 16D projected visual-text interactions, within-pair delta, cosine stats, actual elapsed times, within-pair gap and frame count. The first layer is shared 24D hidden projection. Previous two slices go through short gated convolution; causal 4-slice local mean and whole-prefix mean provide two contextual scales. Gated blend produces shared state used by foreground, occupancy-saliency proxy, positive-only start/end and explicit query presence heads. No future feature available to hidden state at a slice; the slice only appears after its second observed frame (or singleton tail). Whole-recording presence is pooled mean/max at end of observed sequence, not a live absence assertion. Candidates remain approximate sample cells, actual underlying source PTS exported for each proposed span. Width24, 4,637 parameters, fixed seed12, 100 full-batch Adam steps, lr .004. Data and objective class/group weighting as V11. Four finite-difference, causal prefix, odd-tail and absent-mask tests passed.

## Frozen development results
Same V9b sealed manifest, 25 clips and 15 conservative source groups, 191 queries (116 positive, 75 sampled absent). Each of 15 folds trained only on other source groups; unrelated reserved independent test untouched. 4,028 native sample PTS become 2,019 actual temporal slices. Label-oracle IoU>=.5 covers 189/191 intervals (mean .79717), vs V9b 191/191. This is a geometric ceiling, not model performance. Preparation 32.417s, actual CV 353.046s, peak 262032 KiB cloud CPU. The aggregate loss falls in all folds, not evidence of generalization.

| Model/gate | Positive qualifying candidates | False candidates on absent | Macro best event IoU |
|---|---:|---:|---:|
| V9b rank/nested primary .8 |0/116|0/75|0|
| V11 own spans, .8 |11/116|5/75|.04843|
| V12 own spans, ungated |15/116|24/75|.05918|
| V12 .5 diagnostic |15/116|17/75|.05918|
| V12 .8 primary |14/116|9/75|.05731|
| V12 .95 diagnostic |13/116|2/75|.04884|

V12 .8 presence passes 70/116 positive and 10/75 absent queries; its own .8 candidate matches 14/116 only. Top1 3/116, top3 8/116; still inferior V11 presence selectivity and V9b span geometry. No threshold selected based on results; no default promotion. See V11 posthoc combination only as separate development exploration, not a production benchmark. No user-facing claims of verified event presence or absence.

## Reproduce
unified_causal_v12.py takes V9b manifest, old fixed4 index directory, expanded dense index directory, and full output JSON. Full aggregate metrics and ungated per-query results retain precise candidate source PTS. Original NumPy architecture and losses are inspectable. No model weights, media, or raw visual features distributed. Next: jointly distill group-excluded V9b span geometry and V11 presence into shared encoder with carefully nested teacher fitting (teacher must not use outer holdout, nor in-sample targets when assessing generalization), without changing the fixed thresholds.
