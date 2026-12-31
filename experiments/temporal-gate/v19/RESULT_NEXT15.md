# V19 next15: larger CCTV ingestion and frozen inner development failure

All 15 additional planned MEVA training-eligible CCTV clips completed: 15 previously unused camera IDs, 3 dates, 135,022 full decoded frames, 9,001 verified actual timestamped 2Hz-ish encoded samples, 4,499.233s visual extent, 167 retained provider good-status event intervals from the 168 originally selected records. 1,758,686,402 bytes of media sequentially downloaded, 262.49s download, 373.02s full timestamp audit, 673.18s encode; peak process RSS 289,624 KiB. Actual scene review: two viewpoints of the same gym, several intersecting outdoor parking/road views, hallway, doorway/stairwell, indoor common area. Distinct camera views do not equal independent physical scenes or actors. No failed clips; raw video removed after every checkpoint, review sheets removed after inspection.

Cumulative two-dataset state: 23 clips (19 MEVA cameras/six dates, four OTW scenes conservatively one group), 176,908 full decoded frames, 11,787 encoded samples, 5,895.445s (98m15s) extent, 257 retained activity intervals, 2.208GB actual original media bytes across batches, 11,263,842 bytes cached indices. Max checked timestamp mismatch .001s across both sources; 38 native decoded frames lacking timestamps (trailing AVI), two proposed samples excluded because no verified PTS. No synthetic replacement. Actual sample count 11,787 of 600k target (~1.96%); nominal 596,898 train manifest not processed. No raw video, identity, GPS, audio or model weights published.

## Frozen held-from-fit inner development

Before computing scores, reserved 2018-03-13 and five new camera IDs (G330/G340/G421/G506/G508) from this training-eligible stage, entirely excluded from all head fitting. 18 fitting clips / 5 inner development clips, 39,792 train query-frame rows, 2,642 positives. Same original facility and possible actor/room overlap; this is **not external** generalization or official sealed test. No earlier independent challenge consumed. Fixed .5 trained head probability threshold and contiguous segment gap max .8s, no threshold shopping. Weak temporal contrast rows are not certified absence.

| Method | Positive top1 point within interval | Top1 segment IoU>=.5 | Positive candidates | Provider-empty candidates |
|---|---:|---:|---:|---:|
| Raw CLIP | 1/16 | n/a | n/a | n/a |
| Learned center | 1/16 | 0/16 | 16/16 | 15/15 |
| Learned temporal | 1/16 | 0/16 | 16/16 | 15/15 |

Provider-empty contrasts not independently confirmed true absence, but all candidates firing is not useful detection. Temporal learns different hit (vehicle turns left) vs raw/center (person talks to person), not an improvement in rate. Both learned heads broadly remain above .5 across long clips, predicting oversized segments, so exact localization fails. No model promoted. Full per-query results and freeze SHA documented; no post-score tuning.

Next direction: continue data scale, but whole-scene CLIP representation clearly fails on tiny actions (door open/close, person entering/exiting, fine vehicle events). Use actual event-supervised region/object features, no person identity matching, motion/temporal model and robust audited absence, retain all source caches. Important: sample full field of view, optional scale-aware tiled/object features only where semantically useful; preserve original PTS and separately calibrate abstention on an unused development split. Do not train on reserved inner-dev to report the same outcome. The original sealed camera/date test and independent challenge remain untouched.
