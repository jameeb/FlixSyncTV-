# CreatorOne physgeo (MMPhysVideo branch) — HANDOFF STATUS
Last update: 2026-12-22 ~00:50 UTC. RUN r1 FINISHED. Results: REPORT.md, results/, checkpoints/ (12 test-bed .pt, sha256 in results/CHECKPOINT_SHA256.txt). Experimental branch only. Nothing here touches C4, its criteria, v5a/v6, P1c VAE, P2 or production code.

## Where things are
- Code (copy): /mnt/project-files/creatorone-video-model/physgeo/code  (README.md explains each paper technique -> file)
- Working copy + runs (this session's container, lost when it is recycled): /home/claude/physgeo, /home/claude/pg_runs/{data,r1}
- Results (copied when finished): /mnt/project-files/creatorone-video-model/physgeo/results/

## Why a test bed and not the champion
v5a/v6 checkpoints, latent caches, the production long_video code, C4 and the Studio V3 14-scene set are not readable from this
session (they live on BigJay / another claude.ai chat). So every technique is tested on a CPU test bed: procedural physics
scenes (gravity, floor bounces, sphere collisions with momentum transfer, moving cameras) with exact ground truth, i.e. what a
Studio V3 reference track provides. A 1.44M-param factorised video DiT trained here is the "champion stand-in".

## Done (measured)
- 13/13 unit tests (tests/test_physgeo.py): zero-init dual stream leaves RGB output bit-identical; student folds exactly and has
  the champion's parameter count; relation loss; IRBL; Studio V3 round-trip; point maps exact.
- CPU annotators vs exact reference (20 clips, 128 px): tracking error 2.5% of frame width, visibility 95% correct (LK + neighbour
  carry); motion segmentation IoU ~0.54 (static camera better than moving).
- Physics labeler v2 from measured tracks (1,600 clips): gravity 84% recall / 100% precision (CPU tracks), collision 60% accuracy;
  elastic NOT usable (CPU track noise flags everything; and see scene bug below).
- Gates locked 21:02Z before any arm trained: r1/GATES_REGISTERED.json sha256 9c9eeb92116345c4235fdd324e61a26267b29fccb5c9f2fc8a7e6c313d182814

## Known issues
- Scene bug: squash recovery (legacy squash_recover=0.25) makes elastic deformation almost invisible in dataset r1. Fixed in code
  (pass squash_recover=0.02); elastic findings from r1 are not valid.
- First champion stand-in (3k steps) was too weak (objects break up, 65% vanish); continued to 9k steps before any arm.

## Finished run r1 (was: running)
run_all.sh: champion 3k -> +6k steps -> arms F0 (RGB continue), F5 dual unified CPU-annotated, F4 dual unified reference, F6 student
(distilled from F4), F1 seg, F2 point map, F3 tracks, F7 IRBL sampler, F0x2 compute-matched RGB. Each arm 1,200 steps (student 400)
from the same champion, same data order. Resumable: rerun ./run_all.sh DATA RUN and it skips finished parts.
Then: python3 physgeo/report.py RUN DATA -> REPORT.json + gate table + visual_sheet.png.

## Next, on the real model (after C4 passes and the Studio V3 14-scene test is done)
1. Annotate the P0 clip pool with perception.annotate (CPU) and encode the perceptual videos with the SAME P1c VAE -> perception latent cache.
2. Wrap the production denoiser with DualStream (needs its embed / blocks / head split), links at ~every 2nd block, zero init.
3. Fine-tune teacher from the champion, then distil the single-stream student (production form, no inference overhead).
4. Score with scorecard_v3 + the registered P2 gates + the physics metrics here; promote only what passes.

## Outcome r1 (see REPORT.md)
- No arm passed every locked gate; nothing promoted.
- Best: F5 (unified perception from CPU annotators): path error -5.4% (CI excludes 0), no identity/quality regression; fails only
  the absolute motion window (1.27 > 1.20; champion stand-in 1.30).
- Single modalities and IRBL-with-CPU-labels lose more objects; students (distillation, 400 steps) did not keep the gain.
- Branch physgeo-dec21 on jameeb/FlixSyncTV- (research/creatorone_physgeo), main untouched, no PR.
## Open choices for Jamee
- Run F5's recipe on the real champion on BigJay after C4 + Studio V3 (longer distillation), or first rerun r2 here with
  elastic fixed + longer student.
