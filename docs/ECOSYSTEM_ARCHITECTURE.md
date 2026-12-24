# FlixSync ecosystem — architecture, inventory, status (Dec 22, 2026)

**Principle:** CreatorOne Studios creates the entertainment. FlixSyncTV distributes and presents it. Both live
together in **one site** (one address, one login): FlixSyncTV at `/flixsync`, CreatorOne Studios as its own section at
`/studios` with its own navigation and workspace, and a bar at the top of both to move between them. Studios still
hands finished titles to FlixSyncTV only through the signed publishing hand-off and the review queue, and FlixSyncTV
keeps its own copy of the media. Running them as two separate sites is still possible (section 9) but is not the
default.

Branch `ecosystem-arch-dec21` (built on credit-billing-dec21 + selfhost-dec21, with runtime-standards, cinematography,
avatar-cast, security-stack and physgeo merged in). `main` is untouched. The CreatorOne Video Model and C4 were not touched.

## 1. Architecture map

One site (default): `web` (REACT_APP_PRODUCT=all) + `api` (FLIXSYNC_PRODUCT=all, one database). The diagram below
shows the two halves; in one-site mode they are the same web app and the same API process, and the publish step
posts to the site's own ingest address.

```
                 CreatorOne Studios (web only)                                FlixSyncTV (viewer + distribution)
  studios-web (REACT_APP_PRODUCT=studios)                         viewer-web (REACT_APP_PRODUCT=viewer)
        |  /api                                                         |  /api
  studios-api (FLIXSYNC_PRODUCT=studios, DB creatorone_studios)   viewer-api (FLIXSYNC_PRODUCT=viewer, DB flixsynctv)
   IDEA -> Story Intelligence -> SeasonMaker -> MovieMaker/Director AI     ingest (signed) -> review queue (admin)
        | PanelVerse Creator -> PictureMe -> CreatorOne/OmniAnime          -> import media (own copy, HLS)
        -> EasyEdit -> Publish package ------ signed HMAC POST ------->    -> catalog title -> destinations:
   Persistent Universe + Continuity Engine (characters, worlds,            Cinema · Series · PanelVerse ·
   history, references) shared by every tool                               Motion Stories · After Dark · CineVerse (10 theaters)
   AI worker pulls generation jobs (/api/studios/worker/next-job)          age gate on every read and playback
        <----------- signed status sync (approved / scheduled / live) ---------
```

## 2. Separation map

| | CreatorOne Studios | FlixSyncTV |
|---|---|---|
| Web app | `REACT_APP_PRODUCT=studios` build: /creator/* tools, /creator/studios workspace. No viewer pages in the bundle. | `REACT_APP_PRODUCT=viewer` build: landing, profiles, /flixsync/*, PanelVerse reader, CineVerse, After Dark, account safety, admin review. No studio pages in the bundle. |
| API | `FLIXSYNC_PRODUCT=studios`: 415 routes. No /api/vod, /api/billing, /api/catalog, live TV. | `FLIXSYNC_PRODUCT=viewer`: 209 routes. No /api/creator, /api/studios or production tools. No generation worker starts. |
| Data owned | productions, universes, characters, locations, assets, analyses, director plans, generation jobs, publish packages (`c1s_*`) | users/profiles, subscriptions, catalog titles, submissions, age status, parental PINs, profile controls, After Dark sessions, play tokens (`fs_*`), its own media copies |
| Link | sends signed packages; serves signed one-day media links | verifies signature, re-checks every rule, downloads its own copy |

`FLIXSYNC_PRODUCT=all` (default) keeps today's single combined app for development.

## 3. Inventory: existing systems mapped to the blueprint

Status words: **working** (runs and tested), **partial** (runs but key parts missing or simulated), **scaffold**
(interface only / placeholder output), **missing**, **new** (built Dec 22).

| Blueprint item | Existing pieces | Status now |
|---|---|---|
| FlixSync Cinema | legacy /vod/content (lists flag-flipped projects) | **new** gated destination; legacy list kept |
| FlixSync Series | legacy seasons/episodes CRUD | **new** destination with episodes; live channels: iptv routes (working, unchanged) |
| FlixSync PanelVerse | panelverse_library (reader, quotas, share) | working + **new** gated destination; all-ages titles mirrored into the library |
| FlixSync Motion Stories | none | **new** (comics-to-motion build + destination) |
| FlixSync After Dark | moderation /verify-age (stateless DOB check only) | **new**: 4 sections, age status, admin verification, parental PIN, profile controls, PIN-unlocked sessions, 10 PM–5 AM badge + dark theme |
| CineVerse VR, 10 theaters | cineverse_service (10 theaters, sync playback), Plaza/Theater pages | working (web 2D pages); **new** publishing target with theater routing. True headset VR (WebXR) not present: **missing** |
| Story Intelligence | script_intel (genre/tone/budget heuristics) | **new** screenplay parser: scenes, acts, pacing, tone per scene, character presence, consistency, shot breakdown. Heuristic, CPU |
| Director AI | creatorone_camera (cinematography-dec21), director_routes (scaffold, placeholder MP4), cinematic_brain (heuristic) | **new** script → shot list → camera plan (lens, rig, move, composition, edit, lighting, 12 measured checks per scene) |
| CreatorOne cinematic engine | video model (protected, elsewhere), video_gen routes (needs torch), longform runtime (runtime-standards) | **partial**: jobs with continuity packs + camera blocks queue for the AI worker; generation itself not run here |
| PictureMe | pictureme routes (needs torch / external) | **partial**: references + posters registered in the shared library; readiness check per character/location |
| OmniAnime | omnianime routes (spec scaffold, placeholder MP4) | **scaffold**; anime productions route to the anime camera profile and the `omnianime` job queue |
| PanelVerse Creator | panelverse mode routes (STATIC/MULTIMEDIA) | **new** panel layout from script, panel attach, vertical webtoon strip, motion story |
| Reality TV Maker | reality_show routes | **partial**: depends on Emergent LLM (paid, external) for story; random mock data elsewhere |
| MovieMaker | movie_mode + longform runtime | working (long-form) + **new** production units, director plans |
| SeasonMaker | SeasonMaker page + seasons CRUD | **new** season plan: arcs per episode, hook check, runtime vs standard |
| EasyEdit | easyedit routes (mock), Cinema Studios (OpenShot build, separate) | **new** CPU final cut (shot order, music ducking, subtitles from dialogue, trailer); OpenShot stays the full editor |
| Persistent universe / continuity | creatorone_runtime continuity (per long-form project), avatar_cast identity | **new** universe engine: versioned characters/locations, history, reference library, continuity packs, scene checks |
| Unified workflow | workflow_routes (7 stages, no auth, fixed db name) | **new** production record with the blueprint's 9 stages; legacy workflow left in place, linkable via `legacy` |
| Publishing | /creator/projects/{id}/publish (flag flip, no review) ; cineverse /publish (no auth) | **new** signed packages, validation, review queue, scheduling, status sync; cineverse /publish now admin-only |

## 4. Shared intelligence, generation and continuity

- `ecosystem/story.py` — parses sluglines, cues, parentheticals, dialogue, action, transitions; acts by running time;
  never adds story content (every shot text is the script's own).
- `ecosystem/director.py` — Story scenes → creatorone_camera storyboard → planner → evaluate; lighting table by genre
  profile × time of day (engineering defaults, tunable in one place).
- `ecosystem/universe.py` — one record per character/location for the whole universe; edits keep versions;
  `continuity_pack()` is what CreatorOne/OmniAnime/MovieMaker/PanelVerse/EasyEdit read; `check_scene()` flags
  unknown characters, deceased/departed characters in present-day scenes, voice swaps, recasts, missing references,
  unexplained lighting changes.
- `ecosystem/production.py` — the production record and workflow; `media.py` — the CPU post tools.

## 5. Publishing and distribution

Studio: `POST /api/studios/productions/{id}/publish/prepare` → validation (destination × format, rating rules,
section, theater, poster, finished units) → package with signed media links → `POST /api/studios/publish/{pkg}/submit`.
Viewer: `POST /api/distribution/ingest` (HMAC, 5-minute window, idempotent) → `pending_review` → admin approve
(rating may only get stricter; can't move in or out of After Dark) or reject → media download + HLS → title is live
when its media is ready and `release_at` has passed. Studio reads the result with a signed status call.

Rules checked on both sides: 18+ goes only to After Dark; After Dark takes only 18+ with one of its 4 sections.
Titles rated 12 and under are also listed in the old public CineVerse / PanelVerse stores (they have no age gate);
anything higher stays in the gated catalog.

## 6. After Dark and profile safety

Access to an 18+ title needs all of: account age status `verified` (admin after an ID check; a self-declared DOB is
not enough unless `AFTER_DARK_REQUIRED_LEVEL=self_declared`), not a kids profile, After Dark turned on for that
profile by the account holder with the parental PIN, and a PIN-unlocked session for that profile (4 h). A declared
age under 18 locks the account; only an admin can change it, and an admin can't verify it as adult. Requests with no
profile are treated as kids level. Hidden titles look like missing ones (404). Published media plays only through
short-lived catalog tokens; the old direct VOD URL refuses published titles. The 10 PM–5 AM window only changes
the badge and suggests the dark theme.

## 7. Test results (measured in this sandbox: 4 CPU, Mongo 7)

- Two-product end-to-end (`backend/tests/ecosystem/run_two_products.sh`): **92/92** checks, 84 s — product separation,
  full film workflow with stand-in clips, validation refusals, forged package refused, review, HLS playback through
  tokens, kids/no-profile/other-account checks, 28 After Dark gate checks, PanelVerse + Motion Stories, CineVerse
  theater routing + legacy listing, scheduled release, SeasonMaker.
- Unit checks (`test_units.py`): 20/20. Existing suites still pass: VOD 21/21, multiroom+billing 21/21, credit billing
  98/98, long-form 16/16, camera 27/27 + 16/16 negatives, avatar cast 19.
- Web builds: viewer 396 kB gz, studios 324 kB gz, combined 539 kB gz. The viewer bundle contains no studio pages and
  the studios bundle no viewer pages (string check).
- Not tested here: clicking through the new pages in a browser (no browser could reach this sandbox), the docker
  images for the compose stack (this sandbox can't download packages inside `docker build`; ecosystem-ci.yml builds
  and tests them on GitHub), real generation (stand-in clips only).

## 8. Missing functionality and priorities

1. Real generation hookup: an AI worker that claims `/api/studios/worker/next-job`, runs the CreatorOne Video Model
   (after C4) or OmniAnime, uploads the clip and attaches it. Needs the model and a machine.
2. A real ID check for After Dark (provider or in-house document review flow). Today an admin records the result.
3. Reality TV Maker and AI content moderation still call Emergent (paid, external): replace with a self-hosted LLM.
4. PictureMe / OmniAnime image and anime rendering on CPU (FastSD CPU plan) wired to write into the asset library.
5. CineVerse WebXR headset mode.
6. Move legacy pages (old /vod/content, flag-flip publish, workflow_routes without auth) onto the new catalog and
   production record, then retire them.
7. Legacy PanelVerse direct publish skips review; route it through Studios → review.
8. Plan prices: checkout now matches the plans page for FlixSyncTV (Basic 5.99, Plus 9.99, Premium 14.99; Dec 24). CreatorOne Studios prices unchanged.

## 9. Deployment

**One site (default):** `deploy/flixsynctv/docker-compose.ecosystem.yml`: mongo, api, web (:8080). Required env:
`ECOSYSTEM_PUBLISH_SECRET`, `JWT_SECRET`, `STUDIO_WORKER_TOKEN`. Local test: `backend/tests/ecosystem/run_one_site.sh`
(87/87 on Dec 22).

**Two separate sites (optional):** `deploy/flixsynctv/docker-compose.ecosystem-split.yml`: mongo, viewer-api,
studios-api, viewer-web (:8080), studios-web (:8081). Required env: `ECOSYSTEM_PUBLISH_SECRET` (same on both),
`VIEWER_JWT_SECRET`, `STUDIOS_JWT_SECRET`, `STUDIO_WORKER_TOKEN`. Local test: `run_two_products.sh` (92/92). CPU only. Fits the Coolify/Homelab setup from selfhost-dec21. GoDaddy currently has only the
domain, the free Airo site and a WordPress trial — no server, so the APIs can't run there; DNS A record points
flixsynctv.com at the Airo site (162.247.54.153).
