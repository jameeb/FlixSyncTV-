from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/stremio", tags=["Stremio"])

class ExternalChannel(BaseModel):
    id: str
    name: str
    description: str
    category: str
    thumbnail: str
    stream_url: str
    source: str

class ExternalContent(BaseModel):
    id: str
    title: str
    year: int
    description: str
    category: str
    duration: int
    thumbnail: str
    video_url: str
    source: str
    imdb_rating: float

class SyncResponse(BaseModel):
    success: bool
    message: str
    channels: int
    content: int
    total_synced: int

@router.post("/sync", response_model=SyncResponse)
async def sync_external_content(
    min_rating: float = 6.0,
    stremio_service = Depends(lambda: None)  # Will be injected
):
    """
    Manually trigger sync of external content sources
    Requires admin privileges in production
    """
    try:
        logger.info(f"Starting external content sync with min rating {min_rating}")
        
        # This will be injected from main app
        from server import db
        from services.stremio_service import StremioService
        
        service = StremioService(db)
        result = await service.sync_external_content(min_imdb_rating=min_rating)
        
        return SyncResponse(
            success=True,
            message="External content synced successfully",
            channels=result["channels"],
            content=result["content"],
            total_synced=result["total_synced"]
        )
    
    except Exception as e:
        logger.error(f"Sync failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")

@router.get("/channels", response_model=List[ExternalChannel])
async def get_external_channels():
    """
    Get all synced external live channels
    """
    try:
        from server import db
        from services.stremio_service import StremioService
        
        service = StremioService(db)
        channels = await service.get_external_channels()
        return channels
    
    except Exception as e:
        logger.error(f"Failed to fetch channels: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch channels")

@router.get("/content", response_model=List[ExternalContent])
async def get_external_content(
    category: Optional[str] = None,
    min_rating: float = 6.0
):
    """
    Get synced external content (movies, shows)
    Filter by category and minimum IMDb rating
    """
    try:
        from server import db
        from services.stremio_service import StremioService
        
        service = StremioService(db)
        content = await service.get_external_content(category=category, min_rating=min_rating)
        return content
    
    except Exception as e:
        logger.error(f"Failed to fetch content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch content")

@router.get("/search", response_model=List[ExternalContent])
async def search_external_content(q: str):
    """
    Search external content by title
    """
    if not q or len(q) < 2:
        raise HTTPException(status_code=400, detail="Search query too short")
    
    try:
        from server import db
        from services.stremio_service import StremioService
        
        service = StremioService(db)
        results = await service.search_external_content(q)
        return results
    
    except Exception as e:
        logger.error(f"Search failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Search failed")
