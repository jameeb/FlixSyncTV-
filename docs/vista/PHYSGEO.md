# VISTA physics and geometry (MMPhysVideo, arXiv 2604.02817) — Dec 31, 2026

Code: `backend/vista/physgeo/`. Tests: `backend/tests/test_vista_physgeo.py` (18 checks, in vista-ci). CPU only, nothing downloaded.
v5a, its 57 gates, C4 and every video model's weights are untouched. Nothing is promoted into the video model.

## What VISTA gets
- **Physics judge** (`physics` in `Judges.all()`): fails a take when a moving subject vanishes mid-picture, teleports, or doubles/halves
  in size in one step, and lists the physics the shot's words ask for. Its objection alone sends the take to a person (confidence .65 x
  default trust .5 is under SURE .35); the director's verdicts raise or lower its trust like every judge.
- **CPU perception**: subject masks, 3D point maps, 3D tracks, and the paper's perceptual video (a normal 3-channel video the existing
  VAE encodes unchanged). 3D Studio V3 reference tracks give exact geometry instead of estimates (`studio_v3.py`).
- **Physics taxonomy**: 17 primitives + gravity, mapped to Jamee's 8 categories; scores from measured tracks or from words; the IRBL
  balanced sampler for training data.
- **Dual-stream training add-on** for a video model: shared blocks, zero-init two-way links (RGB output identical at start), and a
  single-stream student for production (same size and speed as the original).

## Physics judge exam (thresholds set on 24 clips, then measured once on 96 others)
| | Result |
|---|---|
| False alarms on real (unfaulted) clips | 14 of 96 (15%) |
| Subject made to vanish, caught | 89 of 96 (93%) |
| Subject made to teleport, caught | 65 of 96 (68%) |
Synthetic scenes with known faults; real model faults can look different. It cannot judge real-world gravity or speed without depth.

## Training test bed (Dec 21–22, separate stand-in model, not the real champion)
## Results (lower is better except PSNR; motion ratio target 1.0)
| arm (technique) | path err px | accel err px | objects lost | size err | PSNR | motion ratio | path err vs F0, 95% CI | gates |
|---|---|---|---|---|---|---|---|---|
| F0 champion continue | 6.13 | 4.08 | 40.0% | 0.631 | 18.59 | 1.30 | — | reference |
| F0x2 compute-matched control | 6.05 | 4.11 | 36.9% | 0.608 | 18.70 | 1.23 | -0.08 [-0.20, +0.04] | fail: path, motion |
| F1 segmentation stream (#1,#5,#6) | 5.65 | 3.64 | 44.2% | 0.641 | 18.84 | 1.17 | -0.48 [-0.81, -0.13] | fail: objects lost |
| F2 point-map stream (#2,#5,#6) | 4.94 | 2.53 | 64.5% | 0.754 | 18.82 | 1.12 | -1.20 [-1.55, -0.85] | fail: objects lost, size |
| F3 2D tracks stream (#3,#5,#6) | 5.60 | 3.08 | 60.8% | 0.741 | 18.79 | 1.14 | -0.54 [-0.92, -0.17] | fail: objects lost, size |
| F4 unified, exact scene data | 5.84 | 3.70 | 46.1% | 0.653 | 18.69 | 1.21 | -0.29 [-0.60, +0.01] | fail: path, motion, objects lost |
| **F5 unified, CPU annotators** | **5.80** | **4.00** | **39.1%** | **0.621** | **18.57** | **1.27** | **-0.33 [-0.59, -0.08]** | **fail: motion only (1.27 > 1.20)** |
| F6 student from F4 (#7) | 6.00 | 4.42 | 36.7% | 0.616 | 18.49 | 1.47 | -0.13 [-0.32, +0.06] | fail: path, accel, flicker, motion |
| F6b student from F5 (#7, added after F4–F6) | 5.94 | 4.18 | 39.5% | 0.629 | 18.45 | 1.42 | -0.20 [-0.38, -0.03] | fail: path, accel, PSNR, motion |
| F7 IRBL sampler, CPU labels (#4) | 5.58 | 3.36 | 50.7% | 0.683 | 19.02 | 1.11 | -0.56 [-0.73, -0.41] | fail: objects lost, size |

Path error is measured only on objects that are still found, so arms that lose more objects can look better on it; the
objects-lost gate is what catches that (F2, F3, F7).

## What this says
1. The paper's unified perception stream (F5) is the only arm that improved physics without losing identity or picture quality:
   path error -5.4% (CI excludes 0), acceleration error -2%, objects lost 39.1% vs 40.0%, PSNR -0.02 dB, flicker lower, motion
   ratio 1.27 vs the champion's 1.30. It fails only the absolute motion window (0.8–1.2), which the champion also fails.
2. Single modalities (seg, point map, tracks) and IRBL with noisy CPU labels trade identity for motion: more accurate paths but
   10–25 points more objects lost. Matches the paper's ablation direction (unified > any single modality).
3. Extra compute alone (F0x2) does not explain F5's gain.
4. Distillation into a single stream (#7) did not carry the gain over at 400 steps: both students got worse motion/flicker. Not proven here.
5. CPU annotators work without downloads: tracking error 2.8% of frame width, visibility 94% correct, segmentation IoU 0.54
   (0.29 on crane shots), identity kept 79%. Physics labels from CPU tracks: gravity 84% recall/100% precision, collision 60% accurate,
   elastic not usable. Studio V3 geometry is the better source wherever it exists.
6. Caveat: the stand-in model is weak (objects break up in every arm, see visual_sheet.png), one training seed per arm, 32x32.
   Treat these as direction, not proof for the real model.

## Not done / blocked
- Real champion, C4, Studio V3 14-scene test: not reachable from here. Execution order kept: this stays experimental.
- Elastic/deformation: scene bug in data r1 (squash recovered too fast to see); fixed in code (squash_recover=0.02), not rerun.
- Liquids, gas, fire, melting, optics: no test-bed scenes yet; only caption keywords + a warm-flicker fire signal exist.
- UltraVideo / training collection annotation: the annotators run on any RGB clip; not run on real footage because no clips are here.

## Suggested next step (needs your OK)
Run F5's recipe (unified perception from CPU annotators, zero-init links, shared weights) on the real champion on BigJay after C4
and Studio V3, with a longer student distillation, scored by scorecard_v3 + these physics metrics.
