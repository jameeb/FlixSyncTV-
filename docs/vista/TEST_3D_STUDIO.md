# Testing 3D Studio (for any person or AI picking this up)

Branch: `vista-agi`. Do not merge, deploy, or change the protected v5a weights or the 57 evaluation gates without Jamee's approval. This repository is public: never add his pictures, films, voices or model weights.

## Run it (Python 3.13, ffmpeg, no graphics card)
```
git clone --depth 1 -b vista-agi https://github.com/jameeb/FlixSyncTV-.git && cd FlixSyncTV-/backend
pip install -r ../deploy/flixsynctv/requirements-api.txt
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install bpy==5.2.6 numpy scipy scikit-image opencv-python-headless httpx
python tests/test_studio3d.py        # expect 17/17, about a minute
python tests/test_vista_bridges.py   # expect 8/8
```
One real shot: `python -c "from studio3d.studio import draw; print(draw(dict(actor='tiger', act='stalk', frames=48, width=640), 'stalk.mp4'))"`
Your own model: `draw(dict(model='thing.glb', move='orbit', frames=48), 'thing.mp4')`

## Where things are
- `backend/studio3d/studio.py` the renderer and the queue; `vista/bridges.py` `Studio3D` the link to VISTA
- `backend/routes/blender_routes.py` `/api/blender/render` (sign-in needed, off until `STUDIO3D_ENABLED=1`)
- `backend/studio3d/move.py`, `acts.py` how the animal moves

## Still to test or build
1. Full-size and 30 second renders (only 3-frame films were tested through the connection).
2. The tiger's LOOK was rejected: it must match Jamee's own picture. Building a 3D animal from a picture does not exist yet (candidate: TripoSR, MIT, 1.68 GB, waiting for his yes).
3. Picture -> 3D world is a prototype and is not in this branch.
4. A page on the site; jobs that survive a server restart.

Rule for every video: AI image -> 3D world -> AI render -> video, 30 seconds or longer. Report real results and failures; 80 out of 100 is the pass mark.
