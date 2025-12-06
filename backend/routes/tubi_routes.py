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


@router.get("/classic-sports")
async def get_classic_sports():
    """
    Get curated classic and vintage sports content from Tubi
    
    Returns:
        List of classic sports content with official Tubi embed URLs
    """
    try:
        service = get_tubi_service()
        content = service.get_classic_sports_content()
        
        return {
            "success": True,
            "content": content,
            "total": len(content),
            "note": "Official Tubi embeds - 100% unmodified player with all branding, ads, and controls preserved"
        }
        
    except Exception as e:
        logger.error(f"Failed to fetch Tubi classic sports: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch content")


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


@router.get("/all-content")
async def get_all_content(category: Optional[str] = None):
    """
    Get all curated Tubi sports content
    
    Query params:
        category: Filter by category (Boxing, Wrestling, Olympics, etc.)
    """
    try:
        service = get_tubi_service()
        
        if category:
            content = service.filter_by_category(category)
            return {
                "success": True,
                "content": content,
                "total": len(content),
                "category": category
            }
        
        all_content = service.get_all_curated_content()
        return {
            "success": True,
            **all_content
        }
        
    except Exception as e:
        logger.error(f"Failed to fetch Tubi content: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch content")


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
