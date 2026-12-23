# C1 VISTA: watching its own videos and getting better (Dec 23 2026)
Self-monitoring of footage, a memory of every take, and fixes that are only kept when a test proves them. It is not consciousness, and nothing here claims so.

| Step | Where |
|---|---|
| What was planned, frame by frame | `watch.Intent` |
| Watch the finished film with a tracker that does not know the plan | `watch.watch()` |
| What fell short, with a likely cause marked as a guess | `watch.findings()` |
| Every take on record: settings, models, references, planned, seen, measures, outcome | `experience.record()`; a take cannot be overwritten |
| Change one setting, tune on some shots, prove on others, keep only if nothing slips | `experience.learn()` |
| Next video starts from what was proven, per project and person | `experience.settings()` |
| Who is known in a project, and which videos they were in | `experience.person()`, `recall()` |
| Progress page, one bar per skill, no overall score | `dashboard.page()` |
| All of it in one call | `Vista.self_review()` |

## Safety
- Anything named like a checkpoint, model weight, gate, mark or threshold is refused by `learn()`. v5a, the older checkpoints and the 57 gates were not touched.
- Numbers never approve a video. A new floor still needs the director's own words (`lessons.approve`).
- Projects do not mix.

## The Pitch: three takes, one meter
Same 10 shots, same voices, 0 to 1. Each take is judged by the settings it was made with.

| Skill (pass mark) | Take 1 | Take 2 | Take 3 |
|---|---|---|---|
| Marcus: lips follow his words (.80) | .645 | .805 | .79, just short |
| Victor: lips (.80) | .911 | .906 | .909 |
| Daniel: lips (.80) | .886 | .885 | .907 |
| Real room kept: Marcus, Victor, Daniel (.90) | .66, .70, .84 | .97, .97, .94 | .97, .97, .94 |
| No scraps around people (.95) | .32 | .98 | .98 |
| Same face as the portrait (.90) | .86 | .92 | .92 |
| Little invented around moving hands (.75) | .03 | .03 | .76 |
| Resting hands stay put (.90) | .835 | .835 | .859, short |

Marcus's lips in takes 2 and 3 use the same mouth setting; the .015 between them is within the meter's own wobble. It is a borderline, not a pass.

Proven on shots or words the setting was not tuned on: repaint band .115 -> .025 (Marcus, Victor) and .035 (Daniel); Marcus's mouth 1.5 times wider; the drawing hand travels less (Victor .2, Marcus .45). Dropped: Marcus's hand at .2, because his writing disappeared.
Code fixes found by eye, not by VISTA: jacket scraps on the rebuilt wall; the sleeve now carries on behind a moving hand.

## The meter was wrong, and was corrected
Tested on still pictures and wrong faces before a score was believed. Pass marks never changed.
- Identity read .64 for a man's own picture (now .99; another man reads .45 or less).
- "Scraps" counted Marcus's own lowered head (over 90% of what it flagged).
- Blinks on lowered faces were missed; resting hands were scored as if they had a job; the light reading failed an unchanged picture.
- Takes 1 and 2 were first judged by take 3's hand plan, which gave all three the same hand score. Now each take is judged by its own.

## Full-size free models on a CPU machine (GitHub, 4 cores, public pictures)
| Part | Result |
|---|---|
| Finds people | right on 7 of 7 pictures |
| Tells who is who | 12 of 12; own face .93 or more, others .09 or less |
| Answers simple questions about a picture | 9 of 9 |
| Describes a picture | useful, not reliable: called a woman "a man", and missed a rocket |
| Small language model as a judge | FAILED: it passes everything. It must now show it can say no before it gets a vote, and this one gets none |

Seven pictures and nine questions are a check that the parts work, not a measure of how good they are on films. Highest memory 6.5 GB.
The film reader's descriptions no longer cross a cut.

## Limits
- The held-out shots are other shots and words of the same scene, not another film. The settings are proven for these three portraits only.
- One film, three takes. This shows the loop works once; it does not show steady improvement over many productions.
- Works on the photo rig. It has not been run on v5a footage: root causes in the decoder or motion model are not covered yet.
- The tracker (ViTPose) is a separate download and is not in the repository.
- Not judged: emotion, touching and holding objects, whether acceleration looks natural, composition, depth, focus, lighting, wardrobe and props across scenes, character development.
- Not connected or not proven: 3D Studio, the ViMax planner, a trusted language model, walking, two people in one shot, new speech in each voice, long scenes. `bridges.readiness()` answers NOT READY for the 15-minute film.
