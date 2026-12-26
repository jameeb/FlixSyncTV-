# Testing 3D Studio (for any person or AI picking this up)

Branch: `vista-agi`. Do not merge, deploy, or change the protected v5a weights or the 57 evaluation gates without Jamee's approval. This repository is public: never add his pictures, films, voices or model weights.

## Run it (Python 3.13, ffmpeg, no graphics card)
```
git clone --depth 1 -b vista-agi https://github.com/jameeb/FlixSyncTV-.git && cd FlixSyncTV-/backend
pip install -r ../deploy/flixsynctv/requirements-api.txt
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install bpy==5.2.6 numpy scipy scikit-image opencv-python-headless httpx
python tests/test_studio3d.py        # expect 28/28, about a minute
python tests/test_vista_bridges.py   # expect 8/8
```
One real shot: `python -c "from studio3d.studio import draw; print(draw(dict(actor='tiger', act='stalk', frames=48, width=640), 'stalk.mp4'))"`
Your own model: `draw(dict(model='thing.glb', move='orbit', frames=48), 'thing.mp4')`
A picture as a 3D world: `python studio3d/world.py picture.jpg depth.npz world.npz` (depth from MoGe: `creatorone_memory.depth.estimate`), then `draw(dict(world='world.npz', move='drift', frames=720, width=1920), 'world.mp4')` (moves: look, drift, crane)
Live motion inside the picture: add `live=['fire','water','waves','sky','leaves','lights','street','rain','snow']` (any of them) to the world shot; masks come from studio3d/live.py (colour, depth, and OWLv2 + SAM on a machine that can reach Hugging Face).
Check a world before filming it: `from studio3d.studio import steady_world; steady_world('world.npz', ['crane'])` (makes the move smaller until no gaps show).
Judge a world film: `python studio3d/judge.py world film.mp4 <kept frames> world.npz drift` (keep frames with STUDIO3D_KEEP=folder)

## Where things are
- `backend/studio3d/studio.py` the renderer and the queue; `vista/bridges.py` `Studio3D` the link to VISTA
- `backend/routes/blender_routes.py` `/api/blender/render` (sign-in needed, off until `STUDIO3D_ENABLED=1`)
- `backend/studio3d/move.py`, `acts.py` how the animal moves

## Still to test or build
1. Full-size and 30 second renders (only 3-frame films were tested through the connection).
2. The tiger video and tiger rebuild are dropped (Jamee, Dec 23). The tiger can still be drawn for 30 s as act 'scene' (720 frames, sliced with 'start').
3. Picture -> 3D world: built on branch claude/project-thread-69pfya (studio3d/world.py, world3d.py). The set is exact from the picture's viewpoint, so cameras turn, zoom and move a little; they do not travel far. Tested: 10 films at 30 s (8 of 10 pass) and 10 at 1 minute plus one 5-minute joined film (9 of 10 pass; 5-minute film 91). Old street retake (rising camera no longer tilts): 85 at 30 s and 85 at 1 minute, so both sets pass 10 of 10. Live motion set (fire, water, waves, clouds, leaves, lights, wet streets, rain, snow) at 30 s: 10 of 10 pass (80-92). People and cars walking are not possible this way: that needs a video model. All in docs/vista/studio3d_test/RESULTS.md.
4. People and animals inside the worlds (phase 2): built (studio3d/person.py, actors3d.py, world.walkable/lane/heights). VISTA takes a `cast` list in a world scene (person looks, the tiger). Results in RESULTS.md.
5. Full scenes (phase 3): `vista.bridges.Studio3D.make_scene` (picture -> checked 3D world with life found) and `film_scene` (films it with the cast and scores it). Workflow studio3d-scene.yml films one continuous minute.
6. Quick look before a long film: studio3d-probe.yml (PROBE.json) draws three small frames per film with where the walks go, the water found and the shadows at the feet.
7. A page on the site; jobs that survive a server restart.

Rule for every video: AI image -> 3D world -> AI render -> video, 30 seconds or longer. Report real results and failures; 80 out of 100 is the pass mark.
