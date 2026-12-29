# SAVER-2B temporal grounding: full-source & independent holdout
All three queries executed sequentially on private localhost native server with exact pinned model and reconstructed projector. Four CPU threads, max image tokens128, 0.1 fps/10s timestamps, temp0; cache_n=0 on all requests. Startup4.314s, peak3,108,348 KiB (~2.96 GiB). Source decode and encode performed single-pass at fixed 10s grid, no event label used to select frames; explicit source duration and NOT_PRESENT instruction. Silent public footage only.

| Real test | Pre-inference visual GT (s) | Output (s) | IoU | Prep (s) | Warm inference (s) | Warm E2E (s) |
|---|---|---|---|---|---|---|
| NASA first flight postflight | 39.75–50.033 | 30–50 | .5117 | 10.544 | 39.125 | 49.669 |
| Poodles pause and stand facing | 13–23 | 16–26 | .5385 | 6.757 | 18.302 | 25.059 |
| Poodles clip, absent helicopter | NOT_PRESENT | 0–25 (false positive) | n/a | 6.757 | 16.032 | 22.789 |

Prior independent cold prepared-input NASA hover [19,40] vs GT [18,37.75], IoU.8523, 50.172s and 3,008,000KiB; preprocessing excluded. Prior SAVER0.8B same hover IoU.482 and postflight.068. These are genuine semantic improvements, but 2B is still weak on event boundaries and hallucinated nonexistent event despite explicit abstention instructions. Do not use as standalone detector; gate only where independent reliable visual evidence exists; uncertain event identity means abstain. 30.964s poodle holdout is a moving-camera semantic holdout, not a fixed-camera positive motion test. Negative static-motion gates correctly refused moving poodles and edited robot. We have not established general reliability or Snapdragon performance.

Source NASA/JPL-Caltech/ASU/MSSS https://science.nasa.gov/photojournal/perseverances-mastcam-z-video-of-ingenuitys-first-full-flight/ ; public poodles footage Wiki Commons A.W. Living in Monrovia CC BY-SA2.0 (exact SHA415f4b733b12b7976365a4dc8a747b55af054a145a85440b670c667b113d6606). Pre-inference visual annotation sealed in warm-pre-model.json. No videos, weights, or private data redistributed. Complete model provenance in this directory’s result and evidence files.
