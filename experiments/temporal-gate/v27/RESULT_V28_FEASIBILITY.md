# V28 pretrained stream representation feasibility

**Both predeclared fit-only source cost/integrity gates passed. No localization quality claim or production promotion.**

The verified Apache-licensed 3.75M-parameter MoViNet A0 stream artifact (15.13 MB) ran via LiteRT 1.4.0 CPU XNNPACK, four threads. The old learned encoder is 12,356 actively used parameters; V27's 26,271 trainable temporal head was not included in those encoder counts. This V28 feasibility tests a different pretrained full-video input representation, not a billion-parameter model. The 480-d spatially pooled fresh feature is conditional on accumulated earlier state but is not cumulative class logits; mean/max across eight real frames yields 960 anchor features. It preserves the old valid anchor PTS exactly and retains no images, identities, tracks or raw file.

| Source (fit, March11) | Native frames | Actual sample PTS | Valid anchors | Native PTS probe | Decode | Resize + encoder | Cache read | Vector cache |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G639 16:35 | 9,002 | 1,125 | 297 | 36.485s | 25.467s | 19.028s | 6.83ms | 416,769 B |
| G330 11:50 | 9,008 | 1,126 | 297 | 46.474s | 41.551s | 17.209s | 5.54ms | 444,102 B |

Total 18,010 native decoded records, 2,251 actual sampled PTS and 594 exact valid anchors. Maximum native timestamp match error 0.3 microseconds. Per-frame inference inclusive host state I/O p50 7.08/5.99ms and p95 54.62/58.80ms. Peak process RSS 461,988 KiB (451.16 MiB). Initial 165MiB source transfer 137.57 s, second 185MiB 24.57 s; transfer, probe, and decode are not encoder time. Source hash and cache SHA verified and raw staging removed. These are observed cloud CPU measurements on two studied clips, not controlled mobile runtime or independent accuracy.

Synthetic reset generated bit-exact repeat outputs; dynamic nonconstant feature and 100 inference calls 1.228 s. Five code regression tests passed (cohort, letterbox, common initialization, invalid anchor mask, backward). Exact artifact rights, source set, and evaluation cap are recorded before observations in V28_FEASIBILITY_PROTOCOL.md. Full 12-train/8-calibration matched screen next, no March9 or held access.
