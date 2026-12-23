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

## First real run: The Pitch
Same 10 shots, same voices, both takes judged by the final meter (0 to 1, pass mark in brackets).

| Skill | Take 1 | Take 2 |
|---|---|---|
| Marcus: lips follow his words (.80) | .645 | .805 |
| Victor, Daniel: lips | .911, .886 | .906, .885 |
| Real room kept: Marcus, Victor, Daniel (.90) | .662, .698, .837 | .972, .968, .937 |
| No scraps around people (.95) | .29 | .725, still short |
| Same face as the portrait, weakest shot (.90) | .846 | .856, still short |
| Head path, hands, blinks, cuts, framing, sound, words | pass | pass |

Proven on shots or words the setting was not tuned on: repaint band .115 -> .025 (Marcus .659 -> .974, Victor .701 -> .979) and .035 (Daniel .860 -> .951); Marcus's mouth opens 1.5 times wider (.805 -> .882).
Take 2 also has a code fix found by eye, not by VISTA: scraps of jacket were copied onto the rebuilt wall. VISTA now has a measure for it.
Still short: Marcus's first two shots. His lowered head may itself be read as a scrap; not proven. The face likeness drops there because his head bends furthest from the portrait; also not proven.
Marcus is close to the mark (.805 against .80), not comfortably past it.

## The meter was wrong three times first
Tested on still pictures and wrong faces before any score was believed:
- Identity read 0.64 for the man's own picture (now 0.99; another man reads 0.45 or less).
- Blinks on lowered faces were not seen at all; the eye itself is now read, and false alarms are subtracted.
- Resting hands were scored as if they had a job.
Take 1 was measured again with the final meter, so both takes are judged the same way.

## Limits
- The held-out shots are other shots and words of the same scene, not another film. The settings are proven for these three portraits only.
- One film, two takes. This shows the loop works once; it does not show steady improvement over many productions.
- Works on the photo rig. It has not been run on v5a footage: root causes in the decoder or motion model are not covered yet.
- The tracker (ViTPose) is a separate download and is not in the repository.
- Not judged: emotion, touching and holding objects, whether acceleration looks natural, composition, depth, focus, lighting, wardrobe and props across scenes, character development.
