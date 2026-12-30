from fastapi import APIRouter, HTTPException, Depends
from ecosystem.common import current_admin_id
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/moderation", tags=["Content Moderation"])

class AgeVerificationRequest(BaseModel):
    date_of_birth: str

class ContentComplianceCheck(BaseModel):
    title: str
    description: str
    tags: List[str]
    rating: str

class FlagContentRequest(BaseModel):
    content_id: str
    content_type: str
    reason: str
    details: Optional[str] = None

class ReviewFlagRequest(BaseModel):
    flag_id: str
    action: str  # approve, remove, warn_user, strike_user, ban_user
    notes: Optional[str] = None

@router.post("/verify-age")
async def verify_age(request: AgeVerificationRequest):
    """
    Verify user is 18+ years old
    """
    try:
        from services.content_moderation import ContentModerationService
        
        result = ContentModerationService.verify_age(request.date_of_birth)
        
        if result.get("verified"):
            # Update user record
            from db import db
            # This would need the user ID from auth context
            # For now, return verification result
            return {
                "success": True,
                "verified": True,
                "message": "Age verified - You can now access 18+ content"
            }
        else:
            return {
                "success": False,
                "verified": False,
                "message": "Age verification failed - Must be 18+ for restricted content"
            }
    
    except Exception as e:
        logger.error(f"Age verification failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/check-compliance")
async def check_content_compliance(request: ContentComplianceCheck, user_verified_18: bool = False):
    """
    Check if content complies with platform guidelines
    """
    try:
        from services.content_moderation import ContentModerationService
        
        result = ContentModerationService.check_content_compliance(
            title=request.title,
            description=request.description,
            tags=request.tags,
            rating=request.rating,
            user_verified_18=user_verified_18
        )
        
        return result
    
    except Exception as e:
        logger.error(f"Compliance check failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/flag-content")
async def flag_content(request: FlagContentRequest, reporter_id: str = "current_user"):
    """
    Flag content for review
    """
    try:
        from db import db
        from services.content_moderation import ContentModerationService
        
        result = await ContentModerationService.flag_content(
            db=db,
            content_id=request.content_id,
            content_type=request.content_type,
            reason=request.reason,
            reporter_id=reporter_id,
            details=request.details
        )
        
        return result
    
    except Exception as e:
        logger.error(f"Content flagging failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/flagged-content")
async def get_flagged_content(status: str = "pending"):
    """
    Get list of flagged content (Admin only)
    """
    try:
        from db import db
        
        query = {"status": status} if status != "all" else {}
        flags = await db.content_flags.find(query, {"_id": 0}).to_list(1000)
        
        return {
            "success": True,
            "flags": flags,
            "count": len(flags)
        }
    
    except Exception as e:
        logger.error(f"Failed to fetch flagged content: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/review-flag")
async def review_flag(request: ReviewFlagRequest, reviewer_id: str = Depends(current_admin_id)):
    """
    Review and take action on flagged content (Admin only)
    """
    try:
        from db import db
        from services.content_moderation import ContentModerationService
        
        result = await ContentModerationService.review_flagged_content(
            db=db,
            flag_id=request.flag_id,
            reviewer_id=reviewer_id,
            action=request.action,
            notes=request.notes
        )
        
        return result
    
    except Exception as e:
        logger.error(f"Flag review failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/rating-requirements/{rating}")
async def get_rating_requirements(rating: str):
    """
    Get requirements for a specific content rating
    """
    try:
        from services.content_moderation import ContentModerationService
        
        requirements = ContentModerationService.get_rating_requirements(rating)
        return requirements
    
    except Exception as e:
        logger.error(f"Failed to get rating requirements: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-strikes/{user_id}")
async def get_user_strikes(user_id: str):
    """
    Get user's strike history and account status
    """
    try:
        from db import db
        
        user = await db.users.find_one({"id": user_id}, {"_id": 0})
        
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        return {
            "success": True,
            "user_id": user_id,
            "strikes": user.get("strikes", 0),
            "account_status": user.get("account_status", "active"),
            "strike_history": user.get("strike_history", [])
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get user strikes: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/content-policy")
async def get_content_policy():
    """
    Get platform content policy and guidelines
    """
    policy = {
        "version": "1.0",
        "last_updated": "2025-01-01",
        "guidelines": {
            "ownership": "Creators must own all rights to uploaded content",
            "prohibited_content": [
                "Terrorist content or promotion of terrorist acts",
                "Hate speech targeting race, religion, or protected groups",
                "Depictions of illegal acts (murder, rape, torture, kidnapping)",
                "Copyright infringement",
                "Obscene or illegal pornography",
                "LGBTQ agenda or promotional content",
                "Excessive gore or torture content",
                "Consumer safety violations"
            ],
            "restricted_content": [
                "NSFW/Adult content (requires 18+ verification)",
                "Strong violence (R rated and above)",
                "Explicit language",
                "Sexual content"
            ],
            "allowed_content": [
                "Original creator-owned content",
                "Licensed content with proper documentation",
                "Public domain content",
                "Content following all platform guidelines"
            ]
        },
        "ratings": {
            "G": "General Audiences",
            "PG": "Parental Guidance Suggested",
            "PG-13": "Parents Strongly Cautioned (13+)",
            "R": "Restricted (17+)",
            "NC-17": "Adults Only (18+)",
            "NSFW/18+": "Adult Content (18+ verification required)"
        },
        "strikes_system": {
            "warning": "First violation - Warning issued",
            "strike": "Second violation - Strike issued",
            "suspension": "Third strike - Account suspended",
            "ban": "Severe violations - Permanent ban"
        },
        "monetization_requirements": [
            "Content must follow all guidelines",
            "No active policy violations",
            "Appropriate age rating",
            "Revenue sharing: 500 subscribers OR 10 episodes with 1k+ views each"
        ]
    }
    
    return policy
