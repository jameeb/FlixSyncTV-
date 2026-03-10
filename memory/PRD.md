# CreativeSync Platform - Product Requirements Document

## Original Problem Statement
A PWA platform with two hubs:
- **CreatorHub**: Content creation tools for creators
- **FlixSyncTV**: Content consumption for viewers

## Core Product Vision
A deterministic AI-directed film production engine with modular output formats, strict layered separation of concerns, and a unified creative workflow.

---

## What's Been Implemented

### CreatorOne "Perfect Architecture" (COMPLETED - Dec 2025)
**Backend Implementation:**
- `backend/services/creatorone_architecture.py` - Full 6-layer implementation
- `backend/routes/creatorone_routes.py` - Complete API routes

**Architecture Layers:**
1. **Authority Layer (CreatorOne)** - Intent interpretation, routing, shot sequencing
2. **Memory Layer (FramePack)** - World state management, continuity guarantee
3. **Physical Reality Layer (Blender)** - 3D execution, physics simulation
4. **Audio Layer (HeartMuLa)** - AI music generation (parallel to Blender)
5. **Performance Layer (WAN/UniAnimate)** - Motion synthesis, animation
6. **Refinement Layer (LTX)** - Visual polish, texture enhancement
7. **Output Layer (Film/VR)** - Encoding/projection

**Pipeline Flow:**
```
CreatorOne → FramePack → [HeartMuLa + Blender + WAN/UniAnimate] → LTX → Output
```

### HeartMuLa AI Music Generator (COMPLETED - Dec 2025)
- Open-source AI music generation (up to 6 minutes)
- 15 genres: pop, rock, electronic, cinematic, orchestral, ambient, lo-fi, etc.
- 12 moods: dramatic, epic, energetic, calm, mysterious, romantic, etc.
- Multilingual lyrics: English, Chinese, Japanese, Korean, Spanish
- Integrated into CreatorOne pipeline as Audio Layer
- **Endpoints:** `/api/heartmula/*`

### Qwen-Image-Edit-2511 (COMPLETED - Dec 2025)
- Upgraded from Nano-Banana to production-grade 20B MMDiT architecture
- Edit modes: appearance, semantic, text, inpaint, outpaint, style_transfer
- Multi-image input (up to 3 images)
- LoRA support for custom styles
- Enhanced character consistency
- **Endpoints:** `/api/pictureme/qwen-edit/*`

### Master Cinematography Guide (COMPLETED - Dec 2025)
- 8 lens ranges with emotional meanings (12mm-200mm+)
- 12+ camera movements with usage guides
- 11 genre cinematography guides (action, kaiju, horror, thriller, etc.)
- Anime cinematography system (hybrid kaiju style, pure anime style)
- Storyboard generation with shot sequences
- **Endpoints:** `/api/cinematography/*`

### S.A.C.A.R.R. AI Tools (COMPLETED - Dec 2025)
- 6-stage storytelling framework
- Script Generator, Character Builder, Dialogue Crafter
- Plot Analyzer, Content Optimizer
- **Page:** `/creator/sacarr-tools`

### Custom Domain (COMPLETED - Dec 2025)
- **flixsynctv.com** - Now live and pointing to FlixSyncTV homepage ✅
- DNS configured via GoDaddy

### Creator Workflow System (COMPLETED)
- Unified workflow: SeasonMaker → PictureMePanel → VideoGenPanel → EasyEdit → ContentReview
- WorkflowContext for state management
- WorkflowBar component for visual progress

### Awards Hub & Subscription Plans (COMPLETED)
- Public pages at `/awards` and `/subscribe`

---

## Resolved Issues

| Issue | Status | Resolution |
|-------|--------|------------|
| GoDaddy Domain | ✅ RESOLVED | User configured DNS manually, flixsynctv.com now live |
| Live TV Codecs | ✅ MITIGATED | Filtered problematic streams, works in real browsers |
| CreatorOne Architecture | ✅ COMPLETED | Full 7-layer pipeline implemented |

---

## Upcoming Tasks

### P1 Priority
1. Complete Content Policy Frontend (`ContentPolicyDashboard.js`)
2. Frontend UI for HeartMuLa music generation in VideoGenPanel
3. Frontend UI for Qwen-Image-Edit in PictureMePanel

### P2 Priority
1. Subtitle Editor (`SubtitleEditorPage.js`)
2. Advanced Security Monitoring
3. Fan Engagement Features for Awards
4. Frontend pagination for large channel lists

---

## Tech Stack
- **Frontend**: React, Tailwind CSS, Shadcn/UI
- **Backend**: FastAPI, Python
- **Database**: MongoDB
- **AI/ML**: HeartMuLa (music), Qwen-Image-Edit-2511 (images), Blender (3D)
- **3rd Party**: OpenAI GPT-4o, Stripe, IPTV-org, Capacitor

---

## API Endpoints Summary

### CreatorOne
- `GET /api/creatorone/architecture` - Full architecture docs
- `POST /api/creatorone/authority/decide` - Creative routing
- `POST /api/creatorone/pipeline/execute` - Full pipeline

### HeartMuLa
- `GET /api/heartmula/capabilities` - Service info
- `POST /api/heartmula/generate` - Generate music
- `POST /api/heartmula/generate-scene-music` - Scene scoring

### Cinematography
- `GET /api/cinematography/lenses` - Lens guide
- `GET /api/cinematography/genres/{genre}` - Genre guide
- `POST /api/cinematography/storyboard/generate-sequence` - Shot planning

### PictureMe (Qwen-Edit)
- `GET /api/pictureme/qwen-edit/capabilities` - Model info
- `POST /api/pictureme/qwen-edit` - Edit images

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
├── heartmula_service.py        # AI music
├── qwen_image_edit_service.py  # Image editing
├── cinematography_service.py   # Shot planning
└── blender_service.py          # 3D rendering

/app/backend/routes/
├── creatorone_routes.py
├── heartmula_routes.py
├── cinematography_routes.py
└── pictureme_routes.py
```
