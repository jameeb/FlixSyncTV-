"""
IPTV API Routes
Provides access to free, legal IPTV channels from public sources

Sources:
- IPTV-org (https://github.com/iptv-org/iptv)
- Free-TV/IPTV (https://github.com/Free-TV/IPTV)

All channels are legally available and embeddable
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
import logging
from datetime import datetime, timezone

from services.iptv_service import get_iptv_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/iptv", tags=["IPTV Channels"])


@router.get("/channels")
async def get_channels(
    category: Optional[str] = Query(None, description="Filter by category (Sports, News, Entertainment, etc.)"),
    country: Optional[str] = Query(None, description="Filter by country code (US, UK, etc.)"),
    language: Optional[str] = Query(None, description="Filter by language (English, Spanish, etc.)"),
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get free, legal IPTV channels from public sources

    All channels are from IPTV-org and Free-TV/IPTV repositories
    - Legally available
    - No CORS restrictions
    - Embeddable
    - Free to use

    Categories include: Sports, News, Entertainment, Movies, Music, etc.
    """
    try:
        service = get_iptv_service()
        channels = await service.get_channels(
            category=category,
            country=country,
            language=language,
            force_refresh=force_refresh
        )

        return {
            "success": True,
            "source": "IPTV-org & Free-TV/IPTV",
            "total_channels": len(channels),
            "channels": channels,
            "filters": {
                "category": category,
                "country": country,
                "language": language
            },
            "legal_status": "All channels are from public, legal sources",
            "note": "Channels from community-curated GitHub repositories"
        }
    except Exception as e:
        logger.error(f"Error getting IPTV channels: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch IPTV channels")


@router.get("/sports")
async def get_sports_channels(
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get sports channels only

    Returns free, legal sports channels from IPTV-org
    Perfect for SportsStream integration
    """
    try:
        service = get_iptv_service()
        channels = await service.get_sports_channels(force_refresh=force_refresh)

        return {
            "success": True,
            "source": "IPTV-org Sports",
            "total_channels": len(channels),
            "channels": channels,
            "legal_status": "All channels are legally available",
            "features": [
                "No CORS restrictions",
                "Embeddable",
                "Free to use",
                "Community-verified"
            ]
        }
    except Exception as e:
        logger.error(f"Error getting sports channels: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch sports channels")


@router.get("/sports/by-language")
async def get_sports_by_language(
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get sports channels organized by language

    Returns sports channels grouped by language for easy filtering
    Perfect for multi-language SportsStream interface

    Example response:
    {
        "English": [list of English sports channels],
        "Spanish": [list of Spanish sports channels],
        "Arabic": [list of Arabic sports channels],
        ...
    }
    """
    try:
        service = get_iptv_service()
        channels_by_language = await service.get_sports_channels_by_language(force_refresh=force_refresh)

        # Calculate statistics
        total_channels = sum(len(channels) for channels in channels_by_language.values())
        languages = list(channels_by_language.keys())

        return {
            "success": True,
            "source": "IPTV-org Sports",
            "total_channels": total_channels,
            "total_languages": len(languages),
            "languages": languages,
            "channels_by_language": channels_by_language,
            "legal_status": "All channels are legally available",
            "note": "Channels organized by language for easy filtering"
        }
    except Exception as e:
        logger.error(f"Error getting sports by language: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch sports channels by language")


@router.get("/non-sports")
async def get_non_sports_channels(
    category: Optional[str] = Query(None, description="Filter by category (Entertainment, News, Movies, etc.)"),
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get non-sports channels only (for FlixSyncTV)

    Returns channels excluding sports category
    Categories: Entertainment, News, Movies, Music, Kids, Documentary, etc.

    Sports channels are exclusively available in SportsStream
    """
    try:
        service = get_iptv_service()
        all_channels = await service.get_channels(force_refresh=force_refresh)

        # Filter OUT sports channels
        non_sports_channels = [
            ch for ch in all_channels
            if 'sport' not in (ch.get('category') or '').lower()
        ]

        # Apply additional category filter if provided
        if category:
            non_sports_channels = [
                ch for ch in non_sports_channels
                if category.lower() in (ch.get('category') or '').lower()
            ]

        return {
            "success": True,
            "source": "IPTV-org (Non-Sports)",
            "total_channels": len(non_sports_channels),
            "channels": non_sports_channels,
            "filters": {
                "category": category,
                "excluded": "Sports (available in SportsStream)"
            },
            "legal_status": "All channels are legally available",
            "note": "Sports channels are exclusively in SportsStream"
        }
    except Exception as e:
        logger.error(f"Error getting non-sports channels: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch non-sports channels")


@router.get("/non-sports/by-category-language")
async def get_non_sports_by_category_and_language(
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get non-sports channels organized by category and language

    Returns channels organized in a nested structure for FlixSyncTV
    First level: Category (News, Movies, Entertainment, Anime, etc.)
    Second level: Language (English, Spanish, French, etc.)

    Example response:
    {
        "News": {
            "English": [list of English news channels],
            "Spanish": [list of Spanish news channels]
        },
        "Movies": {
            "English": [list of English movie channels],
            "French": [list of French movie channels]
        },
        "Anime": {
            "Japanese": [list of Japanese anime channels],
            "English": [list of English anime channels]
        }
    }

    Sports channels are exclusively in SportsStream
    """
    try:
        service = get_iptv_service()
        organized_channels = await service.get_channels_by_category_and_language(
            exclude_sports=True,
            force_refresh=force_refresh
        )

        # Calculate statistics
        total_channels = 0
        total_categories = len(organized_channels)
        categories = list(organized_channels.keys())
        
        for category_data in organized_channels.values():
            for language_channels in category_data.values():
                total_channels += len(language_channels)

        return {
            "success": True,
            "source": "IPTV-org (Non-Sports)",
            "total_channels": total_channels,
            "total_categories": total_categories,
            "categories": categories,
            "channels_by_category_and_language": organized_channels,
            "legal_status": "All channels are legally available",
            "note": "Organized by category then language. Sports are exclusively in SportsStream."
        }
    except Exception as e:
        logger.error(f"Error getting organized non-sports channels: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch organized channels")


@router.get("/categories")
async def get_categories(
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get list of available channel categories

    Categories are extracted from the IPTV channel metadata
    """
    try:
        service = get_iptv_service()
        categories = await service.get_categories(force_refresh=force_refresh)

        return {
            "success": True,
            "source": "IPTV-org",
            "categories": categories,
            "total_categories": len(categories)
        }
    except Exception as e:
        logger.error(f"Error getting categories: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch categories")


@router.get("/countries")
async def get_countries(
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get list of available countries

    Countries are extracted from the IPTV channel metadata
    """
    try:
        service = get_iptv_service()
        countries = await service.get_countries(force_refresh=force_refresh)

        return {
            "success": True,
            "source": "IPTV-org",
            "countries": countries,
            "total_countries": len(countries)
        }
    except Exception as e:
        logger.error(f"Error getting countries: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch countries")


@router.post("/refresh")
async def refresh_cache():
    """
    Manually refresh the IPTV channel cache

    This will fetch fresh data from all IPTV sources
    Cache is automatically refreshed every 6 hours
    """
    try:
        service = get_iptv_service()
        channels = await service.fetch_all_channels(force_refresh=True)

        return {
            "success": True,
            "message": "IPTV cache refreshed successfully",
            "total_channels": len(channels),
            "refreshed_at": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        logger.error(f"Error refreshing cache: {e}")
        raise HTTPException(status_code=500, detail="Failed to refresh cache")


@router.get("/info")
async def get_info():
    """
    Get information about the IPTV service

    Details about sources, features, and legal status
    """
    return {
        "service": "IPTV Channel Aggregator",
        "description": "Free, legal IPTV channels from community-curated public sources",
        "sources": {
            "iptv_org": {
                "name": "IPTV-org",
                "url": "https://github.com/iptv-org/iptv",
                "description": "Large collection of publicly available IPTV channels worldwide",
                "legal_status": "Only links to officially free public streams",
                "channels": "8000+ channels"
            },
            "free_tv_iptv": {
                "name": "Free-TV/IPTV",
                "url": "https://github.com/Free-TV/IPTV",
                "description": "Free TV channels available over the air or internet",
                "legal_status": "Legally free mainstream channels only",
                "channels": "Community-curated"
            }
        },
        "features": [
            "No CORS restrictions",
            "Embeddable M3U8 streams",
            "HLS.js compatible",
            "Automatic caching (6 hour refresh)",
            "Category and country filtering",
            "Sports, News, Entertainment, Movies, and more"
        ],
        "legal_compliance": [
            "All channels from public, legal sources",
            "Community-verified free streams",
            "No paid or subscription channels",
            "No pirated content",
            "Maintained by open-source community"
        ],
        "technical_details": {
            "format": "M3U8 playlists",
            "protocol": "HLS (HTTP Live Streaming)",
            "compatibility": "Works with HLS.js, Video.js, native HLS players",
            "cache_duration": "6 hours",
            "update_frequency": "Daily (via GitHub repositories)"
        },
        "categories_available": [
            "Sports",
            "News",
            "Entertainment",
            "Movies",
            "Music",
            "Kids",
            "Documentary",
            "General",
            "And more..."
        ]
    }
