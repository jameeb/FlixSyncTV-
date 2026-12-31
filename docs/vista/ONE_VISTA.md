# One VISTA (Dec 23, 2026)

One agent (`vista.Vista`), one trained network (`vista/learning/mind.py`), one private memory. The video models, VideoAgent, 3D Studio and OmniRender are tools it uses.
Not merged, not deployed. The video model's training, its weights and the 57 gates are not touched; the weight files are fingerprinted before and after learning.

**Loop.** understand -> plan -> direct -> make -> watch -> name the mistakes -> change one setting -> watch again -> keep what worked -> the next film starts with it.

**Private.** The memory lives outside this repository (`VISTA_PRIVATE`) and refuses to be put inside one. It keeps numbers and the director's words, never pictures. No trained brain or footage is on GitHub.

**Rules in the code.** A made clip can never be stored as real footage. Only a review can approve one. A brain that fails its exam, or is worse than the last, is not used. A correction is "verified" after two different shots with no failure.

## Measured (6 real films kept out of all learning; 84 clips, plus 504 copies with a known fault)
| Skill | Result | Compare |
|---|---|---|
| Names the mistake (softening, flicker, stutter, shaking, melting, shimmer) | .957 average, worst .924 (1 is perfect) | .5 is guessing |
| False alarms on real clips | 2% to 13% for each kind of mistake | |
| How much is going on | 82% right | 36% by always guessing the commonest |
| Genre | 62% right | 17% |
| Predicts how a real film shoots a scene from a picture alone | 28% of the difference | 0% by always guessing the average |
| Tells v5a's output from real footage | 334 of 334 pieces ranked correctly, 7 films | could partly be picture quality |

Real tool, set wrong on purpose (`picture_memory`: shaken camera, frames held): first shot passed on take 3 after two corrections; the other shot and both shots of a second film passed first time.
15-minute script: 180 shots planned and directed in 28 s. No 15-minute film has been made.

## Physics (Dec 31)
A physics judge and the MMPhysVideo tools joined VISTA: see PHYSGEO.md. Judge exam: 93% of vanishing and 68% of teleporting subjects caught, 15% false alarms.

## Not learned
Acting and emotion, faces and body language, whether the story works, lip sync, the director's taste (too few verdicts). It found nothing wrong in a video the director turned down for its fur, mouth and side view: it cannot see those yet.
The exam faults are ones we add to real clips; real model faults can look different. The exam was corrected once, after the first run, because it had given each film only one kind of fault; the pass marks stayed the same.
The licence of the reference footage for commercial use has not been checked.
