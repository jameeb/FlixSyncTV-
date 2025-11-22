"""
Content Aggregator Routes
API endpoints for legal content from licensed sources
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
import logging

from services.content_aggregator_service import get_content_aggregator_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/content-aggregator", tags=["Content Aggregator"])


@router.get("/sources")
async def get_sources():
    """
    Get information about all legal content sources
    
    Sources include:
    - Pluto TV (modern TV/movies with ads)
    - FilmOn (free streaming)
    - YouTube Legal Channels
    - Archive.org (public domain)
    - Prelinger Archives (old TV shows)
    - Public Domain films (pre-1927, select 1928-1963)
    """
    try:
        service = get_content_aggregator_service()
        sources = service.get_all_sources()
        
        return {
            "success": True,
            "sources": sources,
            "total_sources": len(sources)
        }
    except Exception as e:
        logger.error(f"Failed to get sources: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get sources")


@router.get("/content")
async def get_content(
    content_type: Optional[str] = Query(None, description="Filter by type: movies, tv_shows, live_tv"),
    source: Optional[str] = Query(None, description="Filter by source: pluto_tv, archive_org, etc"),
    modern_only: bool = Query(False, description="Only return modern content (1990+)")
):
    """
    Get aggregated legal content from all sources
    
    All content is verified legal:
    - Licensed (Pluto TV, FilmOn, YouTube)
    - Public Domain (pre-1927, verified 1928-1963)
    - Free with ads (legal streaming services)
    """
    try:
        service = get_content_aggregator_service()
        content = service.get_aggregated_content(
            content_type=content_type,
            source=source,
            modern_only=modern_only
        )
        
        return {
            "success": True,
            "content": content,
            "total_items": len(content),
            "filters": {
                "content_type": content_type,
                "source": source,
                "modern_only": modern_only
            }
        }
    except Exception as e:
        logger.error(f"Failed to get content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get content")


@router.get("/public-domain")
async def get_public_domain(
    era: Optional[str] = Query("all", description="Filter by era: pre_1927, 1928_1963, classic, all")
):
    """
    Get public domain movies
    
    Eras:
    - pre_1927: Always public domain in USA
    - 1928_1963: Selected films where copyright wasn't renewed
    - classic: All pre-1970 public domain films
    - all: All public domain content
    
    All items verified as public domain
    """
    try:
        service = get_content_aggregator_service()
        movies = service.get_public_domain_movies(era=era)
        
        return {
            "success": True,
            "movies": movies,
            "total_movies": len(movies),
            "era": era,
            "note": "All films verified as public domain"
        }
    except Exception as e:
        logger.error(f"Failed to get public domain content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get public domain content")


@router.get("/old-tv-shows")
async def get_old_tv_shows():
    """
    Get old TV shows from 1940s-1960s
    
    Sources:
    - Archive.org
    - Prelinger Archives
    - Public domain broadcasts
    
    All verified as legal/public domain
    """
    try:
        service = get_content_aggregator_service()
        shows = service.get_old_tv_shows()
        
        return {
            "success": True,
            "tv_shows": shows,
            "total_shows": len(shows),
            "era": "1940s-1960s",
            "note": "Public domain and educational content"
        }
    except Exception as e:
        logger.error(f"Failed to get old TV shows: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get old TV shows")


@router.get("/modern-free")
async def get_modern_free():
    """
    Get modern free TV shows & movies
    
    Sources:
    - Pluto TV (free with ads)
    - FilmOn (free with ads)
    - YouTube Legal Channels (Crackle, Paramount, etc)
    - Indie CC0 films
    
    All legal and licensed
    """
    try:
        service = get_content_aggregator_service()
        content = service.get_modern_free_content()
        
        return {
            "success": True,
            "content": content,
            "total_items": len(content),
            "note": "All content legally licensed or free with ads"
        }
    except Exception as e:
        logger.error(f"Failed to get modern free content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get modern free content")


@router.get("/verify-copyright/{year}")
async def verify_copyright(year: int, title: str = Query(..., description="Title of the work")):
    """
    Verify copyright status based on year and title
    
    Returns likelihood of public domain status
    
    Note: This is a simplified check. Always verify specific films
    through copyright databases before use.
    """
    try:
        service = get_content_aggregator_service()
        status = service.verify_copyright_status(year, title)
        
        return {
            "success": True,
            "copyright_status": status,
            "disclaimer": "This is a preliminary check. Always verify specific works through official copyright records."
        }
    except Exception as e:
        logger.error(f"Failed to verify copyright: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to verify copyright")


@router.get("/stats")
async def get_stats():
    """
    Get statistics about aggregated content
    
    Shows breakdown by:
    - Content type (movies, TV shows, live TV)
    - Source (Pluto TV, Archive.org, etc)
    - License type (public domain, licensed, free with ads)
    """
    try:
        service = get_content_aggregator_service()
        stats = service.get_content_stats()
        
        return {
            "success": True,
            "stats": stats
        }
    except Exception as e:
        logger.error(f"Failed to get stats: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get stats")


@router.get("/info")
async def get_info():
    """
    Get content aggregator platform information
    """
    return {
        "platform": "Content Aggregator",
        "description": "Auto-pulls legal metadata from licensed sources",
        "sources": {
            "pluto_tv": "Modern TV shows & movies (free with ads)",
            "filmon": "Free live TV streaming",
            "youtube_legal": "Licensed channels (Crackle, Paramount, MGM, Sony, Warner Bros)",
            "archive_org": "Public domain films and TV shows",
            "prelinger": "Educational and historical content (1940s-1960s)",
            "public_domain": "Pre-1927 films and verified 1928-1963 films",
            "classic_cinema": "Classic films (1920s-1960s)"
        },
        "content_types": {
            "old_movies": "Pre-1927 films (always public domain), select 1928-1963 (copyright checked)",
            "old_tv_shows": "1940s-1960s shows from Archive/Prelinger",
            "modern_free": "Pluto TV, FilmOn, YouTube legal channels, indie CC0 films"
        },
        "legal_compliance": [
            "All content verified as legal",
            "Public domain films checked for copyright status",
            "Licensed content from official sources only",
            "No pirated or unauthorized content",
            "Stremio/Kodi add-ons: only legal sources used"
        ],
        "features": [
            "Auto-pull metadata from multiple sources",
            "Copyright verification for old films",
            "Curated legal content only",
            "Modern and classic content mix",
            "Free legal streaming sources"
        ]
    }
