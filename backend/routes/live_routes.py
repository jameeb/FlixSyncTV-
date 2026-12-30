from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from pydantic import BaseModel
from typing import Dict
import logging

from ecosystem.common import current_creator, current_user, optional_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/live", tags=["Live Streaming"])

class LiveStreamCreate(BaseModel):
    title: str
    description: str = ""

class LiveStream(BaseModel):
    id: str
    creator_id: str
    title: str
    description: str
    stream_key: Optional[str] = None        # only for the stream's owner (and admins)
    rtmp_ingest_url: Optional[str] = None
    hls_playback_url: str
    status: str
    viewers_count: int
    created_at: str
    started_at: Optional[str] = None
    ended_at: Optional[str] = None

class SRSStatus(BaseModel):
    status: str
    message: str
    rtmp_url: str
    hls_url: str
    ready_for_production: bool

def _view(stream, user: Optional[Dict]):
    """Anyone can see a stream; only its owner (or an admin) sees the key that broadcasts to it."""
    s = dict(stream) if isinstance(stream, dict) else stream.model_dump() if hasattr(stream, "model_dump") else dict(stream)
    if not user or (str(s.get("creator_id")) != str(user.get("id")) and user.get("role") != "admin"):
        s["stream_key"] = None
        s["rtmp_ingest_url"] = None
    return s


async def _owned_stream(service, stream_id: str, user: Dict):
    stream = await service.get_stream_by_id(stream_id)
    mine = stream and (str(stream.get("creator_id")) == str(user["id"]) or user.get("role") == "admin")
    if not mine:
        raise HTTPException(status_code=404, detail="Stream not found")   # same answer as a missing stream
    return stream


@router.get("/status", response_model=SRSStatus)
async def get_srs_status():
    """
    Check SRS server status
    """
    try:
        from db import db
        from services.srs_service import SRSService
        
        service = SRSService(db)
        status = await service.check_srs_status()
        return status
    except Exception as e:
        logger.error(f"Failed to check SRS status: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to check SRS status")

@router.post("/streams", response_model=LiveStream)
async def create_live_stream(
    stream_data: LiveStreamCreate,
    user: Dict = Depends(current_creator),
):
    """
    Create a new live stream
    Requires creator privileges
    """
    try:
        from db import db
        from services.srs_service import SRSService

        creator_id = str(user["id"])
        
        service = SRSService(db)
        stream = await service.create_live_stream(
            creator_id=creator_id,
            title=stream_data.title,
            description=stream_data.description
        )
        return stream
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create stream: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create stream: {str(e)}")

@router.get("/streams", response_model=List[LiveStream])
async def get_live_streams(status: Optional[str] = None, user: Optional[Dict] = Depends(optional_user)):
    """
    Get all live streams
    Filter by status: created, live, ended
    """
    try:
        from db import db
        from services.srs_service import SRSService
        
        service = SRSService(db)
        streams = await service.get_live_streams(status=status)
        return [_view(s, user) for s in streams]
    except Exception as e:
        logger.error(f"Failed to fetch streams: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch streams")

@router.get("/streams/{stream_id}", response_model=LiveStream)
async def get_stream(stream_id: str, user: Optional[Dict] = Depends(optional_user)):
    """
    Get a specific live stream by ID
    """
    try:
        from db import db
        from services.srs_service import SRSService
        
        service = SRSService(db)
        stream = await service.get_stream_by_id(stream_id)
        
        if not stream:
            raise HTTPException(status_code=404, detail="Stream not found")

        return _view(stream, user)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch stream: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch stream")

@router.post("/streams/{stream_id}/start", response_model=LiveStream)
async def start_stream(stream_id: str, user: Dict = Depends(current_user)):
    """
    Start a live stream (mark as live)
    Requires creator privileges
    """
    try:
        from db import db
        from services.srs_service import SRSService
        
        service = SRSService(db)
        await _owned_stream(service, stream_id, user)
        stream = await service.start_stream(stream_id)
        return stream
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to start stream: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to start stream")

@router.post("/streams/{stream_id}/end", response_model=LiveStream)
async def end_stream(stream_id: str, user: Dict = Depends(current_user)):
    """
    End a live stream
    Requires creator privileges
    """
    try:
        from db import db
        from services.srs_service import SRSService
        
        service = SRSService(db)
        await _owned_stream(service, stream_id, user)
        stream = await service.end_stream(stream_id)
        return stream
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to end stream: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to end stream")
