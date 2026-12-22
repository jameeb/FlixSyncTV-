# CreatorOne physgeo — experimental physics-and-geometry branch (MMPhysVideo adaptation)

Separate experimental branch. It does not touch C4, its registered criteria, the champion (v5a/v6), the P1c VAE,
P2, studio.py or any production file. CPU-only, no cloud APIs, no model downloads.

Source: MMPhysVideo, arXiv 2604.02817 (dual-stream RGB + perception DiT, zero-init bidirectional links,
representation-alignment distillation, physics-rich data pipeline with IRBL resampling).

## What each paper technique became here

| # | Paper | CreatorOne CPU version | File |
|---|---|---|---|
| 1 | SAM3 segmentation of VLM-named subjects | Studio V3 instance ids when available (exact); otherwise weight-free motion segmentation: LK+RANSAC camera compensation, 3-frame differencing, GrabCut refinement, flow-linked ids | perception.py |
| 2 | VGGT point maps (XYZ) | depth + intrinsics (+ Studio V3 camera path -> world frame); live footage takes any depth_fn (ONNX etc.) | perception.py, studio_v3.py |
| 3 | SpatialTrackerV2 3D tracks | pyramidal LK tracks with forward-backward check + neighbour carry, lifted to 3D with depth and camera | perception.py |
| 4 | Physics taxonomy + Qwen3-VL scores + IRBL resampling | 17 WISA primitives + gravity, mapped to Jamee's 8 categories; 1-5 scores from measured signals (3D tracks: gravity fit, impulses, non-rigidity; warm-flicker for fire) + caption keywords (UltraVideo's 10 captions); IRBL sampler exactly as the paper | taxonomy.py, rescore.py |
| 5 | Joint RGB + perception, parallel branches with shared weights | DualStream: same blocks, two passes, modality embeddings (RGB one zero-init) | model.py |
| 6 | Bidirectional zero-init control links | zero-init linear links both ways at blocks (1,3,5) + before block 0; RGB output identical to the champion at step 0 (unit test, exact equality) | model.py |
| 7 | Representation-alignment distillation to a single stream | student = base architecture initialised from the teacher (RGB embeddings folded exactly), token-relation (spatial + temporal) distillation through an MLP projector used only in training; inference = champion size and cost | model.py, train.py |

Perceptual video encoding follows the paper: points sampled inside subject masks, coloured by normalised
(x, y, 1/z) in frame-1 camera coordinates, colour fixed per point, re-projected into each frame with a z-buffer.
It is a normal 3-channel video, so the existing VAE encodes it unchanged (no VAE change).

## Run
    python3 tests/test_physgeo.py                      # 13 unit tests
    python3 tests/measure_annotators.py 128 out.json   # annotator accuracy vs exact reference tracks
    python3 physgeo/dataset.py DATA_DIR                # synthetic physics clips + all encodings
    python3 physgeo/gates.py RUN_DIR/GATES_REGISTERED.json   # lock gates BEFORE training
    ./run_all.sh DATA_DIR RUN_DIR                      # champion stand-in + 9 arms + evals (resumable)
    python3 physgeo/report.py RUN_DIR DATA_DIR         # gate table, REPORT.json, visual_sheet.png
Needs: python3, numpy, torch (CPU), opencv-python-headless.
