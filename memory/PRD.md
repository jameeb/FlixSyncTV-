# Creator One Cinema Studios — Product Requirements Document

## Identity
**Creator One Cinema Studios** — a web-based AI cinema production system. Transforms ideas/scripts into cinematic productions through AI directing, casting, storyboarding, cinematography, generation, editing, and FlixSyncTV delivery.

## Strict Rule: CreatorOne v4.0 Nomenclature
**Zero third-party model names exposed in UI or API.** Banned: `seedance`, `bytedance`, `ltx`, `wan`, `blender` (UI), `musetalk`, `wav2lip`, `sadtalker`, `rife`, `gfpgan`, `real-esrgan`, `codeformer`, `blendergpt`, `vllm`, `deepspeed`, `megatron`.

---

## ✅ Master Pipeline — ALL 10 STAGES LIVE

| # | Stage | Spec § | Status | Route / API |
|---|---|---|---|---|
| 1 | Idea / Script | — | ✅ | `/creator` |
| 2 | Script Intelligence Engine | §4 | ✅ | `/api/script-intel/*` · `/creator/script-intel` |
| 3 | Story Structure (S.A.C.A.R.R.) | — | ✅ | `/creator/sacarr-tools` |
| 4 | CinemaAIcast | §6 | ✅ | `/api/cast/*` · `/creator/script-intel` |
| 5 | Scene Planning | — | ✅ | `/creator/season-maker` |
| 6 | Cinematic Brain | §7 | ✅ | `/api/cinematic-brain/*` · `/creator/cinematic-brain` |
| 7 | PictureBoardus | §8 | ✅ | `/api/storyboard/*` · `/creator/storyboard` |
| 8 | CreatorOne Production | §11 | ✅ | `/creator/fusion` |
| 9 | EasyEdit | §12 | ✅ | `/creator/easyedit` |
| 10 | FlixSyncTV Delivery | §17 | ✅ | `/flixsync` |

## Supporting Systems — ALL LIVE

| Section | System | Status | Endpoint / Route |
|---|---|---|---|
| §5  | AI Budget Engine | ✅ Derived inside Script Intelligence | — |
| §9  | PictureMe (Visual Stack) | ✅ | `/creator/picture-me` |
| §10 | Enhancement System | ✅ NEW | `/api/enhance/*` · `/creator/enhance` |
| §13 | Crowd System (5 types × 4 scales) | ✅ NEW | `/api/crowd/*` · `/creator/crowd` |
| §14 | Evolution Memory | ✅ NEW | `/api/evolution/*` · `/creator/evolution` |
| §15 | Web UI Architecture | ✅ | Interactive dashboard + Master Pipeline |
| §17 | FlixSyncTV Connection | ✅ | `/flixsync` + `/cineverse` |

## Additional Cinema Tools (beyond spec)
- **Director Studio** (Multimodal cinema) — `/creator/director`
- **OmniAnime Studio** (Autonomous anime OS) — `/creator/omnianime`
- **FlixSync CineVerse** (VR Cinema OS) — `/cineverse`
- **PanelVerse** (STATIC/MULTIMEDIA modes) — `/creator/panelverse`

---

## 🧪 Testing Status (Feb 2026)

| Suite | Tests | Pass |
|---|---|---|
| `test_director_api.py` | 10 | 10 ✅ |
| `test_omnianime_api.py` | 9 | 9 ✅ |
| `test_script_intel_api.py` | 5 | 5 ✅ |
| `test_cinemacast_api.py` | 9 | 9 ✅ |
| `test_cinema_studios_engines.py` (Cinematic Brain + PictureBoardus + Enhancement + Crowd + Evolution) | 16 | 16 ✅ |
| **TOTAL** | **49** | **49 ✅** |

Frontend Playwright iteration_5 — all critical flows green.

---

## 🛠️ Code Map

```
/app/
├── backend/
│   ├── routes/
│   │   ├── script_intel_routes.py        # §4 + §5 (NEW)
│   │   ├── cinemacast_routes.py          # §6 (NEW)
│   │   ├── cinematic_brain_routes.py     # §7 (NEW)
│   │   ├── pictureboardus_routes.py      # §8 (NEW)
│   │   ├── enhancement_routes.py         # §10 (NEW)
│   │   ├── crowd_routes.py               # §13 (NEW)
│   │   ├── evolution_memory_routes.py    # §14 (NEW)
│   │   ├── director_routes.py            # multimodal cinema (scaffold)
│   │   ├── omnianime_routes.py           # autonomous anime OS
│   │   ├── cineverse_routes.py           # VR cinema
│   │   └── ... (50+ files)
│   └── tests/
│       └── (5 pytest suites, 49 tests total)
├── frontend/src/pages/
│   ├── CreatorDashboard.js               # REBRANDED "Creator One Cinema Studios"
│   ├── ScriptIntelligenceStudio.js       # §4 + §5 + §6 UI
│   ├── CinematicBrainStudio.js           # §7 UI (NEW)
│   ├── PictureBoardusStudio.js           # §8 UI (NEW)
│   ├── EnhancementStudio.js              # §10 UI (NEW)
│   ├── CrowdStudio.js                    # §13 UI (NEW)
│   ├── EvolutionMemoryStudio.js          # §14 UI (NEW)
│   ├── DirectorStudio.js
│   ├── OmniAnimeStudio.js
│   ├── CineVersePlaza.js
│   ├── CineVerseTheater.js
│   ├── PictureMePanel.js                 # refactored (763→245 lines)
│   ├── picturemepanel/                   # NEW co-located sub-components
│   │   ├── PromptInputCard.js · AnalysisPreviewCard.js · FusionStatusCard.js
│   │   ├── QwenEditCard.js · ExamplesCard.js · CapabilitiesCard.js
│   ├── ExportCenter.js                   # refactored (707→181 lines)
│   ├── exportcenter/                     # NEW co-located sub-components
│   │   ├── CreditsCard.js · ExportJobsList.js · PurchaseDialog.js
│   │   ├── NewExportDialog.js (controlled Tabs)
│   │   ├── FormatQualityTab.js · MetadataTab.js · AdvancedTab.js
│   └── aitools/                          # Refactored AIToolsPanel sub-components
│       ├── constants.js
│       ├── ScriptTab.js · SceneTab.js · DialogueTab.js · CharacterTab.js · PlotTab.js
│       └── OutputPanel.js
└── memory/
    ├── PRD.md                            # this file
    └── test_credentials.md               # creator@test.com / password123, quicktest@test.com / test123
```

---

## 🐛 Known Issues / Backlog

### Completed (July 2026, latest)
- ✅ **GPU Rotation Orchestrator** — new backend module + scheduler + UI card in Mission Control. Implements the user-specified rotation `Lightning AI → Kaggle → Lightning AI → Colab → SageMaker Studio Lab` with 30-minute lead auto-transition, Vast.ai (RTX 5080 · ComfyUI · $0.264/hr) paid fallback, per-session cost ledger and Nextcloud pre-shutdown upload hook.
  - Backend: `services/gpu_rotation.py` (state + session lifecycle + Vast.ai REST + Kaggle stub), `services/gpu_rotation_scheduler.py` (1-min tick loop that auto-transitions when ≤ 30 min remain), `routes/gpu_rotation_routes.py` (9 endpoints under `/api/gpu/rotation/*`). Storage: MongoDB collections `gpu_rotation_state` (singleton), `gpu_sessions` (ledger).
  - Frontend: `pages/studio/GpuRotationCard.js` — shows active session with countdown, colour-coded rotation timeline (active=green, exhausted=red strikethrough, next=amber), Vast.ai/Kaggle status badges, session ledger with paid totals, one-click transition/end/exhaust controls.
  - Secrets: `KAGGLE_API_TOKEN` and `VAST_AI_API_KEY` stored in `backend/.env` (never in code).
  - Verified: full lifecycle test (bootstrap → start → mark exhausted → transition (correctly skipped exhausted slot) → ledger → end); Vast.ai API key is valid but account has 2FA enforced on API keys → user must generate a 2FA-authenticated key at cloud.vast.ai; Kaggle token accepted but quota polling requires a full `kaggle.json` (username+key pair); Lightning/Colab/SageMaker labeled `MANUAL` in the UI (no automation APIs).
  - Nextcloud upload hook wired into `end_session` — configured vaults archive automatically before session end.
- ✅ **GPUStack reference bundle** at `/app/gpu_nodes/gpustack/` (~48 KB, Apache 2.0).
- ✅ **Docker recipes bundle** at `/app/gpu_nodes/docker_recipes/` (~80 KB) — `snakers4/gpu-box-setup` Layer0/Layer1 Dockerfiles.
- ✅ **One-command self-host installer** at `/app/gpu_nodes/install.sh` (301 lines, shellcheck-clean).
- ✅ **ROCm 7.2.0 reference drop bundled** at `/app/gpu_nodes/rocm/` (~112 KB, MIT).
- ✅ **Data Layer service node** (`data_layer` · sudowing/service-engine).
- ✅ **Voice Node service node** (`voice_node` · env `VOICE_NODE_ENDPOINT`): completes the media trifecta (Image Engine · Motion Engine · Voice Node). Registered with OmniVoice · Coqui XTTS · Piper. New `services/voice_service.py` speaks two contracts (sync `POST /api/tts`, async `POST /synthesize` + `/status/{id}`) with auto-detection. Attach/detach verified.
- ✅ **Vault Browser** (in Export Center): new `VaultBrowserCard.js` + `GET /api/storage/browse?path=` endpoint. PROPFIND-based Nextcloud folder listing, robust XML parser (folders-first, size/mtime/content-type), path-traversal sanitization, breadcrumb navigation, per-file DAV external links. Empty/offline/not-configured states handled.
- ✅ **Preview Renderer service node** (`preview_renderer` · env `PREVIEW_RENDERER_ENDPOINT`): renderling + wgpu, Rust/WebGPU real-time PBR/GLTF scene preview.
- ✅ **Functions Node service node** (`functions_node` · env `FUNCTIONS_ENDPOINT`): lambdachad/cloud + Wasmer, self-hosted serverless WASM.
- ✅ `/app/gpu_nodes/README.md` extended: Stage → Node map + dedicated sections for Preview Renderer, Functions Node, Voice Node, Data Layer with clone/build instructions and endpoint contracts.

### Completed (June 2026)
- ✅ **CreatorOne v4.0 Internal Routing Architecture** replaces the vendor-tied video path. Director standard mode now routes ALL 10 subsystems (Script Intelligence → Temporal Foundation → First Frame Lock → Shot Planning → Timeline Control → World Build → Motion Engine → Facial Intelligence → Score & Mix → Continuity & Output) as a background job with live per-stage Mongo updates. Verified: iteration_14 — backend 9/9 pytest, frontend 100% (stage overlay, green-dot progression, simulation badge, video playback, Fast mode).
- ✅ **Sora 2 removed entirely** (`sora_video_service.py` deleted). Nothing ties to any proprietary vendor. No "Sora" strings in UI (only cast name "Sora Linh", a legit character).
- ✅ **Swappable open-source render nodes** in `services/motion_engine.py`: Motion Engine → Open-Sora (hpcaitech, env `OPEN_SORA_ENDPOINT`), Temporal Foundation → FramePack (lllyasviel, env `FRAMEPACK_ENDPOINT`). Unattached nodes = simulation mode (placeholder MP4 + simulated anchors). `/api/director/info` exposes `render_nodes` attachment status.
- ✅ **Image Engine node (Stable Diffusion WebUI / AMDGPU fork)**: `services/sd_image_service.py` speaks the A1111 sdapi protocol (txt2img + img2img). Registered as service node `image_engine` (env SD_WEBUI_ENDPOINT, attachable via Nodes panel — SERVICE_NODES appended to GET /nodes pipeline so it shows in modal + status board). When attached: storyboard frames (`_generate_one_frame`) and enhancement passes (`/api/enhance/process`) render on the self-hosted SD node with graceful fallback to Nano Banana. Verified: adapter txt2img/img2img against mock SD server + fallback path E2E. ROCm dual-vendor bootstrap + SD WebUI hosting docs added.
- ✅ **System Status page** (`/creator/status`, `StudioStatus.js`): mission-control board — 10 subsystem node tiles (live/sim), Asset Vault state, recent Director renders + Auto-Pilot reels with output links; auto-refreshes 15s; "Status" button in Studio top bar. Verified via screenshot.
- ✅ **GPUStack = Script Intelligence node**: `motion_engine.script_intelligence_via_node()` speaks OpenAI-compatible protocol (auto model discovery via /v1/models, optional SCRIPT_INTEL_MODEL + SCRIPT_INTEL_API_KEY envs). When attached: storyboard `/breakdown` derives the shot list from scene text via the self-hosted LLM (falls back to default template on failure), and the director pipeline stores scene-graph analysis in `stage_outputs.script_intelligence`. Verified E2E against a mock GPUStack server. GPUStack cluster guide added to gpu_nodes README.
- ✅ **Asset Vault (Nextcloud AIO)**: self-hosted WebDAV archiving in `services/nextcloud_storage.py` — when configured (Studio → Nodes → Asset Vault: URL/username/app password, persisted in Mongo `storage_settings`), all generated artifacts auto-mirror to `CreatorOne/{renders,storyboards,enhancements}/` via fire-and-forget threads. Hooks: `_save_image` (nano banana), `generate_demo_video`, `motion_engine.generate_via_gpu`. API: GET/PUT `/api/storage/config`, POST `/api/storage/test`. Nextcloud AIO docker setup documented in gpu_nodes README.
- ✅ **Auto-Pilot routes through the node registry**: stage 8 (CreatorOne Production) renders on the Motion Engine node when attached — returns instantly with `render_pending=true`, background task renders and updates the run doc (stages 8+10), AutoPilotModal polls `/api/orchestrator/runs/{run_id}` every 5s with a rendering banner. Unreachable nodes fast-fail (5s connect timeout) and fall back to simulation. No node = unchanged sync simulation path.
- ✅ CinemaPreview render overlay shows current stage + 10-stage live tracker; amber simulation badge when `engine_mode='simulated'`.

### Completed (Feb 2026)
- ✅ **Real Nano Banana image generation** wired into PictureBoardus (storyboard frames) and Enhancement System (upscale/cinematic finish). Frames render at ~7-8s each in the Studio Workspace and are served from `/api/media/generated/*` (verified by testing agent — 13/13 pytest pass, 4/4 real thumbnails in Studio).
- ✅ Shared `services/nano_banana_image_service.py` wrapper (text→image + image+text→image via `emergentintegrations`) with mime-honoring output and graceful fallback.
- ✅ **Stale service-worker kill switch** in place at `public/sw.js` + inline cleanup script in `index.html`. Page title + apple-mobile-web-app-title + meta description all rebranded to "Creator One Cinema Studios".
- ✅ /creator now IS the Studio Workspace (3-pane Cinema Studios); legacy tools-grid moved to /creator/dashboard.
- ✅ **Auto-Pilot 10-stage orchestrator** at `/api/orchestrator/auto-pilot` (runs Script Intelligence → Story Structure → CinemaAIcast → Scene Planning → Cinematic Director → PictureBoardus → CreatorOne → EasyEdit → FlixSyncTV) + dashboard AutoPilotModal with real MP4 output.
- ✅ **Studio Projects persisted to MongoDB** (`/api/studio/projects` CRUD) + Cloud Projects drawer replacing localStorage.
- ✅ MongoDB persistence for Director, OmniAnime, PictureBoardus, Evolution Memory engines.
- ✅ Refactored `PictureMePanel.js` and `ExportCenter.js` into co-located sub-components.
- ✅ Sonner Toaster repositioned to bottom-right (no more click intercept).
- ✅ Fixes: 422 detail arrays safely stringified, lens label `mmmm` bug, `LandingPage` `Theater` icon import, `db.py` Motor closed-loop rebuild.

### P1
- Live TV playback verification on real browsers (Playwright headless codec limitation)
- Silence carryover styled-jsx `Received true for non-boolean attribute` React warning

### P2
- Attach real GPU render nodes: host the wrappers in `/app/gpu_nodes/` on GPU infra and paste URLs into Studio → Nodes (or set stage env vars) to replace simulation-mode outputs
- Cloudflare/ingress override strips `Cache-Control: public, max-age=86400` from `/api/media/generated/*` — needs edge cache policy change if browser caching matters

### Future
- Story Structure Engine canonical wrapper (alongside S.A.C.A.R.R.)
- Final Output Engine consolidated dashboard
- Fan Engagement & Live Ceremony for Awards

---

## 🔐 Credentials
- Creator: `creator@test.com` / `password123`
- Viewer:  `quicktest@test.com` / `test123`
- Stored in `/app/memory/test_credentials.md`
il arrays safely stringified, lens label `mmmm` bug, `LandingPage` `Theater` icon import, `db.py` Motor closed-loop rebuild.

### P1
- Live TV playback verification on real browsers (Playwright headless codec limitation)
- Silence carryover styled-jsx `Received true for non-boolean attribute` React warning

### P2
- Attach real GPU render nodes: host Open-Sora (`OPEN_SORA_ENDPOINT`) and FramePack (`FRAMEPACK_ENDPOINT`) inference wrappers on GPU infra to replace simulation-mode outputs
- Cloudflare/ingress override strips `Cache-Control: public, max-age=86400` from `/api/media/generated/*` — needs edge cache policy change if browser caching matters

### Future
- Story Structure Engine canonical wrapper (alongside S.A.C.A.R.R.)
- Final Output Engine consolidated dashboard
- Fan Engagement & Live Ceremony for Awards

---

## 🔐 Credentials
- Creator: `creator@test.com` / `password123`
- Viewer:  `quicktest@test.com` / `test123`
- Stored in `/app/memory/test_credentials.md`
