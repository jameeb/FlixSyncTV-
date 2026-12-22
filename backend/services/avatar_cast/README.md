# FlixSyncTV / CreatorOne master AI avatar cast (220 slots)

Permanent cast database for every FlixSyncTV production (films, TV episodes, micro-episodes, anime, animation).
CPU only, self-hosted, stdlib + numpy + Pillow (+ ffmpeg for voice checks). No cloud service.

## Source of truth
`data/master_cast_source.txt` is Jamee's supplied list, word for word. `source.py` parses it; the 220 IDs and 8
category ranges come from his table. ACTOR021-050 have no supplied profiles: they are kept as reserved,
visibly incomplete slots, not castable until a director fills them in (or Jamee supplies them; re-seeding then
fills the slot in without renumbering anything). Nothing is invented.

## What each avatar holds (`profile.py`)
- `supplied`: ID, stage name, profile (heritage text), height, backstory - exact text, read-only, pinned by sha256.
- `derived`: height in inches; search tags taken only from words in the supplied backstory (each tag lists its words).
- `to_fill`: appearance spec, body proportions, facial identity, distinguishing features, hair, eyes, voice profile,
  expression range, emotional range, movement - empty until a director enters them.
- wardrobe / appearance variations (controlled; identity-locked parts can't vary), identity references (sha256-pinned),
  production history (from assignments). Roles live in productions, never on the avatar.

## Age-category safeguards (`safeguards.py`, fixed rules)
Own age category only (adult / teen / child / young child, both directions). Minor avatars: no romantic, sexual or
suggestive roles, dialogue, wardrobe or direction; no adult-appearance changes; a shot with a minor and an adult in a
romantic, intimate or secrecy context is refused. Age metadata travels in every packet and is checked against the
master database (tamper check). Substance use / violence with a minor = director REVIEW.

## Casting (`casting.py`, `script_reader.py`, `workflow.py`)
10 steps: identify characters from the script -> analyse needs (age, dialogue, physical, emotion, content, with the
script lines as evidence; director overrides) -> search all 220 -> recommend (explained scores) -> director selects
(manual or recommended; no automatic reuse of one avatar in two roles unless allowed) -> attach pinned identity
references -> voice + performance profiles -> generation packets (same references every shot; shots without
references must be `reference_creation` first) -> MAGNUS identity / voice / continuity checks -> save (locked).

## Hookups (`integrations.py`)
MagaHuman HumanRequest fields (fixed identity seed per avatar), EmotionSync and SyncMaster inputs (creatorone_v4),
voice_service.synthesize arguments, motion payload, creatorone.shot_packet/1 characters block (Cinema Studios long-form
continuity bible / CreatorOne Video Model), S.A.C.A.R.R. requirements, FlixSyncTV catalog credits.
`identity.py` uses the existing identity_protection stage (dlib faces, audio_identity) when CREATORONE_IDENTITY_DIR is
set and its packages are installed; otherwise a numpy fallback with per-avatar thresholds calibrated from references.
`legacy.py` points the older /api/casting engine at the same avatars (exact text; its invented ACTOR021-050 set aside
as flagged legacy records, not deleted).

## Run
- In FlixSyncTV: `routes/avatar_cast_routes.py` (registered in server.py): API `/api/avatar-cast/...`, screen `/cast-manager`.
- Standalone: from `backend/`: `CREATORONE_CAST_TOKENS="secret:director,pipe:system" CREATORONE_CAST_DB=/data/cast.sqlite3
  python3 -m services.avatar_cast serve --host 0.0.0.0 --port 8740`, then open `http://<server>:8740/`.
- Env: `CREATORONE_CAST_DB` (SQLite path), `CREATORONE_CAST_TOKENS` (token:role, roles read/system/director),
  `CREATORONE_CAST_REF_ROOT` (reference files must be inside it), `CREATORONE_IDENTITY_DIR` (identity_protection).
- Tests: `python3 -m pytest tests/avatar_cast -q` (results in tests/avatar_cast/results/).
