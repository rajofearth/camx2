# V28 preregistered fit-only representation screen

Publisher rights: TensorFlow's official [MoViNet project](https://github.com/tensorflow/models/tree/master/official/projects/movinet) declares Apache-2.0 and directly links its original trained A0-Stream checkpoint. [Atze00's port](https://github.com/Atze00/MoViNet-pytorch) declares MIT and states its weights come from the original authors. [Converted artifact card](https://huggingface.co/litert-community/MoViNet-A0-Stream-LiteRT/blob/96019eb1a31ffbe48485a5b3e107501a3332ad9c/README.md) explicitly Apache-2.0, states port provenance and the exact graph state convention. Immutable converted artifact revision 96019eb1a31ffbe48485a5b3e107501a3332ad9c, LFS SHA256 0565d6e2173caf3e144e6a0a6461edfef9dc5cccacf9a093f311f8a8f05434c8, 15,131,688 bytes. No weight redistribution here. LiteRT CPU 1.4.0.

Use exact original-fit source hashes; no original held, no March9. Predeclare two sources selected using prior provider annotation metadata, not new representations: March11 G639 16:35 (40 short entries) and G330 11:50 (21 conversations over 30s). These are the first two cohort members below. Stage one source ≤250 MiB at a time, delete media after decode. Reuse exact original PTS match logic; preserve real PTS; no interpolation or duplicate samples. Original ~3.75 actual fps (rather than MoViNet recommended 5 fps), scale 172 square with letterboxing; never stretch original scene. Feed each frame once, reset recurrent state at source start and >1s gaps. Extract fresh per-frame final head spatial mean output 27 [1,480,1,1], not cumulative action logits. It is local spatial aggregate conditioned by prior temporal/SE state, not an independent frame embedding. Verify graph slot and input history grouping on exact artifact. Read only whole-frame semantic feature, never identity or tracks. Aggregate each old valid anchor's exact 8-frame window mean+max to 960 dimensions, compare original corresponding map spatial mean+max (64 dims), no alignment based on predicted output. Retain only anonymous global vectors at exact old anchor PTS. No images, state buffers, logits, or raw frame cache retained. Track decode (including native PTS probe), resize+encoder, and vector cache retrieval separately, source transfer separately. Gate each source: no nonfinite values, exact old anchor PTS/mask agreement, ≤120s encoder for 5-minute source and ≤2GiB peak RSS. Fixed cap/threshold comparisons only after both pass.

Cohort chosen solely from prior fit metadata, distinct camera/day groups within each split, original nested dates. 12 train and 8 calibration, 8 epochs, seed2702, 96 updates per arm, matched grid, masked pooled 1D head with common latent width64, same class loss and output decoding NMS .5, fixed cap25 and presence .65. Compare isolated representation change first; old feature 64 dims, new 960, input projection parameter sizes differ; equal schedule not equal FLOPs. Calibration previously studied; report AP50/70, recall, top, duration, candidates, reviewed negative time and group-bootstrap uncertainty. No threshold tuning, no original held evaluation or release.

Training:
- 2018-03-11.16-35-00.16-40-00.school.G639
- 2018-03-11.11-50-00.11-55-00.school.G330
- 2018-03-11.13-55-01.14-00-01.school.G421
- 2018-03-11.13-55-00.14-00-00.school.G299
- 2018-03-11.11-25-00.11-30-00.school.G419
- 2018-03-11.17-10-08.17-15-08.bus.G340
- 2018-03-11.11-20-00.11-25-00.admin.G329
- 2018-03-05.14-00-00.14-05-00.school.G421
- 2018-03-05.14-10-00.14-15-00.school.G299
- 2018-03-05.14-10-01.14-15-01.bus.G331
- 2018-03-11.14-10-08.14-15-08.hospital.G301
- 2018-03-05.14-05-01.14-10-01.school.G419

Calibration:
- 2018-03-12.10-05-01.10-10-01.school.G419
- 2018-03-12.10-10-00.10-15-00.school.G330
- 2018-03-12.11-05-00.11-10-00.school.G299
- 2018-03-12.10-30-01.10-35-01.school.G639
- 2018-03-12.10-30-00.10-35-00.school.G638
- 2018-03-12.10-15-00.10-20-00.school.G421
- 2018-03-12.11-05-00.11-10-00.hospital.G301
- 2018-03-12.10-25-00.10-30-00.bus.G331

The reviewed G421, G301 and G331 calibration contexts give sparse absence coverage; no independent negative evidence or release gate implied. No further same-dev threshold search. 
