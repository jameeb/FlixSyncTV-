# CreatorOne Cinematography & Virtual Camera System — build report (Dec 21, 2026)

Status: working and tested as a separate module. Not connected to the production video model, C4 or its
registered criteria (none of those were touched). CPU only, numpy (+ OpenCV only for the optional motion meter).

## What it is
`creatorone_camera/` turns a scene (subjects, foreground references, story beats) and a genre into a shot plan
with per-frame camera paths that other systems can load, then grades the plan with its own measured checks.

| Part | File | What it does |
|---|---|---|
| Master Cinematography Guide | `mcg_guide.json`, `guide.py` | Extracted from FlixSyncTV `backend/services/cinematography_service.py` (main) + the MCG text from the Jul 17 chat. Single source for lens meanings, genre rules, anime rules. |
| Virtual lens system | `lens.py` | 6 sensor formats (36x20.25 matches the Previz Recorder), FOV, depth of field, framing → camera distance, perspective compression. The camera is placed from shot size + lens; perspective comes from distance, so focal length never stands in for position. Your 7 focal profiles (12-18 … 200mm+) are the bands. |
| Movement library | `moves.py` | 24 moves: locked-off, pan, vertical reveal, dolly-in, pull-back, tracking, side tracking, crane up/down, jib, orbit, arc, whip pan, snap pan, handheld, drone, parallax, dutch, dolly zoom, crash zoom, impact zoom + anime-only impossible flip, spiral orbit, 1-frame smash zoom. Modifiers: speed ramp, controlled impact shake (starts after the hit, sized to the frame). |
| Directing profiles | `profiles.py` | 13: action/superhero, martial arts, fantasy, sci-fi, kaiju, horror, thriller, drama, crime, comedy, tokusatsu, hybrid kaiju×tokusatsu×anime, pure anime. Each sets lens bands, moves, shot sizes, angles per beat, shot length, rhythm, hold/reaction timing, aerial cap, locked-frame share, ground-POV + foreground-scale rules, where dutch is allowed. Every option quotes the guide line it applies. |
| Planner | `planner.py` | Scene + profile → shots: lens, distance, height, side of the 180° line, move, per-frame path, impact timing (hold → strike → impact → delayed reaction, silence before impact), two-shot framing for fights, camera behind a human-scale foreground for kaiju scale, aerials only for geography then back to ground POV, long takes split into generator-length segments with one continuous path, a camera line for text-prompt generators. Deterministic (plan hash). |
| Evaluation | `evaluate.py` | 12 measured checks: lens fit, movement vs intention, 180° line, screen direction, readability in action (both fighters), scale (ground POV, looking up, foreground reference that doesn't hide the subject), impact timing, segment-boundary continuity, live-action rig limits vs anime freedom, aerial use, locked-frame weight, composition. MAGNUS review lines = failures rated 6/10+. |
| Exports / hooks | `export.py`, `adapters.py`, `motion.py`, `render.py` | Camera path JSON, Three.js AnimationClip (3D Studio / Previz Recorder), Blender script, camera conditioning (per-frame extrinsics + intrinsics) and a packet `camera` block for the runtime generator contract, S.A.C.A.R.R. stage, storyboard (ViMax / VideoAgent) input, CMX3600 EDL + previz clips for Cinema Studios, v5b motion value from the previz. |

## Measured results (this machine, 4 CPU cores)
- **Unit + negative tests:** 27/27 pass. The 16 planted faults (wrong lens, crossed line, aerial in a fight, shake before impact, anime flip in live action, jump at a segment boundary, no foreground, constant motion, subject out of frame, busy camera on an emotional beat, anime without stylised camera, no return to ground POV, dutch in drama, screen direction flip, foreground hiding the subject, second fighter out of frame) are each caught by the check meant to catch them: 16/16. `results/tests.json`
- **14 test scenes, all 13 profiles:** every plan passes 12/12 checks. `results/scene_eval.txt`
- **Against the old CinematographyService (same scenes, same placement engine, same checks; only move + lens choice differs):** new 168/168 checks, old 131/168; scenes passing every check new 14/14, old 1/14. Caveat: lens fit and movement-intent are scored against the guide tables the new profiles are built from, so they favour the new system. On the 10 geometry checks that don't use those tables: new 140/140, old 128/140. `results/baseline_compare.json`
- **Integration:** 8/8 — S.A.C.A.R.R. (real `MiniMaxInterpreter`, `SceneElement`, `SceneGraph`; released when checks pass, blocked with reasons after 3 fail-soft attempts when they can't), storyboard classifier and planning, OpenShot's own EDL regexes on our EDL, Blender script compiles, packet block. `results/integration.json`
- **Three.js r160:** 16 clips / 1,478 frames loaded with `AnimationClip.parse` + `AnimationMixer`: max position error 0.00006 m, view direction 0.07°, FOV 0.000002°. `results/threejs_verify.json`
- **Camera path → v5b motion meter:** 76 shots rendered as grey-box previz (256x144) and measured with v5b's own Farneback code: the planner's motion energy predicts measured flow with rank correlation 0.79; 23 locked shots of still subjects measure ≤ 0.006 px/frame. `results/motion_bridge.json`
- **Speed:** planning + evaluation of a 10-shot scene is well under a second; previz render ≈ 1-3 s per shot at 256x144.

## Not verified / limits
1. **3D Studio V3:** its code isn't reachable from here (another chat's workspace / Airo / your PC). The Three.js clip matches the Previz Recorder's camera convention and loads in Three.js, but it hasn't been loaded into V3 itself. The V3 14-scene validation (your step order) hasn't been run, so nothing here is wired into V3 yet.
2. **Video model:** no generation was run. The conditioning block and motion value are outputs only; the production model doesn't read them. The motion value needs the training set's `motion_stats.json` to normalise (the raw px/frame is on the same Farneback scale).
3. **VideoAgent / ViMax:** still no code found; the storyboard JSON is the interface they'd call.
4. **Blender:** the script is syntax-checked only, not run inside Blender.
5. **FlixSyncTV API route:** `/api/camera/*` was written and compiles, but wasn't run (FastAPI isn't installed here and installing the project's requirements needs your OK).
6. **Engineering defaults:** average shot lengths, hold lengths, rig limits and thresholds are my defaults, not from the guide. They're in `profiles.py` / `evaluate.py` and should be tuned on real footage.
7. **Original guide:** the version used is the one stored in FlixSyncTV and the Jul 17 chat. If your MASTER CINEMATOGRAPHY GUIDE has more, `tools/extract_guide.py` re-reads it once it's in the repo or the project folder.
8. Test scenes are generic grey-box tests (no film characters).

## Use
```
cd backend
python3 -m creatorone_camera profiles
python3 -m creatorone_camera plan scene.json --out out_dir            # plan + checks + previz + exports
python3 -m creatorone_camera storyboard board.json --out out_dir      # ViMax / VideoAgent storyboard in
python3 tests/creatorone_camera/test_camera.py                        # unit + negative-control tests
```
API (registered in server.py, not run here): GET /api/camera/profiles, POST /api/camera/plan, /api/camera/storyboard, /api/camera/sacarr.
Test results and previz demos: project files, creatorone-cinematography/.
