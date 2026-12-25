# Talking: mouth and voice (Dec 24, 2026). EXPERIMENTAL
`backend/creatorone_talk`: our own code for two published ideas (JoVA paper, arXiv 2512.13677). JoVA released no code, model or licence; nothing of theirs is here.
v5a is not opened or changed, and no production path uses this.

- `mouth.py`: finds the mouth's cells in the model's small picture and counts mistakes there extra while training. With extra 0 it is exactly the ordinary loss.
- `joint.py`: picture and voice look at each other in every layer, on one clock in seconds. Added to a trained model with `gated=True` it changes nothing until trained.

## Measured on a drawn talking face (0.3M-size test model, CPU, 900 rounds, two starts each, 48 new faces and voices)
| Trained with | Mouth follows the voice (1 is perfect) | Error in the rest of the picture |
|---|---|---|
| No voice | .08, .08 | .061, .060 |
| Voice, mouth counted normally | .07, .08 | .070, .061 |
| Voice, mouth counted 2 extra | .86, .89 | .057, .060 |
| Voice, mouth counted 5 extra | .89, .92 | .056, .056 |

This shows the method works. It does not show real people talking.

## Did not work
A small lips-against-voice judge learned from scratch on about 290 real talking clips (about 20 minutes) stayed at guessing level on films it had not seen, in both forms tried. The clips do carry a weak lip signal. It needs far more footage of one clear speaker on screen, or a first round on drawn faces.
v5a's picture is 256x128 in blocks of 16: in a normal shot a mouth is about one block. Talking needs a closer crop or a larger picture.

## The lip exam (`creatorone_talk/fair_exam.py`)

A judge is shown one stretch of mouth and several stretches of sound. The right sound and every wrong one are cut to the
same length and handed over separately in the same way, so clip edges, length and order carry no answer. Four traps
(wrong voice, frozen mouth, somebody else's mouth, plain noise) must land on 50; if one does not, the score is void.
A run with the lips covered shows how much of a score comes from the rest of the face. `tests/test_fair_exam.py` puts an
honest judge and several cheating ones through it. Earlier lip scores measured on whole clips are withdrawn.
Current judge: 59 of 100 (guessing is 50, the bar is 80). Not passed.
