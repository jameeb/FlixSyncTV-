from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import os
from motor.motor_asyncio import AsyncIOMotorClient
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt

from models.upcoming_content import UpcomingContent, UserNotification, ContentType, ReleaseStatus

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL')
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'flixsync')]

SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'dev-secret-key-change-in-production')
ALGORITHM = "HS256"
security = HTTPBearer()

router = APIRouter(prefix="/api/upcoming", tags=["upcoming"])

async def get_db():
    return db

async def get_current_user_optional(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    if not credentials:
        return None
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            return None
        user_doc = await db.users.find_one({"id": user_id}, {"_id": 0})
        return user_doc
    except:
        return None

@router.get("/featured", response_model=Optional[UpcomingContent])
async def get_featured_upcoming(db=Depends(get_db)):
    """Get the featured upcoming content for hero card"""
    featured = await db.upcoming_content.find_one(
        {"is_featured": True, "status": {"$ne": "released"}},
        {"_id": 0}
    )
    
    if not featured:
        # Get most anticipated if no featured set
        featured = await db.upcoming_content.find_one(
            {"status": {"$ne": "released"}},
            {"_id": 0}
        ).sort("anticipation_score", -1)
    
    return UpcomingContent(**featured) if featured else None

@router.get("/timeline")
async def get_upcoming_timeline(
    content_type: Optional[ContentType] = None,
    sort_by: str = Query(default="soonest", regex="^(soonest|anticipated|trending)$"),
    limit: int = Query(default=50, le=100),
    db=Depends(get_db)
):
    """Get upcoming content timeline"""
    query = {"status": {"$in": ["coming_soon", "this_week"]}}
    
    if content_type:
        query["content_type"] = content_type.value
    
    # Sort mapping
    sort_field = {
        "soonest": ("release_date", 1),
        "anticipated": ("anticipation_score", -1),
        "trending": ("notify_count", -1)
    }[sort_by]
    
    content_list = await db.upcoming_content.find(
        query,
        {"_id": 0}
    ).sort(*sort_field).limit(limit).to_list(limit)
    
    return {"content": content_list}

@router.get("/this-week")
async def get_this_week_releases(db=Depends(get_db)):
    """Get content releasing this week"""
    now = datetime.now(timezone.utc)
    week_end = now + timedelta(days=7)
    
    content_list = await db.upcoming_content.find(
        {
            "release_date": {"$gte": now, "$lte": week_end},
            "status": {"$ne": "released"}
        },
        {"_id": 0}
    ).sort("release_date", 1).to_list(50)
    
    # Group by day
    by_day = {}
    for content in content_list:
        day_key = content["release_date"].strftime("%A").upper()[:3]  # MON, TUE, etc
        if day_key not in by_day:
            by_day[day_key] = []
        by_day[day_key].append(content)
    
    return {"by_day": by_day, "content": content_list}

@router.get("/personalized/{user_id}")
async def get_personalized_upcoming(
    user_id: str,
    section: str = Query(default="watched", regex="^(watched|following|events|seasons)$"),
    limit: int = Query(default=20, le=50),
    db=Depends(get_db)
):
    """Get personalized upcoming content sections"""
    
    if section == "following":
        # Get creators user follows
        follows = await db.user_follows.find(
            {"user_id": user_id},
            {"_id": 0, "creator_id": 1}
        ).to_list(100)
        
        creator_ids = [f["creator_id"] for f in follows]
        
        content_list = await db.upcoming_content.find(
            {
                "creator_id": {"$in": creator_ids},
                "status": {"$ne": "released"}
            },
            {"_id": 0}
        ).sort("release_date", 1).limit(limit).to_list(limit)
        
        return {"title": "From Creators You Follow", "content": content_list}
    
    elif section == "events":
        content_list = await db.upcoming_content.find(
            {
                "content_type": ContentType.LIVE_EVENT.value,
                "status": {"$ne": "released"}
            },
            {"_id": 0}
        ).sort("release_date", 1).limit(limit).to_list(limit)
        
        return {"title": "Upcoming Live Events", "content": content_list}
    
    elif section == "seasons":
        content_list = await db.upcoming_content.find(
            {
                "content_type": ContentType.SERIES.value,
                "status": {"$ne": "released"}
            },
            {"_id": 0}
        ).sort("release_date", 1).limit(limit).to_list(limit)
        
        return {"title": "New Seasons Arriving", "content": content_list}
    
    else:  # watched
        # Default: most anticipated
        content_list = await db.upcoming_content.find(
            {"status": {"$ne": "released"}},
            {"_id": 0}
        ).sort("anticipation_score", -1).limit(limit).to_list(limit)
        
        return {"title": "Most Anticipated", "content": content_list}

@router.get("/{content_id}", response_model=UpcomingContent)
async def get_upcoming_content_detail(content_id: str, db=Depends(get_db)):
    """Get detailed info for upcoming content"""
    content = await db.upcoming_content.find_one(
        {"id": content_id},
        {"_id": 0}
    )
    
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    
    return UpcomingContent(**content)

@router.post("/{content_id}/notify")
async def set_notification(
    content_id: str,
    email_enabled: bool = True,
    push_enabled: bool = True,
    user=Depends(get_current_user_optional),
    db=Depends(get_db)
):
    """Set notification for upcoming content"""
    if not user:
        raise HTTPException(status_code=401, detail="Login required")
    
    # Get content
    content = await db.upcoming_content.find_one({"id": content_id}, {"_id": 0})
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    
    # Check if already notified
    existing = await db.user_notifications.find_one({
        "user_id": user["id"],
        "content_id": content_id
    })
    
    if existing:
        return {"message": "Already set to notify", "notification": existing}
    
    # Create notification
    notification = UserNotification(
        id=str(uuid4()),
        user_id=user["id"],
        content_id=content_id,
        content_title=content["title"],
        release_date=content["release_date"],
        email_enabled=email_enabled,
        push_enabled=push_enabled,
        created_at=datetime.now(timezone.utc)
    )
    
    await db.user_notifications.insert_one(notification.dict())
    
    # Increment notify count
    await db.upcoming_content.update_one(
        {"id": content_id},
        {"$inc": {"notify_count": 1}}
    )
    
    return {"message": "Notification set successfully", "notification": notification}

@router.delete("/{content_id}/notify")
async def remove_notification(
    content_id: str,
    user=Depends(get_current_user_optional),
    db=Depends(get_db)
):
    """Remove notification for upcoming content"""
    if not user:
        raise HTTPException(status_code=401, detail="Login required")
    
    result = await db.user_notifications.delete_one({
        "user_id": user["id"],
        "content_id": content_id
    })
    
    if result.deleted_count > 0:
        # Decrement notify count
        await db.upcoming_content.update_one(
            {"id": content_id},
            {"$inc": {"notify_count": -1}}
        )
        return {"message": "Notification removed"}
    
    raise HTTPException(status_code=404, detail="Notification not found")

@router.get("/user/notifications")
async def get_user_notifications(
    user=Depends(get_current_user_optional),
    db=Depends(get_db)
):
    """Get all notifications for user"""
    if not user:
        raise HTTPException(status_code=401, detail="Login required")
    
    notifications = await db.user_notifications.find(
        {"user_id": user["id"]},
        {"_id": 0}
    ).sort("release_date", 1).to_list(100)
    
    return {"notifications": notifications}

@router.post("/admin/create")
async def create_upcoming_content(
    content: UpcomingContent,
    db=Depends(get_db)
):
    """Create upcoming content (admin)"""
    await db.upcoming_content.insert_one(content.dict())
    return {"message": "Content created", "content": content}
