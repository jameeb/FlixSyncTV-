"""
Content Aggregator API Routes
Fetches legal content from Pluto TV API and other sources
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta, timezone
import logging
import httpx
import asyncio
from pathlib import Path
import json

from services.content_aggregator_service import get_content_aggregator_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/content-aggregator", tags=["Content Aggregator"])

# Cache configuration
CACHE_DIR = Path("/mnt/encrypted_data/aggregator_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
PLUTO_CACHE_FILE = CACHE_DIR / "pluto_channels_cache.json"
CACHE_DURATION_HOURS = 1  # Refresh cache every hour

# Pluto TV API Configuration
PLUTO_TV_API_BASE = "https://api.pluto.tv"
PLUTO_TV_CHANNELS_ENDPOINT = f"{PLUTO_TV_API_BASE}/v2/channels"


class PlutoTVChannel(BaseModel):
    """Pluto TV channel model"""
    id: str
    name: str
    description: Optional[str] = ""
    category: Optional[str] = "General"
    thumbnail: Optional[str] = None
    stream_url: Optional[str] = None
    current_program: Optional[Dict[str, Any]] = None
    next_program: Optional[Dict[str, Any]] = None
    slug: Optional[str] = None


async def fetch_pluto_tv_channels(force_refresh: bool = False) -> List[PlutoTVChannel]:
    """
    Fetch channels from Pluto TV API with caching
    
    Args:
        force_refresh: Force refresh cache ignoring cache duration
    
    Returns:
        List of PlutoTVChannel objects
    """
    # Check cache first
    if not force_refresh and PLUTO_CACHE_FILE.exists():
        try:
            with open(PLUTO_CACHE_FILE, 'r') as f:
                cache_data = json.load(f)
            
            # Check if cache is still valid
            cached_time = datetime.fromisoformat(cache_data.get('cached_at'))
            cache_age = datetime.now(timezone.utc) - cached_time
            
            if cache_age < timedelta(hours=CACHE_DURATION_HOURS):
                logger.info(f"Using cached Pluto TV data (age: {cache_age.total_seconds() / 60:.1f} minutes)")
                return [PlutoTVChannel(**ch) for ch in cache_data.get('channels', [])]
        except Exception as e:
            logger.warning(f"Cache read failed, fetching fresh data: {e}")
    
    # Fetch fresh data from Pluto TV API
    try:
        logger.info("Fetching fresh data from Pluto TV API...")
        
        # Calculate time window for EPG data (current time + 8 hours)
        now = datetime.now(timezone.utc)
        start_time = now - timedelta(minutes=now.minute % 30, seconds=now.second, microseconds=now.microsecond)
        stop_time = start_time + timedelta(hours=8)
        
        epg_begin = start_time.strftime("%Y-%m-%dT%H:%M:%S-00:00")
        epg_end = stop_time.strftime("%Y-%m-%dT%H:%M:%S-00:00")
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                PLUTO_TV_CHANNELS_ENDPOINT,
                params={
                    "start": epg_begin,
                    "stop": epg_end
                }
            )
            response.raise_for_status()
            channels_data = response.json()
        
        # Parse channels
        channels = []
        for ch_data in channels_data:
            try:
                # Extract stream URL from stitched.urls (correct format from Pluto TV API)
                stream_url = None
                stitched = ch_data.get('stitched', {})
                if stitched and 'urls' in stitched:
                    urls = stitched.get('urls', [])
                    for url_obj in urls:
                        if url_obj.get('type') == 'hls':
                            raw_url = url_obj.get('url', '')
                            # Update URL parameters with proper values for better compatibility
                            if raw_url:
                                # Replace empty deviceId with a generated one for better stream access
                                import uuid
                                device_id = str(uuid.uuid4())
                                stream_url = raw_url.replace('deviceId=unknown', f'deviceId={device_id}')
                                stream_url = stream_url.replace('appName=&', 'appName=web&')
                                stream_url = stream_url.replace('appVersion=unknown', 'appVersion=1.0.0')
                                stream_url = stream_url.replace('deviceType=&', 'deviceType=web&')
                            break
                
                # Extract channel info
                channel = PlutoTVChannel(
                    id=ch_data.get('_id', ch_data.get('id', 'unknown')),
                    name=ch_data.get('name', 'Unknown Channel'),
                    description=ch_data.get('summary', ch_data.get('description', '')),
                    category=ch_data.get('category', 'General'),
                    thumbnail=ch_data.get('images', [{}])[0].get('url') if ch_data.get('images') else None,
                    stream_url=stream_url,
                    slug=ch_data.get('slug', '')
                )
                
                # Extract current program info
                timelines = ch_data.get('timelines', [])
                if timelines:
                    current_time = datetime.now(timezone.utc)
                    
                    for i, program in enumerate(timelines):
                        start = datetime.fromisoformat(program.get('start', '').replace('Z', '+00:00'))
                        stop = datetime.fromisoformat(program.get('stop', '').replace('Z', '+00:00'))
                        
                        if start <= current_time < stop:
                            # This is the current program
                            channel.current_program = {
                                'title': program.get('title', 'Unknown'),
                                'episode': program.get('episode', {}),
                                'start': start.isoformat(),
                                'stop': stop.isoformat()
                            }
                            
                            # Next program is the following one
                            if i + 1 < len(timelines):
                                next_program = timelines[i + 1]
                                channel.next_program = {
                                    'title': next_program.get('title', 'Unknown'),
                                    'episode': next_program.get('episode', {}),
                                    'start': datetime.fromisoformat(next_program.get('start', '').replace('Z', '+00:00')).isoformat(),
                                    'stop': datetime.fromisoformat(next_program.get('stop', '').replace('Z', '+00:00')).isoformat()
                                }
                            break
                
                channels.append(channel)
            except Exception as e:
                logger.warning(f"Error parsing channel {ch_data.get('name', 'unknown')}: {e}")
                continue
        
        # Cache the results
        cache_data = {
            'cached_at': datetime.now(timezone.utc).isoformat(),
            'channels': [ch.model_dump() for ch in channels]
        }
        
        with open(PLUTO_CACHE_FILE, 'w') as f:
            json.dump(cache_data, f, indent=2)
        
        logger.info(f"Successfully fetched and cached {len(channels)} Pluto TV channels")
        return channels
        
    except httpx.HTTPError as e:
        logger.error(f"HTTP error fetching Pluto TV channels: {e}")
        raise HTTPException(status_code=503, detail="Failed to fetch Pluto TV channels")
    except Exception as e:
        logger.error(f"Error fetching Pluto TV channels: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/pluto-tv/channels")
async def get_pluto_tv_channels(
    category: Optional[str] = Query(None, description="Filter by category"),
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """Get Pluto TV live channels with EPG data"""
    try:
        channels = await fetch_pluto_tv_channels(force_refresh=force_refresh)
        
        # Apply category filter
        if category:
            channels = [ch for ch in channels if ch.category and category.lower() in ch.category.lower()]
        
        # Get cache age
        cache_age_minutes = None
        if PLUTO_CACHE_FILE.exists():
            with open(PLUTO_CACHE_FILE, 'r') as f:
                cache_data = json.load(f)
                cached_time = datetime.fromisoformat(cache_data.get('cached_at'))
                cache_age = datetime.now(timezone.utc) - cached_time
                cache_age_minutes = int(cache_age.total_seconds() / 60)
        
        return {
            "success": True,
            "source": "Pluto TV",
            "total_channels": len(channels),
            "cache_age_minutes": cache_age_minutes,
            "channels": [ch.model_dump() for ch in channels],
            "note": "Live TV channels from Pluto TV with current program info"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in get_pluto_tv_channels: {e}")
        raise HTTPException(status_code=500, detail="Failed to get channels")


@router.get("/pluto-tv/categories")
async def get_pluto_tv_categories():
    """Get available categories from Pluto TV"""
    try:
        channels = await fetch_pluto_tv_channels()
        
        # Extract unique categories
        categories = set()
        for ch in channels:
            if ch.category:
                categories.add(ch.category)
        
        return {
            "success": True,
            "source": "Pluto TV",
            "categories": sorted(list(categories)),
            "total_categories": len(categories)
        }
    except Exception as e:
        logger.error(f"Error getting categories: {e}")
        raise HTTPException(status_code=500, detail="Failed to get categories")


@router.get("/sources")
async def get_sources():
    """
    Get information about all legal content sources
    
    Sources include:
    - Pluto TV (modern TV/movies with ads) - Real-time API integration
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
            "total_sources": len(sources),
            "note": "Pluto TV data fetched in real-time with caching"
        }
    except Exception as e:
        logger.error(f"Failed to get sources: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get sources")


@router.get("/content")
async def get_content(
    content_type: Optional[str] = Query(None, description="Filter by type: movies, tv_shows, live_tv, channel"),
    source: Optional[str] = Query(None, description="Filter by source: pluto_tv, archive_org, etc"),
    modern_only: bool = Query(False, description="Only return modern content (1990+)"),
    include_pluto: bool = Query(True, description="Include live Pluto TV channels (real-time)")
):
    """
    Get aggregated legal content from all sources
    
    All content is verified legal:
    - Licensed (Pluto TV - real-time API)
    - Public Domain (pre-1927, verified 1928-1963)
    - Free with ads (legal streaming services)
    
    NEW: Includes real-time Pluto TV channel data with EPG
    """
    try:
        service = get_content_aggregator_service()
        
        # Get curated content from service
        curated_content = service.get_aggregated_content(
            content_type=content_type,
            source=source,
            modern_only=modern_only
        )
        
        all_content = list(curated_content)
        
        # Add Pluto TV channels if requested and not filtered out
        if include_pluto and (not content_type or content_type in ["live_tv", "channel"]):
            try:
                pluto_channels = await fetch_pluto_tv_channels()
                
                # Convert to standard format
                for ch in pluto_channels:
                    all_content.append({
                        "id": f"pluto_{ch.id}",
                        "title": ch.name,
                        "type": "live_tv",
                        "genre": [ch.category] if ch.category else ["General"],
                        "description": ch.description,
                        "thumbnail": ch.thumbnail,
                        "stream_url": ch.stream_url,
                        "source": "Pluto TV",
                        "legal": True,
                        "license": "Free with ads",
                        "current_program": ch.current_program,
                        "next_program": ch.next_program
                    })
            except Exception as e:
                logger.warning(f"Failed to fetch Pluto TV channels: {e}")
        
        # Apply source filter after adding Pluto
        if source:
            all_content = [item for item in all_content if item.get("source", "").lower() == source.lower()]
        
        return {
            "success": True,
            "content": all_content,
            "total_items": len(all_content),
            "sources": list(set(item.get("source", "Unknown") for item in all_content)),
            "filters": {
                "content_type": content_type,
                "source": source,
                "modern_only": modern_only,
                "include_pluto": include_pluto
            }
        }
    except Exception as e:
        logger.error(f"Failed to get content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get content")


@router.get("/public-domain/movies")
async def get_public_domain_movies(
    era: Optional[str] = Query("all", description="Filter by era: pre_1927, 1928_1963, classic, all")
):
    """
    Get public domain movies from Archive.org
    
    Eras:
    - pre_1927: Always public domain in USA
    - 1928_1963: Selected films where copyright was not renewed
    - classic: All pre-1970 public domain films
    - all: All public domain content
    
    All items verified as public domain
    """
    try:
        service = get_content_aggregator_service()
        movies = service.get_public_domain_movies(era=era)
        
        return {
            "success": True,
            "source": "Archive.org",
            "era_filter": era or "all",
            "movies": movies,
            "total_movies": len(movies),
            "note": "All films verified as public domain"
        }
    except Exception as e:
        logger.error(f"Failed to get public domain content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get public domain content")


@router.get("/old-tv-shows")
async def get_old_tv_shows():
    """Get classic TV shows from public archives"""
    try:
        service = get_content_aggregator_service()
        shows = service.get_old_tv_shows()
        
        return {
            "success": True,
            "tv_shows": shows,
            "total_shows": len(shows),
            "era": "classic",
            "note": "Public domain and educational content"
        }
    except Exception as e:
        logger.error(f"Failed to get old TV shows: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get old TV shows")


@router.get("/modern-free")
async def get_modern_free(include_pluto_realtime: bool = Query(True, description="Include real-time Pluto TV channels")):
    """
    Get modern free TV shows & movies
    
    Sources:
    - Pluto TV (free with ads) - Real-time API integration
    - YouTube Legal Channels (Crackle, Paramount, etc)
    
    All legal and licensed
    """
    try:
        service = get_content_aggregator_service()
        content = list(service.get_modern_free_content())
        
        # Add real-time Pluto TV channels if requested
        if include_pluto_realtime:
            try:
                pluto_channels = await fetch_pluto_tv_channels()
                for ch in pluto_channels:
                    content.append({
                        "id": f"pluto_{ch.id}",
                        "title": ch.name,
                        "type": "live_tv",
                        "genre": [ch.category] if ch.category else ["General"],
                        "description": ch.description,
                        "thumbnail": ch.thumbnail,
                        "stream_url": ch.stream_url,
                        "source": "Pluto TV",
                        "legal": True,
                        "license": "Free with ads",
                        "current_program": ch.current_program
                    })
            except Exception as e:
                logger.warning(f"Failed to add real-time Pluto TV: {e}")
        
        return {
            "success": True,
            "content": content,
            "total_items": len(content),
            "note": "All content legally licensed or free with ads. Pluto TV data is real-time."
        }
    except Exception as e:
        logger.error(f"Failed to get modern free content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get modern free content")


@router.post("/refresh-cache")
async def refresh_content_cache():
    """
    Manually trigger cache refresh for Pluto TV channels
    
    Returns:
        Status of cache refresh operation
    """
    try:
        channels = await fetch_pluto_tv_channels(force_refresh=True)
        
        return {
            "success": True,
            "message": "Cache refreshed successfully",
            "channels_cached": len(channels),
            "cached_at": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        logger.error(f"Error refreshing cache: {e}")
        raise HTTPException(status_code=500, detail="Failed to refresh cache")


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
    
    Includes real-time Pluto TV channel count
    """
    try:
        service = get_content_aggregator_service()
        stats = service.get_content_stats()
        
        # Add Pluto TV stats
        try:
            pluto_channels = await fetch_pluto_tv_channels()
            stats["pluto_tv_channels_live"] = len(pluto_channels)
            stats["pluto_tv_data_source"] = "Real-time API"
        except Exception as e:
            logger.warning(f"Failed to get Pluto TV stats: {e}")
            stats["pluto_tv_channels_live"] = "unavailable"
        
        return {
            "success": True,
            "stats": stats,
            "note": "Pluto TV stats are fetched in real-time"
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
        "description": "Auto-pulls legal metadata from licensed sources with real-time API integration",
        "sources": {
            "pluto_tv": {
                "type": "Live TV Channels",
                "integration": "Real-time Pluto TV API",
                "features": ["Live EPG data", "Current/Next program info", "Automatic caching"],
                "update_frequency": "Every hour (or on-demand refresh)"
            },
            "archive_org": {
                "type": "Public Domain Movies",
                "features": ["Pre-1927 films", "Selected 1928-1963 films", "Classic cinema"],
                "copyright_status": "Verified public domain"
            },
            "prelinger_archives": {
                "type": "Classic TV Shows",
                "features": ["1940s-1960s content", "Educational films", "Historical content"],
                "copyright_status": "Public domain"
            }
        },
        "content_types": {
            "live_tv": "Pluto TV channels with real-time EPG (Electronic Program Guide)",
            "old_movies": "Pre-1927 films (always public domain), select 1928-1963 (copyright checked)",
            "old_tv_shows": "1940s-1960s shows from Archive/Prelinger",
            "modern_free": "Pluto TV channels (real-time API)"
        },
        "legal_compliance": [
            "All content verified as legal",
            "Public domain films checked for copyright status",
            "Licensed content from official sources only (Pluto TV API)",
            "No pirated or unauthorized content",
            "Real-time data from legal streaming APIs"
        ],
        "features": [
            "Real-time Pluto TV channel fetching via public API",
            "Automatic caching with hourly refresh",
            "Extended metadata (EPG, thumbnails, categories, current/next programs)",
            "Public domain content verification",
            "Copyright verification for old films",
            "Multiple content filtering options",
            "Manual cache refresh capability"
        ],
        "api_integration": {
            "pluto_tv": {
                "endpoint": "https://api.pluto.tv/v2/channels",
                "auth_required": False,
                "rate_limiting": "Automatic caching to minimize requests",
                "cache_duration": "1 hour"
            }
        }
    }
