# CreativeSync Platform - Product Requirements Document

## Original Problem Statement
A PWA platform with two hubs:
- **CreatorHub**: Content creation tools for creators
- **FlixSyncTV**: Content consumption for viewers

## Core Product Vision
A deterministic AI-directed film production engine with modular output formats, strict layered separation of concerns, and a unified creative workflow.

---

## CreatorOne Pipeline Architecture (v4.0 — Final System)

CreatorOne = Cinematic Director & Orchestrator. **No subsystem thinks. They execute.**

### 11-Layer Pipeline
I. Script Intelligence → II. Temporal Foundation → III. Human & Identity → IV. Cinematic Planning → V. Physical World → VI. Motion & Performance → VII. Facial Intelligence Stack → VIII. Audio System → IX. Continuity → X. Output

### Conflict Laws (single authority per domain)
| Domain | Authority |
|--------|-----------|
| Timing | OVI |
| Emotion | EmotionSync |
| Voice Detail | OmniVoice |
| Face Output | SyncMaster |
| Identity | Lynx |
| Geometry | Blender |
| Motion Path | RealisMotion |
| Execution | Open-Sora |
| Direction | CreatorOne |

> **Frontend Rule:** All third-party model names are hidden from end users. The UI exposes only generic functional layer labels (e.g., "Cinematic Video Layer", "Physical Reality Engine", "Identity Preservation").
| Identity Lock | Lynx |
| Motion Transfer | Mocha |
| Output | OpenXR / Encoder |

### One-Sentence Summary
> CreatorOne directs. FramePack remembers. MagaHuman creates humans. Blender builds reality. HeartMuLa scores. UniAnimate performs. LTX refines. OmniRender renders. Nothing overlaps. Nothing improvises.

---

## Implemented Systems

### 1. CreatorOne Authority Layer (COMPLETED)
- Intent interpretation, routing, shot sequencing
- 7 intent types: narrative, action, dialogue, establishing, emotional, transition, vfx

### 2. FramePack Memory Layer (COMPLETED)
- World state management, continuity guarantee
- State locking during rendering

### 3. MagaHuman Human Synthesis Layer (COMPLETED - Dec 2025)
- Human asset generation BEFORE animation
- Facial structure, skin detail, body mesh, identity seed
- **Triggers**: human_present, identity_locked, close_up, dialogue_scene
- **Hard Rule**: WAN-Animate cannot use MagaHuman outputs

### 4. HeartMuLa Audio Layer (COMPLETED - Dec 2025)
- AI music generation up to 6 minutes
- 15 genres, 12 moods, multilingual lyrics
- Parallel to Blender and Performance layers

### 5. Blender Physical Reality Layer (COMPLETED)
- 3D execution, physics simulation
- Receives MagaHuman rigged models

### 6. UniAnimate/WAN Performance Layer (COMPLETED)
- Motion synthesis, animation
- UniAnimate for MagaHuman humans, WAN for stylized

### 7. LTX Refinement Layer (COMPLETED)
- Visual polish, texture enhancement, micro-expressions

### 8. OmniRender Output Layer (COMPLETED - Dec 2025)
**Dual-Style Fusion Rendering System**

#### Owner Version (Full)
- 6 anime layers + 7 live-action layers
- Full infrastructure: OpenCue, MoonRay, CrowdRender, MinIO, Ceph, K8s, Docker, Ray, Grafana, Argo, Prometheus, Redis
- Up to 8K, 4096 samples, virtual production

#### Creator Version (Lite)
- 4 anime layers + 4 live-action layers
- Optimized for speed and efficiency
- Up to 4K, 512 samples

#### Anime Layers (Full)
1. Base Layer — Painted Reality (Ghibli + CloverWorks)
2. Lighting Layer — Soft Cinematic (Kyoto + Wit)
3. Detail Layer — Selective Realism (MAPPA + Madhouse)
4. FX Layer — Cinematic Effects (Ufotable)
5. Motion Layer — Animated Priority (Bones)
6. Stylization Override — Controlled Chaos (Trigger)

#### Live-Action Layers (Full)
1. Base Lighting — Natural & Organic (A24 + Universal)
2. Cinematic Depth & Composition (Paramount)
3. Clean VFX & CGI Integration (Marvel + Lucasfilm)
4. Scale & Atmospheric (Legendary)
5. Dark Mode / Contrast & Mood (Warner + Blumhouse)
6. Real-Time & Virtual Production (Lucasfilm)
7. Adaptive Balancing (Universal)

### 9. Qwen-Image-Edit-2511 (COMPLETED - Dec 2025)
- 20B MMDiT architecture
- Edit modes: appearance, semantic, text, inpaint, outpaint, style_transfer

### 10. Cinematography Guide (COMPLETED - Dec 2025)
- 8 lens ranges with emotional meanings
- 12+ camera movements
- 11 genre cinematography guides
- Anime cinematography system (hybrid + pure)

### 11. S.A.C.A.R.R. AI Tools (COMPLETED)
- Script Generator, Character Builder, Dialogue Crafter
- Plot Analyzer, Content Optimizer

---

## Frontend UI Components

### VideoGenPanel (`/creator/video-gen`)
- **Blender 3D Options**: Physics flags, camera paths, environment controls
- **HeartMuLa AI Music**: Genre, mood, tempo, lyrics, music generation
- **OmniRender Engine**: Tier selection (Owner/Creator), style (Anime/Live-Action/Hybrid/Adaptive), studio inspirations, sample control

### PictureMePanel (`/creator/picture-me`)
- **Qwen-Image-Edit-2511**: 6 edit modes, presets, multi-image support

### S.A.C.A.R.R. Tools (`/creator/sacarr-tools`)
- Script Generator, Character Builder, Dialogue Crafter, Plot Analyzer, Content Optimizer

---

## Custom Domain
- **flixsynctv.com** - Live ✅

---

## API Endpoints Summary

### CreatorOne
- `/api/creatorone/*` - Pipeline orchestration

### MagaHuman
- `/api/magahuman/*` - Human synthesis

### HeartMuLa
- `/api/heartmula/*` - AI music generation

### OmniRender
- `/api/omnirender/*` - Dual-style rendering

### Cinematography
- `/api/cinematography/*` - Shot planning

### PictureMe
- `/api/pictureme/*` - Image generation/editing

---

## Test Credentials
- **Viewer**: `quicktest@test.com` / `test123`
- **Creator**: `creator@test.com` / `password123`
- **Owner**: `knightgatetv@gmail.com` / `atomic`

---

## Key Files Reference
```
/app/backend/services/
├── creatorone_architecture.py  # Main pipeline
├── magahuman_service.py        # Human synthesis
├── heartmula_service.py        # AI music
├── omnirender_service.py       # Dual-style rendering
├── qwen_image_edit_service.py  # Image editing
├── cinematography_service.py   # Shot planning
└── blender_service.py          # 3D rendering

/app/backend/routes/
├── creatorone_routes.py
├── magahuman_routes.py
├── heartmula_routes.py
├── omnirender_routes.py
├── cinematography_routes.py
└── pictureme_routes.py
```


---

## CHANGELOG

### 2026-05-22 (PM) — All Library Action Items Shipped
- ✅ **Stripe upgrade flow** wired: `/library` paywall + upgrade callouts route to `/subscribe` (existing `viewer_premium` Stripe checkout — $9.99/mo).
- ✅ **MongoDB persistence**: Library service migrated from in-memory to Mongo (collections: `panelverse_series`, `panelverse_chapters`, `panelverse_reads`, `panelverse_share_redemptions`). Idempotent demo seed on first request.
- ✅ **Creator publish endpoints**: `POST /api/panelverse-library/publish/series`, `POST /publish/chapter`, `GET /my-series`. Ownership enforced via JWT user_id stored on series.
- ✅ **Continue Reading shelf** on LandingPage: cookie-aware (`pv_did`), shows up to 4 recently-read series with "Resume Ch. N" CTA. Only renders for returning anonymous readers.
- ✅ **PanelVerse landing card**: prominent "Read Free" hero card with Open Library CTA above featured content.
- ✅ **Viral share pass**: `GET /api/panelverse-library/share/issue/{slug}/{n}` issues deterministic SHA-256 token; `?ref=<token>` on chapter URL bypasses quota for one redemption per IP, stored in Mongo. Reader has "Share Free" button that copies URL to clipboard.
- ✅ Backend curl-verified: share tokens unlock chapters from fresh devices regardless of quota state; redemption is idempotent per IP.
- ✅ Browser smoke-tested: Continue Reading shelf populated, Share Free button visible, full flow works without login.


### 2026-05-22 — PanelVerse Library + FlixSyncTV Premium Monetization
- ✅ New backend `services/panelverse_library_service.py` + `routes/panelverse_library_routes.py` at `/api/panelverse-library/*` (info, series, series/{slug}, chapter, quota).
- ✅ **Free tier (no account required)**: 10 chapters/week (Sun 00:00 UTC reset), ≤2 distinct titles, ≤10 per title, first 3 chapters of every series always free.
- ✅ **Premium tier**: subscription_tier=='premium' bypasses quota, ads disabled, early-release flag respected.
- ✅ **Anonymous tracking**: `pv_did` HttpOnly cookie (1-year) primary + hashed IP secondary cross-check (SHA-256 + env salt).
- ✅ **402 paywall responses** with explicit reason codes (`weekly_limit`, `title_limit`, `per_title_limit`, `premium_only`) + upgrade CTA.
- ✅ **Soft upgrade prompt** fires only after 5+ paid reads (don't push login early, push when invested).
- ✅ Backend curl-verified: free previews don't count, paid reads decrement, 3rd title blocked at 402, exact 10/10 hits weekly cap.
- ✅ New frontend `pages/PanelVerseLibrary.js` (3 components: Library, SeriesDetail, Reader) wired at public routes `/library`, `/library/:slug`, `/library/:slug/:number` (no auth wall).
- ✅ Includes quota bar, ad slot for non-premium, paywall screen with upgrade CTA, soft toast prompt after 5 reads.
- ✅ Browser smoke-tested: 3 seed series load, reader shows ad slot + chapter preview + nav, quota bar shows 0/10 → updates on read.


### 2026-05-22 — PanelVerse Mode System (STATIC vs MULTIMEDIA)
- ✅ New backend service `services/panelverse_service.py` + routes `routes/panelverse_routes.py` at `/api/creatorone/panelverse/*` (info, modes, preview-pipeline, generate, output).
- ✅ Mode enforcement: STATIC blocks 23 motion/audio engines (Blender, WAN, UniAnimate, LTX, Panels Engine, OVI, S2V, etc.); MULTIMEDIA requires timeline + motion directives.
- ✅ STATIC pipeline (10 stages): Script Intelligence → NUMINA → FramePack (Memory Only) → PictureMe → comicbubbles → Manga109 Order → LayoutGAN → CreatorOne → Panel Composer → Encoder (PNG/PSD).
- ✅ MULTIMEDIA pipeline conditionally inserts Blender when `complex_camera` or `environment_heavy`.
- ✅ Three panel styles implemented with PIL: **Western** (kraft + halftone + speech bubbles), **Manga** (B&W + screentones + speed lines), **Webtoon** (vertical gradient + caption box).
- ✅ Output: composite PNG (~40 KB) + layered PSD (~4.7 MB, 6 named layers: background/midground/characters/fx/foreground/text) via `psd-tools 1.17`.
- ✅ Fusion `/create` now accepts `mode` and `panel_style`; STATIC short-circuits to PanelVerse and returns completed with png_url/psd_url; MULTIMEDIA continues to the v4.0 24-stage flow.
- ✅ Frontend `FusionEngine.js`: Panel Mode selector (Static / Multimedia), Panel Style picker (Western/Manga/Webtoon, shown only for STATIC), button label flips to "Generate Panel Now", static panel preview + Download PNG/PSD rendered inline.
- ✅ Curl + browser verified: STATIC manga style generated in 1.5s with full pipeline visualization.


### 2026-05-21 — End-to-End Fusion Video Playback
- ✅ `services/demo_output_service.py` generates 5-sec H.264 placeholder MP4 (OpenCV) when no GPU; auto-enabled via `ENABLE_DEMO_OUTPUT` or `torch.cuda.is_available()==False`.
- ✅ Stream endpoint `GET /api/creatorone/fusion/output/{fusion_id}` (FileResponse, video/mp4) — works for demo + real.
- ✅ `_complete_fusion` populates `final_output`, `final_output_url`, `output_mode` (real/demo/none). Frontend plays inline `<video>` + Download MP4 + Demo Preview banner.
- ✅ Verified: 24 v4.0 stages in ~28s on CPU; 11.3 MB playable MP4.
- ✅ Cloud-inference extension hook (`CLOUD_INFERENCE_*` env prefix) ready for Fal.ai/Replicate wiring.

### 2026-05-20 — Fusion Pipeline Emits Full v4.0 Architecture
- ✅ Rewrote `PromptAnalyzer.analyze()` to emit CreatorOne v4.0 24-stage ordered pipeline (Script Intelligence → … → Encoder).
- ✅ Executor gracefully handles orchestration-only stages (auto-completes); runnable stages mapped via `V4_RUNNABLE_MAP`.
- ✅ Frontend `layerLabels.js`: legacy 3rd-party brand names (LTX/WAN/HoloCine/SkyReels/Lucy/Mocha Pro) get remapped; v4.0 canonical names pass through unchanged.


### 2026-05-16 — Backlog Sweep (a + b + d)
- ✅ **Channel pagination**: `GET /api/premium-channels/` now accepts `page`, `limit`, `category`, `search` — verified with 153 channels paginating across 31 pages, category filter (`news`→42), and bounded limit (1–200). Frontend `FlixSyncTV.js` caps each category carousel at 25 items to prevent DOM bloat on slow devices.
- ✅ **Security Monitoring UI**: New page `/creator/security-monitoring` consuming `/api/security/{health,metrics,alerts,enforcement/stats,audit-log,ip-check/policy}`. Shows real-time health score, 8 key metrics, active alerts (with acknowledge), enforcement breakdown, IP originality policy, and recent audit log. Routed via Quick Action tile.
- ✅ **VideoGenPanel refactor**: Extracted `OmniRenderCard` (~206 lines) into `/app/frontend/src/components/videogen/OmniRenderCard.js`. Main file shrunk from 1764 → 1578 lines.
- ✅ Fixed routing bug: Onboarding, Indie Film, and Security Monitor tiles now use `/creator/*` prefix (they're under `CreatorRoutes`).

### 2026-02-02 — CreatorOne v4.0 Final System
- ✅ Registered `creatorone_v4_routes.py` in `server.py` (replaces older v2/v3 creatorone routes at `/api/creatorone/*`).
- ✅ Backend validated: 10 layers, 24 engines, 9 conflict laws. `POST /api/creatorone/generate` executes full 24-engine pipeline for prompts with humans + dialogue + 3D world.
- ✅ Frontend `VideoGenPanel.js` refactored: all third-party model names (LTX, WAN, Blender, SkyReels, FramePack, MoCha, Lynx, OVI, HoloCine, UniAnimate, Lucy Edit) hidden behind a `LAYER_LABELS` mapping. UI now shows generic functional names.
- ✅ "Blender 3D Engine" card renamed to "Physical Reality Engine" with engine-neutral rules.
- ✅ Onboarding & Indie Film tiles wired into CreatorDashboard Quick Actions.
- ✅ Verified existing P1 pages (`ContentPolicyDashboard.js`, `SubtitleEditorPage.js`) already implemented and routed; backends `/api/content-policy/*` and `/api/subtitles/*` operational.

## Active Roadmap

### P0 — DONE
- CreatorOne v4.0 backend registration ✅
- Hide AI model names in frontend ✅

### P1 — DONE
- Content Policy Dashboard ✅
- Subtitle Editor ✅

### P2 — DONE
- Onboarding & Indie Film navigation tiles ✅

### Backlog
- Live TV codec recurring playback (USER VERIFICATION PENDING on Chrome/Safari)
- FlixSyncTV channel pagination / virtualization for performance
- Advanced Security Monitoring UI (backend done)
- Fan Engagement & Live Ceremony for Awards
- `VideoGenPanel.js` is 1700+ lines — future refactor into subcomponents recommended (logic-only, no UX change)
