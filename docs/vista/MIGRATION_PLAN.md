# C1 VISTA: what exists, what overlaps, where it goes
Branch `vista-agi`, made from `preview-jan7`. Experimental. Nothing in the site calls it. Nothing here was merged or deployed.

## The three systems as found in the code
| Job | Long Video Agent (`backend/creatorone_runtime`) | CPU VideoAgent (`videoagent_cpu`, not on GitHub before) | ViMax side: S.A.C.A.R.R., MAGNUS (`creatorone_vimax`, separate) | Big-AGI |
|---|---|---|---|---|
| Plan long films | Yes: segments, shots, formats 10-90+ min | No | Screenplay parser, shot planner | No |
| Read a script | Through `ecosystem/story.py` | No | Own parser (overlap) | No |
| Make shots | Yes: any model behind one interface, retries, resume, versions | No | Own provider layer (overlap) | No |
| Join, sound, subtitles, export | Yes | No | Own assembly (overlap) | No |
| Read footage | Colour and loudness at cuts only | Yes: cuts, words, people, search | Asks VideoAgent through a bridge | No |
| Remember | Project file | One database per video | Production state file | Chat history |
| Judge | Technical, joins, drift | Compares a video with its shot plan | MAGNUS loop: review, correct, lock | A person compares answers |
| Reason with several models | No | One small language model | No | Yes: Beam scatter and gather |

## Decision for each piece
| Piece | Where it goes | State |
|---|---|---|
| Footage reading, tracking, re-identification, per-film memory | Moved in: `vista/understanding` | In, tested. Three faults fixed (below) |
| Long-film making, resume, joins, export | Stays `creatorone_runtime`; VISTA drives it. One production engine, not two | In use, unchanged |
| Script reading | Stays `ecosystem/story.py`; `vista/planning.py` turns it into a film plan | In, tested |
| Production memory across films, takes and runs | New: `vista/memory.py` | In, tested |
| Beam-style reasoning | New: `vista/reasoning.py` (see BIG_AGI_ASSESSMENT.md) | In, tested without a language model |
| Judges, choice of video model, corrections | New: `vista/judges.py`, `engines.py`, `agent.py` | In, tested |
| MAGNUS B.O.C.E. | Unchanged. Asked as one judge through its own code and its own verdict rule | Works when its folder is present; it is not on GitHub |
| Appearance memory, photo rig, action check | Stay in `creatorone_memory`; used as video models and a judge | In use. Storyboard shot still fails its own check, so it is not used |
| S.A.C.A.R.R. | VISTA asks it through `vista/bridges.py`; it is not a second planner | Link in, tested with its own code; its folder is not on GitHub |
| ViMax planner, assembly, providers | Overlap with the above; keep for ViMax until VISTA covers the same tests, then retire | NOT STARTED |
| OmniRender, Cinema Studios | `vista/bridges.py`: jobs to OmniRender, cut list to Cinema Studios | Link in, tested; no full film sent through yet |
| 3D Studio | Called as a picture and motion source | CONNECTED on this branch, off by default (see below) |
| Old `videoagent_cpu` web address, training-set tools, benchmark | Not moved: not needed by the agent; the web address needs a security review | LEFT OUT |
| Language models (planning help, judging) | A 0.5B model was tried and passes everything | FAILED as a judge; barred from voting until one can say no |

## Faults found in the old footage reader and fixed on the way in
1. Cuts between rooms of similar colour were missed (0 of 4 in a real test film). Now every frame is compared: 4 of 4, and 5 of 5 in the 60-second film.
2. A person's track carried on through a cut into the next person. Tracks now end at cuts.
3. Sampled frames were stamped up to half a step early (0.71 s of film called 0.50 s).

## Order from here
1. Done Dec 23: full-size vision models work on a CPU machine; the small language model does not judge (see SELF_REVIEW.md).
2. S.A.C.A.R.R. sends its work to VISTA; same instructions, same results, tested side by side.
3. OmniRender as the place long jobs run; then Cinema Studios and 3D Studio.
4. A supervised 15-minute film with real shots.
5. Only then: a request to Jamee to merge. Each step keeps the old path working until the new one passes the same tests.

## 3D Studio (Dec 23)
Connected on this branch: `vista/bridges.py: Studio3D` hands a shot to `studio3d/studio.py`, Blender draws it on the processor and the film comes back; `/api/blender/render` does the same for a signed-in person. `tests/test_studio3d.py` 17/17 with real renders (tiny ones: 3 frames, 192 wide).
Off by default (`STUDIO3D_ENABLED=1` switches it on). Not merged, not deployed. The server needs `pip install bpy==5.2.6`.
**Unfinished:** the built-in tiger does not look like the director's tiger and was rejected by him on Dec 23; making a 3D animal from a picture is not built; no page on the site uses the new addresses yet; jobs are kept in memory and are lost if the server restarts.
