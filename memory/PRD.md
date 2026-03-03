# CreativeSync Platform - Product Requirements Document

## Original Problem Statement
A PWA platform with two hubs:
- **CreatorHub**: Content creation tools for creators
- **FlixSyncTV**: Content consumption for viewers

## Core Product Vision
A deterministic AI-directed film production engine with modular output formats, strict layered separation of concerns, and a unified creative workflow.

---

## What's Been Implemented

### CreatorOne "Perfect Architecture" (COMPLETED - March 2026)
**Backend Implementation:**
- `backend/services/creatorone_architecture.py` - Full 6-layer implementation
- `backend/routes/creatorone_routes.py` - Complete API routes

**Architecture Layers:**
1. **Authority Layer (CreatorOne)** - Intent interpretation, routing, shot sequencing
2. **Memory Layer (FramePack)** - World state management, continuity guarantee
3. **Physical Reality Layer (Blender)** - 3D execution, physics simulation
4. **Performance Layer (WAN/UniAnimate)** - Motion synthesis, animation
5. **Refinement Layer (LTX)** - Visual polish, texture enhancement
6. **Output Layer (Film/VR)** - Encoding/projection

**Hard Architectural Laws Enforced:**
1. No engine owns more than one domain
2. Physical reality is deterministic
3. Creative authority exists only at the top
4. Memory is immutable during rendering
5. Output layers cannot modify generation layers
6. VR is display-only
7. Hardware abstraction happens after render

**API Endpoints (13 total):**
- GET `/api/creatorone/architecture`
- POST `/api/creatorone/authority/decide`
- GET `/api/creatorone/authority/intents`
- POST `/api/creatorone/memory/create-state`
- POST `/api/creatorone/memory/lock/{state_id}`
- GET `/api/creatorone/memory/state/{state_id}`
- POST `/api/creatorone/performance/synthesize`
- GET `/api/creatorone/performance/engines`
- POST `/api/creatorone/refinement/polish`
- POST `/api/creatorone/output/encode`
- GET `/api/creatorone/output/formats`
- POST `/api/creatorone/pipeline/execute`
- GET `/api/creatorone/pipeline/diagram`

### Creator Workflow System (COMPLETED)
- Unified workflow connecting SeasonMaker -> PictureMePanel -> VideoGenPanel -> EasyEdit -> ContentReview
- WorkflowContext for state management
- WorkflowBar component for visual progress

### Blender Integration (COMPLETED)
- `backend/services/blender_service.py`
- `backend/routes/blender_routes.py`
- Deterministic 3D rendering as "World Compiler"

### Awards Hub (COMPLETED)
- Public page at `/awards`
- Category filters, winner display

### Subscription Plans (COMPLETED)
- Public page at `/subscribe`
- Viewer and Creator tier options

---

## Pending Issues

### P0 - Critical
- None currently

### P1 - High
- **Live TV Playback**: Some streams fail due to codec issues in Playwright (works in real browsers)
- **GoDaddy Domain**: Blocked on user DNS configuration

### P2 - Medium
- Frontend pagination for large channel lists

---

## Upcoming Tasks

### P1 Priority
1. Complete S.A.C.A.R.R. Tool (`SACARROptimizer.js`)
2. Complete Content Policy Frontend (`ContentPolicyDashboard.js`)

### P2 Priority
1. Subtitle Editor (`SubtitleEditorPage.js`)
2. Advanced Security Monitoring
3. Fan Engagement Features for Awards

---

## Tech Stack
- **Frontend**: React, Tailwind CSS, Shadcn/UI
- **Backend**: FastAPI, Python
- **Database**: MongoDB
- **3rd Party**: OpenAI GPT-4o, Stripe, IPTV-org, Capacitor, Blender

---

## Test Credentials
- **Viewer**: `quicktest@test.com` / `test123`
- **Creator**: `creator@test.com` / `password123`
- **Owner**: `knightgatetv@gmail.com` / `atomic`

---

## Key Files Reference
```
/app/backend/services/creatorone_architecture.py  # Main architecture
/app/backend/routes/creatorone_routes.py          # API routes
/app/backend/services/blender_service.py          # Blender integration
/app/frontend/src/contexts/WorkflowContext.js     # Workflow state
/app/frontend/src/components/WorkflowBar.js       # Progress visualization
```
