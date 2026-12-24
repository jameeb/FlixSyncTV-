import logging
import asyncio
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime, timezone
import uuid

from pymongo.errors import DuplicateKeyError

from services.credit_billing import (
    FINAL_EXPORT,
    credits_hundredths_for_seconds,
    credits_to_hundredths,
    ensure_ledger_indexes,
    format_credits,
    hundredths_to_credits,
    is_billable,
    normalize_engine,
    normalize_kind,
    probe_duration_seconds,
)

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
        style_preset: Optional[str] = None,
        export_kind: str = FINAL_EXPORT,
        engine: Optional[str] = None,
        estimated_duration_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Create a new export job for Filmhub distribution.

        Nothing is charged here. The renderer reports the finished file through
        complete_export_job() (charged by its measured runtime) or
        fail_export_job() (never charged).
        """
        
        # Verify project ownership
        project = await self.db.projects.find_one({"id": project_id, "creator_id": creator_id})
        if not project:
            raise ValueError("Project not found or access denied")
        
        kind = normalize_kind(export_kind)
        billable = is_billable(kind)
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
            "export_kind": kind,
            "engine": normalize_engine(engine),
            "status": "processing",  # processing, completed, failed
            "progress": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "output_file_url": None,
            "metadata": self._generate_metadata(project),
            "estimated_file_size_mb": self._estimate_file_size(resolution, video_codec),
            "estimated_duration_seconds": estimated_duration_seconds,
            "estimated_credits": (
                hundredths_to_credits(credits_hundredths_for_seconds(estimated_duration_seconds))
                if billable and estimated_duration_seconds is not None else 0.0
            ),
            # billing: pending (final, not finished) | free | charged | not_charged (failed)
            #          | insufficient_credits (finished but balance too low; file held)
            "billable": billable,
            "billing_status": "pending" if billable else "free",
            "duration_seconds": None,
            "duration_source": None,
            "credits_charged": 0.0,
            "credits_charged_hundredths": 0,
        }
        
        await self.db.export_jobs.insert_one(export_job)
        export_job.pop("_id", None)
        
        logger.info(f"Created export job {export_job['id']} ({kind}) for project {project_id}")
        return export_job

    async def complete_export_job(
        self,
        export_id: str,
        output_path: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        output_file_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Called by the renderer when the final file is written.

        Runtime comes from the file itself (ffprobe) when output_path is given;
        otherwise from the renderer's own measurement (duration_seconds).
        A file that can't be measured counts as a FAILED export: no charge.
        Calling this twice for the same export never charges twice.
        """
        job = await self.db.export_jobs.find_one({"id": export_id}, {"_id": 0})
        if not job:
            raise ValueError("Export job not found")
        if job["status"] == "completed" and job.get("billing_status") != "insufficient_credits":
            return job  # already settled; idempotent
        if job["status"] == "failed":
            raise ValueError("Export already marked failed")

        try:
            if job.get("billing_status") == "insufficient_credits" and job.get("duration_seconds"):
                seconds, source = float(job["duration_seconds"]), job.get("duration_source")
            elif output_path:
                seconds = probe_duration_seconds(output_path)
                source = "ffprobe"
            elif duration_seconds is not None:
                seconds = float(duration_seconds)
                if seconds <= 0:
                    raise ValueError("duration must be > 0")
                source = "renderer_reported"
            else:
                raise ValueError("no output file or duration given")
        except Exception as e:  # unreadable output = failed export, free
            return await self.fail_export_job(export_id, f"export output unreadable: {e}")

        cost = credits_hundredths_for_seconds(seconds) if job.get("billable") else 0
        update = {
            "status": "completed",
            "progress": 100,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": round(seconds, 3),
            "duration_source": source,
            "metadata.runtime_minutes": round(seconds / 60, 2),
        }
        url = output_file_url or job.get("held_output_file_url") or (f"file://{output_path}" if output_path else None)

        if not job.get("billable"):
            update.update({"billing_status": "free", "output_file_url": url})
        else:
            charged = await self._charge(job["creator_id"], job["resolution"], cost, export_id, job.get("engine"))
            if charged:
                update.update({
                    "billing_status": "charged",
                    "credits_charged_hundredths": cost,
                    "credits_charged": hundredths_to_credits(cost),
                    "output_file_url": url,
                    "held_output_file_url": None,
                })
            else:
                # Export worked but the balance can't cover it: keep the file, hold the link.
                update.update({
                    "billing_status": "insufficient_credits",
                    "credits_due_hundredths": cost,
                    "credits_due": hundredths_to_credits(cost),
                    "output_file_url": None,
                    "held_output_file_url": url,
                })
        await self.db.export_jobs.update_one({"id": export_id}, {"$set": update})
        return await self.db.export_jobs.find_one({"id": export_id}, {"_id": 0})

    async def fail_export_job(self, export_id: str, reason: str = "export failed") -> Dict[str, Any]:
        """A failed export never consumes credits."""
        job = await self.db.export_jobs.find_one({"id": export_id}, {"_id": 0})
        if not job:
            raise ValueError("Export job not found")
        if job["status"] == "completed":
            raise ValueError("Export already completed")
        await self.db.export_jobs.update_one(
            {"id": export_id},
            {"$set": {
                "status": "failed",
                "error": reason[:500],
                "billing_status": "not_charged" if job.get("billable") else "free",
                "credits_charged": 0.0,
                "credits_charged_hundredths": 0,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            }},
        )
        logger.info(f"Export {export_id} failed ({reason}); no credits charged")
        return await self.db.export_jobs.find_one({"id": export_id}, {"_id": 0})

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
            # 1 credit = 1 minute of final video; stored as hundredths
            "credits_hundredths": credits_to_hundredths(pack["count"]),
            "price_paid": pack["price"],
            "purchased_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": None  # No expiration
        }
        
        # Insert without _id in response
        purchase_copy = purchase.copy()
        await self.db.export_purchases.insert_one(purchase_copy)
        
        logger.info(f"Creator {creator_id} purchased export pack {pack_id}")
        return purchase
    
    async def _migrate_legacy_purchases(self, creator_id: str):
        """Old packs counted whole exports (exports_remaining). Convert each to
        credits once: N exports left -> N credits (N minutes)."""
        legacy = await self.db.export_purchases.find(
            {"creator_id": creator_id, "credits_hundredths": {"$exists": False}}
        ).to_list(1000)
        for p in legacy:
            await self.db.export_purchases.update_one(
                {"id": p["id"], "credits_hundredths": {"$exists": False}},
                {"$set": {
                    "credits_hundredths": credits_to_hundredths(p.get("exports_remaining", 0)),
                    "migrated_from_exports_remaining": p.get("exports_remaining", 0),
                }},
            )

    async def _balance_hundredths(self, creator_id: str, resolution: str) -> int:
        await self._migrate_legacy_purchases(creator_id)
        docs = await self.db.export_purchases.find(
            {"creator_id": creator_id, "resolution": resolution, "credits_hundredths": {"$gt": 0}},
            {"credits_hundredths": 1},
        ).to_list(1000)
        return sum(int(d["credits_hundredths"]) for d in docs)

    async def plan_credits_remaining(self, creator_id: str) -> Optional[int]:
        """This month's CreatorOne Studios plan credits left, in hundredths.
        None = owner/admin (unlimited internally)."""
        from models.creator_subscription_plans import monthly_credit_hundredths
        user = await self.db.users.find_one({"id": creator_id}, {"_id": 0, "password": 0, "hashed_password": 0}) or {}
        cap = monthly_credit_hundredths(user)
        if cap is None:
            return None
        period = datetime.now(timezone.utc).strftime("%Y-%m")
        doc = await self.db.studio_allowances.find_one({"creator_id": creator_id, "period": period}) or {}
        return max(0, cap - int(doc.get("hundredths_used", 0)))

    async def get_creator_export_credits(self, creator_id: str) -> Dict[str, Any]:
        """
        Remaining export credits (1 credit = 1 minute of final video), to 2 decimals.
        """
        await self._migrate_legacy_purchases(creator_id)
        purchases = await self.db.export_purchases.find(
            {"creator_id": creator_id, "credits_hundredths": {"$gt": 0}},
            {"_id": 0}
        ).to_list(100)
        for p in purchases:
            p["credits_remaining"] = hundredths_to_credits(p["credits_hundredths"])
        
        h_1080p = sum(p["credits_hundredths"] for p in purchases if p["resolution"] == "1080p")
        h_4k = sum(p["credits_hundredths"] for p in purchases if p["resolution"] == "4K")
        
        return {
            "1080p_remaining": hundredths_to_credits(h_1080p),
            "4k_remaining": hundredths_to_credits(h_4k),
            "1080p_remaining_hundredths": h_1080p,
            "4k_remaining_hundredths": h_4k,
            "unit": "1 credit = 1 minute of final exported video",
            "purchases": purchases,
            **(await self._plan_credit_fields(creator_id)),
        }

    async def _plan_credit_fields(self, creator_id: str) -> Dict[str, Any]:
        plan = await self.plan_credits_remaining(creator_id)
        if plan is None:
            return {"owner_unlimited": True, "plan_credits_remaining": None, "plan_credits_remaining_hundredths": None}
        return {"owner_unlimited": False, "plan_credits_remaining": hundredths_to_credits(plan),
                "plan_credits_remaining_hundredths": plan}

    async def _charge(self, creator_id: str, resolution: str, cost: int,
                      export_id: str, engine: Optional[str]) -> bool:
        """Take `cost` hundredths from the creator's packs, oldest first.
        Returns False (and takes nothing) if the balance can't cover it."""
        await ensure_ledger_indexes(self.db)
        try:
            await self.db.credit_ledger.insert_one({
                "export_id": export_id, "creator_id": creator_id, "resolution": resolution,
                "engine": normalize_engine(engine), "hundredths": cost, "status": "charging",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        except DuplicateKeyError:
            row = await self.db.credit_ledger.find_one({"export_id": export_id})
            return bool(row and row.get("status") == "charged")

        if cost == 0:
            await self.db.credit_ledger.update_one({"export_id": export_id}, {"$set": {"status": "charged", "takes": []}})
            return True

        from models.creator_subscription_plans import monthly_credit_hundredths, tier_for_user
        user = await self.db.users.find_one({"id": creator_id}, {"_id": 0, "password": 0, "hashed_password": 0}) or {}
        cap = monthly_credit_hundredths(user)
        if cap is None:  # owner/admin: unlimited internally, nothing deducted
            await self.db.credit_ledger.update_one(
                {"export_id": export_id},
                {"$set": {"status": "charged", "takes": [], "owner_unlimited": True, "hundredths_deducted": 0}})
            logger.info(f"Export {export_id}: owner/admin account, {format_credits(cost)} credits not deducted")
            return True

        # 1) This month's plan credits first.
        period = datetime.now(timezone.utc).strftime("%Y-%m")
        await self.db.studio_allowances.update_one(
            {"creator_id": creator_id, "period": period},
            {"$setOnInsert": {"hundredths_used": 0, "tier": tier_for_user(user).value}}, upsert=True)
        allowance_take = 0
        for _ in range(50):
            doc = await self.db.studio_allowances.find_one({"creator_id": creator_id, "period": period})
            used = int(doc.get("hundredths_used", 0))
            want = min(cost, max(0, cap - used))
            if want == 0:
                break
            r = await self.db.studio_allowances.update_one(
                {"creator_id": creator_id, "period": period, "hundredths_used": used},
                {"$inc": {"hundredths_used": want}})
            if r.modified_count:
                allowance_take = want
                break

        # 2) Then purchased packs for the rest.
        takes: List[Dict[str, Any]] = []
        if allowance_take:
            takes.append({"allowance_period": period, "hundredths": allowance_take})
        need = cost - allowance_take
        for _ in range(50):  # retry loop for concurrent spends
            if need == 0:
                break
            if await self._balance_hundredths(creator_id, resolution) < need:
                break
            docs = await self.db.export_purchases.find(
                {"creator_id": creator_id, "resolution": resolution, "credits_hundredths": {"$gt": 0}},
                {"_id": 0, "id": 1, "credits_hundredths": 1},
            ).sort("purchased_at", 1).to_list(1000)
            for d in docs:
                take = min(need, int(d["credits_hundredths"]))
                r = await self.db.export_purchases.update_one(
                    {"id": d["id"], "credits_hundredths": {"$gte": take}},
                    {"$inc": {"credits_hundredths": -take}},
                )
                if r.modified_count:
                    takes.append({"purchase_id": d["id"], "hundredths": take})
                    need -= take
                    if need == 0:
                        break
        if need:
            for t in takes:  # put back anything taken
                if "allowance_period" in t:
                    await self.db.studio_allowances.update_one(
                        {"creator_id": creator_id, "period": t["allowance_period"]},
                        {"$inc": {"hundredths_used": -t["hundredths"]}})
                    continue
                await self.db.export_purchases.update_one(
                    {"id": t["purchase_id"]}, {"$inc": {"credits_hundredths": t["hundredths"]}})
            await self.db.credit_ledger.delete_one({"export_id": export_id})
            logger.info(f"Export {export_id}: balance too low for {format_credits(cost)} credits")
            return False
        await self.db.credit_ledger.update_one(
            {"export_id": export_id}, {"$set": {"status": "charged", "takes": takes}})
        logger.info(f"Charged {format_credits(cost)} {resolution} credits for export {export_id}")
        return True

    async def record_finished_export(
        self,
        creator_id: str,
        external_id: str,
        succeeded: bool,
        engine: Optional[str] = None,
        export_kind: str = FINAL_EXPORT,
        resolution: str = "1080p",
        output_path: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        output_file_url: Optional[str] = None,
        project_id: Optional[str] = None,
        title: Optional[str] = None,
        error: Optional[str] = None,
        source: str = "worker",
    ) -> Dict[str, Any]:
        """
        One call for a renderer that ran the export itself (Cinema Studios on the
        creator's PC, a GPU node, an AI worker job flagged as the final export).
        Creates the export record and settles it. Reporting the same external_id
        again returns the same record and never charges twice.
        """
        res = "4K" if str(resolution).lower() in ("4k", "2160p", "uhd") else "1080p"
        existing = await self.db.export_jobs.find_one({"external_id": external_id}, {"_id": 0})
        if existing:
            if existing["status"] == "processing" or existing.get("billing_status") == "insufficient_credits":
                if succeeded:
                    return await self.complete_export_job(existing["id"], output_path=output_path,
                                                          duration_seconds=duration_seconds,
                                                          output_file_url=output_file_url)
                return await self.fail_export_job(existing["id"], error or "export failed")
            return existing
        kind = normalize_kind(export_kind)
        job = {
            "id": str(uuid.uuid4()),
            "external_id": external_id,
            "source": source,
            "creator_id": creator_id,
            "project_id": project_id,
            "episode_id": None,
            "resolution": res,
            "video_codec": "h264",
            "audio_codec": "aac_stereo",
            "include_subtitles": False,
            "subtitle_format": None,
            "apply_mocha_transfer": False,
            "mocha_source_video": None,
            "style_preset": None,
            "export_kind": kind,
            "engine": normalize_engine(engine),
            "status": "processing",
            "progress": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "output_file_url": None,
            "metadata": {"title": title or "Untitled", "runtime_minutes": 0},
            "estimated_file_size_mb": 0,
            "estimated_duration_seconds": None,
            "estimated_credits": 0.0,
            "billable": is_billable(kind),
            "billing_status": "pending" if is_billable(kind) else "free",
            "duration_seconds": None,
            "duration_source": None,
            "credits_charged": 0.0,
            "credits_charged_hundredths": 0,
        }
        await self.db.export_jobs.create_index("external_id", unique=True, sparse=True)
        try:
            await self.db.export_jobs.insert_one(job)
        except DuplicateKeyError:  # same report arrived twice at once
            return await self.record_finished_export(creator_id, external_id, succeeded, engine, export_kind,
                                                     resolution, output_path, duration_seconds, output_file_url,
                                                     project_id, title, error, source)
        if succeeded:
            return await self.complete_export_job(job["id"], output_path=output_path,
                                                  duration_seconds=duration_seconds, output_file_url=output_file_url)
        return await self.fail_export_job(job["id"], error or "export failed")

    async def balance_for(self, creator_id: str, resolution: str = "1080p") -> Dict[str, Any]:
        res = "4K" if str(resolution).lower() in ("4k", "2160p", "uhd") else "1080p"
        packs = await self._balance_hundredths(creator_id, res)
        plan = await self.plan_credits_remaining(creator_id)
        # "credits" is what the creator can spend now: this month's plan credits + packs (Cinema Studios shows it).
        h = packs + (plan or 0)
        return {"creator_id": creator_id, "resolution": res, "credits": hundredths_to_credits(h), "hundredths": h,
                "pack_credits": hundredths_to_credits(packs), "owner_unlimited": plan is None,
                "plan_credits_remaining": None if plan is None else hundredths_to_credits(plan)}

    async def retry_billing(self, export_id: str) -> Dict[str, Any]:
        """After a top-up, settle an export that finished with too few credits."""
        job = await self.db.export_jobs.find_one({"id": export_id}, {"_id": 0})
        if not job or job.get("billing_status") != "insufficient_credits":
            return job
        return await self.complete_export_job(export_id, duration_seconds=job["duration_seconds"])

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
