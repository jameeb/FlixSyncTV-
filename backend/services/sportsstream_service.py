"""
SportsStream Service
Manages legal sports streams and public domain content
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class SportsStreamService:
    """
    Service for managing legal sports streams and content
    Uses direct embeds without requiring external APIs
    """
    
    def __init__(self):
        self.pluto_tv_channels = self._init_pluto_channels()
        # YouTube embeds disabled - iframe not allowed
        self.youtube_channels = []
        # Twitch embeds disabled - iframe not allowed
        self.twitch_channels = []
        self.public_domain_sources = self._init_public_domain()
        logger.info("SportsStream Service initialized")
    
    def _init_pluto_channels(self) -> List[Dict[str, Any]]:
        """Initialize Pluto TV sports channels (legal and free)"""
        return [
            {
                "id": "cbs-sports-hq",
                "name": "CBS Sports HQ",
                "description": "24/7 sports news and highlights",
                "sport": "Multi-Sport",
                "embed_url": "https://pluto.tv/live-tv/cbs-sports-hq",
                "logo": "https://images.pluto.tv/channels/5f4d3696d938c900072679fd/colorLogoPNG.png",
                "is_live": True
            },
            {
                "id": "fox-sports",
                "name": "Fox Sports",
                "description": "Live sports coverage and analysis",
                "sport": "Multi-Sport",
                "embed_url": "https://pluto.tv/live-tv/fox-sports",
                "logo": "https://images.pluto.tv/channels/5a74b8e1e98b55148d971d88/colorLogoPNG.png",
                "is_live": True
            },
            {
                "id": "stadium",
                "name": "Stadium",
                "description": "Live sports and original programming",
                "sport": "Multi-Sport",
                "embed_url": "https://pluto.tv/live-tv/stadium",
                "logo": "https://images.pluto.tv/channels/5e98b0447665f0000796d4df/colorLogoPNG.png",
                "is_live": True
            },
            {
                "id": "bein-sports-xtra",
                "name": "beIN SPORTS XTRA",
                "description": "Live soccer and sports coverage",
                "sport": "Soccer",
                "embed_url": "https://pluto.tv/live-tv/bein-sports-xtra",
                "logo": "https://images.pluto.tv/channels/5e80c4a1734a5000078c826a/colorLogoPNG.png",
                "is_live": True
            },
            {
                "id": "mlb",
                "name": "MLB",
                "description": "Classic MLB games and highlights",
                "sport": "Baseball",
                "embed_url": "https://pluto.tv/live-tv/mlb",
                "logo": "https://images.pluto.tv/channels/5d18041b903bb00090e70a07/colorLogoPNG.png",
                "is_live": True
            },
            {
                "id": "fight",
                "name": "FIGHT",
                "description": "Combat sports and fighting",
                "sport": "Combat Sports",
                "embed_url": "https://pluto.tv/live-tv/fight",
                "logo": "https://images.pluto.tv/channels/5d1776b1eb6e5fbe2dcf8f32/colorLogoPNG.png",
                "is_live": True
            }
        ]
    
    def _init_youtube_channels(self) -> List[Dict[str, Any]]:
        """Initialize official YouTube sports channels"""
        return [
            {
                "id": "nfl-youtube",
                "name": "NFL",
                "description": "Official NFL highlights and updates",
                "sport": "NFL",
                "channel_url": "https://www.youtube.com/@NFL",
                "embed_type": "playlist",
                "logo": "https://yt3.googleusercontent.com/ytc/AGIKgqPPg_RjTMI_JaY7mF05Y4TjO_lWRdHqJ0j-qOaWaA=s176-c-k-c0x00ffffff-no-rj",
                "is_live": False
            },
            {
                "id": "nba-youtube",
                "name": "NBA",
                "description": "Official NBA highlights and games",
                "sport": "NBA",
                "channel_url": "https://www.youtube.com/@NBA",
                "embed_type": "playlist",
                "logo": "https://yt3.googleusercontent.com/XrtOY7DzGAL7Fvqp2SK1KPAcOCNhbTxAKW-3qMBYZzOIUJKuZ7PHzqVjHWUEqhp9oC2kWdR3Jg=s176-c-k-c0x00ffffff-no-rj",
                "is_live": False
            },
            {
                "id": "espn-youtube",
                "name": "ESPN",
                "description": "ESPN highlights and sports news",
                "sport": "Multi-Sport",
                "channel_url": "https://www.youtube.com/@ESPN",
                "embed_type": "playlist",
                "logo": "https://yt3.googleusercontent.com/YtsNqkLkQzPGYN7RmZOOhVH-F67jMQMBLlJ11uOvTCaR1gzQrqWCPJqPFXrVMlKBEvw0VDt7=s176-c-k-c0x00ffffff-no-rj",
                "is_live": False
            },
            {
                "id": "uefa-youtube",
                "name": "UEFA",
                "description": "Champions League highlights",
                "sport": "Soccer",
                "channel_url": "https://www.youtube.com/@UEFA",
                "embed_type": "playlist",
                "logo": "https://yt3.googleusercontent.com/ytc/AGIKgqOo0Vn2QF8qnR4WqNPCWkPJjv0b1fIjqBP5FnOz=s176-c-k-c0x00ffffff-no-rj",
                "is_live": False
            },
            {
                "id": "mlb-youtube",
                "name": "MLB",
                "description": "Official MLB highlights",
                "sport": "Baseball",
                "channel_url": "https://www.youtube.com/@MLB",
                "embed_type": "playlist",
                "logo": "https://yt3.googleusercontent.com/ytc/AGIKgqN5qzZCNrwqXbJqJYPRBmqMXdXzqZX8r0PqXMCQ=s176-c-k-c0x00ffffff-no-rj",
                "is_live": False
            }
        ]
    
    def _init_twitch_channels(self) -> List[Dict[str, Any]]:
        """Initialize Twitch sports streams"""
        return [
            {
                "id": "ibai-twitch",
                "name": "Ibai",
                "description": "Sports commentary and events",
                "sport": "Multi-Sport",
                "channel_url": "https://www.twitch.tv/ibai",
                "embed_url": "https://player.twitch.tv/?channel=ibai&parent=localhost",
                "logo": "https://static-cdn.jtvnw.net/jtv_user_pictures/574228be-01ef-4eab-bc0e-a4f6b68bedba-profile_image-150x150.png",
                "is_live": True
            },
            {
                "id": "ufc-twitch",
                "name": "UFC",
                "description": "Official UFC content",
                "sport": "Combat Sports",
                "channel_url": "https://www.twitch.tv/ufc",
                "embed_url": "https://player.twitch.tv/?channel=ufc&parent=localhost",
                "logo": "https://static-cdn.jtvnw.net/jtv_user_pictures/ufc-profile_image-2b3c8e44b0f2e22e-150x150.jpeg",
                "is_live": True
            }
        ]
    
    def _init_public_domain(self) -> List[Dict[str, Any]]:
        """Initialize public domain content sources"""
        return [
            {
                "id": "archive-sports",
                "name": "Archive.org Sports",
                "description": "Historic sports footage and documentaries",
                "type": "archive",
                "url": "https://archive.org/details/sports",
                "content_type": "Historic Sports"
            },
            {
                "id": "archive-cinema",
                "name": "Classic Cinema",
                "description": "Pre-1927 films and public domain movies",
                "type": "archive",
                "url": "https://archive.org/details/moviesandfilms",
                "content_type": "Classic Films"
            },
            {
                "id": "archive-tv",
                "name": "Classic TV Shows",
                "description": "1940s-1960s public domain TV shows",
                "type": "archive",
                "url": "https://archive.org/details/television",
                "content_type": "Classic TV"
            },
            {
                "id": "prelinger",
                "name": "Prelinger Archives",
                "description": "Educational and industrial films",
                "type": "archive",
                "url": "https://archive.org/details/prelinger",
                "content_type": "Educational"
            }
        ]
    
    def get_all_streams(self, sport: Optional[str] = None) -> Dict[str, Any]:
        """Get all available streams, optionally filtered by sport"""
        all_streams = {
            "pluto_tv": self.pluto_tv_channels,
            "youtube": self.youtube_channels,
            "twitch": self.twitch_channels
        }
        
        if sport:
            # Filter by sport
            filtered = {
                "pluto_tv": [ch for ch in self.pluto_tv_channels if sport.lower() in ch["sport"].lower() or ch["sport"] == "Multi-Sport"],
                "youtube": [ch for ch in self.youtube_channels if sport.lower() in ch["sport"].lower() or ch["sport"] == "Multi-Sport"],
                "twitch": [ch for ch in self.twitch_channels if sport.lower() in ch["sport"].lower() or ch["sport"] == "Multi-Sport"]
            }
            return filtered
        
        return all_streams
    
    def get_public_domain_content(self) -> List[Dict[str, Any]]:
        """Get public domain content sources"""
        return self.public_domain_sources
    
    def get_sports_categories(self) -> List[str]:
        """Get list of available sports categories"""
        categories = set()
        
        for channel in self.pluto_tv_channels + self.youtube_channels + self.twitch_channels:
            sport = channel.get("sport", "")
            if sport and sport != "Multi-Sport":
                categories.add(sport)
        
        return sorted(list(categories))


# Global instance
_sportsstream_service = None

def get_sportsstream_service() -> SportsStreamService:
    """Get or create global SportsStream service"""
    global _sportsstream_service
    if _sportsstream_service is None:
        _sportsstream_service = SportsStreamService()
    return _sportsstream_service
