import logging
import asyncio
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime, timezone
import uuid

logger = logging.getLogger(__name__)

class ExportService:
    """
    Service for managing Filmhub-ready exports
    Handles video exports with professional broadcast standards
    """
    
    def __init__(self, db):
        self.db = db
        
        # Export pricing tiers
        self.export_packs = {
            "1080p_5": {"resolution": "1080p", "count": 5, "price": 14.99},
            "1080p_10": {"resolution": "1080p", "count": 10, "price": 24.99},
            "4k_5": {"resolution": "4K", "count": 5, "price": 29.99},
            "4k_10": {"resolution": "4K", "count": 10, "price": 39.99},
        }
        
        # Style presets
        self.style_presets = {
            "anime_classic": {"name": "Classic Anime", "category": "anime"},
            "anime_cel_shaded": {"name": "Cel-Shaded", "category": "anime"},
            "anime_modern": {"name": "Modern Anime", "category": "anime"},
            "anime_watership": {"name": "Watership-Tone", "category": "anime"},
            "realistic_anime": {"name": "Realistic Anime", "category": "realistic"},
            "realistic_blended": {"name": "Blended Realistic", "category": "realistic"},
            "realistic_cinematic": {"name": "Cinematic Realistic", "category": "realistic"},
        }
    
    async def create_export_job(
        self,
        creator_id: str,
        project_id: str,
        episode_id: Optional[str] = None,
        resolution: Literal["1080p", "4K"] = "1080p",
        video_codec: Literal["prores_hq", "h264"] = "h264",
        audio_codec: Literal["pcm_stereo", "pcm_5.1", "aac_stereo", "aac_5.1"] = "aac_stereo",
        include_subtitles: bool = True,
        subtitle_format: Literal["srt", "vtt"] = "srt",
        apply_mocha_transfer: bool = False,
        mocha_source_video: Optional[str] = None,
        style_preset: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a new export job for Filmhub distribution
        """
        
        # Verify project ownership
        project = await self.db.projects.find_one({"id": project_id, "creator_id": creator_id})
        if not project:
            raise ValueError("Project not found or access denied")
        
        # Create export job
        export_job = {
            "id": str(uuid.uuid4()),
            "creator_id": creator_id,
            "project_id": project_id,
            "episode_id": episode_id,
            "resolution": resolution,
            "video_codec": video_codec,
            "audio_codec": audio_codec,
            "include_subtitles": include_subtitles,
            "subtitle_format": subtitle_format if include_subtitles else None,
            "apply_mocha_transfer": apply_mocha_transfer,
            "mocha_source_video": mocha_source_video,
            "style_preset": style_preset,
            "status": "pending",  # pending, processing, completed, failed
            "progress": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "output_file_url": None,
            "metadata": self._generate_metadata(project),
            "estimated_file_size_mb": self._estimate_file_size(resolution, video_codec)
        }
        
        await self.db.export_jobs.insert_one(export_job)
        
        logger.info(f"Created export job {export_job['id']} for project {project_id}")
        
        # In production, trigger async export processing
        # For now, mock completion
        await self._mock_export_processing(export_job['id'])
        
        return export_job
    
    def _generate_metadata(self, project: Dict[str, Any]) -> Dict[str, Any]:
        """
        Auto-generate Filmhub-compliant metadata
        """
        return {
            "title": project.get("title", "Untitled"),
            "description": project.get("description", ""),
            "genre": ["Drama", "Action"],  # Should be extracted from project
            "language": "en",
            "country": "US",
            "year": datetime.now().year,
            "rating": "NR",  # Not Rated
            "runtime_minutes": 0,  # Should be calculated from episode duration
            "aspect_ratio": "16:9",
            "framerate": "23.976",
            "color_space": "Rec.709",
            "audio_channels": "Stereo",
        }
    
    def _estimate_file_size(self, resolution: str, codec: str) -> int:
        """
        Estimate output file size in MB
        """
        # Rough estimates for 60-minute content
        estimates = {
            ("1080p", "h264"): 2500,
            ("1080p", "prores_hq"): 45000,
            ("4K", "h264"): 8000,
            ("4K", "prores_hq"): 180000,
        }
        return estimates.get((resolution, codec), 5000)
    
    async def _mock_export_processing(self, export_id: str):
        """
        Mock export processing (in production, this would be async job)
        """
        await asyncio.sleep(0.1)  # Simulate processing
        
        await self.db.export_jobs.update_one(
            {"id": export_id},
            {"$set": {
                "status": "completed",
                "progress": 100,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "output_file_url": f"https://exports.example.com/{export_id}.mp4"
            }}
        )
    
    async def get_export_jobs(self, creator_id: str) -> List[Dict[str, Any]]:
        """
        Get all export jobs for a creator
        """
        jobs = await self.db.export_jobs.find(
            {"creator_id": creator_id},
            {"_id": 0}
        ).sort("created_at", -1).to_list(100)
        return jobs
    
    async def get_export_job(self, export_id: str, creator_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific export job
        """
        job = await self.db.export_jobs.find_one(
            {"id": export_id, "creator_id": creator_id},
            {"_id": 0}
        )
        return job
    
    async def purchase_export_pack(self, creator_id: str, pack_id: str) -> Dict[str, Any]:
        """
        Purchase an export pack
        Returns purchase confirmation
        """
        pack = self.export_packs.get(pack_id)
        if not pack:
            raise ValueError(f"Invalid pack ID: {pack_id}")
        
        # In production, process payment via Stripe
        # For now, mock purchase
        
        purchase = {
            "id": str(uuid.uuid4()),
            "creator_id": creator_id,
            "pack_id": pack_id,
            "resolution": pack["resolution"],
            "exports_remaining": pack["count"],
            "price_paid": pack["price"],
            "purchased_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": None  # No expiration
        }
        
        # Insert without _id in response
        purchase_copy = purchase.copy()
        await self.db.export_purchases.insert_one(purchase_copy)
        
        logger.info(f"Creator {creator_id} purchased export pack {pack_id}")
        return purchase
    
    async def get_creator_export_credits(self, creator_id: str) -> Dict[str, Any]:
        """
        Get remaining export credits for a creator
        """
        purchases = await self.db.export_purchases.find(
            {"creator_id": creator_id, "exports_remaining": {"$gt": 0}},
            {"_id": 0}
        ).to_list(100)
        
        total_1080p = sum(p["exports_remaining"] for p in purchases if p["resolution"] == "1080p")
        total_4k = sum(p["exports_remaining"] for p in purchases if p["resolution"] == "4K")
        
        return {
            "1080p_remaining": total_1080p,
            "4k_remaining": total_4k,
            "purchases": purchases
        }
    
    async def deduct_export_credit(self, creator_id: str, resolution: str):
        """
        Deduct one export credit after successful export
        """
        purchase = await self.db.export_purchases.find_one({
            "creator_id": creator_id,
            "resolution": resolution,
            "exports_remaining": {"$gt": 0}
        })
        
        if purchase:
            await self.db.export_purchases.update_one(
                {"id": purchase["id"]},
                {"$inc": {"exports_remaining": -1}}
            )
            logger.info(f"Deducted 1 {resolution} export credit for creator {creator_id}")
    
    def get_export_packs(self) -> Dict[str, Any]:
        """
        Get available export packs and pricing
        """
        return self.export_packs
    
    def get_style_presets(self) -> Dict[str, Any]:
        """
        Get available style presets
        """
        return self.style_presets
