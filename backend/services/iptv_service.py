"""
IPTV Service - Free Legal Streaming Channels
Fetches and parses M3U8 playlists from legal, public IPTV sources

Sources:
- IPTV-org (https://github.com/iptv-org/iptv)
- Free-TV/IPTV (https://github.com/Free-TV/IPTV)

All channels are legally available and embeddable
"""

import os
import re
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
import httpx
from urllib.parse import urlparse, unquote

logger = logging.getLogger(__name__)

# Cache configuration
CACHE_DIR = Path("/mnt/encrypted_data/iptv_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
CHANNELS_CACHE_FILE = CACHE_DIR / "iptv_channels.json"
CACHE_DURATION_HOURS = 6  # Refresh every 6 hours

# IPTV playlist sources (legal, free, publicly available)
IPTV_SOURCES = {
    "iptv_org_sports": {
        "name": "IPTV-org Sports",
        "url": "https://iptv-org.github.io/iptv/categories/sports.m3u",
        "category": "Sports",
        "legal": True,
        "description": "Free sports channels from IPTV-org"
    },
    "iptv_org_news": {
        "name": "IPTV-org News",
        "url": "https://iptv-org.github.io/iptv/categories/news.m3u",
        "category": "News",
        "legal": True,
        "description": "Free news channels from IPTV-org"
    },
    "iptv_org_entertainment": {
        "name": "IPTV-org Entertainment",
        "url": "https://iptv-org.github.io/iptv/categories/entertainment.m3u",
        "category": "Entertainment",
        "legal": True,
        "description": "Free entertainment channels from IPTV-org"
    },
    "iptv_org_movies": {
        "name": "IPTV-org Movies",
        "url": "https://iptv-org.github.io/iptv/categories/movies.m3u",
        "category": "Movies",
        "legal": True,
        "description": "Free movie channels from IPTV-org"
    },
    "iptv_org_usa": {
        "name": "IPTV-org USA",
        "url": "https://iptv-org.github.io/iptv/countries/us.m3u",
        "category": "USA",
        "legal": True,
        "description": "Free US channels from IPTV-org"
    }
}


class IPTVChannel:
    """IPTV Channel model"""
    def __init__(
        self,
        id: str,
        name: str,
        url: str,
        logo: Optional[str] = None,
        group: Optional[str] = None,
        country: Optional[str] = None,
        language: Optional[str] = None,
        tvg_id: Optional[str] = None,
        source: str = "IPTV-org"
    ):
        self.id = id
        self.name = name
        self.url = url
        self.logo = logo
        self.group = group
        self.country = country
        self.language = language
        self.tvg_id = tvg_id
        self.source = source

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "stream_url": self.url,
            "thumbnail": self.logo,
            "category": self.group or "General",
            "country": self.country,
            "language": self.language,
            "tvg_id": self.tvg_id,
            "source": self.source,
            "description": f"{self.name} - {self.group or 'Live TV'}",
            "legal": True,
            "type": "live_tv"
        }


class IPTVService:
    """Service for fetching and managing IPTV channels"""

    def __init__(self):
        self.sources = IPTV_SOURCES
        self.cache_file = CHANNELS_CACHE_FILE

    def parse_m3u_playlist(self, content: str, source_name: str) -> List[IPTVChannel]:
        """
        Parse M3U8 playlist content and extract channel information

        Args:
            content: M3U8 playlist content
            source_name: Name of the source for tracking

        Returns:
            List of IPTVChannel objects
        """
        channels = []
        lines = content.split('\n')
        i = 0

        while i < len(lines):
            line = lines[i].strip()

            # Look for #EXTINF lines (channel metadata)
            if line.startswith('#EXTINF:'):
                # Extract metadata from #EXTINF line
                # Format: #EXTINF:-1 tvg-id="..." tvg-logo="..." group-title="...",Channel Name
                
                # Extract attributes
                tvg_id = None
                tvg_logo = None
                group_title = None
                tvg_country = None
                tvg_language = None
                
                # Extract tvg-id
                tvg_id_match = re.search(r'tvg-id="([^"]*)"', line)
                if tvg_id_match:
                    tvg_id = tvg_id_match.group(1)
                
                # Extract tvg-logo
                tvg_logo_match = re.search(r'tvg-logo="([^"]*)"', line)
                if tvg_logo_match:
                    tvg_logo = tvg_logo_match.group(1)
                
                # Extract group-title
                group_match = re.search(r'group-title="([^"]*)"', line)
                if group_match:
                    group_title = group_match.group(1)
                
                # Extract tvg-country
                country_match = re.search(r'tvg-country="([^"]*)"', line)
                if country_match:
                    tvg_country = country_match.group(1)
                
                # Extract tvg-language
                language_match = re.search(r'tvg-language="([^"]*)"', line)
                if language_match:
                    tvg_language = language_match.group(1)
                
                # Extract channel name (after last comma)
                name_match = re.search(r',(.+)$', line)
                channel_name = name_match.group(1).strip() if name_match else "Unknown Channel"
                
                # Get the next line which should be the stream URL
                i += 1
                if i < len(lines):
                    url = lines[i].strip()
                    
                    # Only add if we have a valid URL
                    if url and not url.startswith('#'):
                        # Generate unique ID
                        channel_id = f"iptv_{hash(url) % 1000000}"
                        
                        channel = IPTVChannel(
                            id=channel_id,
                            name=channel_name,
                            url=url,
                            logo=tvg_logo,
                            group=group_title,
                            country=tvg_country,
                            language=tvg_language,
                            tvg_id=tvg_id,
                            source=source_name
                        )
                        channels.append(channel)
            
            i += 1

        logger.info(f"Parsed {len(channels)} channels from {source_name}")
        return channels

    async def fetch_channels_from_source(self, source_key: str) -> List[IPTVChannel]:
        """
        Fetch channels from a specific IPTV source

        Args:
            source_key: Key of the source in IPTV_SOURCES

        Returns:
            List of IPTVChannel objects
        """
        if source_key not in self.sources:
            logger.error(f"Unknown source: {source_key}")
            return []

        source = self.sources[source_key]
        
        try:
            logger.info(f"Fetching channels from {source['name']}...")
            
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(source['url'])
                response.raise_for_status()
                
                content = response.text
                channels = self.parse_m3u_playlist(content, source['name'])
                
                logger.info(f"Successfully fetched {len(channels)} channels from {source['name']}")
                return channels
                
        except httpx.HTTPError as e:
            logger.error(f"HTTP error fetching from {source['name']}: {e}")
            return []
        except Exception as e:
            logger.error(f"Error fetching from {source['name']}: {e}")
            return []

    async def fetch_all_channels(self, force_refresh: bool = False) -> List[IPTVChannel]:
        """
        Fetch channels from all sources with caching

        Args:
            force_refresh: Force refresh cache ignoring cache duration

        Returns:
            List of all IPTVChannel objects
        """
        # Check cache first
        if not force_refresh and self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    cache_data = json.load(f)
                
                # Check if cache is still valid
                cached_time = datetime.fromisoformat(cache_data.get('cached_at'))
                cache_age = datetime.now(timezone.utc) - cached_time
                
                if cache_age < timedelta(hours=CACHE_DURATION_HOURS):
                    logger.info(f"Using cached IPTV data (age: {cache_age.total_seconds() / 3600:.1f} hours)")
                    channels = [
                        IPTVChannel(
                            id=ch['id'],
                            name=ch['name'],
                            url=ch['stream_url'],
                            logo=ch.get('thumbnail'),
                            group=ch.get('category'),
                            country=ch.get('country'),
                            language=ch.get('language'),
                            tvg_id=ch.get('tvg_id'),
                            source=ch.get('source', 'IPTV')
                        )
                        for ch in cache_data.get('channels', [])
                    ]
                    return channels
            except Exception as e:
                logger.warning(f"Cache read failed, fetching fresh data: {e}")

        # Fetch fresh data from all sources
        all_channels = []
        
        for source_key in self.sources.keys():
            channels = await self.fetch_channels_from_source(source_key)
            all_channels.extend(channels)

        # Remove duplicates based on URL
        seen_urls = set()
        unique_channels = []
        for channel in all_channels:
            if channel.url not in seen_urls:
                seen_urls.add(channel.url)
                unique_channels.append(channel)

        # Cache the results
        cache_data = {
            'cached_at': datetime.now(timezone.utc).isoformat(),
            'total_channels': len(unique_channels),
            'channels': [ch.to_dict() for ch in unique_channels]
        }

        with open(self.cache_file, 'w') as f:
            json.dump(cache_data, f, indent=2)

        logger.info(f"Successfully fetched and cached {len(unique_channels)} unique IPTV channels")
        return unique_channels

    async def get_channels(
        self,
        category: Optional[str] = None,
        country: Optional[str] = None,
        language: Optional[str] = None,
        force_refresh: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Get IPTV channels with optional filters

        Args:
            category: Filter by category (Sports, News, Entertainment, etc.)
            country: Filter by country code
            language: Filter by language
            force_refresh: Force refresh cache

        Returns:
            List of channel dictionaries
        """
        channels = await self.fetch_all_channels(force_refresh=force_refresh)

        # Apply filters
        filtered_channels = channels
        
        if category:
            filtered_channels = [
                ch for ch in filtered_channels
                if ch.group and category.lower() in ch.group.lower()
            ]
        
        if country:
            filtered_channels = [
                ch for ch in filtered_channels
                if ch.country and country.lower() in ch.country.lower()
            ]
        
        if language:
            filtered_channels = [
                ch for ch in filtered_channels
                if ch.language and language.lower() in ch.language.lower()
            ]

        return [ch.to_dict() for ch in filtered_channels]

    async def get_sports_channels(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """Get only sports channels"""
        return await self.get_channels(category="sports", force_refresh=force_refresh)
    
    def detect_language_from_channel(self, channel_dict: Dict[str, Any]) -> str:
        """
        Detect language from channel name, country, or other metadata
        
        Uses heuristics to guess language when not explicitly provided
        """
        channel_name = channel_dict.get('name', '').lower()
        country = (channel_dict.get('country') or '').upper()
        language = channel_dict.get('language') or ''
        
        # If language is already set, normalize and return
        if language:
            language = language.strip()
            if language:
                return language.title()
        
        # Country to language mapping (common cases)
        country_language_map = {
            'US': 'English',
            'GB': 'English',
            'UK': 'English',
            'CA': 'English',
            'AU': 'English',
            'NZ': 'English',
            'IE': 'English',
            'ES': 'Spanish',
            'MX': 'Spanish',
            'AR': 'Spanish',
            'CO': 'Spanish',
            'CL': 'Spanish',
            'PE': 'Spanish',
            'VE': 'Spanish',
            'FR': 'French',
            'DE': 'German',
            'IT': 'Italian',
            'PT': 'Portuguese',
            'BR': 'Portuguese',
            'RU': 'Russian',
            'CN': 'Chinese',
            'JP': 'Japanese',
            'KR': 'Korean',
            'IN': 'Hindi',
            'SA': 'Arabic',
            'AE': 'Arabic',
            'EG': 'Arabic',
            'TR': 'Turkish',
            'PL': 'Polish',
            'NL': 'Dutch',
            'SE': 'Swedish',
            'NO': 'Norwegian',
            'DK': 'Danish',
            'FI': 'Finnish',
            'GR': 'Greek',
            'IL': 'Hebrew',
            'TH': 'Thai',
            'VN': 'Vietnamese',
            'ID': 'Indonesian',
            'MY': 'Malay',
            'PH': 'Filipino'
        }
        
        # Try country mapping
        if country in country_language_map:
            return country_language_map[country]
        
        # Language keyword detection in channel name
        language_keywords = {
            'English': ['espn', 'cbs', 'nbc', 'fox', 'abc', 'usa', 'sports hq', 'network', 'tv'],
            'Spanish': ['deportes', 'espanol', 'latino', 'univision', 'telemundo'],
            'Portuguese': ['esporte', 'globo', 'sportv'],
            'French': ['sport', 'france', 'rmc'],
            'German': ['sport', 'deutschland', 'bundesliga'],
            'Arabic': ['sport', 'sports', 'رياضة', 'العربية'],
            'Italian': ['sport', 'calcio', 'italia'],
            'Turkish': ['spor', 'türk'],
            'Russian': ['спорт', 'sport'],
            'Chinese': ['体育', 'sports', 'cctv'],
            'Japanese': ['スポーツ', 'sports'],
            'Korean': ['스포츠', 'sports'],
            'Hindi': ['sports', 'cricket', 'star']
        }
        
        for lang, keywords in language_keywords.items():
            for keyword in keywords:
                if keyword in channel_name:
                    # Only return if it's a strong match
                    if lang == 'English' and any(k in channel_name for k in ['espn', 'cbs', 'fox', 'nbc']):
                        return lang
                    elif lang != 'English':
                        return lang
        
        # Default to International if we can't determine
        return 'International'
    
    async def get_sports_channels_by_language(self, force_refresh: bool = False) -> Dict[str, List[Dict[str, Any]]]:
        """
        Get sports channels organized by language
        
        Returns:
            Dictionary with language codes as keys and list of channels as values
            Example: {
                "English": [...],
                "Spanish": [...],
                "Arabic": [...]
            }
        """
        sports_channels = await self.get_sports_channels(force_refresh=force_refresh)
        
        # Group channels by language
        channels_by_language = {}
        
        for channel in sports_channels:
            # Detect language using multiple methods
            language = self.detect_language_from_channel(channel)
            
            if language not in channels_by_language:
                channels_by_language[language] = []
            
            # Update channel with detected language
            channel['detected_language'] = language
            channels_by_language[language].append(channel)
        
        # Sort languages alphabetically, but keep English and International first
        sorted_languages = {}
        
        # Priority languages first
        priority_langs = ['English', 'International']
        for lang in priority_langs:
            if lang in channels_by_language:
                sorted_languages[lang] = channels_by_language[lang]
        
        # Then other languages alphabetically
        for lang in sorted(channels_by_language.keys()):
            if lang not in priority_langs:
                sorted_languages[lang] = channels_by_language[lang]
        
        return sorted_languages
    
    async def get_channels_by_category_and_language(
        self, 
        exclude_sports: bool = True,
        force_refresh: bool = False
    ) -> Dict[str, Dict[str, List[Dict[str, Any]]]]:
        """
        Get channels organized by category and language
        
        Returns:
            Nested dictionary: {
                "News": {
                    "English": [...],
                    "Spanish": [...]
                },
                "Movies": {
                    "English": [...],
                    "French": [...]
                },
                ...
            }
        """
        # Get all channels
        all_channels = await self.fetch_all_channels(force_refresh=force_refresh)
        
        # Filter out sports if requested
        if exclude_sports:
            all_channels = [
                ch for ch in all_channels
                if 'sport' not in (ch.group or '').lower()
            ]
        
        # Organize by category then language
        organized = {}
        
        for channel in all_channels:
            # Get category
            category = channel.group or 'General'
            
            # Normalize category name
            category = category.strip()
            if not category:
                category = 'General'
            
            # Detect language
            language = self.detect_language_from_channel(channel.to_dict())
            
            # Create nested structure
            if category not in organized:
                organized[category] = {}
            
            if language not in organized[category]:
                organized[category][language] = []
            
            # Add detected language to channel
            channel_dict = channel.to_dict()
            channel_dict['detected_language'] = language
            organized[category][language].append(channel_dict)
        
        # Sort categories by channel count (most popular first)
        category_counts = {cat: sum(len(langs) for langs in langs_dict.values()) 
                          for cat, langs_dict in organized.items()}
        sorted_categories = dict(sorted(organized.items(), 
                                       key=lambda x: category_counts[x[0]], 
                                       reverse=True))
        
        # Sort languages within each category (English first, then others alphabetically)
        for category in sorted_categories:
            sorted_langs = {}
            priority_langs = ['English', 'International']
            
            # Add priority languages first
            for lang in priority_langs:
                if lang in sorted_categories[category]:
                    sorted_langs[lang] = sorted_categories[category][lang]
            
            # Add other languages alphabetically
            for lang in sorted(sorted_categories[category].keys()):
                if lang not in priority_langs:
                    sorted_langs[lang] = sorted_categories[category][lang]
            
            sorted_categories[category] = sorted_langs
        
        return sorted_categories

    async def get_categories(self, force_refresh: bool = False) -> List[str]:
        """Get list of available categories"""
        channels = await self.fetch_all_channels(force_refresh=force_refresh)
        
        categories = set()
        for ch in channels:
            if ch.group:
                categories.add(ch.group)
        
        return sorted(list(categories))

    async def get_countries(self, force_refresh: bool = False) -> List[str]:
        """Get list of available countries"""
        channels = await self.fetch_all_channels(force_refresh=force_refresh)
        
        countries = set()
        for ch in channels:
            if ch.country:
                countries.add(ch.country)
        
        return sorted(list(countries))


# Global service instance
_iptv_service = None


def get_iptv_service() -> IPTVService:
    """Get or create IPTVService instance"""
    global _iptv_service
    
    if _iptv_service is None:
        _iptv_service = IPTVService()
    
    return _iptv_service
