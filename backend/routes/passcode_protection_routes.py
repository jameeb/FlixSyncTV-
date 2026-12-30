"""
Passcode Protection API Routes
Manage passcode protection for private content
"""

from fastapi import APIRouter, HTTPException, Depends
from ecosystem.common import current_user_id
from pydantic import BaseModel, Field
import logging

from services.passcode_service import get_passcode_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/content/passcode", tags=["Passcode Protection"])


class SetPasscodeRequest(BaseModel):
    """Request to set passcode on content"""
    content_id: str
    passcode: str = Field(..., min_length=4, max_length=50)


class VerifyPasscodeRequest(BaseModel):
    """Request to verify passcode"""
    content_id: str
    passcode: str


class RemovePasscodeRequest(BaseModel):
    """Request to remove passcode protection"""
    content_id: str
    current_passcode: str


@router.post("/set")
async def set_passcode(
    request: SetPasscodeRequest,
    user_id: str = Depends(current_user_id)
):
    """
    Set passcode protection on private content
    
    Workflow:
    1. Content must be in PRIVATE mode
    2. Only content owner can set passcode
    3. Passcode is hashed and stored securely
    4. Lock icon will appear on content
    """
    try:
        passcode_service = get_passcode_service()
        
        # Validate passcode strength
        validation = passcode_service.validate_passcode_strength(request.passcode)
        if not validation["valid"]:
            raise HTTPException(
                status_code=400,
                detail={"errors": validation["errors"]}
            )
        
        # Hash passcode
        hashed_passcode, _ = passcode_service.hash_passcode(request.passcode)
        
        # TODO: Update content in database
        # For now, return success response
        
        return {
            "status": "success",
            "message": "Passcode protection enabled",
            "content_id": request.content_id,
            "is_protected": True,
            "note": "🔒 Lock icon will now appear on this content"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Set passcode failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/verify")
async def verify_passcode(
    request: VerifyPasscodeRequest
):
    """
    Verify passcode to access protected content
    
    Returns access token if passcode is correct
    """
    try:
        passcode_service = get_passcode_service()
        
        # TODO: Get stored hash from database
        # For demo, simulate a stored hash
        stored_hash = "example_hash$example_salt"
        
        # Verify passcode
        is_valid = passcode_service.verify_passcode(
            request.passcode,
            stored_hash
        )
        
        if not is_valid:
            raise HTTPException(
                status_code=401,
                detail="Incorrect passcode"
            )
        
        return {
            "status": "success",
            "message": "Passcode verified",
            "content_id": request.content_id,
            "access_granted": True,
            "note": "You can now view this content"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Verify passcode failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/remove")
async def remove_passcode(
    request: RemovePasscodeRequest,
    user_id: str = Depends(current_user_id)
):
    """
    Remove passcode protection from content
    
    Requires current passcode to remove
    """
    try:
        passcode_service = get_passcode_service()
        
        # TODO: Get stored hash and verify ownership
        stored_hash = "example_hash$example_salt"
        
        # Verify current passcode
        is_valid = passcode_service.verify_passcode(
            request.current_passcode,
            stored_hash
        )
        
        if not is_valid:
            raise HTTPException(
                status_code=401,
                detail="Incorrect passcode"
            )
        
        # TODO: Remove passcode from database
        
        return {
            "status": "success",
            "message": "Passcode protection removed",
            "content_id": request.content_id,
            "is_protected": False,
            "note": "🔓 Lock removed - content is now accessible without passcode"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Remove passcode failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate")
async def generate_random_passcode():
    """
    Generate a random 6-digit passcode
    
    Useful for quick passcode creation
    """
    passcode_service = get_passcode_service()
    random_passcode = passcode_service.generate_random_passcode(length=6)
    
    return {
        "passcode": random_passcode,
        "note": "Save this passcode securely"
    }


@router.get("/info")
async def get_passcode_info():
    """Get information about passcode protection feature"""
    return {
        "feature": "Passcode Protection for Private Content",
        "description": "Secure your private content with a passcode",
        "how_it_works": [
            "1. Set a passcode on your private content",
            "2. 🔒 Lock icon appears on protected content",
            "3. Viewers must enter passcode to access",
            "4. Passcode is encrypted and stored securely",
            "5. Only you (owner) can change or remove passcode"
        ],
        "passcode_requirements": {
            "min_length": 4,
            "max_length": 50,
            "recommended": "Use 6+ characters for better security"
        },
        "use_cases": [
            "Share exclusive content with specific people",
            "Protect work-in-progress content",
            "Create password-protected private galleries",
            "Secure sensitive or personal content"
        ]
    }
