"""CreatorOne appearance memory (experimental, off unless chosen).

The shot's start frame is remembered with its depth and every output frame reads its pixels back from it through
geometry, so the subject cannot dissolve and colour cannot drift. It does not use, change or replace the video model.
What it can do: camera moves with real parallax, and small natural movement. What it cannot do: new actions."""
