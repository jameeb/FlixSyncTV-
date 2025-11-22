"""
FlixSyncTV Content Routes
Unified content search and request handling
Shows only official FlixSyncTV content - no external links
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List
import logging

from services.flixsync_content_service import get_flixsync_content_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/flixsync", tags=["FlixSyncTV Content"])


# Request/Response Models
class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search query")
    content_type: Optional[str] = Field(None, description="Filter by type: movie, series, sports")
    limit: Optional[int] = Field(20, ge=1, le=50, description="Maximum results")
    
    class Config:
        schema_extra = {
            "example": {
                "query": "space adventure",
                "content_type": "movie",
                "limit": 10
            }
        }


class ContentRequestModel(BaseModel):
    query: str = Field(..., min_length=1, description="Content request (movie, show, sports)")
    
    class Config:
        schema_extra = {
            "example": {
                "query": "Spider-Man movie"
            }
        }


@router.post("/search")
async def search_content(request: SearchRequest):
    """
    Universal content search across FlixSyncTV catalog
    
    Returns only official FlixSyncTV content - no external links
    
    Supported types:
    - movie: Feature films
    - series: TV shows and series
    - sports: Live sports streams (via SportsStream)
    """
    try:
        service = get_flixsync_content_service()
        
        results = service.search_content(
            query=request.query,
            content_type=request.content_type,
            limit=request.limit
        )
        
        return {
            "success": True,
            "query": request.query,
            "results": results,
            "total_results": len(results),
            "source": "FlixSyncTV",
            "message": f"Found {len(results)} results in FlixSyncTV catalog"
        }
        
    except Exception as e:
        logger.error(f"Search failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Search failed")


@router.post("/request-content")
async def request_content(request: ContentRequestModel):
    """
    Request specific content by name
    
    Automatically redirects to FlixSyncTV version
    Shows only official FlixSyncTV content
    Returns best match + related content from FlixSyncTV only
    
    Example: "I want to watch Spider-Man"
    → Returns Spider-Man from FlixSyncTV + Related Marvel movies from FlixSyncTV
    
    NO EXTERNAL LINKS - FlixSyncTV catalog only
    """
    try:
        service = get_flixsync_content_service()
        
        result = service.request_content(request.query)
        
        if not result.get("found"):
            return {
                "success": False,
                "found": False,
                "message": result.get("message"),
                "query": request.query,
                "suggestion": result.get("suggestion")
            }
        
        return {
            "success": True,
            "found": True,
            "content": result["content"],
            "related": result["related"],
            "message": result["message"],
            "source": "FlixSyncTV",
            "redirect_url": result["redirect_url"],
            "note": "Showing only official FlixSyncTV content"
        }
        
    except Exception as e:
        logger.error(f"Content request failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Content request failed")


@router.get("/content/{content_id}")
async def get_content(content_id: str):
    """
    Get specific content by ID from FlixSyncTV catalog
    
    Returns only FlixSyncTV content - no external links
    """
    try:
        service = get_flixsync_content_service()
        
        content = service.get_content_by_id(content_id)
        
        if not content:
            raise HTTPException(status_code=404, detail="Content not found in FlixSyncTV catalog")
        
        return {
            "success": True,
            "content": content,
            "source": "FlixSyncTV"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get content failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get content")


@router.get("/related/{content_id}")
async def get_related_content(
    content_id: str,
    limit: int = 10
):
    """
    Get related content from FlixSyncTV catalog only
    
    Based on genre, type, and metadata
    NO EXTERNAL RECOMMENDATIONS - FlixSyncTV only
    """
    try:
        service = get_flixsync_content_service()
        
        # Verify content exists
        content = service.get_content_by_id(content_id)
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")
        
        # Get related content
        related = service.get_related_content(content_id, limit=limit)
        
        return {
            "success": True,
            "content_id": content_id,
            "related": related,
            "total_related": len(related),
            "source": "FlixSyncTV",
            "note": "Related content from FlixSyncTV catalog only"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get related content failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get related content")


@router.get("/catalog")
async def get_catalog(
    content_type: Optional[str] = None,
    genre: Optional[str] = None,
    limit: Optional[int] = None
):
    """
    Get FlixSyncTV catalog with optional filters
    
    Always returns only official FlixSyncTV content
    
    Filters:
    - content_type: movie, series, sports
    - genre: Action, Comedy, Drama, Sci-Fi, etc.
    - limit: Maximum results
    """
    try:
        service = get_flixsync_content_service()
        
        catalog = service.get_catalog(
            content_type=content_type,
            genre=genre,
            limit=limit
        )
        
        return {
            "success": True,
            "catalog": catalog,
            "total_items": len(catalog),
            "source": "FlixSyncTV",
            "filters": {
                "content_type": content_type,
                "genre": genre,
                "limit": limit
            }
        }
        
    except Exception as e:
        logger.error(f"Get catalog failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get catalog")


@router.get("/info")
async def get_flixsync_info():
    """
    Get FlixSyncTV platform information
    """
    return {
        "platform": "FlixSyncTV",
        "description": "Unified content platform with movies, series, and live sports",
        "content_policy": "FlixSyncTV shows only official, legal content from our catalog. No external links or unauthorized streams.",
        "content_types": {
            "movie": "Feature films and documentaries",
            "series": "TV shows and original series",
            "sports": "Live sports streams via SportsStream (legal sources only)"
        },
        "features": [
            "Universal content search",
            "Smart content matching",
            "Related content recommendations (FlixSyncTV only)",
            "Auto-redirect to official FlixSyncTV versions",
            "No external links or unauthorized content"
        ],
        "catalog_size": len(get_flixsync_content_service().catalog),
        "source": "FlixSyncTV Official"
    }
