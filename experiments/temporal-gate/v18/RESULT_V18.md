# V18 held-domain results — candidate-only

See [acquisition and split](DIVERSE_PILOT_V18.md) and [complete per-query results](geometry-pilot-results.json). Six independent creators/environments and six activity domains; four train sources (24 queries), two held domains (13 queries: seven positives and six sampled scene-absence contrasts). No prior challenge accessed; test labels and split frozen before scoring. Label SHA256 ab66abfe090b5f5600df21e58551aba9ec562f20224faa03c2274582c3808219.

| Model | Ungated top1 IoU >= .5 | Gated positives IoU >= .5 | Gated absent candidates | Mean top1 positive IoU |
|---|---:|---:|---:|---:|
| Raw CLIP | 0/7 | 0/7 | 0/6 | .00769 |
| V9b geometry, trained on diverse cohort | 1/7 | 0/7 | 0/6 | .08144 |

Train-family-only out-of-fold presence calibration, fixed .8 presence floor, .5 span floor. 8,382 training proposals; 15,279 held proposals. No threshold tuning on held domains. The only ungated hit is basketball players gathering near the left hoop: approximate annotated playback interval [1.502,15.549] seconds, raw CLIP [9.042,9.543] (IoU .0357), geometry [6.039,14.047] (IoU .5701). The geometry candidate was **rejected** by the gate (presence .4394), correctly not exposed as confirmed evidence. A nonresponding system can achieve 0/6 absent false candidates, so that number is not a useful demonstration of negative-query accuracy.

Actual CPU-only cloud wall times: 85.621s decode and timestamp audit, 43.762s vision encode including initialization, 4.857s query preparation, .132s model fitting, .0206s held scoring. Peak process RSS 394,252 KiB. Per-source visual encoding times: pottery 4.819s, rail 4.291s, fish 5.005s, robot 4.137s, EVA 20.599s, basketball 4.415s. 600 sampled native frames across 299.146533s visual extent; all match original FFprobe PTS, with documented per-source playback origin. No audio decoding or user laptop usage.

This is a tiny pilot and a decisive failure to show usable cross-domain localization. More independent scenes and action contrasts, not merely additional clips from one scripted dataset, are necessary. CLIP cosine geometry cannot reliably infer action duration here; the gate prevents unsupported assertions, but rejects all positives. No learned foundation model fine-tuning, no production changes, no promotion. A useful next corpus needs multiple creators/sessions per domain plus new complete held domains and temporally precise human-reviewed positives/absences. Preserve the independent V15/V16 challenge.
