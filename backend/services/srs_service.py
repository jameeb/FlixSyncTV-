import logging
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

class SRSService:
    """
    Service for managing SRS (Simple Realtime Server) live streaming
    Handles YouTube-style live channels with low latency
    """
    
    def __init__(self, db, srs_base_url: str = "http://localhost:1935"):
        self.db = db
        self.srs_base_url = srs_base_url
        self.rtmp_url = f"rtmp://localhost:1935/live"
        self.hls_url = f"{srs_base_url}/live"
    
    async def create_live_stream(self, creator_id: str, title: str, description: str = "") -> Dict[str, Any]:
        """
        Create a new live stream for a creator
        Returns stream configuration including RTMP ingest URL
        """
        import uuid
        
        stream_key = str(uuid.uuid4())
        
        stream = {
            "id": str(uuid.uuid4()),
            "creator_id": creator_id,
            "title": title,
            "description": description,
            "stream_key": stream_key,
            "rtmp_ingest_url": f"{self.rtmp_url}/{stream_key}",
            "hls_playback_url": f"{self.hls_url}/{stream_key}/index.m3u8",
            "status": "created",  # created, live, ended
            "viewers_count": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "started_at": None,
            "ended_at": None
        }
        
        await self.db.live_streams.insert_one(stream)
        
        logger.info(f"Created live stream {stream['id']} for creator {creator_id}")
        return stream
    
    async def start_stream(self, stream_id: str) -> Dict[str, Any]:
        """
        Mark a stream as live
        """
        result = await self.db.live_streams.update_one(
            {"id": stream_id},
            {"$set": {
                "status": "live",
                "started_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        if result.matched_count == 0:
            raise ValueError(f"Stream {stream_id} not found")
        
        stream = await self.db.live_streams.find_one({"id": stream_id}, {"_id": 0})
        logger.info(f"Stream {stream_id} is now live")
        return stream
    
    async def end_stream(self, stream_id: str) -> Dict[str, Any]:
        """
        End a live stream and optionally save to VOD
        """
        result = await self.db.live_streams.update_one(
            {"id": stream_id},
            {"$set": {
                "status": "ended",
                "ended_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        if result.matched_count == 0:
            raise ValueError(f"Stream {stream_id} not found")
        
        stream = await self.db.live_streams.find_one({"id": stream_id}, {"_id": 0})
        logger.info(f"Stream {stream_id} has ended")
        
        # TODO: Optionally save recording to VOD catalog
        
        return stream
    
    async def get_live_streams(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get all live streams, optionally filtered by status
        """
        query = {}
        if status:
            query["status"] = status
        
        streams = await self.db.live_streams.find(query, {"_id": 0}).to_list(1000)
        return streams
    
    async def get_stream_by_id(self, stream_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific stream by ID
        """
        stream = await self.db.live_streams.find_one({"id": stream_id}, {"_id": 0})
        return stream
    
    async def get_creator_streams(self, creator_id: str) -> List[Dict[str, Any]]:
        """
        Get all streams for a specific creator
        """
        streams = await self.db.live_streams.find(
            {"creator_id": creator_id},
            {"_id": 0}
        ).sort("created_at", -1).to_list(100)
        return streams
    
    async def update_viewer_count(self, stream_id: str, viewers_count: int):
        """
        Update viewer count for a live stream
        """
        await self.db.live_streams.update_one(
            {"id": stream_id},
            {"$set": {"viewers_count": viewers_count}}
        )
    
    async def check_srs_status(self) -> Dict[str, Any]:
        """
        Check if SRS server is running and accessible
        Returns server status and configuration
        """
        # In production, this would ping the SRS API
        # For now, return mocked status
        return {
            "status": "mocked",
            "message": "SRS integration is mocked for development",
            "rtmp_url": self.rtmp_url,
            "hls_url": self.hls_url,
            "ready_for_production": False
        }
