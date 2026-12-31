# Marlin-inspired CamX2 supervision (V8; experimental)
## What to reproduce
The [publisher's Marlin-2B card](https://huggingface.co/NemoStation/Marlin-2B) identifies the model as post-training of Qwen3.5-2B without replacing the video tower. It describes roughly 400,000 dense training annotations produced by a stronger Gemini teacher and selected human review, a separately tuned grounding dataset, fixed caption/find formats, supervised tuning followed by reference-free SimPO preference alignment on one H100. It reports mixed sources including ActivityNet, LSMDC, Charades/Ego, TREC-VTT, WebVid, HC-STVG, VidSTG and TimeLens, plus captions from YouCook2, COIN, GOT-10k/LaSOT. Its card reports Apache-2.0 weights but the repository is gated; the described curated corpus and training recipe paper were not verified public. We do not copy the dataset/weights, infer rights from metadata, or claim comparable benchmark results. No Marlin teacher invocation in this run.

Related primary works: [TimeLens](https://arxiv.org/abs/2512.14698) emphasizes cleaned temporal labels, timestamp text and verifiable reward; [Tarsier](https://arxiv.org/abs/2407.00634) improves temporal descriptions with carefully curated supervision over per-frame encoders; [SimPO](https://arxiv.org/abs/2405.14734) avoids a reference model via normalized sequence likelihood and target reward margin. Our small **pairwise ranking** loss is only inspired by the last approach: it is not VLM SFT or SimPO proper. Speculative token decoding cannot fix the video-encoding/semantic grounding bottleneck.

## Implementation & initial measured result
`atomic_supervision.py` validates immutable source digests, rights/attribution, training split, timestamp bounds, repeated atomic events, teacher identity/revision/license and explicit per-event review. The Marlin typed-result adapter maps chunk-local timestamps to source PTS; unparseable/absent find output remains unknown, not a negative. Model candidates are pending review and rejected by the training normalizer until reviewed. A missing annotation does not become source-level absence.

`preference_training.py` freezes the protocol before scoring (SHA-256 `c6806fd80bd0a2a935cb1130287fb37cca7c9b819fc643a306d8343bfbd8b98f`). It tests fold-only supervised fitting versus a fixed joint pairwise ranking objective: correct-window winners against three highest frozen CLIP scored nonoverlapping windows in the same source, excluding ambiguous overlap. Pointwise terms provide calibrated candidate score of 0.5 threshold; no test fitting. Forward/reverse controls and CLIP comparator use identical PTS. This is 1,026 learned coefficients for each fused forward or reverse model, not a trained multimodal LLM.

Initial actual cloud CPU run on prior 11 licensed development clips, eight groups, 86 queries, 1,861 window labels, 780 pairs: 7.06s preparation and 42.26s fold fit/scoring. 41 tests passed. Measured source-group held-out development results:

| Head | Top1/53 | Top3/53 | Merged hits/53 | Mean event IoU | Macro-group IoU | Absence false candidates/33 |
|---|---:|---:|---:|---:|---:|---:|
| CLIP | 7 | 15 | 7 | .05787 | .13020 | 18 |
| Forward pointwise | 4 | 8 | 15 | .15716 | .17280 | 15 |
| Forward preference | 4 | 7 | 15 | .12949 | .12672 | 15 |
| Reverse pointwise | 5 | 8 | 10 | .11096 | .11610 | 14 |
| Reverse preference | 5 | 9 | 6 | .08910 | .07753 | 14 |

The fixed preference objective degraded localization. No promotion, no generated checkpoint or production claims. Exact results in companion files. No reserved independent source touched.

## Data alternatives and next bounded batch
- [Perception Test](https://github.com/google-deepmind/perception_test), publisher's CC BY 4.0 filmed data: designated training split, selective ZIP member CRC and source hash, microsecond spans, verify actual PTS. Eight additional >=30 s clips fetched using 129,613,155 range bytes, no validation/test media extracted; same-script groups conservative, actor identity unavailable and source disjointness alone does not guarantee actor disjointness.
- [NVIDIA PhysicalAI-Human-1M-100K](https://huggingface.co/datasets/nvidia/PhysicalAI-Human-1M-100K), explicit CC BY 4.0 commercial/noncommercial, 100K hours and broader T2 segments. Pinned revision `ccac06e17db1d704f6083313f4589452ba46af32`. Three ungated publisher sample archives, 43.7 + 164 + 246 MB; actual sample flower is 27.868 s and excluded by long-clip minimum. Desk 35.467s and repair 59.967s have only one subtask index and missing subtasks dictionary, so **do not claim T2 ground truth** for these two. Visual annotation required; same vendor, distinct pseudonymous collector and scene verified by equality check. One viewpoint only, no unrelated metadata, source group task/session; no media published. Hashes checked against publisher manifest.
- [HubEgo-100K](https://huggingface.co/datasets/HubLabs/HubEgo-100K): 30,120 hours of contributor-recorded video currently published and 4.1M model-written spans, CC BY 4.0. Good next large source because it includes collector/recording IDs and per-episode transfers. Gated form requires personal data and communications consent; don't submit without authorization; step text needs factual review.
- [HoloAssist](https://holoassist.github.io/): CDLA-permissive 2.0 with fine/coarse human action annotations. Need bounded video-only transfer and confirmed source split; not obtained here.
- [Molmo2-VideoPoint](https://huggingface.co/datasets/allenai/Molmo2-VideoPoint): ODC-BY annotation collection and separate CC BY footage subset; dataset has mixed annotations/terms, GCS requester-pays download instructions; not selected for zero-spend training. Likewise public annotation licenses do not establish third-party media rights for ActivityNet/YouTube-based sources.

After new source review and extraction, freeze expanded manifest and evaluate this same objective and controls (no threshold search). Preserve reserved test; future promotion requires fresh independent sources including minimum 30 positive and 30 absent cases across at least ten groups, boundary overlap gate, honest abstention. User-specific/private footage is never transferred. 
