"""
Tubi Integration Routes
Official Tubi embed player for classic/vintage sports content
"""

from fastapi import APIRouter, HTTPException
from typing import Optional
import logging

from services.tubi_content_service import get_tubi_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tubi", tags=["Tubi Integration"])


@router.get("/live-sports")
async def get_live_sports():
    """
    Get Tubi live sports channels
    
    Returns:
        List of live sports channels with deep links to tubitv.com
    """
    try:
        service = get_tubi_service()
        channels = service.get_live_sports_channels()
        
        return {
            "success": True,
            "channels": channels,
            "total": len(channels),
            "watch_url": "https://tubitv.com/live",
            "note": "Watch live on Tubi's official website at tubitv.com/live"
        }
        
    except Exception as e:
        logger.error(f"Failed to fetch Tubi live sports: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch channels")


@router.get("/documentaries")
async def get_documentaries():
    """
    Get recognized sports documentaries from Tubi
    """
    try:
        service = get_tubi_service()
        docs = service.get_sports_documentaries()
        
        return {
            "success": True,
            "documentaries": docs,
            "total": len(docs)
        }
        
    except Exception as e:
        logger.error(f"Failed to fetch Tubi documentaries: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch documentaries")


@router.get("/all-channels")
async def get_all_channels(category: Optional[str] = None):
    """
    Get all Tubi live sports channels
    
    Query params:
        category: Filter by category (Combat Sports, Racing, etc.)
    """
    try:
        service = get_tubi_service()
        
        if category:
            channels = service.filter_by_category(category)
            return {
                "success": True,
                "channels": channels,
                "total": len(channels),
                "category": category,
                "watch_url": "https://tubitv.com/live"
            }
        
        all_channels = service.get_all_live_sports()
        return {
            "success": True,
            **all_channels
        }
        
    except Exception as e:
        logger.error(f"Failed to fetch Tubi channels: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch channels")


@router.get("/embed-url/{content_id}")
async def get_embed_url(content_id: str):
    """
    Get official Tubi embed URL for specific content
    
    Args:
        content_id: Tubi content identifier
        
    Returns:
        Official Tubi embed URL with 100% preserved player
    """
    try:
        service = get_tubi_service()
        embed_url = service.get_embed_url(content_id)
        
        if not embed_url:
            raise HTTPException(status_code=404, detail="Content not found")
        
        return {
            "success": True,
            "content_id": content_id,
            "embed_url": embed_url,
            "player_info": {
                "type": "Official Tubi Embed",
                "branding": "100% Tubi-preserved",
                "ads": "Included (as per Tubi terms)",
                "controls": "Full Tubi player controls",
                "hosted_by": "Tubi servers"
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get embed URL: {e}")
        raise HTTPException(status_code=500, detail="Failed to get embed URL")


@router.get("/categories")
async def get_categories():
    """
    Get available content categories
    """
    try:
        service = get_tubi_service()
        all_content = service.get_all_curated_content()
        
        return {
            "success": True,
            "categories": all_content["categories"],
            "total_categories": len(all_content["categories"])
        }
        
    except Exception as e:
        logger.error(f"Failed to fetch categories: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch categories")
