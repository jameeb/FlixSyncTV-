"""
Subtitle Editing API Routes
Sync, translate, and convert subtitle formats
"""

from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
from typing import List, Dict, Optional
import logging

from services.subtitle_service import get_subtitle_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/subtitles", tags=["Subtitle Editor"])


class SubtitleParseRequest(BaseModel):
    content: str = Field(..., description="Subtitle file content")
    format: str = Field(..., description="Format: srt, vtt, ssa, ass")


class SubtitleSyncRequest(BaseModel):
    subtitles: List[Dict] = Field(..., description="Parsed subtitle entries")
    offset_ms: int = Field(..., description="Offset in milliseconds (+ delay, - advance)")


class SubtitleExportRequest(BaseModel):
    subtitles: List[Dict] = Field(..., description="Subtitle entries to export")
    format: str = Field(..., description="Export format: srt, vtt, ass")


class SubtitleTranslateRequest(BaseModel):
    subtitles: List[Dict] = Field(..., description="Subtitle entries")
    target_language: str = Field(..., description="Target language code")
    source_language: Optional[str] = Field("auto", description="Source language (auto-detect)")


@router.post("/parse")
async def parse_subtitles(request: SubtitleParseRequest):
    """
    Parse subtitle file content
    
    Supports: SRT, VTT, SSA/ASS formats
    """
    try:
        service = get_subtitle_service()
        
        subtitles = service.parse_subtitles(request.content, request.format)
        
        return {
            "success": True,
            "format": request.format,
            "subtitle_count": len(subtitles),
            "subtitles": subtitles
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to parse subtitles: {e}")
        raise HTTPException(status_code=500, detail="Failed to parse subtitles")


@router.post("/sync")
async def sync_subtitles(request: SubtitleSyncRequest):
    """
    Sync subtitle timing
    
    Adjust all subtitle timings by offset:
    - Positive offset: Delay subtitles (push forward)
    - Negative offset: Advance subtitles (pull back)
    """
    try:
        service = get_subtitle_service()
        
        synced_subtitles = service.sync_subtitles(request.subtitles, request.offset_ms)
        
        return {
            "success": True,
            "offset_ms": request.offset_ms,
            "subtitle_count": len(synced_subtitles),
            "subtitles": synced_subtitles,
            "sync_info": {
                "offset_seconds": request.offset_ms / 1000,
                "direction": "delayed" if request.offset_ms > 0 else "advanced"
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to sync subtitles: {e}")
        raise HTTPException(status_code=500, detail="Failed to sync subtitles")


@router.post("/export")
async def export_subtitles(request: SubtitleExportRequest):
    """
    Export subtitles to specified format
    
    Supports: SRT, VTT, ASS
    """
    try:
        service = get_subtitle_service()
        
        exported_content = service.export_subtitles(request.subtitles, request.format)
        
        return {
            "success": True,
            "format": request.format,
            "content": exported_content,
            "size_bytes": len(exported_content.encode('utf-8')),
            "filename": f"subtitles.{request.format}"
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to export subtitles: {e}")
        raise HTTPException(status_code=500, detail="Failed to export subtitles")


@router.post("/translate")
async def translate_subtitles(request: SubtitleTranslateRequest):
    """
    Translate subtitle text to another language
    
    NOTE: This is a placeholder for translation integration.
    Actual translation would require integration with a translation API
    (Google Translate, DeepL, etc.)
    """
    try:
        # Placeholder: In production, integrate with translation API
        translated_subtitles = []
        
        for sub in request.subtitles:
            translated_subtitles.append({
                **sub,
                "text": f"[{request.target_language.upper()}] {sub['text']}"
            })
        
        return {
            "success": True,
            "source_language": request.source_language,
            "target_language": request.target_language,
            "subtitle_count": len(translated_subtitles),
            "subtitles": translated_subtitles,
            "note": "Translation feature requires API integration (Google Translate, DeepL, etc.)"
        }
        
    except Exception as e:
        logger.error(f"Failed to translate subtitles: {e}")
        raise HTTPException(status_code=500, detail="Failed to translate subtitles")


@router.post("/upload")
async def upload_subtitle_file(file: UploadFile = File(...)):
    """
    Upload and parse subtitle file
    
    Accepts: .srt, .vtt, .ssa, .ass files
    """
    try:
        # Validate file extension
        filename = file.filename.lower()
        
        if filename.endswith('.srt'):
            format_type = 'srt'
        elif filename.endswith('.vtt'):
            format_type = 'vtt'
        elif filename.endswith('.ssa'):
            format_type = 'ssa'
        elif filename.endswith('.ass'):
            format_type = 'ass'
        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Accepted: .srt, .vtt, .ssa, .ass"
            )
        
        # Read file content
        content = await file.read()
        content = content.decode('utf-8')
        
        # Parse subtitles
        service = get_subtitle_service()
        subtitles = service.parse_subtitles(content, format_type)
        
        return {
            "success": True,
            "filename": file.filename,
            "format": format_type,
            "size_bytes": len(content.encode('utf-8')),
            "subtitle_count": len(subtitles),
            "subtitles": subtitles
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to upload subtitle file: {e}")
        raise HTTPException(status_code=500, detail="Failed to process subtitle file")


@router.get("/formats")
async def get_supported_formats():
    """
    Get list of supported subtitle formats
    """
    return {
        "success": True,
        "supported_formats": {
            "srt": {
                "name": "SubRip",
                "extension": ".srt",
                "description": "Most common subtitle format"
            },
            "vtt": {
                "name": "WebVTT",
                "extension": ".vtt",
                "description": "Web Video Text Tracks (HTML5)"
            },
            "ass": {
                "name": "Advanced SubStation Alpha",
                "extension": ".ass",
                "description": "Advanced styling support"
            },
            "ssa": {
                "name": "SubStation Alpha",
                "extension": ".ssa",
                "description": "Legacy SSA format"
            }
        }
    }
