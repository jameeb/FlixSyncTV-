# Measuring the 3D adapters

1. `python fixtures_blender.py /tmp/fx` draws two scenes with known answers (needs Blender as a Python module).
2. `python depth_truth_blender.py /tmp/fx` adds the true depth of the room's first frame.
3. Run any of `eval_path.py`, `eval_object.py`, `eval_depth.py` with `/tmp/fx`.

Nothing here uses private pictures. Results measured on a 2-core CPU machine on 2026-12-28 are in
`docs/creatorone_3d/README.md`.
