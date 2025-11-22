"""
FlixSyncTV Content Service
Unified content search and request handling
Shows only official FlixSyncTV catalog content
"""

import os
import uuid
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)

# FlixSyncTV Official Catalog
# This is the ONLY source of content - no external links allowed
FLIXSYNC_CATALOG = [
    # Movies - Using public domain and demo videos
    {
        "id": "movie_001",
        "title": "Big Buck Bunny",
        "type": "movie",
        "genre": ["Animation", "Comedy"],
        "year": 2008,
        "duration_minutes": 10,
        "description": "A large and lovable rabbit deals with three tiny bullies. Public domain short film.",
        "rating": "G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/BigBuckBunny.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
        "source": "FlixSyncTV - Public Domain"
    },
    {
        "id": "movie_002",
        "title": "Elephants Dream",
        "type": "movie",
        "genre": ["Animation", "Sci-Fi"],
        "year": 2006,
        "duration_minutes": 11,
        "description": "The first open movie project by Blender Foundation. Public domain.",
        "rating": "PG",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ElephantsDream.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4",
        "source": "FlixSyncTV - Public Domain"
    },
    {
        "id": "movie_003",
        "title": "Sintel",
        "type": "movie",
        "genre": ["Animation", "Fantasy"],
        "year": 2010,
        "duration_minutes": 15,
        "description": "An epic fantasy short film from Blender Foundation. Public domain.",
        "rating": "PG",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/Sintel.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/Sintel.mp4",
        "source": "FlixSyncTV - Public Domain"
    },
    {
        "id": "movie_004",
        "title": "Tears of Steel",
        "type": "movie",
        "genre": ["Sci-Fi", "Action"],
        "year": 2012,
        "duration_minutes": 12,
        "description": "A sci-fi short film featuring a group of warriors. Public domain.",
        "rating": "PG-13",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/TearsOfSteel.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/TearsOfSteel.mp4",
        "source": "FlixSyncTV - Public Domain"
    },
    {
        "id": "movie_005",
        "title": "For Bigger Blazes",
        "type": "movie",
        "genre": ["Documentary"],
        "year": 2015,
        "duration_minutes": 1,
        "description": "Demo video showcasing high quality video streaming.",
        "rating": "G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerBlazes.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
        "source": "FlixSyncTV"
    },
    
    # TV Shows - Using demo content
    {
        "id": "show_001",
        "title": "What is VP9?",
        "type": "series",
        "genre": ["Documentary", "Technology"],
        "year": 2015,
        "seasons": 1,
        "episodes": 1,
        "description": "Learn about VP9 video codec technology",
        "rating": "TV-G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/WhatCarCanYouGetForAGrand.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/WhatCarCanYouGetForAGrand.mp4",
        "source": "FlixSyncTV"
    },
    {
        "id": "show_002",
        "title": "Subaru Outback",
        "type": "series",
        "genre": ["Documentary", "Automotive"],
        "year": 2015,
        "seasons": 1,
        "episodes": 1,
        "description": "Exploring the Subaru Outback",
        "rating": "TV-G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/SubaruOutbackOnStreetAndDirt.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/SubaruOutbackOnStreetAndDirt.mp4",
        "source": "FlixSyncTV"
    },
    {
        "id": "show_003",
        "title": "Volkswagen GTI",
        "type": "series",
        "genre": ["Documentary", "Automotive"],
        "year": 2015,
        "seasons": 1,
        "episodes": 1,
        "description": "Review of the Volkswagen GTI",
        "rating": "TV-G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/VolkswagenGTIReview.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/VolkswagenGTIReview.mp4",
        "source": "FlixSyncTV"
    },
    
    # Sports Content - Using demo/sample videos
    {
        "id": "sports_001",
        "title": "We Are Going On Bullrun",
        "type": "sports",
        "genre": ["Documentary", "Sports"],
        "year": 2015,
        "description": "Documentary about the Bullrun road rally",
        "rating": "TV-G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/WeAreGoingOnBullrun.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/WeAreGoingOnBullrun.mp4",
        "source": "FlixSyncTV"
    },
    {
        "id": "sports_002",
        "title": "For Bigger Fun",
        "type": "sports",
        "genre": ["Sports", "Action"],
        "year": 2015,
        "description": "Action sports highlights",
        "rating": "TV-G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerFun.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4",
        "source": "FlixSyncTV"
    },
    {
        "id": "sports_003",
        "title": "For Bigger Joyrides",
        "type": "sports",
        "genre": ["Sports", "Automotive"],
        "year": 2015,
        "description": "Extreme driving and motorsports",
        "rating": "TV-G",
        "thumbnail": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerJoyrides.jpg",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerJoyrides.mp4",
        "source": "FlixSyncTV"
    }
]


class FlixSyncContentService:
    """Service for FlixSyncTV content management and search"""
    
    def __init__(self):
        self.catalog = FLIXSYNC_CATALOG
    
    def search_content(
        self,
        query: str,
        content_type: Optional[str] = None,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Universal search across FlixSyncTV catalog
        Returns only official FlixSyncTV content
        """
        if not query or not query.strip():
            return []
        
        query = query.lower().strip()
        results = []
        
        for item in self.catalog:
            # Filter by type if specified
            if content_type and item.get("type") != content_type:
                continue
            
            # Calculate match score
            score = self._calculate_match_score(query, item)
            
            if score > 0.3:  # Threshold for relevance
                result = item.copy()
                result["match_score"] = score
                results.append(result)
        
        # Sort by match score (highest first)
        results.sort(key=lambda x: x["match_score"], reverse=True)
        
        # Limit results
        return results[:limit]
    
    def request_content(self, query: str) -> Dict[str, Any]:
        """
        Handle content request and return best match from FlixSyncTV
        Always redirects to FlixSyncTV content only
        """
        # Search for best match
        results = self.search_content(query, limit=1)
        
        if not results:
            return {
                "found": False,
                "message": "Content not found in FlixSyncTV catalog",
                "query": query,
                "suggestion": "Try searching with a different title or browse our catalog"
            }
        
        best_match = results[0]
        
        # Get related content
        related = self.get_related_content(best_match["id"], limit=5)
        
        return {
            "found": True,
            "content": best_match,
            "related": related,
            "message": f"Found '{best_match['title']}' on FlixSyncTV",
            "source": "FlixSyncTV",
            "redirect_url": best_match["video_url"]
        }
    
    def get_content_by_id(self, content_id: str) -> Optional[Dict[str, Any]]:
        """Get specific content by ID from FlixSyncTV catalog"""
        for item in self.catalog:
            if item["id"] == content_id:
                return item.copy()
        return None
    
    def get_related_content(
        self,
        content_id: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get related content from FlixSyncTV catalog only
        Based on genre, type, and other metadata
        """
        content = self.get_content_by_id(content_id)
        
        if not content:
            return []
        
        related = []
        content_genres = set(content.get("genre", []))
        content_type = content.get("type")
        
        for item in self.catalog:
            # Skip the same content
            if item["id"] == content_id:
                continue
            
            # Calculate similarity score
            item_genres = set(item.get("genre", []))
            genre_overlap = len(content_genres & item_genres)
            
            # Prefer same type
            type_match = 1.0 if item.get("type") == content_type else 0.5
            
            # Calculate final score
            score = (genre_overlap * 0.6) + (type_match * 0.4)
            
            if score > 0:
                result = item.copy()
                result["similarity_score"] = score
                related.append(result)
        
        # Sort by similarity
        related.sort(key=lambda x: x["similarity_score"], reverse=True)
        
        return related[:limit]
    
    def get_catalog(
        self,
        content_type: Optional[str] = None,
        genre: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get FlixSyncTV catalog with optional filters
        Always returns only official FlixSyncTV content
        """
        results = []
        
        for item in self.catalog:
            # Filter by type
            if content_type and item.get("type") != content_type:
                continue
            
            # Filter by genre
            if genre and genre not in item.get("genre", []):
                continue
            
            results.append(item.copy())
        
        # Apply limit if specified
        if limit:
            results = results[:limit]
        
        return results
    
    def _calculate_match_score(self, query: str, item: Dict[str, Any]) -> float:
        """Calculate how well a query matches a catalog item"""
        title = item.get("title", "").lower()
        description = item.get("description", "").lower()
        genres = " ".join(item.get("genre", [])).lower()
        
        # Calculate similarity scores
        title_score = SequenceMatcher(None, query, title).ratio()
        description_score = SequenceMatcher(None, query, description).ratio() * 0.5
        genre_score = SequenceMatcher(None, query, genres).ratio() * 0.3
        
        # Check for exact word matches
        query_words = set(query.split())
        title_words = set(title.split())
        word_match = len(query_words & title_words) / len(query_words) if query_words else 0
        
        # Combine scores
        final_score = max(title_score, word_match * 0.8) + description_score + genre_score
        
        return min(final_score, 1.0)  # Cap at 1.0


# Global service instance
_flixsync_content_service = None

def get_flixsync_content_service() -> FlixSyncContentService:
    """Get or create FlixSyncContentService instance"""
    global _flixsync_content_service
    
    if _flixsync_content_service is None:
        _flixsync_content_service = FlixSyncContentService()
    
    return _flixsync_content_service
