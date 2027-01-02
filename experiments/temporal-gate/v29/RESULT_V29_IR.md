# V29 separate thermal IR modality feasibility

**Technical pass only; no IR semantic accuracy, night-camera or production claim.**

Two exact fit-side public training MEVA drops-123-r13 IR sources (distinct cameras/dates), school G474 March5 and hospital G476 March11. Provider [camera table](https://gitlab.kitware.com/meva/meva-data-repo/-/blob/master/metadata/meva-clip-camera-and-time-table.txt) labels these cameras IR, and [MEVA dataset paper](https://openaccess.thecvf.com/content/WACV2021/papers/Corona_MEVA_A_Large-Scale_Multiview_Multimodal_Video_Dataset_for_Activity_Detection_WACV_2021_paper.pdf) identifies thermal IR and EO pairs. [Provider terms](https://mevadata.org/resources/README-meva-kf1-data.html) CC BY4. Both single-part source ETags matched MD5, exact byte sizes and recorded SHA. Public training-annotation metadata lookup for each exact source returned 404; broader pinned training metadata for March5 and March11 found 0 IR activity annotation filenames across 329/939 repository entries. No event annotation, no inferred absence; raw contents were not visually reviewed. Two separate March12 IR groups explicitly metadata-sealed, no original March9/held or drop4. No RGB matched-study mixing.

Both source videos 352×240, 9008 native decoded records with 2 missing native PTS each (preserved as missing); 1126 actual samples each at median .266667s spacing. Max matched timestamp error0.3 microseconds. Exact V28 eight-frame geometry supported 297/300 anchors on each (99%), no interpolation. 18,016 native records and 2,252 actual PTS total, not a claim about unique thermal sensor exposures (encoded frames may repeat). 594 valid aligned anchor sequences.

| Metric | School G474 | Hospital G476 |
| --- | ---: | ---: |
| Source bytes | 2,762,322 | 2,267,250 |
| Transfer | 14.02s | 11.90s |
| Native PTS probe | 1.65s | 1.75s |
| Decode | 4.45s | 6.97s |
| RGB container encoder | 15.41s | 20.97s |
| Replicated gray encoder | 13.90s | 10.98s |
| Mean decoded channel delta | .5122 | .5539 |
| Max decoded channel delta | 14 | 14 |
| Max feature abs difference RGB vs gray | 1.1046 | .3686 |
| Gray feature temporal std (mean) | .05401 | .02771 |
| Adjacent gray feature median L2 | .29621 | .43168 |
| Valid anchors | 297/300 | 297/300 |

Thermal containers are not perfectly channel-identical, so both genuine decoded input treatments ran separately; grayscale is actual luma replicated into three channels to match the pinned A0 Stream graph, not synthesized color. Finite nonconstant real feature variation and bit-exact reset demonstrated input compatibility; different channel treatment changes features, not necessarily better representation. Both fit probes passed deterministic untrained V29 head (88,714 parameters) forward/backward connectivity, level validity [297,148,73,36,17], finite gradients, zero optimizer steps and unchanged weights. Peak 558,564 KiB. No semantic loss or annotation generated. No raw media or IR features retained; only aggregate metrics, exact source hashes and metadata. 

The clips were selected from daytime hour 11, not documented night conditions. Do not equate thermal input with measured nighttime performance. To establish IR detection performance, need source-level event/absence annotations and fit/development groups with verified IR diversity; original held and March9 remain sealed. Further IR training not launched. 
