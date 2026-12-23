# Character movement from one start frame (experimental, off by default)
`backend/creatorone_memory/actor.py` (the rig) and `acting.py` (the action list). CPU only. Nothing in the site calls it. It does not use or change v5a.

Needs numpy, OpenCV, scipy and gcc. scipy is not in the site's requirements yet; it is only added to the test workflow.

How: track 133 body, hand and face points -> cut the person and their working hand onto layers -> rebuild what is behind them -> bend bones in 3D on real depth -> edit eyelids and mouth -> draw over the moving-camera background.

Actions: look, nod, shake, tap, write, reach, lean, face, blink; speech from a voice recording through CreatorOne's own mouth track.

## Did they do what the script asked? (Dec 22 2026)
`acting_check.py` compares tracked points in the finished video with the action list and reports in MAGNUS's issue format. MAGNUS is unchanged. Its own quick checks passed the earlier video, which the owner had rejected as nearly static, so a MAGNUS pass alone does not show that people act.

| Shot (1280x720, 24 fps, CPU) | Reviewed video | New video | Verdict with the action check | Hand travel, before -> after |
|---|---|---|---|---|
| Manager talks, tablet, gestures (12 s) | 10/19 | 19/19 | pass | 34% -> 49% |
| Older man writes, looks up (10 s) | 5/9 | 9/9 | pass | 27% -> 34% |
| Storyboard man draws, looks up (10 s) | 1/7 | 6/7 | FAIL: first small head turn not visible | 7% -> 45% |

Read these with care: the reviewed video is judged against the new script, not the one it was made from. A still picture scores 0 on all three. Played backwards: 12/19, 4/9, 2/7. Wrong script: 7/9 and 5/7, so the check is weak at telling two similar desk scenes apart. Eyes, lean, expression and grip cannot be read from the points and are listed as not checked. The head-turn scale was set on one man at 8 degrees.
Nods were slowed and scripted deeper (5-6 to 9-10 degrees), one head turn was scripted larger, and the tablet lift was halved because it exposed a damaged patch of table. Pass marks were not lowered; the nod target was redefined with the new down-and-back nod.

## Morphing fix (Dec 22 2026, second round)
The owner reported some morphing. Causes found in close-ups, all in the rig:
1. When a chin is lowered in front of the shoulders, the jaw was tied to the jacket: the face turned and the chin stayed. The whole face now moves with the head and stays in front of the shoulders.
2. The hole-filling routine faded to zero far from visible picture, which pulled sleeve outlines toward the lens (furry edge) and darkened patches. Fixed at the source; it also serves the appearance memory.
3. Patches behind hands copied stray texture (a repeated chart strip, plaid cloth, grey page). They now take the nearest surface colour at the same height.
4. The rebuilt ring around people is about a third as wide.
Each of 1 and 2 has a test. Action check after the fix: 19/19 pass, 9/9 pass, 6/7 FAIL (storyboard: first head turn reads 0.36, needs 0.40).
The face-shape number (points against one stiff head) barely shows this: 1.05 -> 1.08%, 1.74 -> 1.51%, 1.59 -> 1.70% on average. The third shot also turns further now. The improvement is judged from the close-ups, not from that number.
The mouth opens 1.3 times wider on speech.

## Head fix (Dec 22 2026, third round)
The owner saw heads morph forward. A nod turned about the base of the neck, so the head slid over the neck and swelled. It now turns just under the ears. The hidden background beside a head is a soft fill instead of copied texture, the head bobs less on loud words, and the storyboard man's first turn was set back from 11 to 8 degrees.
Action check, same pass marks: 19/19, 9/9, 7/7. All three shots pass for the first time. Still not checked by it: eyes, expression, grip, lean. Lip-sync realism is for the owner's eye.
Left: a soft patch beside the storyboard man's head when he looks up, and a thin cut edge between the older man and the bookshelf.

## Heads and handwriting (Dec 22 2026, fourth round)
Owner's note: unnatural movement around the head, and the writing. Causes and changes:
- A seam in the rebuilt wall showed beside every head. The fill now melts into the real picture over a wide band; shelves carry on behind a head (`behind='level'`), busy walls go soft.
- Heads floated and nodded too fast. Idle drift is halved, nods are slower and smaller (7 degrees, 0.75 s), shoulders follow a little.
- The hand slid as a block. Fingers and wrist now make the letters, the arm only steps from word to word, the pen lifts between words.
- The older man's pen point was missing from his cut-out and stayed on the page. Fixed; ink now starts exactly at the point.
- The page depth had a bump under the hand, which bends printed words as the camera moves. It is flattened. The storyboard man no longer draws over his own sketches.
Printed words on walls and boards bend at most 0.9 px and jitter about 0.02 px a frame at 1280 wide.
Action check, same pass marks: 19/19, 9/9, 7/7. Rig tests 16/16.
Left: white paper shows under the storyboard man's hand where the picture has nothing behind it; background beside heads is softer than the rest.

## Seated bodies (Dec 22 2026, fifth round)
Owner's note: the body shifts in two shots. The two seated men slid sideways while leaning. New action `rest`: a hand that lies on the table stays there, and arms on a table hold the shoulders. Shoulder movement across, in pixels at 1280 wide: older man 17 -> 10, storyboard man 33 -> 6 (camera movement included).
Changed in the directing: the older man no longer slides his resting hand (so 8 actions are checked, not 9), and the storyboard man's first turn goes toward his drawing hand, because the old one could not be seen once his body stopped carrying it.
Action check, same pass marks: 19/19, 8/8, 7/7. Rig tests 17/17.

## Eyes, lips, arms, drawing (Dec 22 2026, sixth round)
Owner's notes: the first man's eyes, lips and arm look unnatural; the last man's arm is too fast and does nothing.
- Lips jumped from shut to nearly open in one frame and then froze half open. Sounds now run together, loud words open wider, only m, b and p shut the mouth.
- A blink pulled the brow down over the eye. It is now an eyelid with a lash line; eyes rest a little lower, glance away and come back, and never blink twice in a row.
- The arm peaked near 300 px a second with five moves. Now one raised-hand gesture with small stresses on words, about 135 at most.
- New action `draw`: he draws a small storyboard frame and a figure on a blank part of the page, line by line at about 34 px a second, and the ink stays. His resting wrist was glued to the drawing hand; separated.
Measuring: the mouth is now tracked on the head alone, because in a whole-body track it is a few pixels (0.31 against the drawn mouth; 0.92 close up). Pass mark unchanged at 0.30: reads 0.74 with his voice, 0.40 or less with the voice shifted a second or more.
Action check: 14/14, 8/8, 6/6. The scripts have fewer actions than before because the busy ones were taken out. Eyes, blinks and expression are still judged by eye only.
Left: eyelids look slightly flat up close; white paper shows beside the drawing hand.

## Eighth round: one scene, three people (scene_the_pitch, 24 s, 10 shots)
The three-shot acting test is passed: Jamee approved acting_v8 on Dec 23, 2026 ("this is a pass it get better with every video"). New bar from him: HappyWan's visual storytelling, Seedance's voice and delivery. Neither is used or copied; everything runs on the CPU with no paid service.
- `story.py`: shots on one clock, so action and voice run across a cut. It refuses cuts inside a word, hidden speakers, jump cuts, dropped lines. Voices levelled, light room sound, one bed under all cuts, pen heard while it touches the paper.
- `delivery.py`: measures how hard each word is stressed (louder, higher, longer) and puts the nod and brow there, a breath before a phrase, a blink in the pause. A flat reading gives a flat performance.
- `lips.py`: full stops and commas are tied to real silences; before this Marcus's words drifted up to 0.4 s and Victor's line was refused. `sure=True` skips the does-it-match test only when a transcript already confirmed the words (needed for Victor).
- Every face gets its own mouth setting and close-up tracking; the old tracking opened Marcus's mouth above his lips.
Measured on the finished video, lips against the sounds: Victor 0.90, Daniel 0.80, Marcus 0.56 (chance about 0.1 to 0.15). Marcus is BELOW the 0.80 mark. The scripted-action check has NOT been run on this scene.
Known: dark smudge at Marcus's left shoulder where a background person is half hidden; nobody turns far enough to share a look; each person is in his own room, so there is no shot with two people; voices are the existing recordings, no new speech is made. `example_pitch_scene.py` shows the setup; it needs the portraits, cut-outs and voices, which are not in the repository.

## Seventh round: the mouth (clip acting_v8)
Review of v7: only the mouth movements were left to fix. Nothing but Daniel's mouth changed.
- Cause: T, S, SH, K, N, Y and EE all shared one mouth shape, so most of the line looked the same; EE, F and S were nearly identical pictures; opening followed loudness more than words.
- `creatorone_memory/lips.py`: words become real sounds (CMU pronouncing dictionary, BSD licence, notice in `data/`), timed against the recording. 39 dictionary sounds drive 7 separate movements: jaw, lips parting, stretch, rounding, lower lip to teeth, lips pressed, tongue. Neighbouring sounds share the mouth; rounding starts before it is heard; only M, B and P shut it.
- `actor.face()`: jaw and lips move separately, upper teeth stay with the skull and lower teeth with the jaw, rounded lips push out, the light rim at the mouth corner is gone.
Measured: tracked lip opening against the drawn mouth 0.91; best match with the voice at zero offset. Match with plain loudness is 0.34 (v7: 0.74) because the mouth now follows the sounds, not the volume; pass mark unchanged at 0.30. Action check 14/14, 8/8, 6/6, still-picture controls 0. `tests/test_lips.py` 12/12.
Known gap in the checker: the storyboard artist's script also passes on the critic's video (6/6), so it proves the asked movements happened, not that a clip belongs to a script.
English only; other languages fall back to spelling rules. Not claimed as realistic lip-sync until approved by eye.

## What was wrong
1. Faces were nearly flat: the depth estimate put the nose no nearer than the jaw, so a turn slid the face. Heads now have a rounded shape. Tracked nose shift for a known 8-degree turn: about 0.03-0.07 with no direction before, 0.30-0.43 in the right direction after.
2. The drawing hand was tied to the wrong arm. 3. Quick nods were smoothed away. 4. Lips were drawn slightly above the real lip line.

## v5a, tested separately (5 held-out clips; v5a is not used in these shots)
| | Real footage | Real footage through the v5a decoder | v5a generated |
|---|---|---|---|
| Fine detail kept, first frame | 100% | 13% | 13% |
| Fine detail kept, 0.1 s / 4 s | 100% | 12% at 2 s | 7% / 4% |
| Movement, pixels a frame at 256x128 | 1.58 | 1.41 | 0.75 |
So there are two causes: the decoder loses most sharpness, and the motion model makes about half the movement and loses the start frame within a frame or two. Movement direction matches the real clip at 0.84 through the decoder and 0.01 when generated; a generated clip need not copy the real one, so that last number is only a hint.

## Outside parts (used locally, not in this repository)
ViTPose (Apache 2.0), SAM 2 (Apache 2.0) and MoGe (MIT): licences from their projects; confirm the exact weight files before commercial release.

## Limits
- No walking, standing up, turning around, or anything that shows a side the start frame does not have. Head turns are safe to about 8 degrees.
- Lips now follow the words from a local transcript. Not claimed as realistic lip-sync until it has been approved by eye.
- Visible flaws: the page under the storyboard man's lifted hand is blank, a soft dark blur sits by the tablet's corner when the hand moves off it, specks show beside moving heads against busy walls, and a small torn edge shows on the table under the lifted tablet.
- No page turning, paper adjusting or picking things up yet. Three shots only, one seed each; no 30 or 60 s takes yet.
- The cut-out points for the working hand were placed by hand for these three frames; making that automatic is next.
- Not yet connected to OmniRender or the long-form runtime.
