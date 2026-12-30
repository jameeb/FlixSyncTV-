"""
Creator Workflow Routes
Unified workflow system connecting all CreatorOne Studios tools
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from enum import Enum
import logging
import uuid

from ecosystem.common import current_user, current_admin

logger = logging.getLogger(__name__)


def _mine(doc: Optional[Dict], user: Dict, what: str = "Workflow") -> Dict:
    """The workflow or project if it belongs to the signed-in person (or they are an admin).
    Someone else's gets the same 404 as a missing one."""
    if not doc or (str(doc.get("creator_id")) != str(user["id"]) and user.get("role") != "admin"):
        raise HTTPException(status_code=404, detail=f"{what} not found")
    return doc

router = APIRouter(prefix="/api/workflow", tags=["Creator Workflow"])

# Global mongo client
_mongo_client = None
_db = None

def set_mongo_client(client):
    global _mongo_client, _db
    _mongo_client = client
    _db = client.flixsync_db


class WorkflowStage(str, Enum):
    """Workflow stages for creator projects"""
    CONCEPT = "concept"              # Initial project setup (Season/Movie/Reality Maker)
    CHARACTER_DESIGN = "character_design"  # PictureMe - character creation
    STORYBOARD = "storyboard"        # CreatorOne - video/storyboard generation
    EDITING = "editing"              # EasyEdit - final editing
    PREVIEW = "preview"              # Private preview page
    REVIEW = "review"                # Content review (AI + admin)
    PUBLISHED = "published"          # Live on platform


class WorkflowType(str, Enum):
    """Type of content being created"""
    SEASON = "season"
    MOVIE = "movie"
    REALITY_SHOW = "reality_show"


class ReviewStatus(str, Enum):
    """Content review status"""
    PENDING = "pending"
    AI_APPROVED = "ai_approved"
    AI_FLAGGED = "ai_flagged"
    ADMIN_APPROVED = "admin_approved"
    ADMIN_REJECTED = "admin_rejected"


# Request/Response Models
class WorkflowCreate(BaseModel):
    project_id: str
    workflow_type: WorkflowType
    title: str


class WorkflowUpdate(BaseModel):
    current_stage: Optional[WorkflowStage] = None
    stage_data: Optional[Dict[str, Any]] = None


class WorkflowAsset(BaseModel):
    """Asset created during workflow"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    asset_type: str  # character, scene, video, audio, etc.
    name: str
    url: Optional[str] = None
    data: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    stage: WorkflowStage


class WorkflowResponse(BaseModel):
    id: str
    project_id: str
    creator_id: str
    workflow_type: WorkflowType
    title: str
    current_stage: WorkflowStage
    stage_history: List[Dict[str, Any]]
    assets: List[Dict[str, Any]]
    review_status: Optional[ReviewStatus] = None
    review_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class NextStageRequest(BaseModel):
    """Request to move to next stage"""
    stage_notes: Optional[str] = None
    assets_to_carry: Optional[List[str]] = None  # Asset IDs to carry forward


class SubmitForReviewRequest(BaseModel):
    """Request to submit for content review"""
    policy_accepted: bool = Field(..., description="Must accept content policy")


class AdminReviewRequest(BaseModel):
    """Admin review decision"""
    approved: bool
    notes: Optional[str] = None


# Helper function to get next stage
def get_next_stage(current: WorkflowStage) -> Optional[WorkflowStage]:
    stage_order = [
        WorkflowStage.CONCEPT,
        WorkflowStage.CHARACTER_DESIGN,
        WorkflowStage.STORYBOARD,
        WorkflowStage.EDITING,
        WorkflowStage.PREVIEW,
        WorkflowStage.REVIEW,
        WorkflowStage.PUBLISHED
    ]
    try:
        idx = stage_order.index(current)
        if idx < len(stage_order) - 1:
            return stage_order[idx + 1]
    except ValueError:
        pass
    return None


def get_stage_info(stage: WorkflowStage) -> Dict[str, str]:
    """Get display info for each stage"""
    info = {
        WorkflowStage.CONCEPT: {
            "name": "Content Creation",
            "description": "Create your story using Season Maker, Movie Mode, or Reality Show Maker",
            "tool": "concept",
            "icon": "Film"
        },
        WorkflowStage.CHARACTER_DESIGN: {
            "name": "Character Design",
            "description": "Design and create characters using PictureMe",
            "tool": "picture-me",
            "icon": "Users"
        },
        WorkflowStage.STORYBOARD: {
            "name": "Video Generation",
            "description": "Generate videos and storyboards using CreatorOne",
            "tool": "video-gen",
            "icon": "Video"
        },
        WorkflowStage.EDITING: {
            "name": "Editing",
            "description": "Edit and polish your content using EasyEdit",
            "tool": "easyedit",
            "icon": "Scissors"
        },
        WorkflowStage.PREVIEW: {
            "name": "Preview",
            "description": "Preview your content privately before publishing",
            "tool": "preview",
            "icon": "Eye"
        },
        WorkflowStage.REVIEW: {
            "name": "Content Review",
            "description": "Your content is being reviewed for publishing",
            "tool": "review",
            "icon": "CheckCircle"
        },
        WorkflowStage.PUBLISHED: {
            "name": "Published",
            "description": "Your content is live!",
            "tool": "published",
            "icon": "Globe"
        }
    }
    return info.get(stage, {"name": stage.value, "description": "", "tool": "", "icon": "Circle"})


# ============ ROUTES ============

@router.post("/create", response_model=WorkflowResponse)
async def create_workflow(request: WorkflowCreate, user: Dict = Depends(current_user)):
    """Create a new workflow for a project"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    # Get the project to verify ownership
    project = _mine(await _db.projects.find_one({"id": request.project_id}, {"_id": 0}), user, "Project")
    
    # Check if workflow already exists
    existing = await _db.workflows.find_one({"project_id": request.project_id}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Workflow already exists for this project")
    
    now = datetime.now(timezone.utc)
    workflow = {
        "id": str(uuid.uuid4()),
        "project_id": request.project_id,
        "creator_id": project["creator_id"],
        "workflow_type": request.workflow_type.value,
        "title": request.title,
        "current_stage": WorkflowStage.CONCEPT.value,
        "stage_history": [{
            "stage": WorkflowStage.CONCEPT.value,
            "entered_at": now.isoformat(),
            "notes": "Workflow started"
        }],
        "assets": [],
        "review_status": None,
        "review_notes": None,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    await _db.workflows.insert_one(workflow)
    
    # Convert for response
    workflow["created_at"] = now
    workflow["updated_at"] = now
    workflow["current_stage"] = WorkflowStage.CONCEPT
    workflow["workflow_type"] = WorkflowType(workflow["workflow_type"])
    
    return WorkflowResponse(**workflow)


@router.get("/project/{project_id}", response_model=WorkflowResponse)
async def read_workflow(project_id: str, user: Dict = Depends(current_user)):
    """Get workflow for a project (its owner or an admin)"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    _mine(await _db.workflows.find_one({"project_id": project_id}, {"_id": 0}), user)
    return await get_workflow(project_id)


async def get_workflow(project_id: str):
    """Get workflow for a project"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflow = await _db.workflows.find_one({"project_id": project_id}, {"_id": 0})
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    # Parse dates
    workflow["created_at"] = datetime.fromisoformat(workflow["created_at"])
    workflow["updated_at"] = datetime.fromisoformat(workflow["updated_at"])
    workflow["current_stage"] = WorkflowStage(workflow["current_stage"])
    workflow["workflow_type"] = WorkflowType(workflow["workflow_type"])
    if workflow.get("review_status"):
        workflow["review_status"] = ReviewStatus(workflow["review_status"])
    
    return WorkflowResponse(**workflow)


@router.get("/my-workflows", response_model=List[WorkflowResponse])
async def get_my_workflows(creator_id: Optional[str] = None, user: Dict = Depends(current_user)):
    """Get all workflows for a creator"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    if creator_id and creator_id != str(user["id"]) and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="You can only list your own workflows")
    workflows = await _db.workflows.find({"creator_id": creator_id or str(user["id"])}, {"_id": 0}).to_list(100)
    
    result = []
    for w in workflows:
        w["created_at"] = datetime.fromisoformat(w["created_at"])
        w["updated_at"] = datetime.fromisoformat(w["updated_at"])
        w["current_stage"] = WorkflowStage(w["current_stage"])
        w["workflow_type"] = WorkflowType(w["workflow_type"])
        if w.get("review_status"):
            w["review_status"] = ReviewStatus(w["review_status"])
        result.append(WorkflowResponse(**w))
    
    return result


@router.post("/{workflow_id}/next-stage", response_model=WorkflowResponse)
async def move_to_next_stage(workflow_id: str, request: NextStageRequest, user: Dict = Depends(current_user)):
    """Move workflow to the next stage"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflow = await _db.workflows.find_one({"id": workflow_id}, {"_id": 0})
    workflow = _mine(workflow, user)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    current = WorkflowStage(workflow["current_stage"])
    next_stage = get_next_stage(current)
    
    if not next_stage:
        raise HTTPException(status_code=400, detail="Already at final stage")
    
    # Can't skip to review without going through preview
    if next_stage == WorkflowStage.REVIEW and current != WorkflowStage.PREVIEW:
        raise HTTPException(status_code=400, detail="Must complete preview before review")
    
    now = datetime.now(timezone.utc)
    
    # Add to stage history
    stage_history = workflow.get("stage_history", [])
    stage_history.append({
        "stage": next_stage.value,
        "entered_at": now.isoformat(),
        "notes": request.stage_notes or f"Moved from {current.value}"
    })
    
    await _db.workflows.update_one(
        {"id": workflow_id},
        {"$set": {
            "current_stage": next_stage.value,
            "stage_history": stage_history,
            "updated_at": now.isoformat()
        }}
    )
    
    # Fetch updated workflow
    return await get_workflow(workflow["project_id"])


@router.post("/{workflow_id}/go-to-stage/{stage}", response_model=WorkflowResponse)
async def go_to_stage(workflow_id: str, stage: WorkflowStage, user: Dict = Depends(current_user)):
    """Skip to a specific stage (for flexibility)"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflow = await _db.workflows.find_one({"id": workflow_id}, {"_id": 0})
    workflow = _mine(workflow, user)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    # Can't skip directly to review or published
    if stage in [WorkflowStage.REVIEW, WorkflowStage.PUBLISHED]:
        raise HTTPException(status_code=400, detail="Cannot skip to review or published stage")
    
    now = datetime.now(timezone.utc)
    
    stage_history = workflow.get("stage_history", [])
    stage_history.append({
        "stage": stage.value,
        "entered_at": now.isoformat(),
        "notes": f"Skipped to {stage.value}"
    })
    
    await _db.workflows.update_one(
        {"id": workflow_id},
        {"$set": {
            "current_stage": stage.value,
            "stage_history": stage_history,
            "updated_at": now.isoformat()
        }}
    )
    
    return await get_workflow(workflow["project_id"])


@router.post("/{workflow_id}/add-asset")
async def add_workflow_asset(workflow_id: str, asset: WorkflowAsset, user: Dict = Depends(current_user)):
    """Add an asset to the workflow"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflow = await _db.workflows.find_one({"id": workflow_id}, {"_id": 0})
    workflow = _mine(workflow, user)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    asset_dict = {
        "id": asset.id,
        "asset_type": asset.asset_type,
        "name": asset.name,
        "url": asset.url,
        "data": asset.data,
        "created_at": asset.created_at.isoformat(),
        "stage": asset.stage.value
    }
    
    await _db.workflows.update_one(
        {"id": workflow_id},
        {
            "$push": {"assets": asset_dict},
            "$set": {"updated_at": datetime.now(timezone.utc).isoformat()}
        }
    )
    
    return {"success": True, "asset_id": asset.id}


@router.get("/{workflow_id}/assets/{stage}")
async def get_stage_assets(workflow_id: str, stage: WorkflowStage, user: Dict = Depends(current_user)):
    """Get assets for a specific stage"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflow = await _db.workflows.find_one({"id": workflow_id}, {"_id": 0})
    workflow = _mine(workflow, user)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    assets = [a for a in workflow.get("assets", []) if a.get("stage") == stage.value]
    return {"assets": assets}


@router.get("/{workflow_id}/all-assets")
async def get_all_assets(workflow_id: str, user: Dict = Depends(current_user)):
    """Get all assets from all stages (for data passing between tools)"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflow = await _db.workflows.find_one({"id": workflow_id}, {"_id": 0})
    workflow = _mine(workflow, user)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    # Group assets by type for easy access
    assets_by_type = {}
    for asset in workflow.get("assets", []):
        asset_type = asset.get("asset_type", "other")
        if asset_type not in assets_by_type:
            assets_by_type[asset_type] = []
        assets_by_type[asset_type].append(asset)
    
    return {
        "all_assets": workflow.get("assets", []),
        "by_type": assets_by_type,
        "characters": assets_by_type.get("character", []),
        "scenes": assets_by_type.get("scene", []),
        "videos": assets_by_type.get("video", []),
        "storyboards": assets_by_type.get("storyboard", [])
    }


@router.post("/{workflow_id}/submit-for-review", response_model=WorkflowResponse)
async def submit_for_review(workflow_id: str, request: SubmitForReviewRequest, user: Dict = Depends(current_user)):
    """Submit workflow for content review"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    if not request.policy_accepted:
        raise HTTPException(status_code=400, detail="Must accept content policy to submit for review")
    
    workflow = await _db.workflows.find_one({"id": workflow_id}, {"_id": 0})
    workflow = _mine(workflow, user)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    current = WorkflowStage(workflow["current_stage"])
    if current != WorkflowStage.PREVIEW:
        raise HTTPException(status_code=400, detail="Must be in preview stage to submit for review")
    
    now = datetime.now(timezone.utc)
    
    # Perform AI content check (simplified - in production would call content policy service)
    ai_check_passed = True  # Would integrate with actual AI service
    
    stage_history = workflow.get("stage_history", [])
    stage_history.append({
        "stage": WorkflowStage.REVIEW.value,
        "entered_at": now.isoformat(),
        "notes": "Submitted for content review"
    })
    
    review_status = ReviewStatus.AI_APPROVED if ai_check_passed else ReviewStatus.AI_FLAGGED
    
    await _db.workflows.update_one(
        {"id": workflow_id},
        {"$set": {
            "current_stage": WorkflowStage.REVIEW.value,
            "stage_history": stage_history,
            "review_status": review_status.value,
            "updated_at": now.isoformat()
        }}
    )
    
    return await get_workflow(workflow["project_id"])


@router.post("/{workflow_id}/admin-review", response_model=WorkflowResponse)
async def admin_review(workflow_id: str, request: AdminReviewRequest):
    """Admin reviews and approves/rejects content"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflow = await _db.workflows.find_one({"id": workflow_id}, {"_id": 0})
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    current = WorkflowStage(workflow["current_stage"])
    if current != WorkflowStage.REVIEW:
        raise HTTPException(status_code=400, detail="Content not in review stage")
    
    now = datetime.now(timezone.utc)
    stage_history = workflow.get("stage_history", [])
    
    if request.approved:
        # Move to published
        stage_history.append({
            "stage": WorkflowStage.PUBLISHED.value,
            "entered_at": now.isoformat(),
            "notes": f"Approved by admin: {request.notes or 'No notes'}"
        })
        
        await _db.workflows.update_one(
            {"id": workflow_id},
            {"$set": {
                "current_stage": WorkflowStage.PUBLISHED.value,
                "stage_history": stage_history,
                "review_status": ReviewStatus.ADMIN_APPROVED.value,
                "review_notes": request.notes,
                "updated_at": now.isoformat()
            }}
        )
        
        # Also publish the project
        await _db.projects.update_one(
            {"id": workflow["project_id"]},
            {"$set": {
                "status": "published",
                "published_at": now.isoformat()
            }}
        )
    else:
        # Rejected - send back to editing
        stage_history.append({
            "stage": WorkflowStage.EDITING.value,
            "entered_at": now.isoformat(),
            "notes": f"Rejected by admin: {request.notes or 'No notes'}"
        })
        
        await _db.workflows.update_one(
            {"id": workflow_id},
            {"$set": {
                "current_stage": WorkflowStage.EDITING.value,
                "stage_history": stage_history,
                "review_status": ReviewStatus.ADMIN_REJECTED.value,
                "review_notes": request.notes,
                "updated_at": now.isoformat()
            }}
        )
    
    return await get_workflow(workflow["project_id"])


@router.get("/stages-info")
async def get_stages_info():
    """Get information about all workflow stages"""
    return {
        "stages": [
            {
                "id": stage.value,
                **get_stage_info(stage)
            }
            for stage in WorkflowStage
        ]
    }


@router.get("/pending-reviews")
async def get_pending_reviews(_admin: Dict = Depends(current_admin)):
    """Get all workflows pending admin review (for admin dashboard)"""
    if _db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    workflows = await _db.workflows.find(
        {"current_stage": WorkflowStage.REVIEW.value},
        {"_id": 0}
    ).to_list(100)
    
    result = []
    for w in workflows:
        w["created_at"] = datetime.fromisoformat(w["created_at"])
        w["updated_at"] = datetime.fromisoformat(w["updated_at"])
        w["current_stage"] = WorkflowStage(w["current_stage"])
        w["workflow_type"] = WorkflowType(w["workflow_type"])
        if w.get("review_status"):
            w["review_status"] = ReviewStatus(w["review_status"])
        result.append(WorkflowResponse(**w))
    
    return result
