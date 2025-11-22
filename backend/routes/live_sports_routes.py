"""
Live Sports Engine Routes
API endpoints for live sports streaming with AI buffer prediction
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List
import logging

from services.live_sports_service import get_live_sports_service, LiveStream

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/livesports", tags=["Live Sports"])


# Request/Response Models
class AddStreamRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Stream title")
    stream_url: str = Field(..., description="Stream URL (HLS/HTML5/embed)")
    sport: str = Field(..., description="Sport category (NFL/NBA/UFC/MLB/etc)")
    is_private: bool = Field(..., description="Private (user-only) or Public (legal sources)")
    stream_type: str = Field("hls", description="Stream type: hls, html5, embed")
    quality: str = Field("720p", description="Stream quality")
    teams: Optional[List[str]] = Field(None, description="Team names")
    
    class Config:
        schema_extra = {
            "example": {
                "title": "NFL Sunday Night Football",
                "stream_url": "https://pluto.tv/live-tv/nfl-channel",
                "sport": "NFL",
                "is_private": False,
                "stream_type": "embed",
                "quality": "720p",
                "teams": ["Team A", "Team B"]
            }
        }


class UpdateBufferRequest(BaseModel):
    health: float = Field(..., ge=0.0, le=1.0, description="Buffer health (0.0-1.0)")


class StreamResponse(BaseModel):
    stream_id: str
    user_id: str
    title: str
    stream_url: str
    sport: str
    is_private: bool
    stream_type: str
    quality: str
    tags: List[str]
    event_date: str
    teams: List[str]
    status: str
    buffer_health: float
    created_at: str
    legal: bool


# Dependency to get current user ID (mock for now)
def get_current_user_id() -> str:
    """Get current user ID - mock implementation"""
    # TODO: Integrate with actual auth system
    return "user_123"


@router.post("/add-stream", response_model=StreamResponse)
async def add_stream(
    request: AddStreamRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Add a new live sports stream
    
    **Private Mode**: User provides stream URL (user's responsibility for legality)
    **Public Mode**: Only verified legal sources (Pluto TV, YouTube, Archive.org)
    
    The system auto-tags events based on title and sport category
    """
    try:
        service = get_live_sports_service()
        
        stream = service.add_stream(
            user_id=user_id,
            title=request.title,
            stream_url=request.stream_url,
            sport=request.sport,
            is_private=request.is_private,
            stream_type=request.stream_type,
            quality=request.quality,
            teams=request.teams
        )
        
        return StreamResponse(**stream.to_dict())
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to add stream: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to add stream")


@router.get("/streams", response_model=List[StreamResponse])
async def get_streams(
    sport: Optional[str] = None,
    include_private: bool = True,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get live sports streams
    
    - Public streams: visible to all users
    - Private streams: only visible to owner
    
    Filter by sport category: NFL, NBA, UFC, MLB, NCAA, Soccer, NHL
    """
    try:
        service = get_live_sports_service()
        streams = service.get_streams(
            user_id=user_id,
            include_private=include_private,
            sport=sport
        )
        
        return [StreamResponse(**s.to_dict()) for s in streams]
        
    except Exception as e:
        logger.error(f"Failed to get streams: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get streams")


@router.get("/streams/{stream_id}", response_model=StreamResponse)
async def get_stream(
    stream_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get a specific live stream
    
    Private streams only accessible by owner
    """
    try:
        service = get_live_sports_service()
        stream = service.get_stream(stream_id, user_id)
        
        if not stream:
            raise HTTPException(status_code=404, detail="Stream not found")
        
        return StreamResponse(**stream.to_dict())
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get stream: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get stream")


@router.post("/streams/{stream_id}/buffer")
async def update_buffer_health(
    stream_id: str,
    request: UpdateBufferRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Update stream buffer health (AI prediction)
    
    Used for adaptive bitrate and failover decisions
    Buffer health: 0.0 (bad) to 1.0 (perfect)
    """
    try:
        service = get_live_sports_service()
        success = service.update_buffer_health(stream_id, request.health)
        
        if not success:
            raise HTTPException(status_code=404, detail="Stream not found")
        
        return {
            "success": True,
            "stream_id": stream_id,
            "buffer_health": request.health,
            "message": "Buffer health updated"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update buffer: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update buffer")


@router.post("/streams/{stream_id}/failover")
async def add_failover_url(
    stream_id: str,
    failover_url: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Add failover URL for stream recovery
    
    Failover URLs are used when primary stream fails
    """
    try:
        service = get_live_sports_service()
        success = service.add_failover_url(stream_id, failover_url)
        
        if not success:
            raise HTTPException(status_code=404, detail="Stream not found")
        
        return {
            "success": True,
            "stream_id": stream_id,
            "failover_url": failover_url,
            "message": "Failover URL added"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to add failover: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to add failover")


@router.delete("/streams/{stream_id}")
async def delete_stream(
    stream_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Delete a live stream
    
    Only owner can delete private streams
    """
    try:
        service = get_live_sports_service()
        success = service.delete_stream(stream_id, user_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Stream not found or unauthorized")
        
        return {
            "success": True,
            "stream_id": stream_id,
            "message": "Stream deleted"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete stream: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete stream")


@router.get("/legal-sources")
async def get_legal_sources():
    """
    Get verified legal streaming sources
    
    These are pre-approved sources for Public Mode:
    - Pluto TV Sports channels
    - YouTube official sports channels
    - Archive.org classic sports
    
    All sources use official embeds - no scraping
    """
    try:
        service = get_live_sports_service()
        sources = service.get_legal_sources()
        
        return {
            "success": True,
            "sources": sources,
            "note": "All sources use official embeds - no unauthorized streaming"
        }
        
    except Exception as e:
        logger.error(f"Failed to get legal sources: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get legal sources")


@router.get("/sports")
async def get_sports_categories():
    """
    Get available sports categories for filtering
    """
    return {
        "success": True,
        "categories": [
            {"id": "NFL", "name": "NFL Football"},
            {"id": "NBA", "name": "NBA Basketball"},
            {"id": "UFC", "name": "UFC/MMA"},
            {"id": "MLB", "name": "MLB Baseball"},
            {"id": "NCAA", "name": "College Sports"},
            {"id": "Soccer", "name": "Soccer/Football"},
            {"id": "NHL", "name": "NHL Hockey"},
            {"id": "General", "name": "General Sports"}
        ]
    }


@router.get("/info")
async def get_live_sports_info():
    """
    Get Live Sports Engine information
    """
    return {
        "platform": "Live Sports Engine",
        "description": "AI-powered live sports streaming with buffer prediction and failover",
        "modes": {
            "private": {
                "name": "Private Mode",
                "description": "User-provided stream URLs (user's responsibility for legality)",
                "visibility": "Only visible to stream owner",
                "features": [
                    "Add custom stream URLs",
                    "Personal viewing only",
                    "No public sharing",
                    "User responsibility for content legality"
                ]
            },
            "public": {
                "name": "Public Mode",
                "description": "Verified legal sources only",
                "visibility": "Visible to all users",
                "sources": [
                    "Pluto TV Sports (official embeds)",
                    "YouTube Sports Channels (official)",
                    "Archive.org (public domain)"
                ],
                "features": [
                    "100% legal content",
                    "Official embeds only",
                    "No unauthorized streams",
                    "Shared with all users"
                ]
            }
        },
        "ai_features": [
            "Bandwidth monitoring",
            "Buffer prediction",
            "Adaptive bitrate switching",
            "Automatic failover recovery",
            "Quality optimization"
        ],
        "auto_tagging": [
            "Event detection (NFL/NBA/UFC/MLB/NCAA)",
            "Team recognition",
            "Live vs Replay detection",
            "Sport category classification"
        ]
    }
