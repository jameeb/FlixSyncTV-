# C1 VISTA: results, Dec 22 2026. Experimental; not merged, not deployed
Machine: 2 CPU cores, 8 GB, no graphics card. Pass marks were set on 4 bad and 10 good clips and not on separate ones, so treat them as provisional.

## The 12 things asked for
| # | | Result | Proof |
|---|---|---|---|
| 1 | Understand a full script | PASS | 36-scene, 15-minute test script: every scene, in order. Prompts are the script's own words; short scripts are not padded |
| 2 | Interpret references | PARTLY | Places become start pictures. A face picture is learned and recognised (0.96, 0.92; the two men to each other 0.61). Costumes and objects: NOT BUILT |
| 3 | Plan scenes and shots | PASS | Frame-exact shots, segments end where scenes end, missing pictures reported |
| 4 | Coordinate a long film | PARTLY | 15 minutes, 120 shots, real video model at 480x270: stopped on purpose twice and carried on each time. 108 of 120 approved, so the film was NOT exported (below) |
| 5 | Analyze footage | PASS | 4 of 4 and 5 of 5 cuts; says who holds a tablet, writes, draws. Words come from a fixed list on this machine |
| 6 | Track and recognise people | PASS, small test | Two men each recognised when they came back; never mixed up. Needs a visible face |
| 7 | Memory over time | PASS | Survives restarts; answers with film and seconds; says when it does not know |
| 8 | Find continuity problems | PASS | Joins, colour, loudness, person changes. It flagged motion jumps in the 15-minute run |
| 9 | Several models | PARTLY | Up to 8 different judges and 3 video models. Language model: place ready, NOT PROVEN |
| 10 | Corrections sent back | PASS | Real: v5a's hall shot refused (17% of detail kept), remade by another model, approved. The next place shot went straight to the better model |
| 11 | CPU only | PASS | Everything above. Peak 1.3 GB in the long run |
| 12 | Support a 15-minute short film | NOT YET | Planned and made, not finished: 12 shots wait for a person |

## Runs
- `test_vista_core.py` 25/25 (small test models, logic only). `test_vista_footage.py` 8/8 on real films here.
- End to end, 1280x720: 4 scenes, 32 s, 5 takes, 961 s, film exported and verified. People shots used rigs prepared by hand.
- 15 minutes: about 11-12 s a take with reviews.

## Failed or weak
- 12 of 120 shots in the long run were sent to a person: the picture-and-words judge was unsure about vague lines ("Closer now, the same place"). Refusing to export was correct behaviour, but the judge is too nervous with such lines.
- MAGNUS's quick checks pass stiff acting. VISTA therefore never approves an action that nothing checked.
- Built-in people finder sees faces only. A lowered or turned head is often missed.
- Automatic cut-outs for acting, page turning, picking things up: NOT BUILT. S.A.C.A.R.R., Cinema Studios, 3D Studio and OmniRender are NOT CONNECTED.

## Protected things
v5a, v3, v4, the 24M model and the 57 gates were not changed. MAGNUS, Studio V3 and SyncMaster were not changed.
