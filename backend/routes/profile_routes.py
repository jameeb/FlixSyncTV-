from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from datetime import datetime, timezone
from uuid import uuid4
from typing import List
import os
from jose import JWTError, jwt
from motor.motor_asyncio import AsyncIOMotorClient

from models.user_profile import UserProfile, CreateProfileRequest, UpdateProfileRequest

# Get MongoDB and security from environment
mongo_url = os.environ.get('MONGO_URL')
client = AsyncIOMotorClient(mongo_url)
db_client = client[os.environ.get('DB_NAME', 'flixsync')]

SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'dev-secret-key-change-in-production')
ALGORITHM = "HS256"
security = HTTPBearer()

router = APIRouter(prefix="/api/profiles", tags=["profiles"])

# Dependency to get database
async def get_db():
    return db_client

# Dependency to get current user
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    
    user_doc = await db_client.users.find_one({"id": user_id}, {"_id": 0})
    if user_doc is None:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user_doc

@router.get("", response_model=List[UserProfile])
async def get_user_profiles(
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db)
):
    """Get all profiles for the current user"""
    try:
        profiles = await db.user_profiles.find(
            {"user_id": current_user["id"]},
            {"_id": 0}
        ).to_list(100)
        
        return profiles
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch profiles: {str(e)}")

@router.post("", response_model=UserProfile)
async def create_profile(
    profile_data: CreateProfileRequest,
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db)
):
    """Create a new profile for the current user"""
    try:
        # Check profile limit (max 5 profiles per user)
        existing_count = await db.user_profiles.count_documents({"user_id": current_user["id"]})
        if existing_count >= 5:
            raise HTTPException(status_code=400, detail="Maximum 5 profiles allowed per user")
        
        # Check if profile name already exists for this user
        existing_profile = await db.user_profiles.find_one({
            "user_id": current_user["id"],
            "profile_name": profile_data.profile_name
        })
        if existing_profile:
            raise HTTPException(status_code=400, detail="Profile name already exists")
        
        # Create new profile
        new_profile = {
            "id": str(uuid4()),
            "user_id": current_user["id"],
            "profile_name": profile_data.profile_name,
            "avatar_url": profile_data.avatar_url,
            "is_kids_mode": profile_data.is_kids_mode,
            "is_guest": profile_data.is_guest,
            "watch_history": [],
            "favorite_categories": [],
            "currently_watching": None,
            "created_at": datetime.now(timezone.utc),
            "last_used": None
        }
        
        await db.user_profiles.insert_one(new_profile)
        
        return UserProfile(**new_profile)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create profile: {str(e)}")

@router.get("/{profile_id}", response_model=UserProfile)
async def get_profile(
    profile_id: str,
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db)
):
    """Get a specific profile"""
    try:
        profile = await db.user_profiles.find_one(
            {"id": profile_id, "user_id": current_user["id"]},
            {"_id": 0}
        )
        
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        
        return UserProfile(**profile)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch profile: {str(e)}")

@router.put("/{profile_id}", response_model=UserProfile)
async def update_profile(
    profile_id: str,
    profile_data: UpdateProfileRequest,
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db)
):
    """Update a profile"""
    try:
        # Check if profile exists and belongs to user
        existing_profile = await db.user_profiles.find_one(
            {"id": profile_id, "user_id": current_user["id"]},
            {"_id": 0}
        )
        
        if not existing_profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        
        # Build update dict (only include fields that are provided)
        update_data = {}
        if profile_data.profile_name is not None:
            # Check if new name conflicts with existing profile
            if profile_data.profile_name != existing_profile["profile_name"]:
                existing_name = await db.user_profiles.find_one({
                    "user_id": current_user["id"],
                    "profile_name": profile_data.profile_name
                })
                if existing_name:
                    raise HTTPException(status_code=400, detail="Profile name already exists")
            update_data["profile_name"] = profile_data.profile_name
        
        if profile_data.avatar_url is not None:
            update_data["avatar_url"] = profile_data.avatar_url
        
        if profile_data.is_kids_mode is not None:
            update_data["is_kids_mode"] = profile_data.is_kids_mode
        
        if profile_data.favorite_categories is not None:
            update_data["favorite_categories"] = profile_data.favorite_categories
        
        if update_data:
            await db.user_profiles.update_one(
                {"id": profile_id},
                {"$set": update_data}
            )
        
        # Fetch updated profile
        updated_profile = await db.user_profiles.find_one(
            {"id": profile_id},
            {"_id": 0}
        )
        
        return UserProfile(**updated_profile)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update profile: {str(e)}")

@router.delete("/{profile_id}")
async def delete_profile(
    profile_id: str,
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db)
):
    """Delete a profile"""
    try:
        # Check if profile exists and belongs to user
        profile = await db.user_profiles.find_one(
            {"id": profile_id, "user_id": current_user["id"]}
        )
        
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        
        # Delete the profile
        await db.user_profiles.delete_one({"id": profile_id})
        
        return {"message": "Profile deleted successfully", "profile_id": profile_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete profile: {str(e)}")

@router.post("/{profile_id}/select")
async def select_profile(
    profile_id: str,
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db)
):
    """Mark a profile as the currently active one"""
    try:
        # Check if profile exists and belongs to user
        profile = await db.user_profiles.find_one(
            {"id": profile_id, "user_id": current_user["id"]},
            {"_id": 0}
        )
        
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        
        # Update last_used timestamp
        await db.user_profiles.update_one(
            {"id": profile_id},
            {"$set": {"last_used": datetime.now(timezone.utc)}}
        )
        
        # Fetch updated profile
        updated_profile = await db.user_profiles.find_one(
            {"id": profile_id},
            {"_id": 0}
        )
        
        return {
            "message": "Profile selected successfully",
            "profile": UserProfile(**updated_profile)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to select profile: {str(e)}")
