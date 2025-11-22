"""
SportsStream Routes
API endpoints for legal sports streams and public domain content
"""

from fastapi import APIRouter, Query
from typing import Optional
import logging

from services.sportsstream_service import get_sportsstream_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sportsstream", tags=["SportsStream"])

@router.get("/streams")
async def get_streams(sport: Optional[str] = Query(None, description="Filter by sport (e.g., NFL, NBA, Soccer)")):
    """
    Get all available legal sports streams
    
    Sources:
    - Pluto TV (free, legal live sports channels)
    - YouTube (official sports channels and highlights)
    - Twitch (live sports streams)
    
    Optional filter by sport category
    """
    try:
        service = get_sportsstream_service()
        streams = service.get_all_streams(sport)
        
        # Count total streams
        total_streams = sum(len(streams[source]) for source in streams)
        
        return {
            "streams": streams,
            "total_streams": total_streams,
            "sources": ["pluto_tv", "youtube", "twitch"],
            "filter": sport if sport else "all"
        }
    except Exception as e:
        logger.error(f"Failed to get streams: {str(e)}")
        return {
            "streams": {"pluto_tv": [], "youtube": [], "twitch": []},
            "total_streams": 0,
            "error": str(e)
        }

@router.get("/categories")
async def get_categories():
    """
    Get list of available sports categories
    
    Returns all sports that have available streams
    """
    try:
        service = get_sportsstream_service()
        categories = service.get_sports_categories()
        
        return {
            "categories": categories,
            "total_count": len(categories)
        }
    except Exception as e:
        logger.error(f"Failed to get categories: {str(e)}")
        return {
            "categories": [],
            "total_count": 0,
            "error": str(e)
        }

@router.get("/public-domain")
async def get_public_domain():
    """
    Get public domain content sources
    
    Includes:
    - Archive.org sports footage
    - Classic cinema (pre-1927 films)
    - Classic TV shows (1940s-1960s)
    - Prelinger Archives (educational films)
    
    All content is legally available in the public domain
    """
    try:
        service = get_sportsstream_service()
        sources = service.get_public_domain_content()
        
        return {
            "sources": sources,
            "total_count": len(sources),
            "note": "All content is legally available in the public domain"
        }
    except Exception as e:
        logger.error(f"Failed to get public domain content: {str(e)}")
        return {
            "sources": [],
            "total_count": 0,
            "error": str(e)
        }

@router.get("/info")
async def get_platform_info():
    """
    Get information about SportsStream platform
    
    Returns details about legal sources and content policy
    """
    return {
        "platform": "SportsStream",
        "description": "Legal sports streaming and public domain content platform",
        "sources": {
            "pluto_tv": {
                "description": "Free, legal live sports channels",
                "examples": ["CBS Sports HQ", "Fox Sports", "Stadium"]
            },
            "youtube": {
                "description": "Official sports channels and highlights",
                "examples": ["NFL", "NBA", "ESPN", "UEFA"]
            },
            "twitch": {
                "description": "Live sports streams and commentary",
                "examples": ["UFC", "Sports commentary"]
            },
            "public_domain": {
                "description": "Historic sports and classic entertainment",
                "examples": ["Archive.org", "Classic cinema", "Classic TV"]
            }
        },
        "content_policy": "All content is legally available - free sports channels, official highlights, and public domain material",
        "features": [
            "Multi-screen viewer (watch up to 4 streams simultaneously)",
            "Sport category filtering",
            "Legal live streams",
            "Official highlights",
            "Public domain archives"
        ]
    }
