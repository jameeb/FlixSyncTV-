from fastapi import APIRouter, HTTPException
from typing import List, Optional
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/stremio-local", tags=["Stremio Local"])

class LocalSyncResponse(BaseModel):
    success: bool
    message: str
    total_found: int
    archive_content: int
    youtube_content: int
    total_synced: int

@router.post("/sync", response_model=LocalSyncResponse)
async def sync_local_content(min_rating: float = 6.0):
    """
    Sync content from local sources (Internet Archive, YouTube RSS)
    Enriched with local IMDb scraping
    """
    try:
        logger.info(f"Starting local content sync with min rating {min_rating}")
        
        from server import db
        from services.stremio_local import StremioLocalService
        
        service = StremioLocalService(db)
        result = await service.sync_local_content(min_imdb_rating=min_rating)
        
        return LocalSyncResponse(
            success=True,
            message="Local content synced successfully",
            total_found=result["total_found"],
            archive_content=result["archive_content"],
            youtube_content=result["youtube_content"],
            total_synced=result["total_synced"]
        )
    
    except Exception as e:
        logger.error(f"Local sync failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")

@router.get("/content")
async def get_local_content(
    category: Optional[str] = None,
    min_rating: float = 6.0
):
    """
    Get locally synced content with IMDb ratings
    """
    try:
        from server import db
        from services.stremio_local import StremioLocalService
        
        service = StremioLocalService(db)
        content = await service.get_external_content(category=category, min_rating=min_rating)
        return content
    
    except Exception as e:
        logger.error(f"Failed to fetch local content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch content")

@router.get("/search")
async def search_local_content(q: str):
    """
    Search locally synced content
    """
    if not q or len(q) < 2:
        raise HTTPException(status_code=400, detail="Search query too short")
    
    try:
        from server import db
        from services.stremio_local import StremioLocalService
        
        service = StremioLocalService(db)
        results = await service.search_external_content(q)
        return results
    
    except Exception as e:
        logger.error(f"Search failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Search failed")
