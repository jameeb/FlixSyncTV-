"""
Live Sports Engine Service
Dynamic stream management with AI buffer prediction and failover
Supports Private Mode (user streams) and Public Mode (legal sources only)
"""

import os
import uuid
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging
import re

logger = logging.getLogger(__name__)

# Storage directory for streams
STREAMS_DIR = Path("/mnt/encrypted_data/live_sports_streams")
STREAMS_DIR.mkdir(parents=True, exist_ok=True)

# Legal Sports Sources (Embeds only - no scraping)
LEGAL_SPORTS_SOURCES = {
    "pluto_tv_sports": [
        {
            "id": "pluto_nfl",
            "name": "Pluto TV - NFL Channel",
            "sport": "NFL",
            "type": "live",
            "embed_url": "https://pluto.tv/live-tv/nfl-channel",
            "quality": "720p",
            "legal": True
        },
        {
            "id": "pluto_sports",
            "name": "Pluto TV - Sports",
            "sport": "General",
            "type": "live",
            "embed_url": "https://pluto.tv/live-tv/pluto-tv-sports",
            "quality": "720p",
            "legal": True
        }
    ],
    "youtube_sports": [
        {
            "id": "youtube_nfl",
            "name": "NFL Official Channel",
            "sport": "NFL",
            "type": "highlights",
            "embed_url": "https://www.youtube.com/c/NFL",
            "quality": "1080p",
            "legal": True
        },
        {
            "id": "youtube_nba",
            "name": "NBA Official Channel",
            "sport": "NBA",
            "type": "highlights",
            "embed_url": "https://www.youtube.com/c/NBA",
            "quality": "1080p",
            "legal": True
        }
    ],
    "archive_sports": [
        {
            "id": "archive_classic",
            "name": "Archive.org - Classic Sports",
            "sport": "Historical",
            "type": "vod",
            "embed_url": "https://archive.org/details/classic-sports",
            "quality": "variable",
            "legal": True
        }
    ]
}

# Sport categories for auto-tagging
SPORT_CATEGORIES = {
    "NFL": ["football", "nfl", "super bowl", "touchdown"],
    "NBA": ["basketball", "nba", "playoffs", "finals"],
    "UFC": ["ufc", "mma", "fight", "combat"],
    "MLB": ["baseball", "mlb", "world series"],
    "NCAA": ["college", "ncaa", "march madness"],
    "Soccer": ["soccer", "football", "premier league", "champions league"],
    "NHL": ["hockey", "nhl", "stanley cup"]
}


class LiveStream:
    """Represents a live sports stream"""
    
    def __init__(
        self,
        stream_id: str,
        user_id: str,
        title: str,
        stream_url: str,
        sport: str,
        is_private: bool,
        stream_type: str = "hls",  # hls, html5, embed
        quality: str = "720p",
        tags: Optional[List[str]] = None,
        event_date: Optional[datetime] = None,
        teams: Optional[List[str]] = None,
        status: str = "active",
        buffer_health: float = 1.0,
        created_at: Optional[datetime] = None,
        legal: bool = True
    ):
        self.stream_id = stream_id
        self.user_id = user_id
        self.title = title
        self.stream_url = stream_url
        self.sport = sport
        self.is_private = is_private
        self.stream_type = stream_type
        self.quality = quality
        self.tags = tags or []
        self.event_date = event_date or datetime.now(timezone.utc)
        self.teams = teams or []
        self.status = status
        self.buffer_health = buffer_health
        self.created_at = created_at or datetime.now(timezone.utc)
        self.legal = legal
        self.failover_urls = []
        self.bandwidth_history = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "stream_id": self.stream_id,
            "user_id": self.user_id,
            "title": self.title,
            "stream_url": self.stream_url if not self.is_private else "***PRIVATE***",
            "sport": self.sport,
            "is_private": self.is_private,
            "stream_type": self.stream_type,
            "quality": self.quality,
            "tags": self.tags,
            "event_date": self.event_date.isoformat(),
            "teams": self.teams,
            "status": self.status,
            "buffer_health": self.buffer_health,
            "created_at": self.created_at.isoformat(),
            "legal": self.legal
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'LiveStream':
        """Create from dictionary"""
        data = data.copy()
        
        # Parse datetime fields
        if isinstance(data.get('event_date'), str):
            data['event_date'] = datetime.fromisoformat(data['event_date'].replace('Z', '+00:00'))
        if isinstance(data.get('created_at'), str):
            data['created_at'] = datetime.fromisoformat(data['created_at'].replace('Z', '+00:00'))
        
        return cls(**data)
    
    def save(self):
        """Save stream to disk"""
        stream_file = STREAMS_DIR / f"{self.stream_id}.json"
        
        with open(stream_file, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        
        logger.info(f"Saved live stream: {self.stream_id}")


class LiveSportsService:
    """Service for managing live sports streams"""
    
    def __init__(self):
        self.streams_dir = STREAMS_DIR
        self.legal_sources = LEGAL_SPORTS_SOURCES
    
    def add_stream(
        self,
        user_id: str,
        title: str,
        stream_url: str,
        sport: str,
        is_private: bool,
        stream_type: str = "hls",
        quality: str = "720p",
        teams: Optional[List[str]] = None
    ) -> LiveStream:
        """
        Add a new live stream
        Private mode: User provides URL (their responsibility)
        Public mode: Only verified legal sources
        """
        
        # Validate public streams must be legal
        if not is_private:
            if not self._is_legal_source(stream_url):
                raise ValueError("Public streams must be from verified legal sources")
        
        # Generate stream ID
        stream_id = str(uuid.uuid4())
        
        # Auto-tag based on title and sport
        tags = self._auto_tag_event(title, sport)
        
        # Create stream
        stream = LiveStream(
            stream_id=stream_id,
            user_id=user_id,
            title=title,
            stream_url=stream_url,
            sport=sport,
            is_private=is_private,
            stream_type=stream_type,
            quality=quality,
            tags=tags,
            teams=teams or [],
            legal=not is_private or self._is_legal_source(stream_url)
        )
        
        # Save stream
        stream.save()
        
        logger.info(f"Added live stream: {stream_id} (private={is_private})")
        
        return stream
    
    def get_stream(self, stream_id: str, user_id: str) -> Optional[LiveStream]:
        """Get a specific stream"""
        stream_file = self.streams_dir / f"{stream_id}.json"
        
        if not stream_file.exists():
            return None
        
        with open(stream_file, 'r') as f:
            data = json.load(f)
        
        stream = LiveStream.from_dict(data)
        
        # Private streams only accessible by owner
        if stream.is_private and stream.user_id != user_id:
            return None
        
        return stream
    
    def get_streams(
        self,
        user_id: str,
        include_private: bool = True,
        sport: Optional[str] = None
    ) -> List[LiveStream]:
        """
        Get streams
        - Public streams: visible to all
        - Private streams: only to owner
        """
        streams = []
        
        for stream_file in self.streams_dir.glob("*.json"):
            try:
                with open(stream_file, 'r') as f:
                    data = json.load(f)
                
                stream = LiveStream.from_dict(data)
                
                # Filter by sport
                if sport and stream.sport != sport:
                    continue
                
                # Include public streams
                if not stream.is_private:
                    streams.append(stream)
                # Include user's private streams if requested
                elif include_private and stream.user_id == user_id:
                    streams.append(stream)
                    
            except Exception as e:
                logger.error(f"Failed to load stream {stream_file}: {str(e)}")
        
        # Sort by event date (newest first)
        streams.sort(key=lambda s: s.event_date, reverse=True)
        
        return streams
    
    def get_legal_sources(self) -> Dict[str, List[Dict]]:
        """Get all legal streaming sources"""
        return self.legal_sources.copy()
    
    def update_buffer_health(self, stream_id: str, health: float) -> bool:
        """Update stream buffer health (AI prediction)"""
        stream_file = self.streams_dir / f"{stream_id}.json"
        
        if not stream_file.exists():
            return False
        
        with open(stream_file, 'r') as f:
            data = json.load(f)
        
        data['buffer_health'] = max(0.0, min(1.0, health))
        data['updated_at'] = datetime.now(timezone.utc).isoformat()
        
        with open(stream_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        return True
    
    def add_failover_url(self, stream_id: str, failover_url: str) -> bool:
        """Add failover URL for stream recovery"""
        stream_file = self.streams_dir / f"{stream_id}.json"
        
        if not stream_file.exists():
            return False
        
        with open(stream_file, 'r') as f:
            data = json.load(f)
        
        if 'failover_urls' not in data:
            data['failover_urls'] = []
        
        if failover_url not in data['failover_urls']:
            data['failover_urls'].append(failover_url)
        
        with open(stream_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        return True
    
    def delete_stream(self, stream_id: str, user_id: str) -> bool:
        """Delete a stream"""
        stream = self.get_stream(stream_id, user_id)
        
        if not stream:
            return False
        
        # Only owner can delete private streams
        if stream.is_private and stream.user_id != user_id:
            return False
        
        stream_file = self.streams_dir / f"{stream_id}.json"
        stream_file.unlink()
        
        logger.info(f"Deleted live stream: {stream_id}")
        
        return True
    
    def _auto_tag_event(self, title: str, sport: str) -> List[str]:
        """Auto-tag event based on title and sport"""
        title_lower = title.lower()
        tags = [sport.lower()]
        
        # Check for sport-specific keywords
        for category, keywords in SPORT_CATEGORIES.items():
            if sport == category or any(kw in title_lower for kw in keywords):
                tags.append(category.lower())
        
        # Detect teams (simple pattern)
        if " vs " in title_lower or " @ " in title_lower:
            tags.append("game")
        
        # Detect live/replay
        if "live" in title_lower:
            tags.append("live")
        elif "replay" in title_lower or "highlights" in title_lower:
            tags.append("replay")
        
        return list(set(tags))
    
    def _is_legal_source(self, url: str) -> bool:
        """Check if URL is from a legal source"""
        legal_domains = [
            "pluto.tv",
            "youtube.com",
            "youtu.be",
            "twitch.tv",
            "archive.org",
            "localhost"  # For testing
        ]
        
        url_lower = url.lower()
        return any(domain in url_lower for domain in legal_domains)


# Global service instance
_live_sports_service = None

def get_live_sports_service() -> LiveSportsService:
    """Get or create LiveSportsService instance"""
    global _live_sports_service
    
    if _live_sports_service is None:
        _live_sports_service = LiveSportsService()
    
    return _live_sports_service
