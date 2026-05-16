"""
Premium Channels API Routes
Provides access to curated US TV channels
"""

from fastapi import APIRouter, Query
from typing import Optional
import logging

from services.premium_channels_service import get_premium_channels_service
from models.subscription_plans import SubscriptionTier

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/premium-channels", tags=["Premium Channels"])


@router.get("/")
async def get_premium_channels(
    force_refresh: bool = Query(False, description="Force refresh cache"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    limit: int = Query(50, ge=1, le=200, description="Channels per page (max 200)"),
    category: Optional[str] = Query(None, description="Filter by category (news, sports, etc.)"),
    search: Optional[str] = Query(None, description="Search by channel name")
):
    """
    Get curated premium US TV channels with pagination.
    
    Includes major networks: CBS, NBC, ABC, Fox, ESPN, CNN, etc.
    All channels are free, legal, and embeddable from IPTV-org.
    """
    try:
        service = get_premium_channels_service()
        all_channels = await service.get_premium_channels(force_refresh=force_refresh)
        
        # Filter
        filtered = all_channels
        if category:
            cat = category.lower()
            filtered = [c for c in filtered if str(c.get("category", "")).lower() == cat]
        if search:
            q = search.lower()
            filtered = [c for c in filtered if q in str(c.get("name", "")).lower()]
        
        total = len(filtered)
        total_pages = max(1, (total + limit - 1) // limit)
        page = min(page, total_pages) if total else 1
        start = (page - 1) * limit
        end = start + limit
        page_items = filtered[start:end]
        
        return {
            "success": True,
            "source": "IPTV-org (Premium Curated)",
            "total_channels": total,
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
            "channels": page_items,
            "description": "Major US TV networks and cable channels"
        }
    except Exception as e:
        logger.error(f"Error getting premium channels: {e}")
        return {
            "success": False,
            "error": str(e),
            "channels": []
        }


@router.get("/by-category")
async def get_premium_by_category(
    tier: Optional[str] = Query(None, description="Subscription tier (free, basic, plus, premium)"),
    limit: Optional[int] = Query(None, description="Manual channel limit"),
    force_refresh: bool = Query(False, description="Force refresh cache")
):
    """
    Get premium channels organized by category
    
    Categories: News, Sports, Entertainment, Kids, Spanish
    Supports subscription tier filtering
    """
    try:
        service = get_premium_channels_service()
        
        # Parse tier
        subscription_tier = None
        if tier:
            try:
                subscription_tier = SubscriptionTier(tier.lower())
            except ValueError:
                pass
        
        organized = await service.get_premium_by_category(
            force_refresh=force_refresh,
            tier=subscription_tier,
            limit=limit
        )
        
        # Calculate totals
        total_channels = sum(len(channels) for channels in organized.values())
        
        return {
            "success": True,
            "source": "IPTV-org (Premium Curated)",
            "total_channels": total_channels,
            "total_categories": len(organized),
            "categories": list(organized.keys()),
            "channels_by_category": organized,
            "description": "Premium US channels organized by type"
        }
    except Exception as e:
        logger.error(f"Error getting organized premium channels: {e}")
        return {
            "success": False,
            "error": str(e),
            "channels_by_category": {}
        }


@router.get("/validation-stats")
async def get_validation_stats():
    """
    Get stream validation statistics
    Shows how many channels have been validated and success rate
    """
    try:
        service = get_premium_channels_service()
        stats = service.stream_validator.get_validation_stats()
        
        return {
            "success": True,
            "validation_stats": stats,
            "note": "Streams are validated every 12 hours to ensure quality"
        }
    except Exception as e:
        logger.error(f"Error getting validation stats: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.post("/revalidate")
async def revalidate_all_channels():
    """
    Force revalidation of all premium channels
    This may take a few minutes
    """
    try:
        service = get_premium_channels_service()
        
        # Get all channels and revalidate
        channels = await service.get_premium_channels(
            force_refresh=True,
            validate_streams=True
        )
        
        stats = service.stream_validator.get_validation_stats()
        
        return {
            "success": True,
            "message": "Revalidation complete",
            "working_channels": len(channels),
            "validation_stats": stats
        }
    except Exception as e:
        logger.error(f"Error revalidating channels: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/info")
async def get_info():
    """Get information about premium channels service"""
    return {
        "service": "Premium US TV Channels",
        "description": "Curated collection of major US TV networks and cable channels",
        "quality_assurance": "All streams are validated to ensure they work before showing to users",
        "networks_included": [
            "CBS", "NBC", "ABC", "Fox", "Fox News",
            "ESPN", "ESPN2", "MSNBC", "CNN",
            "Univision", "Telemundo",
            "TNT", "TBS", "Hallmark", "HGTV",
            "USA Network", "History Channel", "Discovery",
            "TLC", "Food Network", "A&E", "FX",
            "Nickelodeon", "Cartoon Network", "Disney Channel",
            "And 40+ more popular channels"
        ],
        "categories": [
            "News - ABC News, CBS News, CNN, MSNBC, Fox News, etc.",
            "Sports - ESPN, Fox Sports, NBC Sports, CBS Sports, etc.",
            "Entertainment - TNT, USA, History, Discovery, HGTV, etc.",
            "Kids - Nickelodeon, Cartoon Network, Disney, Nick Jr., etc.",
            "Spanish - Univision, Telemundo, Unimas, ESPN Deportes, etc."
        ],
        "source": "IPTV-org community repository",
        "legal_status": "All channels are free and legally available",
        "validation": "Streams validated every 12 hours - only working channels shown"
    }
