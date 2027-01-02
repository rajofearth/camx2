# SAVER 2B reliability research (opt-in, no application integration)
This research deliberately preserves failures as well as improvements. Read [actual cold result](SAVER-2B-result.md), [warm/independent holdout](SAVER-2B-holdout.md), and [failed 0.8B tri-state / hybrid](SAVER-reliability-checkpoint.md). Neither version is a default detector. A missing event was hallucinated in the independent dog clip, so explicit absence instructions alone are insufficient. Motion-only evidence cannot establish semantic identity.

## Reproduce locally (Linux x64, public fixtures only)
Run in the parent `experiments/temporal-models/saver` directory unless stated otherwise. Python 3, NumPy, SciPy, ffmpeg/ffprobe, llama.cpp b13792 (commit `4ce0974e706b419540b3b3e94d08210963761654`) and matching gguf-py source. Set `SAVER_LLAMA_BIN_DIR` to directory containing native llama-server/llama-mtmd-cli and their libraries. Checkout pinned official llama.cpp source as `llama-convert` adjacent to the saver2 directory. Dependencies remain local, not installed by app. No network inference or private video.

The official model is [lmsdss/SAVER-2B](https://huggingface.co/lmsdss/SAVER-2B/tree/826d7a82564abf0975521cf4266c9d6b7290ef27), Apache-2.0; [authors' paper](https://arxiv.org/abs/2610.10893). Download [matching community quant](https://huggingface.co/mradermacher/SAVER-2B-GGUF/tree/18e668175743c4260d7e6ac50b12e7ccafbace7d) as `saver2/saver2-q4.gguf` and verify SHA256:
`87e2ba1187a8367bf18abd39afc525782205a3aad2671482f0dc4a2e49ff301e`. The community projector metadata was incomplete; use exact original visual tensors, not a base-model substitute. In saver2:
```sh
BASE=https://huggingface.co/lmsdss/SAVER-2B/resolve/826d7a82564abf0975521cf4266c9d6b7290ef27
curl -fL "$BASE/config.json" -o base-config.json
curl -fL "$BASE/processor_config.json" -o base-processor_config.json
curl -fL --range 0-262143 "$BASE/model.safetensors" -o model-header.bin
python -c 'import struct,json; b=open("model-header.bin","rb").read(); n=struct.unpack_from("<Q",b)[0]; json.dump(json.loads(b[8:8+n]),open("safetensors-index.json","w"))'
curl -fL --range 4780858576-5443691727 -D vision-range-http.txt "$BASE/model.safetensors" -o vision-range.bin
echo "866d93177ada0712acc5036ca22c815189d64ebb7389aa3d441a375ee79923c5  vision-range.bin" | sha256sum -c -
python reconstruct-projector-2b.py
echo "1543c55b2eaa7c816afcff456b3143a69c988e0a6a6cc2dc69de7c05553fc914  saver2-mmproj-f16.gguf" | sha256sum -c -
```
Original official object SHA256 `a49bb987b8c64a409bd8a6fcf8eaa55dcb38869c4022a5860cf5ac25a017d7bf`. Check correct HTTP Content-Range and linked digest; do not publish raw signed redirect URLs or response headers. Range takes 662,833,152 B; output projector 668,226,784 B. Conversion verifies 297 original tensors -> 298 GGUF tensors by exact readback hashes, including split temporal patch embedding. Inspect evidence/projector-provenance.json. Retain upstream licenses for externally downloaded model and tools.

NASA first Ingenuity clip source and exact SHA in ../ground-truth.json (original filename `nasa-original.mp4` in saver parent). Use documented fixed 400x400 crop and prepared sparse fixture (see parent README/schedules); warm runner takes original raw source and produces fixed-grid single-pass clip itself. Dog footage [Two poodles playing.ogv](https://commons.wikimedia.org/wiki/File:Two_poodles_playing.ogv), Wikimedia Commons, author A.W. Living in Monrovia, [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/), `poodles.ogv` exact SHA256 `415f4b733b12b7976365a4dc8a747b55af054a145a85440b670c667b113d6606`, 30.964267s. No media redistributed. Robot negative-control source and license in evidence/robot-labels.json.

From saver parent, run:
```sh
python saver2-run.py 0.1 saver2/hover-sparse01 128
python saver2/warm-eval.py
python reliable-evidence-long.py --suite frames --max-cases 1
python reliable-evidence.py --suite pairs --max-cases 1
python hybrid-motion-saver.py nasa-original.mp4 --duration 50.033058 --crop crop=400:400:440:300 --query 'the small helicopter remains airborne and hovering above the ground after lifting off, before descending' --motion stable-displacement --tag hybrid-nasa
```
The 0.8B experiments require prior model and projector setup in parent README. They are negative evidence, not recommended deployment. Source grid is absolute playback seconds, not physical flight duration. Native models are CPU-only 4 threads, 128 max image tokens, context4096, temp0. Cold result excludes source preprocessing. Warm measured preprocessing includes source decode/encoding, warm model response includes request and generation; server startup separate and all cache_n=0. No external model inference or publication. Tests below only recheck recorded evidence and motion math, not execute models.

## Future 10–120 min research
Index once, sequential source PTS, scene changes, low-cost visual evidence, sparse cached image embeddings keyed model/version/content hash. Retrieve top windows, run heavier temporal model on bounded overlapping windows, refine boundaries and abstain on missing independent verification. Report ingest seconds/minute, memory/index bytes per hour, retrieval recall, temporal IoU and negative alarms on genuinely held-out footage. Public benchmark candidate: [Fish4Knowledge fixed seabed camera videos](https://groups.inf.ed.ac.uk/vision/DATASETS/FISH4KNOWLEDGE/WEBSITE/F4KDATASAMPLES/INTERFACE/DATASAMPLES/search.php), [official manual annotation report D5.5](https://homepages.inf.ed.ac.uk/rbf/Fish4Knowledge/DELIVERABLES/F4KDel55.pdf#page=12), [LifeCLEF labels](https://www.imageclef.org/node/181). Match source clip/annotations and verify license before downloading; no long-video performance claims.

All files are research source or measured public-fixture metadata. No weights, model binaries, original footage, tokenizer, live camera, or private account data. Follow original repo license on this original experimental code; respect separate upstream licenses of assets downloaded to reproduce.
