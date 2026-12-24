# 3D Studio + VISTA test results (Dec 23-24, 2026)

Route for every film: AI picture (SDXL-Turbo, made fresh from the words in WORLDS.json / MINUTES.json; none of Jamee's pictures) -> depth (MoGe v1) -> 3D world (studio3d/world.py) -> drawn by Blender through VISTA's own link (vista.bridges.Studio3D) at 1920x1080, 24 fps -> judged (studio3d/judge.py world).
Score = weakest measured skill x 100. Pass = 80 or more. A set passes with 8 of 10.
Measures: no_holes, same_picture (first frame of each piece vs its picture, SSIM), steady_light, moves_smoothly, depth_shows (near things move more than far ones; not measured for "look", which only turns and zooms).

## 30-second set (10 films)
| # | picture | camera | score | weakest | where |
|---|---|---|---|---|---|
| 1 | forest stream | drift | 80 pass | same picture .80 | w08/0 |
| 2 | old street | crane | 66 FAIL | depth shows .66 | w08/1 |
| 3 | living room | drift | 90 pass | same picture .90 | w02/2 |
| 4 | mountain lake | look | 91 pass | same picture .91 | w02/3 |
| 5 | tropical beach | crane | 90 pass | same picture .90 | w11/4 |
| 6 | red canyon | drift | 86 pass | same picture .86 | w02/5 |
| 7 | night alley | look | 89 pass | same picture .89 | w11/6 |
| 8 | jungle temple | crane | 79 FAIL | same picture .79 (blocky edges) | w02/7 |
| 9 | snow village | drift | 87 pass | same picture .87 | w11/8 |
| 10 | ship corridor | look | 90 pass | same picture .90 | w02/9 |
First try: 8 of 10 pass, so the set passes. Jungle temple retake with the finer surface (960 columns): 82 pass (w11/7).
w02 and w08 films: 480-column surface, 16 samples. w11 films: 960 columns, 6 samples (same picture as 16 samples to 47.5 dB).

## 1-minute set (10 films) and one 5-minute film (m02)
Each minute drawn by 4 machines and joined. 960 columns, 6 samples.
forest 85, old street 62 FAIL (depth shows .62), living room 91, mountain lake 92, beach 90, red canyon 88, night alley 89, jungle temple 82, snow village 87, ship corridor 92: 9 of 10 pass.
5-minute film (living room; look, drift, crane, look, drift, cut together): 91 pass, 300.0 s, every piece's first frame matches the picture (.91-.93).
Joins inside a minute: frame difference .88 of 255 at a join vs .10-.25 between frames inside a part (not visible).

## What failed and why
- Old street (crane) fails in both sets: the rising, pushing camera shows too little depth difference in a long straight street (near/far motion ratio 1.6).
- Jungle temple first try: torn edges of the 3D surface showed as blocks on leaves and pillars; fixed by the finer surface.
- Machines dying: a full-size SVD in the ground finder (needed tens of GB; fixed), and the picture maker at half precision crawling for hours on some CPUs (now full precision with the text readers freed first).

## Limits, honestly
- The 3D world is exact only from the picture's own viewpoint, so cameras turn, zoom and move a little; they do not travel through the place.
- MoGe v1 gives depth up to an unknown scale, so "metres" in world.py are not true metres.
- Nothing moves inside the picture (water, leaves, people); only the camera moves.
- Drawing time: about 1 machine-minute per second of film at 1920x1080 on GitHub's free 4-processor machines (the 5-minute film took 300 machine-minutes on 20 machines). A 90-minute film would be about 90 machine-hours.
- v5a and the 57 gates were not touched or used.
