# CamX2 research lab

**Research, not a deployed model.**

The app does not automatically load any temporal experiment. Results use distinct datasets, protocols and runtime stages; cross-study speed/accuracy comparisons are not implied. Reports retain failed approaches, exact source rights, metrics and reproducible commands. Raw recordings, source frames and private checkpoints are excluded.

## Early temporal retrieval and benchmarks

- [Long-video CLIP indexing](long-video-index/README.md)
- [Native / quantized whole-video experiments](temporal-models/README.md)
- [V1–V2 temporal gate](temporal-gate/README.md)

## Temporal inference and data scale

- [V3 motion fusion](temporal-gate/V3.md)
- [V4 encoder](temporal-gate/V4.md)
- [Perception Test expansion](temporal-gate/PERCEPTION.md)
- [Dense sampling](temporal-gate/PERCEPTION_DENSE.md)
- [Native CLIP sampling](temporal-gate/NATIVE_ARM64.md)
- [V5 adaptive sampling](temporal-gate/ADAPTIVE.md)
- [V6 native MoViNet](temporal-gate/MOVINET_NATIVE_ARM64.md)
- [V7 pooled alignment](temporal-gate/POOLED_ALIGNMENT.md)
- [V8 timestamp preference](temporal-gate/MARLIN_RECIPE.md)
- [V8b expanded atomic supervision](temporal-gate/EXPANDED_ATOMIC.md)
- [V9 multi-scale localization](temporal-gate/MULTISCALE_BOUNDARIES.md)
- [V9b HABIT span model](temporal-gate/HABIT_SPAN_MODEL.md)
- [V10 compact verifier](temporal-gate/VLM_VERIFIER_V10.md)
- [V11 saliency](temporal-gate/NEGATIVE_AWARE_V11.md)
- [V11b cached visual verification](temporal-gate/VERIFIER_CACHE_V11B.md)

## Unified representation and looped latent state

- [V12 shared causal encoder](temporal-gate/UNIFIED_CAUSAL_V12.md)
- [LFM3 native-video smoke](temporal-gate/LFM3_NATIVE_SMOKE.md)
- [V13 crossfit distillation](temporal-gate/DISTILLED_UNIFIED_V13.md)
- [V14 shared latent loops](temporal-gate/LOOPING_LATENT_V14.md)
- [V15 adaptive halting](temporal-gate/ADAPTIVE_HALTING_V15.md)
- [V16 native video representations](temporal-gate/REPRESENTATION_ADAPTER_V16.md)
- [V17 scaled action corpus](temporal-gate/v17/SCALED_CORPUS_V17.md)
- [V18 cross-domain localization](temporal-gate/v18/RESULT_V18.md)

## Fixed-camera and CCTV focus

- [V19 staged CCTV corpus](temporal-gate/v19/RESULT_V19.md)
- [V20 region motion](temporal-gate/v20/RESULT_V20.md)
- [V21 temporal action regions](temporal-gate/v21/RESULT_V21.md)
- [V22 scaled supervision](temporal-gate/v22/RESULT_V22.md)
- [V23 fit diagnostics](temporal-gate/v23/RESULT_V23.md)
- [V24 ordered motion sequences](temporal-gate/v24/RESULT_V24.md)
- [V25 physical optical flow](temporal-gate/v25/RESULT_V25.md)
- [V26 spatial action maps](temporal-gate/v26/RESULT_V26.md)
- [V27 cached multiscale design](temporal-gate/v27/README.md)
- [V27 42-clip fit snapshot included in the consolidated default branch](temporal-gate/v27/RESULT_42_FIT.md)

### Subsequent research (pinned snapshots, 2 January 2027)

- [V27 complete 96-source experimental fit and failure diagnosis](https://github.com/rajofearth/camx2/blob/5e3fb5b64d59f3e2a89d32cb29b7953bf5fffacf/experiments/temporal-gate/v27/RESULT_96_FIT.md)
- [V28 matched representation ablation, 12 training and eight calibration clips](https://github.com/rajofearth/camx2/blob/d517806d7f54a63af4084e89818b4e6a573756df/experiments/temporal-gate/v27/RESULT_V28_MATCHED.md)

The later reports are pinned to their exact research-branch commits; the consolidated default retains its original experiment snapshot and stable runtime. Full fit coverage, optimization and fit-only calibration do not demonstrate independent accuracy. No held footage was accessed and no model promoted in either report.

## Source history

All public branch tips in the consolidation snapshot are reachable from the candidate commit; the original default branch is retained as first parent. [Integration provenance](../docs/INTEGRATION-2027-01-02.md).
