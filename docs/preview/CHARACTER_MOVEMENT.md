# Character movement from one start frame (experimental, off by default)
`backend/creatorone_memory/actor.py` (the rig) and `acting.py` (the action list). CPU only. Nothing in the site calls it. It does not use or change v5a.

How: track 133 body, hand and face points -> cut the person and their working hand onto layers -> rebuild what is behind them -> bend bones in 3D on real depth -> edit eyelids and mouth -> draw over the moving-camera background.

Actions: look, nod, shake, tap, write, reach, lean, face, blink; speech from a voice recording through CreatorOne's own mouth track.

## Measured on three 10-12 s shots, 1280x720, 24 fps, 2 CPU cores
| Shot | Hand travel (share of shoulder width) | Head travel | Frozen frames | Biggest frame change vs usual | Lowest face-tracking score |
|---|---|---|---|---|---|
| Standing man talks, taps tablet | 33% | 9% | 0 | 2.2x | 0.95 |
| Man at desk writes, looks up | 27% | 8% | 0 | 3.2x | 0.96 |
| Man in jacket writes, looks up | 7% | 7% | 0 | 4.1x | 0.96 |
About 0.58 s a frame. The standing shot was re-rendered afterwards with a wider mouth; its numbers are from before that.

## Outside parts (used locally, not in this repository)
ViTPose (Apache 2.0), SAM 2 (Apache 2.0) and MoGe (MIT): licences from their projects; confirm the exact weight files before commercial release.

## Limits
- No walking, standing up, turning around, or anything that shows a side the start frame does not have. Head turns are safe to about 8 degrees.
- Eyes do not look around on their own yet; they move with the head.
- Lip movement follows the sound by ear, not the words. Not claimed as realistic lip-sync.
- Small smudges can show where a hand lifts off a page, and faint specks beside a turned head.
- The cut-out points for the working hand were placed by hand for these three frames; making that automatic is next.
- Not yet connected to OmniRender or the long-form runtime.
