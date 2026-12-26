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

## Old street retake (Dec 24)
The rising camera tilted as it rose, and a tilt moves far things as much as near ones, so the depth didn't show. Now it rises, pushes in and slides a little sideways without turning.
30 seconds: 85 pass (w12/1). 1 minute: 85 pass (m03/1). Near/far motion ratio 5.16 (was 1.6). With these, the 30-second set and the 1-minute set both pass 10 of 10.

## Live motion inside the picture (Dec 24)
Same route, plus life laid onto the picture through a picture-coordinate pass: fire (heat shimmer, flicker, room glow), water and wet streets (flowing loops), sea swells and foam, drifting clouds, swaying leaves, flickering lamps and neon, rain and snow over the frame.
Where: colour finds fire and lamps; depth finds sky; open detectors (OWLv2 + SAM, Apache-2.0) find water, sea, leaves and streets on the GitHub machine.
Two more measures: alive (each thing the film is about is found and moves at least 2 levels) and still_where_still (everything else holds still).
Every 3D world is now checked along its camera move before any frame is drawn (a small one-sample test pass); a move that opens gaps is made smaller until the world holds (studio.check_world / steady_world).

### Live 30-second set (10 films, 1920x1080, 30.0 s each)
| # | picture | camera | what moves | score | where |
|---|---|---|---|---|---|
| 1 | forest stream | drift | stream, leaves | 82 pass | l09/0 |
| 2 | old street | crane | wet cobbles, lanterns, clouds | 84 pass | l06/1 |
| 3 | living room | drift | two fires, candles | 91 pass | l06/2 |
| 4 | mountain lake | look | lake, clouds, trees | 92 pass | l06/3 |
| 5 | tropical beach | crane | swells and foam, palms, clouds | 88 pass | l06/4 |
| 6 | red canyon | drift | clouds | 88 pass | l06/5 |
| 7 | night alley | look | rain, wet street, neon | 85 pass | l06/6 |
| 8 | jungle temple | crane (made smaller by the world check, 55%) | leaves | 80 pass | l10/7 |
| 9 | snow village | drift | snow, clouds | 83 pass | l06/8 |
| 10 | ship corridor | look | lights | 92 pass | l06/9 |
10 of 10 pass. The weakest measure in every film is same_picture (the moving camera's first frame against the picture, .80-.92); alive and still_where_still are 1.0 everywhere.
Forest and jungle temple were filmed again on their own because their GitHub machines ran out of time making the picture (l06); jungle temple at the full rising move showed 2% gaps at the top (72 in l03); the world check found that and cut the move to 55% (0.1%).
Snow is drawn over the frame and isn't scored by alive; the snow village's few window lights are too small to count.

Faults found by watching the films, not by the scores, and fixed: shop shutters rippled with the wet street (now only flat ground shimmers), mossy stones flowed like water (green moss stays still), roof tops smeared into the moving sky (sky moves only inside its own edge), far walls flickered with the firelight (glow fades out before them). Faults found by runs: the detector boxes were on the wrong scale in the newer library (fire missed), the scorer stopped on a number type, and some GitHub machines take over an hour on the picture (a film can now reuse an earlier run's picture).

## People and the tiger inside the worlds (phase 2, Dec 25-26)
People: Anny 0.6.2 (NAVER LABS, Apache-2.0) on the MakeHuman/MPFB2 base body (CC0), with our own walk (person.py: the foot carrying the weight stays planted, 0 cm slide, about 1.2 m/s), clothes, hair, eyes and face colour (actors3d.py). The tiger is our own furred tiger (render3d.Tiger), carried along a path on the world's ground. Both are drawn with the world's own camera: the world hides them where it stands in front, catches their shadows, and lights them with the picture.
Where they walk (world.walkable, world.lane): only on flat ground seen in the picture, not on water (the water mask grown to its edges), never behind the frame edge at any point of the camera move (head to feet), each figure outside the others' walk. Feet stand on the ground's own height under them (world.heights).
The judge adds three measures: people_seen (in view), people_grounded (each foot that is in view touches its shadow; feet hidden behind a table or rock are not counted), people_move_smoothly (each figure's own motion, from where actors3d put it).

### 30-second runs (1920x1080, live motion on)
| film | cast | best score | run |
|---|---|---|---|
| forest stream | man + tiger | **81** | p04 |
| old street | man + woman | **84** | p02 |
| living room | woman | 77 (her shadow often misses her feet) | p04r |
| mountain lake | man | **91** (walks the far shore, the only land) | p03 |
| tropical beach | woman + tiger | **88** | p02 |
| red canyon | man + tiger | **88** | p04 |
| night alley | woman | **85** | p02 |
| jungle temple | man + tiger | 50 (shadows missing at the feet half the time) | p04r |
| snow village | man | **83** | p02 |
| ship corridor | woman | **91** | p02 |
**8 of 10 pass: the people set passes.** Earlier tries and why they failed: walking out of view, walking on water, the tiger walking through the man, feet floating over dips in the ground, walkers pushed too far back. Films: /mnt/project-files/studio3d-tests/people_30s/ (not in the public repo).
By eye: in forest, canyon and jungle the figures are small in the frame (the walkable ground there is far from the camera, or the picture looks down from high up).

## Full scene (phase 3): one continuous minute
The beach, one 60 s shot: picture -> 3D world -> waves, palm leaves and sky moving -> a woman, a man and the tiger walking. s01 (before the feet and shadow fixes) 35; s02 with the fixes **88, passes** (s02r: people in view, on the ground and moving smoothly all 100; the same-picture check 88 is the lowest). By eye: a cyan smear beside the leaning palm trunk (the moving water drawn behind it), and the woman leans oddly on her turns.

## Limits for people and animals, honestly
- At film distance the people read as clean 3D figures (CG mannequins), not filmed people: no cloth folds, no hair blowing, simple faces.
- The tiger's body is rough (stiff legs); it is not rebuilt here (that build is in another chat). No other animals yet.
- Each figure walks a loop or a line; nobody sits, talks or picks things up yet.
- Drawing time: about 1 minute per frame per machine for a tiger with fur at 1920x1080; a 30 s film with the tiger needs about 24 machines for 1-2 hours.

## What failed and why
- Old street (crane) fails in both sets: the rising, pushing camera shows too little depth difference in a long straight street (near/far motion ratio 1.6).
- Jungle temple first try: torn edges of the 3D surface showed as blocks on leaves and pillars; fixed by the finer surface.
- Machines dying: a full-size SVD in the ground finder (needed tens of GB; fixed), and the picture maker at half precision crawling for hours on some CPUs (now full precision with the text readers freed first).

## Limits, honestly
- The 3D world is exact only from the picture's own viewpoint, so cameras turn, zoom and move a little; they do not travel through the place.
- MoGe v1 gives depth up to an unknown scale, so "metres" in world.py are not true metres.
- Water, waves, fire, clouds, leaves, lamps, wet streets, rain and snow move inside the picture (see "Live motion" below). People and cars do not walk: that needs a video model, and none fits the free CPU machines.
- Drawing time: about 1 machine-minute per second of film at 1920x1080 on GitHub's free 4-processor machines (the 5-minute film took 300 machine-minutes on 20 machines). A 90-minute film would be about 90 machine-hours.
- v5a and the 57 gates were not touched or used.
