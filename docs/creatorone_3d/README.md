# CreatorOne 3D generation

One runtime, one contract, one site API. Code: `backend/creatorone_3d_generation/`.

```
Studio / VISTA ──> /api/creatorone/3d-generation  (signed-in creators, own projects only)
                     │  private references (uploaded into the project)
                     ▼
              CreatorOne 3D Runtime  (runtime/core.py)
                one queue · one job at a time · each job in its own worker process
                cancel · restart-safe records · provenance on every result
                     │
   ┌─────────────────┼──────────────────────┐
object_from_picture  depth_world          scene_from_video
 picture -> GLB      picture -> set+camera  video -> camera path + points
 (TripoSR, MIT)      (MoGe, MIT)            (own code, OpenCV)
                     │
                     ▼
  POST /jobs/{id}/film  ->  3D Studio's existing Blender queue  ->  film
```

## What works today (measured on a 2-core CPU machine, 2026-12-28)

| Adapter | Task | Test scene with known answer | Result | Time |
|---|---|---|---|---|
| `scene_from_video` | video -> camera path | Blender room, 40 frames, true path known | path error 0.9% of distance travelled (0.7% with the lens given); turn error 1.6° median, 2.5° worst; lens found within 8% | 37 s |
| `scene_from_video` | same | synthetic walk (automated test) | path error 1.3%; turn error 2.2° worst | 3 s |
| `object_from_picture` | picture -> object | Blender's Suzanne head on white, 3/4 view | clean, closed, one piece, coloured; outline matches the picture 0.88 (IoU); shape error 4.3% of size (hidden side is a guess) | 51 s |
| `depth_world` | picture -> 3D set | Blender room, true depth by ray casting | depth error 1.7% (AbsRel); 99.3% of pixels within 25%; field of view 72° vs 65.5° true | 10 min at full detail |

What these are **not**: `object_from_picture` sees one side; the back is the network's guess. `depth_world`
builds only what the picture shows (no back of objects, no rooms behind walls). `scene_from_video`
gives a sparse point cloud and relative scale; it has no bundle adjustment yet, so long videos drift.
None of them generates from text.

## Licences

Local adapters use only code and weights that allow commercial use: TripoSR (code MIT, weights MIT),
MoGe (code MIT; weights per their model card), OpenCV (Apache-2.0), trimesh (MIT), scikit-image (BSD).
Every outside project that was looked at, with its licence and the decision, is listed in `catalog.py`
(`EXTERNAL`) and returned by `GET /api/creatorone/3d-generation/capabilities`. Projects without a licence
or with non-commercial/AGPL terms were not used; CreatorOne's own code covers what they would have done.

## Settings

| Variable | Meaning |
|---|---|
| `CREATORONE_3D_DATA` | where references, jobs and results are kept (private; default `/tmp/creatorone_3d`) |
| `CREATORONE_TRIPOSR_CODE`, `CREATORONE_TRIPOSR_WEIGHTS` | TripoSR source folder; folder with `config.yaml` + `model.ckpt` |
| `CREATORONE_MOGE_SRC`, `CREATORONE_MOGE_WEIGHTS` | MoGe source folder; `model.pt` |
| `CREATORONE_3D_PARALLEL` | jobs at once (default 1) |
| `CREATORONE_3D_TIMEOUT_S` | longest a job may run (default 3600) |
| `STUDIO3D_ENABLED=1` | lets finished assets go on to 3D Studio's Blender queue |

An adapter is reported ready only when its packages and files are actually present.

## API (all need a signed-in creator)

| Call | Does |
|---|---|
| `GET /capabilities` | runtime health, local adapters with readiness, external engines with licences and decisions |
| `POST /references` (form: `project_id`, `file`) | adds a private picture or video to one of your projects; type, size and contents are checked |
| `POST /jobs` | `{project_id, task, reference_ids, options}`; file paths are never accepted |
| `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/cancel` | your jobs only |
| `GET /jobs/{id}/files/{name}` | download a result |
| `POST /jobs/{id}/film` | hand the GLB to 3D Studio to film (orbit, push-in or still) |

## Re-measuring

`backend/creatorone_3d_generation/eval/` draws the test scenes in Blender and scores each adapter.
`backend/tests/test_creatorone_3d.py` runs the runtime end to end on every test run.

## Added Dec 30, 2026 (measured on the 2-core CPU machine)

**Textured light copy** (`runtime/texture.py`, Blender on CPU). Every picture-to-3D job also writes
`asset_textured.glb`: 20,000 faces with a 1024 colour texture baked from the dense model.
Test object: colour error 1.27 of 255, shape error 0.34% of size, closed surface, about 3 s.

**glTF colours.** `.glb` vertex colours are now stored as linear light, as glTF requires. Before, they
were written as screen values and showed washed out in Blender, 3D Studio and web viewers.

**Video to set** (`runtime/dense.py`, own code on OpenCV and SciPy):
- bundle adjustment of all cameras and points together (robust loss). Synthetic walk: path error
  1.34% to 1.06% of the distance walked.
- dense points between keyframe pairs (rectified semi-global matching, left-right check, inside-both-
  pictures check, depth window from the tracked points), kept only where two different pairs agree.
  Output `set_points.ply`.

Blender room with its true surfaces (`eval/eval_set.py`), lens found automatically:

| keyframe spacing (`min_move`) | camera path error | dense points | median error | 90% error | room covered |
|---|---|---|---|---|---|
| 0.035 (default) | 0.88% | 16,388 | 1.8% | 6.5% | 11.8% |
| 0.02 | 0.49% | 46,478 | 2.5% | 3.3% | 20.0% |

Errors are % of the room's size (9.5). The closer spacing is better on the room but worse on the
synthetic walk (7% path error), so the default stays at 0.035. Coverage is low: pairs with mostly forward
camera movement give no dense points with this matcher.

## Scene scripts (3D Studio's scene builder)

`backend/studio3d/codescene/` builds whole scenes from a plan: cities, towers that fall with real rigid-body physics,
smoke, fire, debris, suns and lamps that change, titles, people's own 3D models, CreatorOne's rigged creatures
(the drakehorse in `studio3d/drake`), and a camera that moves, zooms, follows and shakes. CPU only (Cycles on the processor).

- `plan.py`: VISTA's shot (words, camera move, cast with their models) -> a scene plan. Anything it cannot place is listed in `unplaced`.
- `writer.py`: plan -> a plain Python scene script (one line per thing). People can edit the script and draw it again.
- `bscene.py`: the building blocks the script calls, inside Blender. A failing block is named in the report; the rest still builds.
- `loop.py`: check -> preview -> look -> fix -> film. The looking is measured: where every subject sits in the picture at each moment
  (from the scene itself) and how dark, bright or empty the preview frames are. Fixes change only what was found and say what they changed.
  A plan writer of your own (CodeBuilder, ADAM) can take the fixing step: `CREATORONE_SCENE_WRITER_CMD`.
- Website: 3D Generation page, "Build a scene" (`POST /api/blender/render-plan`, signed in; no file paths or code from the site).
- VISTA: engine `scene_code` in `vista/engines.py`.
- Command line: `BPY_DIR=... python studio3d/codescene/loop.py plan.json out/` (or a scene script `.py`).

The plan -> code -> render -> critic -> fix loop follows Code2Video (showlab/Code2Video, MIT licence), moved from 2D Manim
and paid chat APIs to 3D Blender and CreatorOne's own parts. No Code2Video code is copied.
- Browser preview: `threejs.py` turns a plan into a Three.js page that plays at once (`POST /api/blender/plan-preview`, "Play it in the browser"),
  with geometry checks first (things inside each other, under the ground, the camera below ground). Idea after img2threejs (Apache-2.0); no code copied.
- Surround sets: adapter `panorama_world` turns a 360 panorama into one set the camera can turn around in (five MoGe pieces,
  scaled through their overlaps). Idea after WorldGen (Apache-2.0); its FLUX and GPU depth models are not used. Measured on a
  Blender test panorama: directions within 1 degree; distances agree to about 18% between pieces (bland synthetic scene); about 31 minutes on 2 cores.
- Rigged creatures as standard files: `studio3d/codescene/rig_export.py` writes a CreatorOne rig as one .glb (mesh, bone weights,
  skeleton, each move a named animation). Checked on the drakehorse: 27 bones, moves sip and stroll; posed size within 3% of the rig's own.
  Idea after AssetFurnace (Apache-2.0); its GPU auto-rigging is not used.
- Not taken: ThreeStudio (each model is hours of a large image model on a GPU). Hunyuan3D-2.1 and HunyuanWorld-Voyager (Tencent community
  licence) and Make-It-3D (no licence) are covered by CreatorOne's own picture->3D and picture/video->set adapters.

## Render presets (after BetterRender)

`backend/studio3d/render_presets.py` — one-click **draft / standard / final** presets and each person's own saved presets for the Blender RenderBridge (render3d.py, model3d.py and the scene builder all pick them up; no separate app). Ideas from [BetterRender](https://github.com/Tzutzu42/BetterRender) (MIT license file): sampling/denoising routed to the final render, the viewport or both; denoiser fallback; camera culling, persistent data and tile size. Written for our headless, processor-first renderer: CPU by default, a graphics card only when the server sets `CREATORONE_RENDER_GPU=1` and Blender finds one. Presets sized for processors; the website still caps samples at 32.

- `GET /api/blender/render-presets` — built-in and your saved presets, plus the allowed settings
- `POST /api/blender/render-presets` `{name, settings}` — save yours (checked: known settings, fixed ranges)
- `DELETE /api/blender/render-presets/{name}`
- `POST /api/blender/render` and `/render-plan` take `preset` (and one-off `settings` / `render_settings`)

Saved presets live in `STUDIO3D_PRESET_DIR` (default `$STUDIO3D_DIR/render_presets`), one file per person.

## CreatorOne Graphics Core (after wgpu)

`backend/graphics_core` — frame compositing, colour matching and blur through [wgpu](https://github.com/gfx-rs/wgpu) (MIT or Apache-2.0; Python binding wgpu-py, BSD-2-Clause). Any graphics card (Vulkan, Metal, DirectX 12, OpenGL — no NVIDIA/CUDA needed) when the server sets `CREATORONE_GPU=1`; a software adapter (Mesa llvmpipe) with `CREATORONE_GRAPHICS=software`; plain NumPy otherwise (the default on machines without a card, and the fastest there). Every shader has a NumPy twin and the tests hold them to the same picture. Used by 3D Studio's film compositing (RenderBridge) and OmniRender's `model_shot`. `GET /api/blender/graphics-core` says which backend a server is using. Blender and MoonRay are untouched.

## CreatorOne Interactive Graphics Engine (after PlayCanvas)

`backend/studio3d/codescene/playcanvas.py` — live pages on [PlayCanvas](https://github.com/playcanvas/engine) (MIT, pinned 2.24.4 from jsDelivr): WebGPU when the browser has it, WebGL2 otherwise (also draws without a graphics card), physically based materials, soft shadows, Gaussian splats, glTF models with their animations, VR/AR buttons via WebXR.

- 3D Studio scene builder: "Play it in the browser" can use PlayCanvas (`POST /api/blender/plan-preview` with `engine: "playcanvas"`)
- 3D generation results: **View in 3D** (GLB) / **View splat** (PLY), from the signed-in download
- CineVerse theater: **3D / VR** puts the film on the screen of a 3D theater
- `POST /api/blender/interactive` `{view: model|splat|theater}` — the page never receives an address from the server; the browser fills in the one it already has

Previews only: Blender and MoonRay still make the films.

## 3D Builder stage (Jan 1 2027)
`backend/studio3d/builder3d.py` drives Topview 3D Builder (topview-3d-cli, Apache-2.0; built-in assets CC BY 4.0, (c) Topview), installed as a package and unmodified. It builds the scene (characters, poses, props, cameras with keyframed moves), checks it (in frame, grounded, valid numbers) and renders a camera as the guide video for the CreatorOne model; the guide's length is the scene's timeline. Its cloud video step is not used. Limits of the builder: static poses and root slides only, no limb animation (rigged motion stays in studio.py). Test: `tests/test_builder3d.py` 5/5.

## Auto-Rigging Core (Jan 1 2027)
`backend/studio3d/autorig.py` (+ `autorig_blender.py`): UniRig skeleton model (VAST-AI-Research, MIT code and weights) run unmodified with a CPU shim (38 s, 3.6 GB peak, 2 cores), own CPU skinning in Blender, checks (weights, joints inside mesh, test pose deforms), .glb export; the original mesh is only read. UniRig 4.4 GB skinning model not used (does not fit 8 GB). Drakehorse: 22 bones, spine + four legs found; the long neck/head got no bones of its own. Test: `tests/test_autorig.py` 6/6.
SkinTokens (VAST-AI-Research, MIT code and weights; Qwen3-0.6B config Apache-2.0) is the preferred engine: skeleton and skin weights from one model, CPU shim, 150 s and 3.3 GB peak on the drakehorse, 41 bones including neck and head. UniRig stays as the fallback. Test 7/7.
