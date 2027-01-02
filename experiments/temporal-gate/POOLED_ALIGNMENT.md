# Pooled video-text alignment V7 (development only)
The 480-dimensional external MoViNet pooling state was extracted from the publisher's frozen A0 stream int8 model. Each two-second window starts from reset state, and count-normalized pool outputs are L2-normalized; forward and reversed sequences are independently processed. All 1,889 source timestamps, 254 window spans and earlier forward/reverse logits match exactly, across 11 consumed clips and eight provisional source/script groups. No reserved data used. See VIDEO_BACKBONE.md and ADAPTIVE.md for source attribution, licenses, official model download, and fixed sampling provenance.

The pre-scoring frozen protocol SHA-256 is `4bfd8306bbd595b9cee1b73f26c7d323c48f01330fb1df9f133b87ce1a5f5398`. The actual feature extraction took 236.14 s across all separate cloud processes including decode, model setup and two directions, longest peak RSS 82,996 KiB, maximum eight buffered frames, and 150,689 total bytes of local compressed feature caches (not distributed). The feature preparation, 8-fold fit and descriptive training-all checkpoint took 5.53 s, 7.38 s and 0.68 s respectively. Not a controlled runtime comparison.

A regularized learned bilinear head uses fixed 32D projections for 480D vision and 512D text, standardized outer products, fold-only supervised fits and exact prior source split/protocol. 1,861 labeled query/window pairs. Forward/reversed heads have 1,025 parameters each; fusion adds raw CLIP and original class-bridge scores (1,027 parameters). A score greater than 0.5 does not prove presence.

| Method | Top1 / 53 | Top3 / 53 | Merged positive hits / 53 | Event mean IoU | Group macro IoU | Negative candidates / 33 |
|---|---:|---:|---:|---:|---:|---:|
| Pooled forward | 5 | 10 | 15 | .14252 | .14478 | 16 |
| Pooled reversed | 4 | 7 | 10 | .11599 | .11457 | 16 |
| Pooled fusion | 5 | 8 | 15 | .15392 | .16816 | 16 |
| V6 CLIP + forward bridge | 8 | 11 | 13 | .12738 | .17529 | 14 |

Direction dependence is observable, but V6 has stronger macro score and fewer false candidates. All heads fail quality gate; no default/app changes. Train-all checkpoint is necessary only for experimental inspection, never production verification. The query CLI requires an explicit experimental flag and returns unverified candidates with exact source PTS; complete windows are strictly constrained to requested time range. Absence is not asserted. Train-only smoke for Folding something in video_11430 over 12–32 s returned five candidates, not a generalization test. 33 unit tests passed.

Reproduce: use the same pinned model, dataset manifest and fixed4 feature caches as V6; run `movinet_pooled.py --help`, `pooled_alignment.py --help`, and `query_pooled.py --help` for entry points. Per-query/fold details and checkpoint are accompanying JSON; no media, pretrained weights, or per-video embeddings published. Next: source-diverse human-reviewed atomic event annotations and counterfactual preference pairs; independent test remains sealed.
