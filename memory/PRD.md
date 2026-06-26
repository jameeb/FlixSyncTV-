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

### Completed (Feb 2026, latest)
- ✅ **REAL working Studio Workspace** at `/creator/studio` matching the user's WEB UI ARCHITECTURE spec (3 panes + 5-tab bottom panel): Asset Library (actors + Face/Body/Clothing/Features locks) → Shot Timeline Workspace (AI Break Down + manual shots, Extend/Remove) → Cinema Preview (Frame/Motion/Final tabs + Cost panel + Render). Bottom tabs: Camera (body/lens/style), Motion (10-button grid), Audio (native sound + 4 layers + packshot zones), Effects (6 FX chips), Output (resolution/duration/export).
- ✅ Top bar with `Project | Script | Budget | Generate | Save | Export` actions
- ✅ Dashboard wireframe block now opens the real Studio
- ✅ Removed all "CreatorHub" / "Choose Hub" user-visible strings (LandingPage CTA, backend service field, data-testids, ExportCenter subtitle)
- ✅ MongoDB persistence for Director, OmniAnime, PictureBoardus, Evolution Memory engines
- ✅ Refactored `PictureMePanel.js` (763 → 245) and `ExportCenter.js` (707 → 181) into co-located sub-components
- ✅ Bug fix: `LandingPage.js` missing `Theater` import (preview was blank)
- ✅ Bug fix: `db.py` Motor client now rebuilds on closed event loops
- ✅ Bug fix: 422 Pydantic detail arrays now safely converted to toast strings (no React object-as-child crash)
- ✅ Bug fix: lens label no longer shows double `mmmm` suffix

### P1
- Live TV playback verification on real browsers (Playwright headless codec limitation)
- Wire the 10 master-pipeline stages into a one-click cinematic demo reel orchestration
- Silence repeating `/api 404` console noise on page load (carry-over)
- Track down the styled-jsx `Received true for non-boolean attribute` React warning (non-blocking)

### P2
- Wire real Seedance 2.0 / Fal.ai into Director Studio when API key provided
- Wire real upscaler into Enhancement System
- Wire real PictureMe call into PictureBoardus frame generation (replaces picsum.photos placeholders)
- Persist Studio projects to MongoDB (currently localStorage)

### Future
- Story Structure Engine canonical wrapper (alongside S.A.C.A.R.R.)
- Final Output Engine consolidated dashboard
- Fan Engagement & Live Ceremony for Awards

---

## 🔐 Credentials
- Creator: `creator@test.com` / `password123`
- Viewer:  `quicktest@test.com` / `test123`
- Stored in `/app/memory/test_credentials.md`
