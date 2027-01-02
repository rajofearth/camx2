# Real fixed-view traffic recording

This demo uses real stationary-view motorway footage, not an artificial simulation, and not a recording sourced from any private camera or training dataset.

## Attribution and reproduction

The underlying video is **Motorway A40: on bridge above the traffic**, filmed by Kathinka Engels for Sounds of Changes in Dortmund, Germany, 6 April 2018. [Original project page](https://www.soundsofchanges.eu/sound/motorway-a40-on-bridge-above-the-traffic/) credits Kathinka Engels as video recordist. [Wikimedia Commons source and license](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) explicitly records the original YouTube CC BY 3.0 release, reviewed in February 2020. The underlying footage in these screenshots remains under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/); no endorsement is implied. It depicts traffic filmed from above; it is not asserted to originate from a security camera.

- Original file: [WebM](https://upload.wikimedia.org/wikipedia/commons/7/75/Motorway_A40_-_on_bridge_above_the_traffic.webm), 9,365,279 bytes, duration 24.574 s, 1280×720 VP9. SHA-1 `432abafd6c1e599826ffc8fc668b2bf500dec072` matches the publisher metadata on Commons; SHA-256 `f4c7c1d826a166b78353386ecdc10ed2090255eaca832c083a64f8ea633257dc`.
- Changes: remove audio, resize to 640×360, encode H.264. Derived duration 24.500 s, 3,491,199 bytes, SHA-256 `bc200388e06e4ab6d6d5d0a6b9c90938d5e01a5df25d74932dd8a26b10fcda8f`. Input and derivative not committed.
- No visible people or readable plates were observed in the selected public screenshot at its supplied resolution. No personal identification or plate recognition was run, nor are any private source recordings retained.
- The source footage embedded in the actual application screenshot remains under the credited media license independently of the repository's code license.

```sh
curl -fL https://upload.wikimedia.org/wikipedia/commons/7/75/Motorway_A40_-_on_bridge_above_the_traffic.webm -o a40-original.webm
ffmpeg -i a40-original.webm -an -vf scale=640:360 -c:v libx264 -crf 20 -pix_fmt yuv420p motorway-A40.mp4
```

With the recorded evidence profile running and verified YOLO26n model available, open `/analysis`, upload the derivative, wait for completion, and select sampled timestamp 00:16.000. Then open Query Observations.

## Actual verification

- Integrated production standalone server used Linux x64 cloud CPU and existing checksum-verified YOLO26n.
- Whole upload/extraction/analysis/polling job took 12.449 s on the 24.5 s derived clip; 25 valid observations, zero missing samples, exact times 00:00.000 through 00:24.000. All 25 reported successful detector execution.
- Independent browser run from a fresh cache completed analysis and displayed results in 9.777 s; selected 00:16.000 and verified seek completion.
- At 00:16.000, recorded detector output was **truck: two boxes, max model confidence 90%; car: two boxes, max model confidence 71%**. Measured adjacent-sample thumbnail difference 10.7%. Model confidence is not a verified probability, the number is bounding boxes rather than validated object count, and pixel change alone does not imply an action.
- Actual browser query `Show truck and car objects at 00:16.000` retrieved those model candidates; `What happened at 00:16.500?` abstained because there was no sampled frame at that timestamp. No browser exceptions.
- [Analysis interface screenshot](media/road-workspace.png) shows the real source clip at the settled selected time, and [query screenshot](media/road-query.png) shows the exact application output. No generated dashboard, drawn detections or edited output text.

These are repeatable real-recording workflow checks, not a statistically controlled performance comparison or accuracy assessment. No incident judgment, identity inference, or continuous event localization is established. The trained temporal-model family remains experimental and is not enabled here.
