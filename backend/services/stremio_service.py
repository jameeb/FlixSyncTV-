import asyncio
import logging
from typing import List, Dict, Any, Optional
import aiohttp
from datetime import datetime, timezone
import re

logger = logging.getLogger(__name__)

class StremioService:
    """Service for aggregating content from Stremio and legal sources"""
    
    def __init__(self, db):
        self.db = db
        self.session = None
        
        # Legal content sources
        self.sources = [
            {
                "name": "Pluto TV",
                "type": "live_tv",
                "url": "https://pluto.tv/api/v2/channels",
                "enabled": True
            },
            {
                "name": "Classic Cinema",
                "type": "vod",
                "category": "public_domain",
                "enabled": True
            },
            {
                "name": "Public Archives",
                "type": "vod",
                "category": "documentary",
                "enabled": True
            }
        ]
    
    async def init_session(self):
        """Initialize HTTP session"""
        if not self.session:
            self.session = aiohttp.ClientSession()
    
    async def close_session(self):
        """Close HTTP session"""
        if self.session:
            await self.session.close()
    
    async def fetch_imdb_rating(self, imdb_id: str) -> Optional[float]:
        """
        Fetch IMDb rating for a title (mocked for now)
        In production, integrate with OMDb API or IMDb datasets
        """
        # Mock implementation - returns random ratings for demo
        # TODO: Replace with real IMDb API integration
        import random
        return round(random.uniform(5.5, 9.5), 1)
    
    async def fetch_content_metadata(self, title: str, year: Optional[int] = None) -> Dict[str, Any]:
        """
        Fetch metadata for a content title
        Mocked implementation - should integrate with OMDb, TMDb, or TVDb
        """
        # Mock metadata
        metadata = {
            "title": title,
            "year": year or 2024,
            "poster": f"https://via.placeholder.com/300x450?text={title.replace(' ', '+')}",
            "plot": f"A compelling story about {title.lower()}",
            "genre": ["Drama", "Action"],
            "director": "Unknown",
            "cast": ["Actor 1", "Actor 2"],
            "runtime": 120,
            "imdb_id": f"tt{hash(title) % 10000000}",
            "imdb_rating": await self.fetch_imdb_rating("tt1234567")
        }
        return metadata
    
    async def fetch_pluto_tv_channels(self) -> List[Dict[str, Any]]:
        """
        Fetch live channels from Pluto TV
        Mocked for development - should integrate with real Pluto TV API
        """
        logger.info("Fetching Pluto TV channels")
        
        # Mock Pluto TV channels
        mock_channels = [
            {
                "id": "pluto-classic-movies",
                "name": "Classic Movies",
                "description": "Timeless cinema from Hollywood's golden age",
                "category": "movies",
                "thumbnail": "https://via.placeholder.com/300x200?text=Classic+Movies",
                "stream_url": "https://stream.example.com/classic-movies",
                "source": "Pluto TV"
            },
            {
                "id": "pluto-documentary",
                "name": "Documentary Channel",
                "description": "Educational documentaries and factual programming",
                "category": "documentary",
                "thumbnail": "https://via.placeholder.com/300x200?text=Documentary",
                "stream_url": "https://stream.example.com/documentary",
                "source": "Pluto TV"
            },
            {
                "id": "pluto-sci-fi",
                "name": "Sci-Fi Classics",
                "description": "Classic science fiction films and series",
                "category": "sci-fi",
                "thumbnail": "https://via.placeholder.com/300x200?text=Sci-Fi",
                "stream_url": "https://stream.example.com/sci-fi",
                "source": "Pluto TV"
            }
        ]
        
        return mock_channels
    
    async def fetch_public_domain_content(self) -> List[Dict[str, Any]]:
        """
        Fetch public domain movies and content
        Mocked for development
        """
        logger.info("Fetching public domain content")
        
        mock_content = [
            {
                "id": "pd-night-of-living-dead",
                "title": "Night of the Living Dead",
                "year": 1968,
                "description": "Classic zombie horror film that's in public domain",
                "category": "horror",
                "duration": 96,
                "thumbnail": "https://via.placeholder.com/300x450?text=Night+of+Living+Dead",
                "video_url": "https://archive.org/download/night_of_the_living_dead",
                "source": "Public Domain",
                "imdb_rating": 7.8
            },
            {
                "id": "pd-metropolis",
                "title": "Metropolis",
                "year": 1927,
                "description": "Iconic silent science fiction film",
                "category": "sci-fi",
                "duration": 153,
                "thumbnail": "https://via.placeholder.com/300x450?text=Metropolis",
                "video_url": "https://archive.org/download/metropolis_1927",
                "source": "Public Domain",
                "imdb_rating": 8.3
            },
            {
                "id": "pd-charade",
                "title": "Charade",
                "year": 1963,
                "description": "Romantic thriller with Audrey Hepburn and Cary Grant",
                "category": "thriller",
                "duration": 113,
                "thumbnail": "https://via.placeholder.com/300x450?text=Charade",
                "video_url": "https://archive.org/download/charade_1963",
                "source": "Public Domain",
                "imdb_rating": 7.9
            },
            {
                "id": "pd-plan-9",
                "title": "Plan 9 from Outer Space",
                "year": 1959,
                "description": "Cult classic sci-fi B-movie",
                "category": "sci-fi",
                "duration": 79,
                "thumbnail": "https://via.placeholder.com/300x450?text=Plan+9",
                "video_url": "https://archive.org/download/plan_9_outer_space",
                "source": "Public Domain",
                "imdb_rating": 6.2
            },
            {
                "id": "pd-his-girl-friday",
                "title": "His Girl Friday",
                "year": 1940,
                "description": "Fast-paced screwball comedy",
                "category": "comedy",
                "duration": 92,
                "thumbnail": "https://via.placeholder.com/300x450?text=His+Girl+Friday",
                "video_url": "https://archive.org/download/his_girl_friday",
                "source": "Public Domain",
                "imdb_rating": 7.9
            }
        ]
        
        return mock_content
    
    async def filter_by_imdb_rating(self, content_list: List[Dict[str, Any]], min_rating: float = 6.0) -> List[Dict[str, Any]]:
        """
        Filter content by minimum IMDb rating
        """
        filtered = []
        for item in content_list:
            rating = item.get('imdb_rating')
            if rating is None:
                # Fetch rating if not present
                imdb_id = item.get('imdb_id')
                if imdb_id:
                    rating = await self.fetch_imdb_rating(imdb_id)
                    item['imdb_rating'] = rating
            
            if rating and rating >= min_rating:
                filtered.append(item)
            else:
                logger.debug(f"Filtered out {item.get('title')} with rating {rating}")
        
        return filtered
    
    async def sync_external_content(self, min_imdb_rating: float = 6.0) -> Dict[str, int]:
        """
        Sync external content to database
        Returns count of synced items
        """
        logger.info(f"Starting external content sync (min IMDb: {min_imdb_rating})")
        
        await self.init_session()
        
        try:
            # Fetch from all sources
            channels = await self.fetch_pluto_tv_channels()
            public_domain = await self.fetch_public_domain_content()
            
            # Filter by IMDb rating
            filtered_content = await self.filter_by_imdb_rating(
                public_domain, 
                min_rating=min_imdb_rating
            )
            
            # Store in database
            synced_count = 0
            
            # Store channels
            for channel in channels:
                existing = await self.db.external_channels.find_one({"id": channel["id"]})
                if not existing:
                    channel['synced_at'] = datetime.now(timezone.utc).isoformat()
                    await self.db.external_channels.insert_one(channel)
                    synced_count += 1
                else:
                    await self.db.external_channels.update_one(
                        {"id": channel["id"]},
                        {"$set": {**channel, "synced_at": datetime.now(timezone.utc).isoformat()}}
                    )
            
            # Store filtered content
            for content in filtered_content:
                existing = await self.db.external_content.find_one({"id": content["id"]})
                if not existing:
                    content['synced_at'] = datetime.now(timezone.utc).isoformat()
                    content['type'] = 'movie'
                    await self.db.external_content.insert_one(content)
                    synced_count += 1
                else:
                    await self.db.external_content.update_one(
                        {"id": content["id"]},
                        {"$set": {**content, "synced_at": datetime.now(timezone.utc).isoformat()}}
                    )
            
            logger.info(f"Synced {synced_count} new items from external sources")
            
            return {
                "channels": len(channels),
                "content": len(filtered_content),
                "total_synced": synced_count
            }
        
        finally:
            await self.close_session()
    
    async def get_external_channels(self) -> List[Dict[str, Any]]:
        """
        Get all synced external channels
        """
        channels = await self.db.external_channels.find({}, {"_id": 0}).to_list(1000)
        return channels
    
    async def get_external_content(self, category: Optional[str] = None, min_rating: float = 6.0) -> List[Dict[str, Any]]:
        """
        Get synced external content with optional filtering
        """
        query = {"imdb_rating": {"$gte": min_rating}}
        if category:
            query["category"] = category
        
        content = await self.db.external_content.find(query, {"_id": 0}).to_list(1000)
        return content
    
    async def search_external_content(self, search_query: str) -> List[Dict[str, Any]]:
        """
        Search external content by title
        """
        # Case-insensitive search
        regex = re.compile(search_query, re.IGNORECASE)
        content = await self.db.external_content.find(
            {"title": regex},
            {"_id": 0}
        ).to_list(1000)
        return content
