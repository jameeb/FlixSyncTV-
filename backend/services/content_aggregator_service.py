"""
Content Aggregator Service
Auto-pulls legal metadata from licensed sources:
- Pluto TV (modern TV/movies)
- FilmOn (free streaming)
- YouTube (legal channels)
- Archive.org (public domain)
- Prelinger Archives (old TV shows)
- Public Domain films (pre-1927, select 1928-1963)
"""

import os
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

# Storage for aggregated content
AGGREGATED_CONTENT_DIR = Path("/mnt/encrypted_data/aggregated_content")
AGGREGATED_CONTENT_DIR.mkdir(parents=True, exist_ok=True)

# Legal Source Configurations
LEGAL_SOURCES = {
    "pluto_tv": {
        "name": "Pluto TV",
        "type": "live_streaming",
        "license": "Free with ads",
        "base_url": "https://pluto.tv",
        "content_types": ["movies", "tv_shows", "live_tv"],
        "modern": True
    },
    "filmon": {
        "name": "FilmOn",
        "type": "live_streaming",
        "license": "Free with ads",
        "base_url": "https://www.filmon.com",
        "content_types": ["movies", "tv_shows", "live_tv"],
        "modern": True
    },
    "youtube_legal": {
        "name": "YouTube Legal Channels",
        "type": "on_demand",
        "license": "Licensed/Official",
        "base_url": "https://www.youtube.com",
        "content_types": ["movies", "tv_shows"],
        "modern": True,
        "channels": [
            "Crackle",
            "Paramount Movies",
            "MGM",
            "Sony Pictures Entertainment",
            "Warner Bros. Entertainment"
        ]
    },
    "archive_org": {
        "name": "Archive.org",
        "type": "on_demand",
        "license": "Public Domain",
        "base_url": "https://archive.org",
        "content_types": ["movies", "tv_shows"],
        "modern": False,
        "collections": [
            "prelinger",  # Educational/industrial films
            "moviesandfilms",  # Classic films
            "classic_tv",  # Old TV shows
            "feature_films"  # Public domain features
        ]
    },
    "public_domain": {
        "name": "Public Domain Films",
        "type": "on_demand",
        "license": "Public Domain",
        "content_types": ["movies"],
        "modern": False,
        "copyright_rules": {
            "pre_1927": "Always public domain in USA",
            "1928_1963": "Check if copyright renewed",
            "post_1963": "Check specific status"
        }
    },
    "classic_cinema": {
        "name": "Classic Cinema",
        "type": "on_demand",
        "license": "Public Domain",
        "content_types": ["movies"],
        "modern": False,
        "era": "1920s-1960s"
    }
}

# Sample curated legal content (in production, this would be pulled from APIs)
CURATED_LEGAL_CONTENT = {
    "pluto_tv_channels": [
        {
            "id": "pluto_movies_1",
            "title": "Pluto TV Movies",
            "type": "live_tv",
            "genre": ["Movies", "Action", "Comedy"],
            "embed_url": "https://pluto.tv/live-tv/pluto-tv-movies",
            "thumbnail": "https://images.pluto.tv/channels/movies.jpg",
            "source": "Pluto TV",
            "legal": True,
            "license": "Free with ads"
        },
        {
            "id": "pluto_drama_1",
            "title": "Pluto TV Drama",
            "type": "live_tv",
            "genre": ["Drama", "TV Shows"],
            "embed_url": "https://pluto.tv/live-tv/pluto-tv-drama",
            "thumbnail": "https://images.pluto.tv/channels/drama.jpg",
            "source": "Pluto TV",
            "legal": True,
            "license": "Free with ads"
        }
    ],
    "public_domain_movies": [
        {
            "id": "pd_nosferatu_1922",
            "title": "Nosferatu (1922)",
            "type": "movie",
            "year": 1922,
            "genre": ["Horror", "Silent"],
            "description": "Classic silent horror film. Public domain (pre-1927).",
            "video_url": "https://archive.org/download/Nosferatu1922/Nosferatu_512kb.mp4",
            "thumbnail": "https://archive.org/download/Nosferatu1922/Nosferatu.thumbs%2FNosferatu_000001.jpg",
            "source": "Archive.org",
            "legal": True,
            "license": "Public Domain",
            "copyright_status": "Public Domain (Pre-1927)",
            "duration_minutes": 94
        },
        {
            "id": "pd_metropolis_1927",
            "title": "Metropolis (1927)",
            "type": "movie",
            "year": 1927,
            "genre": ["Sci-Fi", "Silent"],
            "description": "Groundbreaking sci-fi film. Public domain (pre-1927).",
            "video_url": "https://archive.org/download/metropolis_1927/metropolis_1927_512kb.mp4",
            "thumbnail": "https://archive.org/download/metropolis_1927/metropolis_1927.thumbs%2Fmetropolis_1927_000001.jpg",
            "source": "Archive.org",
            "legal": True,
            "license": "Public Domain",
            "copyright_status": "Public Domain (Pre-1927)",
            "duration_minutes": 153
        },
        {
            "id": "pd_night_living_dead_1968",
            "title": "Night of the Living Dead (1968)",
            "type": "movie",
            "year": 1968,
            "genre": ["Horror", "Zombie"],
            "description": "Classic zombie film. Public domain due to copyright error.",
            "video_url": "https://archive.org/download/night_of_the_living_dead/night_of_the_living_dead_512kb.mp4",
            "thumbnail": "https://archive.org/download/night_of_the_living_dead/night_of_the_living_dead.thumbs%2Fnight_of_the_living_dead_000001.jpg",
            "source": "Archive.org",
            "legal": True,
            "license": "Public Domain",
            "copyright_status": "Public Domain (Copyright notice omitted)",
            "duration_minutes": 96
        },
        {
            "id": "pd_plan9_1959",
            "title": "Plan 9 from Outer Space (1959)",
            "type": "movie",
            "year": 1959,
            "genre": ["Sci-Fi", "Cult Classic"],
            "description": "Cult classic sci-fi film. Public domain.",
            "video_url": "https://archive.org/download/Plan9FromOuterSpace_728/Plan9FromOuterSpace_512kb.mp4",
            "thumbnail": "https://archive.org/download/Plan9FromOuterSpace_728/Plan9FromOuterSpace.thumbs%2FPlan9FromOuterSpace_000001.jpg",
            "source": "Archive.org",
            "legal": True,
            "license": "Public Domain",
            "copyright_status": "Public Domain (Not renewed)",
            "duration_minutes": 79
        },
        {
            "id": "pd_charade_1963",
            "title": "Charade (1963)",
            "type": "movie",
            "year": 1963,
            "genre": ["Thriller", "Romance"],
            "description": "Audrey Hepburn & Cary Grant thriller. Public domain.",
            "video_url": "https://archive.org/download/Charade_201611/Charade.mp4",
            "thumbnail": "https://archive.org/download/Charade_201611/Charade.thumbs%2FCharade_000001.jpg",
            "source": "Archive.org",
            "legal": True,
            "license": "Public Domain",
            "copyright_status": "Public Domain (Copyright not renewed)",
            "duration_minutes": 113
        }
    ],
    "old_tv_shows": [
        {
            "id": "pd_tv_prelinger_1",
            "title": "Duck and Cover (1952)",
            "type": "tv_show",
            "year": 1952,
            "genre": ["Educational", "Historical"],
            "description": "Civil defense film from Prelinger Archives.",
            "video_url": "https://archive.org/download/DuckandC1951/DuckandC1951_512kb.mp4",
            "thumbnail": "https://archive.org/download/DuckandC1951/DuckandC1951.thumbs%2FDuckandC1951_000001.jpg",
            "source": "Prelinger Archives",
            "legal": True,
            "license": "Public Domain",
            "copyright_status": "Public Domain (Government film)",
            "duration_minutes": 9
        }
    ],
    "youtube_legal": [
        {
            "id": "yt_crackle_sample",
            "title": "Movies from Crackle",
            "type": "channel",
            "genre": ["Movies", "Action", "Comedy"],
            "embed_url": "https://www.youtube.com/channel/UCsRBwvXzckDB2Sp7L45nmDg",
            "thumbnail": "https://yt3.googleusercontent.com/crackle_thumb.jpg",
            "source": "YouTube - Crackle",
            "legal": True,
            "license": "Licensed streaming",
            "description": "Free movies from Sony's Crackle service"
        }
    ]
}


class ContentAggregatorService:
    """Service for aggregating legal content from multiple sources"""
    
    def __init__(self):
        self.sources = LEGAL_SOURCES
        self.curated_content = CURATED_LEGAL_CONTENT
        self.content_cache_file = AGGREGATED_CONTENT_DIR / "aggregated_catalog.json"
    
    def get_all_sources(self) -> Dict[str, Any]:
        """Get information about all legal sources"""
        return self.sources
    
    def get_aggregated_content(
        self,
        content_type: Optional[str] = None,
        source: Optional[str] = None,
        modern_only: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Get aggregated content from all sources
        
        Args:
            content_type: Filter by type (movies, tv_shows, live_tv)
            source: Filter by source (pluto_tv, archive_org, etc)
            modern_only: Only return modern content
        """
        all_content = []
        
        # Combine all curated content
        for source_key, items in self.curated_content.items():
            for item in items:
                # Apply filters
                if content_type and item.get("type") != content_type:
                    continue
                
                if source and item.get("source", "").lower() != source.lower():
                    continue
                
                if modern_only and item.get("year", 2000) < 1990:
                    continue
                
                all_content.append(item)
        
        return all_content
    
    def get_public_domain_movies(self, era: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get public domain movies
        
        Args:
            era: Filter by era (pre_1927, 1928_1963, classic, all)
        """
        pd_movies = self.curated_content.get("public_domain_movies", [])
        
        if not era or era == "all":
            return pd_movies
        
        filtered = []
        for movie in pd_movies:
            year = movie.get("year", 0)
            
            if era == "pre_1927" and year < 1927:
                filtered.append(movie)
            elif era == "1928_1963" and 1928 <= year <= 1963:
                filtered.append(movie)
            elif era == "classic" and year < 1970:
                filtered.append(movie)
        
        return filtered
    
    def get_old_tv_shows(self) -> List[Dict[str, Any]]:
        """Get old TV shows from 1940s-1960s"""
        return self.curated_content.get("old_tv_shows", [])
    
    def get_modern_free_content(self) -> List[Dict[str, Any]]:
        """Get modern free TV shows & movies from legal sources"""
        modern_content = []
        
        # Pluto TV channels
        modern_content.extend(self.curated_content.get("pluto_tv_channels", []))
        
        # YouTube legal channels
        modern_content.extend(self.curated_content.get("youtube_legal", []))
        
        return modern_content
    
    def verify_copyright_status(self, year: int, title: str) -> Dict[str, Any]:
        """
        Verify copyright status based on year and other factors
        
        Note: This is a simplified check. Real implementation should:
        - Check copyright renewal records
        - Verify specific film status
        - Consult legal databases
        """
        status = {
            "year": year,
            "title": title,
            "likely_public_domain": False,
            "reason": "",
            "verification_needed": True
        }
        
        if year < 1927:
            status["likely_public_domain"] = True
            status["reason"] = "Published before 1927 (public domain in USA)"
            status["verification_needed"] = False
        elif 1928 <= year <= 1963:
            status["likely_public_domain"] = False
            status["reason"] = "1928-1963: Check if copyright was renewed"
            status["verification_needed"] = True
        elif year >= 1964:
            status["likely_public_domain"] = False
            status["reason"] = "Post-1963: Likely still under copyright"
            status["verification_needed"] = True
        
        return status
    
    def save_aggregated_catalog(self, content: List[Dict[str, Any]]):
        """Save aggregated content to cache file"""
        cache_data = {
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "content_count": len(content),
            "content": content
        }
        
        with open(self.content_cache_file, 'w') as f:
            json.dump(cache_data, f, indent=2)
        
        logger.info(f"Saved {len(content)} items to aggregated catalog")
    
    def load_aggregated_catalog(self) -> Dict[str, Any]:
        """Load aggregated content from cache"""
        if not self.content_cache_file.exists():
            return {
                "last_updated": None,
                "content_count": 0,
                "content": []
            }
        
        with open(self.content_cache_file, 'r') as f:
            return json.load(f)
    
    def get_content_stats(self) -> Dict[str, Any]:
        """Get statistics about aggregated content"""
        all_content = self.get_aggregated_content()
        
        stats = {
            "total_items": len(all_content),
            "by_type": {},
            "by_source": {},
            "by_license": {},
            "public_domain_count": 0,
            "modern_count": 0
        }
        
        for item in all_content:
            # Count by type
            item_type = item.get("type", "unknown")
            stats["by_type"][item_type] = stats["by_type"].get(item_type, 0) + 1
            
            # Count by source
            source = item.get("source", "unknown")
            stats["by_source"][source] = stats["by_source"].get(source, 0) + 1
            
            # Count by license
            license_type = item.get("license", "unknown")
            stats["by_license"][license_type] = stats["by_license"].get(license_type, 0) + 1
            
            # Count public domain
            if item.get("license") == "Public Domain":
                stats["public_domain_count"] += 1
            
            # Count modern content
            if item.get("year", 0) >= 1990:
                stats["modern_count"] += 1
        
        return stats


# Global service instance
_content_aggregator_service = None

def get_content_aggregator_service() -> ContentAggregatorService:
    """Get or create ContentAggregatorService instance"""
    global _content_aggregator_service
    
    if _content_aggregator_service is None:
        _content_aggregator_service = ContentAggregatorService()
    
    return _content_aggregator_service
