"""
Premium Channels Service
Curates popular US TV channels from IPTV sources
Supports subscription tier filtering
Validates streams to ensure they work
"""

from typing import List, Dict, Any, Optional
import logging
from services.iptv_service import get_iptv_service
from services.stream_validator import get_stream_validator
from models.subscription_plans import SubscriptionTier, get_max_channels_for_tier

logger = logging.getLogger(__name__)

# Premium channel keywords (major US networks and cable channels)
PREMIUM_CHANNEL_KEYWORDS = [
    # Major Networks
    'CBS', 'NBC', 'ABC', 'Fox News', 'Fox Sports', 'Fox ',
    
    # Sports
    'ESPN', 'TNT', 'TBS',
    
    # News
    'CNN', 'MSNBC', 'Newsmax',
    
    # Spanish
    'Univision', 'Telemundo', 'Unimas',
    
    # Entertainment
    'ION Television', 'Hallmark', 'HGTV', 'USA Network', 'History',
    'MeTV', 'Discovery', 'INSP', 'TLC', 'Food Network', 'Grit',
    'The CW', 'Bravo', 'Investigation Discovery', 'TV Land',
    'A&E', 'FX', 'Paramount', 'Lifetime', 'Game Show', 'AMC',
    'We TV', 'Reelz', 'Oxygen', 'Syfy', 'BET', 'Bounce TV',
    'Nat Geo', 'MTV', 'Adult Swim', 'Nick at Nite', 'Freeform',
    'Comedy Central',
    
    # Kids
    'Nickelodeon', 'Cartoon Network', 'Nick Jr', 'Disney Channel',
    'Disney Jr', 'Nicktoons', 'Universal Kids'
]


class PremiumChannelsService:
    """Service for managing premium US TV channels"""
    
    def __init__(self):
        self.iptv_service = get_iptv_service()
        self.stream_validator = get_stream_validator()
    
    async def get_premium_channels(
        self, 
        force_refresh: bool = False,
        tier: Optional[SubscriptionTier] = None,
        limit: Optional[int] = None,
        validate_streams: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Get curated premium US channels from IPTV sources
        
        Args:
            force_refresh: Force cache refresh
            tier: Subscription tier (limits channel count)
            limit: Manual limit override
            validate_streams: Validate streams are working (default True)
        
        Returns only channels matching major US networks and cable channels
        """
        # Get all IPTV channels
        all_channels = await self.iptv_service.fetch_all_channels(force_refresh=force_refresh)
        
        # Filter for premium channels
        premium_channels = []
        seen_names = set()  # Avoid duplicates
        
        for channel in all_channels:
            channel_dict = channel.to_dict()
            channel_name = channel_dict.get('name', '').lower()
            stream_url = channel_dict.get('stream_url', '')
            
            # Skip Pluto TV channels - URLs are consistently dead/404
            if 'pluto.tv' in stream_url.lower():
                continue
            
            # Skip HTTP-only streams (mixed content blocked by browsers on HTTPS sites)
            if stream_url.startswith('http://'):
                logger.debug(f"Skipping HTTP-only stream: {channel_name}")
                continue
            
            # Skip MJH.nz streams - they use HEVC codecs not supported in most browsers
            if 'mjh.nz' in stream_url.lower():
                logger.debug(f"Skipping HEVC stream: {channel_name}")
                continue
            
            # Skip moveonjoy.com streams - they use incompatible HEVC/H.265 codecs
            if 'moveonjoy.com' in stream_url.lower():
                logger.debug(f"Skipping moveonjoy stream (HEVC): {channel_name}")
                continue
            
            # Skip uplynk.com streams - they often use incompatible codecs
            if 'uplynk.com' in stream_url.lower():
                logger.debug(f"Skipping uplynk stream (codec issues): {channel_name}")
                continue
            
            # Skip tvpass.org streams - often have codec compatibility issues
            if 'tvpass.org' in stream_url.lower():
                logger.debug(f"Skipping tvpass stream (codec issues): {channel_name}")
                continue
            
            # Skip klowdtv.com streams - frequently have playback issues
            if 'klowdtv.com' in stream_url.lower():
                logger.debug(f"Skipping klowdtv stream: {channel_name}")
                continue
            
            # Check if channel matches any premium keyword
            for keyword in PREMIUM_CHANNEL_KEYWORDS:
                if keyword.lower() in channel_name:
                    # Avoid duplicates
                    if channel_name not in seen_names:
                        seen_names.add(channel_name)
                        premium_channels.append(channel_dict)
                        break
        
        logger.info(f"Found {len(premium_channels)} premium channels before validation")
        
        # Validate streams to filter out non-working channels
        if validate_streams:
            logger.info("Validating premium channel streams...")
            premium_channels = await self.stream_validator.filter_working_channels(
                premium_channels,
                validate_all=force_refresh
            )
            logger.info(f"After validation: {len(premium_channels)} working channels")
        
        # Apply tier-based limit
        if tier:
            max_channels = get_max_channels_for_tier(tier)
            if max_channels > 0:
                premium_channels = premium_channels[:max_channels]
        elif limit:
            premium_channels = premium_channels[:limit]
        
        return premium_channels
    
    async def get_premium_by_category(
        self, 
        force_refresh: bool = False,
        tier: Optional[SubscriptionTier] = None,
        limit: Optional[int] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Get premium channels organized by category
        
        Args:
            force_refresh: Force cache refresh
            tier: Subscription tier (limits channel count)
            limit: Manual limit override
        
        Categories: News, Sports, Entertainment, Kids, Spanish
        """
        premium_channels = await self.get_premium_channels(
            force_refresh=force_refresh,
            tier=tier,
            limit=limit
        )
        
        organized = {
            'News': [],
            'Sports': [],
            'Entertainment': [],
            'Kids': [],
            'Spanish': []
        }
        
        for channel in premium_channels:
            name = channel.get('name', '').lower()
            category = channel.get('category', '').lower()
            
            # Categorize channels
            if any(k in name for k in ['news', 'cnn', 'msnbc', 'newsmax', 'abc news', 'cbs news', 'nbc news']):
                organized['News'].append(channel)
            elif any(k in name for k in ['espn', 'sports', 'fox sports', 'nbc sports', 'cbs sports']):
                organized['Sports'].append(channel)
            elif any(k in name for k in ['nickelodeon', 'cartoon', 'nick jr', 'disney', 'nicktoons', 'universal kids']):
                organized['Kids'].append(channel)
            elif any(k in name for k in ['univision', 'telemundo', 'unimas', 'español', 'deportes']):
                organized['Spanish'].append(channel)
            else:
                organized['Entertainment'].append(channel)
        
        # Remove empty categories
        return {k: v for k, v in organized.items() if v}


# Global service instance
_premium_service = None


def get_premium_channels_service() -> PremiumChannelsService:
    """Get or create PremiumChannelsService instance"""
    global _premium_service
    
    if _premium_service is None:
        _premium_service = PremiumChannelsService()
    
    return _premium_service
