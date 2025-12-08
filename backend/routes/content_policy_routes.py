"""
Content Policy API Routes
FS-AICCS-12.9 Implementation
"""

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
import logging
import os

from models.content_policy import (
    ContentMetadata,
    VisibilityMode,
    ComplianceStatus,
    LicensingMetadata,
    AuditLog,
    SACARRScores
)
from services.content_policy_service import get_content_policy_service
from motor.motor_asyncio import AsyncIOMotorClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/content-policy", tags=["Content Policy"])

# Global mongo client (will be set in server.py)
_mongo_client = None

def set_mongo_client(client: AsyncIOMotorClient):
    global _mongo_client
    _mongo_client = client

def get_policy_service():
    """Dependency to get policy service"""
    if _mongo_client is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    return get_content_policy_service(_mongo_client)


# Request/Response Models

class ContentUploadRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=5000)
    is_adult: bool = Field(False)
    visibility_mode: VisibilityMode = Field(VisibilityMode.PRIVATE)
    content_type: str = Field("video", description="video, audio, image")
    policy_accepted: bool = Field(False, description="User accepted content policy")


class PublicContentRequest(BaseModel):
    """Request to make content public"""
    content_id: str
    policy_accepted: bool = Field(..., description="Must accept policy to go public")


class ContentUploadResponse(BaseModel):
    content_id: str
    status: str
    message: str
    content: ContentMetadata


class PublicReleaseRequest(BaseModel):
    content_id: str


class PublicReleaseResponse(BaseModel):
    status: str
    message: str
    compliance_result: Optional[dict] = None
    rejection_reasons: Optional[List[str]] = None


class LicensingUpdateRequest(BaseModel):
    content_id: str
    license_type: str = Field(..., description="owned, licensed, public_domain")
    license_holder: Optional[str] = None
    license_document_url: Optional[str] = None
    expiry_date: Optional[datetime] = None
    notes: Optional[str] = None


class AgeVerificationRequest(BaseModel):
    date_of_birth: Optional[str] = None
    verification_method: str = Field("checkbox", description="checkbox, id_upload, third_party")


class ComplianceCheckResponse(BaseModel):
    content_id: str
    compliance_status: ComplianceStatus
    sacarr_scores: Optional[SACARRScores] = None
    average_score: Optional[float] = None
    prohibited_flags: Optional[dict] = None
    rejection_reasons: List[str] = []


# API Endpoints

@router.post("/upload/register", response_model=ContentUploadResponse)
async def register_content_upload(
    request: ContentUploadRequest,
    user_id: str = "test_user"  # TODO: Get from auth token
):
    """
    Register uploaded content with policy system
    
    Workflow:
    1. Content always starts in PRIVATE mode
    2. If user wants public, they must accept policy first
    3. Content goes to private page after registration
    4. Separate endpoint to request public visibility
    """
    try:
        service = get_policy_service()
        
        # Always create content in PRIVATE mode first
        # User will request public separately after accepting policy
        file_path = f"/mnt/encrypted_data/uploads/videos/{request.title.replace(' ', '_')}.mp4"
        file_size = 0
        
        content = await service.create_content_entry(
            user_id=user_id,
            title=request.title,
            description=request.description,
            file_path=file_path,
            file_size_bytes=file_size,
            content_type=request.content_type,
            is_adult=request.is_adult,
            visibility_mode=VisibilityMode.PRIVATE  # Always start private
        )
        
        return ContentUploadResponse(
            content_id=content.content_id,
            status="success",
            message="Content registered in private mode. Review content policy to make public.",
            content=content
        )
        
    except Exception as e:
        logger.error(f"Content registration failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/request-public")
async def request_public_visibility(
    request: PublicContentRequest,
    user_id: str = "test_user"  # TODO: Get from auth token
):
    """
    Request to make content public
    
    Workflow:
    1. User must accept content policy (policy_accepted = true)
    2. Content visibility set to PENDING (awaiting moderation)
    3. Content stays on user's private page until approved
    4. After moderation approval, becomes PUBLIC
    """
    try:
        if not request.policy_accepted:
            raise HTTPException(
                status_code=400, 
                detail="You must accept the content policy before making content public"
            )
        
        service = get_policy_service()
        
        # Get content
        content = await service.get_content(request.content_id)
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")
        
        # Verify ownership
        if content.creator_id != user_id:
            raise HTTPException(status_code=403, detail="Not authorized")
        
        # Set to PENDING status (awaiting moderation)
        content.compliance_status = ComplianceStatus.PENDING
        content.visibility_mode = VisibilityMode.PRIVATE  # Stays private until approved
        
        # Update in database
        await service.update_content_status(
            content_id=request.content_id,
            status=ComplianceStatus.PENDING,
            notes="User requested public visibility. Policy accepted. Awaiting moderation."
        )
        
        return {
            "status": "success",
            "message": "Public visibility requested. Content will remain on your private page until moderation is complete.",
            "content_id": request.content_id,
            "current_status": "pending_moderation",
            "visibility": "private",
            "note": "Content stays private until approved by moderators"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Request public failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compliance/check/{content_id}", response_model=ComplianceCheckResponse)
async def run_compliance_check(
    content_id: str,
    user_id: str = "test_user"  # TODO: Get from auth token
):
    """
    Run AI compliance check on content
    Analyzes S.A.C.A.R.R structure and prohibited content
    """
    try:
        service = get_policy_service()
        
        # Verify user owns content
        content = await service.get_content_by_id(content_id, user_id)
        if not content:
            raise HTTPException(status_code=404, detail="Content not found or access denied")
        
        # Run compliance check
        result = await service.run_compliance_check(content_id)
        
        return ComplianceCheckResponse(
            content_id=content_id,
            compliance_status=result["compliance_status"],
            sacarr_scores=result["sacarr_scores"],
            average_score=result["average_sacarr_score"],
            prohibited_flags=result["prohibited_flags"].model_dump(),
            rejection_reasons=result["rejection_reasons"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Compliance check failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/release/request", response_model=PublicReleaseResponse)
async def request_public_release(
    request: PublicReleaseRequest,
    user_id: str = "test_user"  # TODO: Get from auth token
):
    """
    Request to move content from Private to Public mode
    Triggers full compliance workflow
    """
    try:
        service = get_policy_service()
        
        result = await service.request_public_release(
            content_id=request.content_id,
            user_id=user_id
        )
        
        return PublicReleaseResponse(
            status=result["status"],
            message=result.get("message", result.get("reason", "")),
            compliance_result=result.get("compliance_result"),
            rejection_reasons=result.get("rejection_reasons")
        )
        
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Public release request failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/licensing/update", response_model=dict)
async def update_content_licensing(
    request: LicensingUpdateRequest,
    user_id: str = "test_user"  # TODO: Get from auth token
):
    """
    Update licensing metadata for content
    Required for Public mode
    """
    try:
        service = get_policy_service()
        
        licensing = LicensingMetadata(
            license_type=request.license_type,
            license_holder=request.license_holder,
            license_document_url=request.license_document_url,
            expiry_date=request.expiry_date,
            notes=request.notes
        )
        
        success = await service.update_licensing(
            content_id=request.content_id,
            user_id=user_id,
            licensing_metadata=licensing
        )
        
        if not success:
            raise HTTPException(status_code=404, detail="Content not found or access denied")
        
        return {
            "status": "success",
            "message": "Licensing updated successfully",
            "content_id": request.content_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Licensing update failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/age-verification", response_model=dict)
async def verify_user_age(
    request: AgeVerificationRequest,
    user_id: str = "test_user"  # TODO: Get from auth token
):
    """
    Verify user is 18+ for adult content access
    """
    try:
        service = get_policy_service()
        
        success = await service.verify_user_age(
            user_id=user_id,
            verification_method=request.verification_method,
            date_of_birth=request.date_of_birth
        )
        
        return {
            "status": "success",
            "message": "Age verification completed",
            "is_verified": success
        }
        
    except Exception as e:
        logger.error(f"Age verification failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/content/{content_id}", response_model=ContentMetadata)
async def get_content(
    content_id: str,
    user_id: Optional[str] = None  # TODO: Get from auth token (optional for public content)
):
    """
    Get content by ID (respects visibility permissions)
    """
    try:
        service = get_policy_service()
        
        content = await service.get_content_by_id(content_id, user_id)
        if not content:
            raise HTTPException(status_code=404, detail="Content not found or not accessible")
        
        return content
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get content failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/content/public/list", response_model=List[ContentMetadata])
async def list_public_content(
    limit: int = 20,
    skip: int = 0
):
    """
    Get all public, approved content
    """
    try:
        service = get_policy_service()
        
        content_list = await service.get_public_content(limit=limit, skip=skip)
        return content_list
        
    except Exception as e:
        logger.error(f"List public content failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/content/user/{user_id}", response_model=List[ContentMetadata])
async def list_user_content(
    user_id: str,
    include_private: bool = True,
    requesting_user_id: Optional[str] = None  # TODO: Get from auth token
):
    """
    Get all content by user
    Only shows private content if requesting user is the owner
    """
    try:
        service = get_policy_service()
        
        # If requesting private content, verify ownership
        if include_private and requesting_user_id != user_id:
            include_private = False
        
        content_list = await service.get_user_content(
            user_id=user_id,
            include_private=include_private
        )
        return content_list
        
    except Exception as e:
        logger.error(f"List user content failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/audit-logs/{content_id}", response_model=List[AuditLog])
async def get_audit_logs(
    content_id: str,
    user_id: str = "test_user"  # TODO: Get from auth token
):
    """
    Get audit log history for content
    Only accessible by content owner
    """
    try:
        service = get_policy_service()
        
        # Verify ownership
        content = await service.get_content_by_id(content_id, user_id)
        if not content:
            raise HTTPException(status_code=404, detail="Content not found or access denied")
        
        logs = await service.get_audit_logs(content_id)
        return logs
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get audit logs failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/policy/document")
async def get_policy_document():
    """
    Get the full FS-AICCS-12.9 policy document
    """
    return {
        "policy_code": "FS-AICCS-12.9",
        "title": "FlixSyncTV — Official Platform Policy",
        "issued_by": "FlixSyncTV — AI Governance & Content Standards Division",
        "summary": "Comprehensive content policy covering AI testing, compliance, licensing, and monetization",
        "key_points": [
            "Private/Public visibility modes",
            "S.A.C.A.R.R 6-stage structural compliance",
            "Prohibited content detection (gore, torture, illegal acts, hate speech, etc.)",
            "Licensing verification required for Public mode",
            "18+ age verification for adult content",
            "Immutable audit logging",
            "Monetization only for compliant public content"
        ],
        "document_url": "/policy/full-document"
    }


@router.get("/stats/overview")
async def get_platform_stats():
    """
    Get platform-wide content statistics
    """
    try:
        service = get_policy_service()
        
        # Get counts
        total_content = await service.content_collection.count_documents({})
        public_content = await service.content_collection.count_documents({
            "visibility_mode": VisibilityMode.PUBLIC.value
        })
        approved_content = await service.content_collection.count_documents({
            "compliance_status": ComplianceStatus.APPROVED.value
        })
        pending_content = await service.content_collection.count_documents({
            "compliance_status": ComplianceStatus.PENDING.value
        })
        
        return {
            "total_content": total_content,
            "public_content": public_content,
            "approved_content": approved_content,
            "pending_moderation": pending_content,
            "policy_version": "FS-AICCS-12.9"
        }
        
    except Exception as e:
        logger.error(f"Get stats failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
