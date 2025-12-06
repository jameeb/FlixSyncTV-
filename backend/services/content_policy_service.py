"""
Content Policy Service
Manages content metadata, visibility, and audit logging for FS-AICCS-12.9
"""

import logging
import uuid
import hashlib
from datetime import datetime
from typing import List, Optional, Dict
from motor.motor_asyncio import AsyncIOMotorClient
import os

from models.content_policy import (
    ContentMetadata,
    AuditLog,
    UserAgeVerification,
    VisibilityMode,
    ComplianceStatus,
    LicensingStatus,
    SACARRScores,
    ProhibitedContentFlags,
    LicensingMetadata
)
from services.ai_content_moderator import get_ai_moderator

logger = logging.getLogger(__name__)


class ContentPolicyService:
    """Service for managing content policy compliance"""
    
    def __init__(self, mongo_client: AsyncIOMotorClient):
        self.db = mongo_client[os.getenv("MONGO_DB", "creativesync")]
        self.content_collection = self.db["policy_content"]
        self.audit_collection = self.db["policy_audit_logs"]
        self.users_collection = self.db["users"]
        self.ai_moderator = get_ai_moderator()
    
    async def create_content_entry(
        self,
        user_id: str,
        title: str,
        description: Optional[str],
        file_path: str,
        file_size_bytes: int,
        content_type: str = "video",
        is_adult: bool = False,
        visibility_mode: VisibilityMode = VisibilityMode.PRIVATE
    ) -> ContentMetadata:
        """
        Create new content entry with policy metadata
        """
        content_id = str(uuid.uuid4())
        
        # Calculate file hash for integrity
        file_hash = await self._calculate_file_hash(file_path)
        
        content = ContentMetadata(
            content_id=content_id,
            user_id=user_id,
            title=title,
            description=description,
            visibility_mode=visibility_mode,
            compliance_status=ComplianceStatus.PENDING,
            licensing_status=LicensingStatus.UNVERIFIED,
            is_adult=is_adult,
            content_type=content_type,
            file_path=file_path,
            file_size_bytes=file_size_bytes,
            file_hash=file_hash,
            monetization_eligible=False
        )
        
        # Store in database
        await self.content_collection.insert_one(content.model_dump())
        
        # Create audit log
        await self._create_audit_log(
            content_id=content_id,
            action="content_created",
            actor=user_id,
            actor_type="human",
            new_status=visibility_mode.value,
            metadata={"content_type": content_type, "is_adult": is_adult}
        )
        
        logger.info(f"Content created: {content_id} by user {user_id}")
        return content
    
    async def run_compliance_check(
        self,
        content_id: str
    ) -> Dict:
        """
        Run full AI compliance check on content
        """
        # Get content
        content = await self.content_collection.find_one({"content_id": content_id})
        if not content:
            raise ValueError(f"Content not found: {content_id}")
        
        # Run AI moderation
        result = await self.ai_moderator.comprehensive_compliance_check(
            title=content["title"],
            description=content.get("description", ""),
            is_adult=content.get("is_adult", False),
            content_type=content.get("content_type", "video")
        )
        
        # Update content with results
        update_data = {
            "sacarr_scores": result["sacarr_scores"].model_dump(),
            "prohibited_flags": result["prohibited_flags"].model_dump(),
            "compliance_status": result["compliance_status"].value,
            "updated_at": datetime.utcnow()
        }
        
        await self.content_collection.update_one(
            {"content_id": content_id},
            {"$set": update_data}
        )
        
        # Create audit log
        await self._create_audit_log(
            content_id=content_id,
            action="compliance_check_completed",
            actor="system",
            actor_type="ai",
            previous_status=content.get("compliance_status"),
            new_status=result["compliance_status"].value,
            compliance_check_results=result,
            reason=", ".join(result["rejection_reasons"]) if result["rejection_reasons"] else "Passed all checks"
        )
        
        logger.info(f"Compliance check completed for {content_id}: {result['compliance_status']}")
        return result
    
    async def request_public_release(
        self,
        content_id: str,
        user_id: str
    ) -> Dict:
        """
        Request to move content from Private to Public mode
        Triggers full compliance workflow
        """
        content = await self.content_collection.find_one({"content_id": content_id})
        if not content:
            raise ValueError(f"Content not found: {content_id}")
        
        if content["user_id"] != user_id:
            raise PermissionError("Only content owner can request public release")
        
        # Check if already public
        if content["visibility_mode"] == VisibilityMode.PUBLIC.value:
            return {"status": "already_public", "message": "Content is already public"}
        
        # Run compliance check
        compliance_result = await self.run_compliance_check(content_id)
        
        # Check licensing
        if content.get("licensing_status") != LicensingStatus.VERIFIED.value:
            await self._create_audit_log(
                content_id=content_id,
                action="public_release_rejected",
                actor="system",
                actor_type="ai",
                reason="Licensing not verified"
            )
            return {
                "status": "rejected",
                "reason": "Licensing verification required",
                "compliance_result": compliance_result
            }
        
        # Check compliance status
        if compliance_result["compliance_status"] != ComplianceStatus.APPROVED:
            return {
                "status": "rejected",
                "reason": "Compliance check failed",
                "rejection_reasons": compliance_result["rejection_reasons"],
                "compliance_result": compliance_result
            }
        
        # Approve public release
        await self.content_collection.update_one(
            {"content_id": content_id},
            {
                "$set": {
                    "visibility_mode": VisibilityMode.PUBLIC.value,
                    "published_at": datetime.utcnow(),
                    "monetization_eligible": True,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        await self._create_audit_log(
            content_id=content_id,
            action="public_release_approved",
            actor="system",
            actor_type="ai",
            previous_status=VisibilityMode.PRIVATE.value,
            new_status=VisibilityMode.PUBLIC.value,
            reason="All compliance checks passed"
        )
        
        logger.info(f"Content {content_id} approved for public release")
        return {
            "status": "approved",
            "message": "Content approved for public visibility",
            "compliance_result": compliance_result
        }
    
    async def get_content_by_id(
        self,
        content_id: str,
        requesting_user_id: Optional[str] = None
    ) -> Optional[ContentMetadata]:
        """
        Get content by ID with visibility check
        """
        content = await self.content_collection.find_one({"content_id": content_id})
        if not content:
            return None
        
        # Check visibility permissions
        if content["visibility_mode"] == VisibilityMode.PRIVATE.value:
            if not requesting_user_id or content["user_id"] != requesting_user_id:
                # Private content only visible to owner
                return None
        
        return ContentMetadata(**content)
    
    async def get_public_content(
        self,
        limit: int = 20,
        skip: int = 0
    ) -> List[ContentMetadata]:
        """
        Get all public content (approved and compliant)
        """
        cursor = self.content_collection.find({
            "visibility_mode": VisibilityMode.PUBLIC.value,
            "compliance_status": ComplianceStatus.APPROVED.value
        }).sort("published_at", -1).skip(skip).limit(limit)
        
        content_list = []
        async for doc in cursor:
            content_list.append(ContentMetadata(**doc))
        
        return content_list
    
    async def get_user_content(
        self,
        user_id: str,
        include_private: bool = True
    ) -> List[ContentMetadata]:
        """
        Get all content by user
        """
        query = {"user_id": user_id}
        if not include_private:
            query["visibility_mode"] = VisibilityMode.PUBLIC.value
        
        cursor = self.content_collection.find(query).sort("created_at", -1)
        
        content_list = []
        async for doc in cursor:
            content_list.append(ContentMetadata(**doc))
        
        return content_list
    
    async def update_licensing(
        self,
        content_id: str,
        user_id: str,
        licensing_metadata: LicensingMetadata
    ) -> bool:
        """
        Update licensing metadata for content
        """
        content = await self.content_collection.find_one({"content_id": content_id})
        if not content or content["user_id"] != user_id:
            return False
        
        await self.content_collection.update_one(
            {"content_id": content_id},
            {
                "$set": {
                    "licensing_metadata": licensing_metadata.model_dump(),
                    "licensing_status": LicensingStatus.VERIFIED.value,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        await self._create_audit_log(
            content_id=content_id,
            action="licensing_updated",
            actor=user_id,
            actor_type="human",
            previous_status=content.get("licensing_status"),
            new_status=LicensingStatus.VERIFIED.value
        )
        
        return True
    
    async def verify_user_age(
        self,
        user_id: str,
        verification_method: str = "checkbox",
        date_of_birth: Optional[str] = None
    ) -> bool:
        """
        Verify user is 18+ for adult content access
        """
        verification = UserAgeVerification(
            user_id=user_id,
            is_verified=True,
            verification_method=verification_method,
            verified_at=datetime.utcnow(),
            date_of_birth=date_of_birth
        )
        
        await self.users_collection.update_one(
            {"user_id": user_id},
            {"$set": {"age_verification": verification.model_dump()}},
            upsert=True
        )
        
        logger.info(f"Age verified for user {user_id} via {verification_method}")
        return True
    
    async def get_audit_logs(
        self,
        content_id: str
    ) -> List[AuditLog]:
        """
        Get audit log history for content
        """
        cursor = self.audit_collection.find(
            {"content_id": content_id}
        ).sort("timestamp", -1)
        
        logs = []
        async for doc in cursor:
            logs.append(AuditLog(**doc))
        
        return logs
    
    async def _create_audit_log(
        self,
        content_id: str,
        action: str,
        actor: str,
        actor_type: str,
        previous_status: Optional[str] = None,
        new_status: Optional[str] = None,
        reason: Optional[str] = None,
        metadata: Optional[Dict] = None,
        compliance_check_results: Optional[Dict] = None
    ):
        """
        Create immutable audit log entry
        """
        log = AuditLog(
            log_id=str(uuid.uuid4()),
            content_id=content_id,
            action=action,
            actor=actor,
            actor_type=actor_type,
            previous_status=previous_status,
            new_status=new_status,
            reason=reason,
            metadata=metadata,
            compliance_check_results=compliance_check_results
        )
        
        await self.audit_collection.insert_one(log.model_dump())
    
    async def _calculate_file_hash(self, file_path: str) -> str:
        """
        Calculate SHA256 hash of file for integrity verification
        """
        try:
            sha256_hash = hashlib.sha256()
            with open(file_path, "rb") as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest()
        except Exception as e:
            logger.error(f"Failed to calculate file hash: {e}")
            return "hash_failed"


# Singleton instance will be initialized with mongo client
_policy_service_instance = None

def get_content_policy_service(mongo_client: AsyncIOMotorClient) -> ContentPolicyService:
    """Get singleton content policy service instance"""
    global _policy_service_instance
    if _policy_service_instance is None:
        _policy_service_instance = ContentPolicyService(mongo_client)
    return _policy_service_instance
