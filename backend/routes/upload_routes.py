from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from typing import List, Optional
from pydantic import BaseModel
import logging
import os
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/upload", tags=["Upload"])

# Configure upload directory
UPLOAD_DIR = Path("/mnt/encrypted_data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Allowed file types
ALLOWED_VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
ALLOWED_AUDIO = {".mp3", ".wav", ".aac", ".flac", ".ogg"}
ALLOWED_IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_ANIMATION = {".gif", ".webm", ".apng"}

class UploadResponse(BaseModel):
    file_id: str
    filename: str
    file_type: str
    size_bytes: int
    url: str

@router.post("/video", response_model=UploadResponse)
async def upload_video(
    file: UploadFile = File(...),
    project_id: Optional[str] = Form(None),
    episode_id: Optional[str] = Form(None)
):
    """
    Upload video file
    Supports: MP4, MOV, AVI, MKV, WebM
    """
    try:
        # Validate file type
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ALLOWED_VIDEO:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid video format. Allowed: {', '.join(ALLOWED_VIDEO)}"
            )
        
        # Generate unique filename
        file_id = str(uuid.uuid4())
        safe_filename = f"{file_id}{file_ext}"
        file_path = UPLOAD_DIR / "videos" / safe_filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save file
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        logger.info(f"Video uploaded: {file.filename} -> {safe_filename}")
        
        # TODO: Store file metadata in database
        # TODO: Associate with project/episode if provided
        
        return UploadResponse(
            file_id=file_id,
            filename=file.filename,
            file_type="video",
            size_bytes=len(content),
            url=f"/uploads/videos/{safe_filename}"
        )
        
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Upload failed")

@router.post("/audio", response_model=UploadResponse)
async def upload_audio(
    file: UploadFile = File(...),
    project_id: Optional[str] = Form(None)
):
    """
    Upload audio file
    Supports: MP3, WAV, AAC, FLAC, OGG
    """
    try:
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ALLOWED_AUDIO:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid audio format. Allowed: {', '.join(ALLOWED_AUDIO)}"
            )
        
        file_id = str(uuid.uuid4())
        safe_filename = f"{file_id}{file_ext}"
        file_path = UPLOAD_DIR / "audio" / safe_filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        logger.info(f"Audio uploaded: {file.filename} -> {safe_filename}")
        
        return UploadResponse(
            file_id=file_id,
            filename=file.filename,
            file_type="audio",
            size_bytes=len(content),
            url=f"/uploads/audio/{safe_filename}"
        )
        
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Upload failed")

@router.post("/image", response_model=UploadResponse)
async def upload_image(
    file: UploadFile = File(...),
    project_id: Optional[str] = Form(None)
):
    """
    Upload image file
    Supports: JPG, PNG, WebP, GIF
    """
    try:
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ALLOWED_IMAGE:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid image format. Allowed: {', '.join(ALLOWED_IMAGE)}"
            )
        
        file_id = str(uuid.uuid4())
        safe_filename = f"{file_id}{file_ext}"
        file_path = UPLOAD_DIR / "images" / safe_filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        logger.info(f"Image uploaded: {file.filename} -> {safe_filename}")
        
        return UploadResponse(
            file_id=file_id,
            filename=file.filename,
            file_type="image",
            size_bytes=len(content),
            url=f"/uploads/images/{safe_filename}"
        )
        
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Upload failed")

@router.post("/animation", response_model=UploadResponse)
async def upload_animation(
    file: UploadFile = File(...),
    project_id: Optional[str] = Form(None)
):
    """
    Upload animation file
    Supports: GIF, WebM, APNG
    """
    try:
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ALLOWED_ANIMATION:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid animation format. Allowed: {', '.join(ALLOWED_ANIMATION)}"
            )
        
        file_id = str(uuid.uuid4())
        safe_filename = f"{file_id}{file_ext}"
        file_path = UPLOAD_DIR / "animations" / safe_filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        logger.info(f"Animation uploaded: {file.filename} -> {safe_filename}")
        
        return UploadResponse(
            file_id=file_id,
            filename=file.filename,
            file_type="animation",
            size_bytes=len(content),
            url=f"/uploads/animations/{safe_filename}"
        )
        
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Upload failed")

@router.get("/limits")
async def get_upload_limits():
    """
    Get upload limits based on subscription tier
    """
    return {
        "free": {
            "max_file_size_mb": 100,
            "max_total_storage_gb": 5,
            "allowed_formats": "basic"
        },
        "basic": {
            "max_file_size_mb": 500,
            "max_total_storage_gb": 50,
            "allowed_formats": "standard"
        },
        "plus": {
            "max_file_size_mb": 2000,
            "max_total_storage_gb": 200,
            "allowed_formats": "advanced"
        },
        "premium": {
            "max_file_size_mb": 5000,
            "max_total_storage_gb": 1000,
            "allowed_formats": "all"
        }
    }
