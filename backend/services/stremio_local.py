"""
Enhanced Stremio Service with Local Scrapers
No external APIs - 100% local processing
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import aiohttp
from bs4 import BeautifulSoup
import json
import re

# Import local scrapers
try:
    from imdb import Cinemagoer  # IMDb scraper
except ImportError:
    Cinemagoer = None
    logger.warning("Cinemagoer not installed - IMDb scraping disabled")

logger = logging.getLogger(__name__)

class StremioLocalService:
    """
    Enhanced Stremio service with local content aggregation
    Sources: Internet Archive, YouTube RSS, Public Domain content
    Metadata: Local IMDb scraping via Cinemagoer
    """
    
    def __init__(self, db):
        self.db = db
        self.session = None
        self.ia = Cinemagoer() if Cinemagoer else None
        
        # Content sources (no API keys needed)
        self.sources = {
            "internet_archive": {
                "name": "Internet Archive",
                "base_url": "https://archive.org",
                "api_url": "https://archive.org/advancedsearch.php",
                "enabled": True
            },
            "youtube_rss": {
                "name": "YouTube (RSS)",
                "enabled": True,
                "channels": [
                    "UCf0nP-9fWOkb2iWOYaYJn4g",  # Public Domain Movies
                    "UCzp_ftFB_a3nJrEFSN3Iq-A",  # Classic Cinema
                ]
            },
            "public_domain_lists": {
                "name": "Curated Public Domain",
                "enabled": True
            }
        }
    
    async def init_session(self):
        """Initialize HTTP session"""
        if not self.session:
            self.session = aiohttp.ClientSession()
    
    async def close_session(self):
        """Close HTTP session"""
        if self.session:
            await self.session.close()
    
    async def fetch_imdb_rating_local(self, title: str, year: Optional[int] = None) -> Optional[float]:
        """
        Fetch IMDb rating using local Cinemagoer scraper
        No API key needed - scrapes IMDb.com
        """
        try:
            if not self.ia:
                logger.warning("Cinemagoer not available")
                return None
            
            # Search for movie
            search_results = self.ia.search_movie(title)
            
            if not search_results:
                return None
            
            # Find best match
            best_match = None
            for result in search_results[:5]:
                if year and 'year' in result.data:
                    if abs(result.data['year'] - year) <= 1:
                        best_match = result
                        break
                elif not year:
                    best_match = result
                    break
            
            if not best_match:
                best_match = search_results[0]
            
            # Get full movie details
            self.ia.update(best_match)
            
            # Extract rating
            rating = best_match.data.get('rating')
            
            if rating:
                logger.info(f"Found IMDb rating for {title}: {rating}")
                return float(rating)
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to fetch IMDb rating for {title}: {str(e)}")
            return None
    
    async def fetch_internet_archive_content(
        self,
        query: str = "mediatype:movies",
        min_rating: float = 6.0,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Fetch content from Internet Archive
        No API key required - public API
        """
        try:
            logger.info(f"Fetching from Internet Archive: {query}")
            
            await self.init_session()
            
            # Build query
            params = {
                "q": query,
                "fl[]": ["identifier", "title", "description", "year", "creator", "downloads"],
                "rows": limit,
                "page": 1,
                "output": "json"
            }
            
            async with self.session.get(
                self.sources["internet_archive"]["api_url"],
                params=params
            ) as response:
                if response.status != 200:
                    logger.error(f"Internet Archive API error: {response.status}")
                    return []
                
                data = await response.json()
                docs = data.get("response", {}).get("docs", [])
                
                logger.info(f"Found {len(docs)} items from Internet Archive")
                
                # Process and enrich content
                content_list = []
                for doc in docs:
                    try:
                        title = doc.get("title", "Unknown")
                        year = doc.get("year", 2000)
                        
                        # Fetch IMDb rating locally
                        imdb_rating = await self.fetch_imdb_rating_local(title, year)
                        
                        # Only include if rating meets threshold
                        if imdb_rating and imdb_rating >= min_rating:
                            content_item = {
                                "id": f"ia-{doc.get('identifier')}",
                                "title": title,
                                "year": year,
                                "description": doc.get("description", "No description available"),
                                "category": "movie",
                                "duration": 0,  # Not always available
                                "thumbnail": f"https://archive.org/services/img/{doc.get('identifier')}",
                                "video_url": f"https://archive.org/download/{doc.get('identifier')}",
                                "source": "Internet Archive",
                                "imdb_rating": imdb_rating,
                                "downloads": doc.get("downloads", 0)
                            }
                            content_list.append(content_item)
                            logger.info(f"Added: {title} (IMDb: {imdb_rating})")
                        elif imdb_rating:
                            logger.debug(f"Filtered: {title} (rating {imdb_rating} < {min_rating})")
                    
                    except Exception as e:
                        logger.error(f"Failed to process item: {str(e)}")
                        continue
                
                return content_list
                
        except Exception as e:
            logger.error(f"Internet Archive fetch failed: {str(e)}")
            return []
    
    async def fetch_youtube_public_domain(
        self,
        channel_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch public domain content from YouTube via RSS feeds
        No API key required - uses public RSS
        """
        try:
            if not channel_ids:
                channel_ids = self.sources["youtube_rss"]["channels"]
            
            logger.info(f"Fetching from YouTube RSS feeds")
            
            await self.init_session()
            content_list = []
            
            for channel_id in channel_ids:
                try:
                    rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
                    
                    async with self.session.get(rss_url) as response:
                        if response.status != 200:
                            continue
                        
                        xml_content = await response.text()
                        soup = BeautifulSoup(xml_content, 'xml')
                        
                        entries = soup.find_all('entry')
                        
                        for entry in entries[:20]:  # Limit per channel
                            try:
                                title = entry.find('title').text
                                video_id = entry.find('videoId').text
                                description = entry.find('description').text if entry.find('description') else ""
                                published = entry.find('published').text if entry.find('published') else ""
                                
                                # Extract year from title or description
                                year_match = re.search(r'(19\d{2}|20\d{2})', title)
                                year = int(year_match.group(1)) if year_match else 2000
                                
                                content_item = {
                                    "id": f"yt-{video_id}",
                                    "title": title,
                                    "year": year,
                                    "description": description,
                                    "category": "movie",
                                    "duration": 0,
                                    "thumbnail": f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg",
                                    "video_url": f"https://www.youtube.com/watch?v={video_id}",
                                    "source": "YouTube",
                                    "imdb_rating": None,  # Will be enriched later
                                    "published": published
                                }
                                content_list.append(content_item)
                            
                            except Exception as e:
                                logger.error(f"Failed to process YouTube entry: {str(e)}")
                                continue
                
                except Exception as e:
                    logger.error(f"Failed to fetch from channel {channel_id}: {str(e)}")
                    continue
            
            logger.info(f"Found {len(content_list)} items from YouTube RSS")
            return content_list
            
        except Exception as e:
            logger.error(f"YouTube RSS fetch failed: {str(e)}")
            return []
    
    async def enrich_metadata_local(self, content_item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enrich content metadata using local IMDb scraper
        """
        try:
            if not self.ia:
                return content_item
            
            title = content_item.get("title")
            year = content_item.get("year")
            
            # Skip if already has rating
            if content_item.get("imdb_rating"):
                return content_item
            
            # Fetch rating
            rating = await self.fetch_imdb_rating_local(title, year)
            
            if rating:
                content_item["imdb_rating"] = rating
                
                # Try to get additional metadata
                try:
                    search_results = self.ia.search_movie(title)
                    if search_results:
                        movie = search_results[0]
                        self.ia.update(movie)
                        
                        # Enrich with cast, director, plot
                        if 'cast' in movie.data:
                            content_item["cast"] = [str(person) for person in movie.data['cast'][:5]]
                        
                        if 'directors' in movie.data:
                            content_item["director"] = [str(person) for person in movie.data['directors']]
                        
                        if 'plot' in movie.data:
                            content_item["plot"] = movie.data['plot'][0] if movie.data['plot'] else content_item.get("description", "")
                        
                        if 'genres' in movie.data:
                            content_item["genres"] = movie.data['genres']
                        
                        if 'runtime' in movie.data:
                            content_item["duration"] = movie.data['runtime'][0] if isinstance(movie.data['runtime'], list) else movie.data['runtime']
                
                except Exception as e:
                    logger.error(f"Failed to enrich metadata: {str(e)}")
            
            return content_item
            
        except Exception as e:
            logger.error(f"Metadata enrichment failed: {str(e)}")
            return content_item
    
    async def sync_local_content(self, min_imdb_rating: float = 6.0) -> Dict[str, int]:
        """
        Sync content from local sources with IMDb enrichment
        """
        logger.info(f"Starting local content sync (min IMDb: {min_imdb_rating})")
        
        await self.init_session()
        
        try:
            # Fetch from all sources
            archive_content = await self.fetch_internet_archive_content(
                query="mediatype:movies AND collection:publicdomain",
                min_rating=min_imdb_rating,
                limit=50
            )
            
            youtube_content = await self.fetch_youtube_public_domain()
            
            # Enrich YouTube content with IMDb ratings
            enriched_youtube = []
            for item in youtube_content[:20]:  # Limit enrichment
                enriched = await self.enrich_metadata_local(item)
                if enriched.get("imdb_rating") and enriched["imdb_rating"] >= min_imdb_rating:
                    enriched_youtube.append(enriched)
            
            # Combine all content
            all_content = archive_content + enriched_youtube
            
            # Store in database
            synced_count = 0
            for content in all_content:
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
            
            logger.info(f"Synced {synced_count} new items (Total: {len(all_content)})")
            
            return {
                "total_found": len(all_content),
                "archive_content": len(archive_content),
                "youtube_content": len(enriched_youtube),
                "total_synced": synced_count
            }
        
        finally:
            await self.close_session()
    
    async def get_external_content(
        self,
        category: Optional[str] = None,
        min_rating: float = 6.0
    ) -> List[Dict[str, Any]]:
        """Get synced external content with filtering"""
        query = {"imdb_rating": {"$gte": min_rating}}
        if category:
            query["category"] = category
        
        content = await self.db.external_content.find(query, {"_id": 0}).to_list(1000)
        return content
    
    async def search_external_content(self, search_query: str) -> List[Dict[str, Any]]:
        """Search external content by title"""
        regex = re.compile(search_query, re.IGNORECASE)
        content = await self.db.external_content.find(
            {"title": regex},
            {"_id": 0}
        ).to_list(1000)
        return content
