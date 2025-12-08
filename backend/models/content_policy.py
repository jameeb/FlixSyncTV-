"""
FlixSyncTV Content Policy Models
FS-AICCS-12.9 Implementation
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class VisibilityMode(str, Enum):
    PRIVATE = "private"
    PUBLIC = "public"


class ComplianceStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    UNDER_REVIEW = "under_review"


class LicensingStatus(str, Enum):
    UNVERIFIED = "unverified"
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class SACARRScores(BaseModel):
    """S.A.C.A.R.R 6-Stage Structural Analysis"""
    stimulation: float = Field(0.0, ge=0, le=10, description="Immediate hook quality")
    anticipation: float = Field(0.0, ge=0, le=10, description="Suspense & motivation")
    captivation: float = Field(0.0, ge=0, le=10, description="Narrative traction")
    affection: float = Field(0.0, ge=0, le=10, description="Emotional bond")
    revelation: float = Field(0.0, ge=0, le=10, description="Twist/evolution")
    resolution: float = Field(0.0, ge=0, le=10, description="Logical payoff")
    
    @property
    def average_score(self) -> float:
        """Calculate average S.A.C.A.R.R score"""
        scores = [
            self.stimulation, self.anticipation, self.captivation,
            self.affection, self.revelation, self.resolution
        ]
        return sum(scores) / len(scores) if scores else 0.0
    
    @property
    def is_compliant(self) -> bool:
        """Check if content meets S.A.C.A.R.R minimum threshold (6.0/10)"""
        return self.average_score >= 6.0


class ProhibitedContentFlags(BaseModel):
    """Prohibited content detection flags"""
    graphic_gore: bool = False
    torture: bool = False
    illegal_acts: bool = False
    copyright_piracy: bool = False
    hate_speech: bool = False
    political_extremism: bool = False
    
    @property
    def has_violations(self) -> bool:
        """Check if any prohibited content detected"""
        return any([
            self.graphic_gore, self.torture, self.illegal_acts,
            self.copyright_piracy, self.hate_speech, self.political_extremism
        ])


class LicensingMetadata(BaseModel):
    """Content licensing information"""
    license_type: str = Field(..., description="Type of license (owned, licensed, public_domain)")
    license_holder: Optional[str] = Field(None, description="License holder name")
    license_document_url: Optional[str] = Field(None, description="URL to license document")
    expiry_date: Optional[datetime] = Field(None, description="License expiry date")
    notes: Optional[str] = Field(None, description="Additional licensing notes")


class ContentMetadata(BaseModel):
    """Extended content metadata for policy compliance"""
    content_id: str = Field(..., description="Unique content identifier")
    user_id: str = Field(..., description="Content owner user ID")
    title: str = Field(..., description="Content title")
    description: Optional[str] = Field(None, description="Content description")
    
    # Visibility & Status
    visibility_mode: VisibilityMode = Field(VisibilityMode.PRIVATE, description="Content visibility")
    compliance_status: ComplianceStatus = Field(ComplianceStatus.PENDING, description="Compliance status")
    licensing_status: LicensingStatus = Field(LicensingStatus.UNVERIFIED, description="Licensing verification status")
    
    # Content Classification
    is_adult: bool = Field(False, description="Adult/NSFW content flag")
    content_type: str = Field("video", description="Content type: video, audio, image")
    
    # Policy Compliance
    sacarr_scores: Optional[SACARRScores] = Field(None, description="S.A.C.A.R.R structural scores")
    prohibited_flags: ProhibitedContentFlags = Field(default_factory=ProhibitedContentFlags)
    licensing_metadata: Optional[LicensingMetadata] = Field(None, description="Licensing information")
    
    # Monetization
    monetization_eligible: bool = Field(False, description="Eligible for monetization")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    published_at: Optional[datetime] = Field(None, description="Public release timestamp")
    
    # File Information
    file_path: str = Field(..., description="File storage path")
    file_size_bytes: int = Field(..., description="File size in bytes")
    file_hash: Optional[str] = Field(None, description="Content hash for integrity")


class AuditLog(BaseModel):
    """Immutable audit log entry"""
    log_id: str = Field(..., description="Unique log ID")
    content_id: str = Field(..., description="Content being audited")
    action: str = Field(..., description="Action taken")
    actor: str = Field(..., description="Who performed action (user_id or 'system')")
    actor_type: str = Field(..., description="'human' or 'ai'")
    
    # Audit Details
    previous_status: Optional[str] = Field(None, description="Status before action")
    new_status: Optional[str] = Field(None, description="Status after action")
    reason: Optional[str] = Field(None, description="Reason for action")
    metadata: Optional[Dict] = Field(None, description="Additional audit metadata")
    
    # Compliance Data
    compliance_check_results: Optional[Dict] = Field(None, description="AI moderation results")
    
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class UserAgeVerification(BaseModel):
    """User age verification status"""
    user_id: str
    is_verified: bool = False
    verification_method: Optional[str] = Field(None, description="checkbox, id_upload, third_party")
    verified_at: Optional[datetime] = None
    date_of_birth: Optional[str] = Field(None, description="DOB for age calculation")


class ContentEntry(BaseModel):
    content_id: str
    creator_id: str
    title: str
    description: Optional[str] = None
    file_path: str
    file_size_bytes: int
    content_type: str  # video, audio, image
    is_adult: bool = False
    
    # Visibility
    visibility_mode: VisibilityMode = VisibilityMode.PRIVATE
    
    # Private Page Passcode Protection
    is_passcode_protected: bool = False
    passcode_hash: Optional[str] = None  # Hashed passcode for security
    
    # Compliance
    compliance_status: ComplianceStatus = ComplianceStatus.PENDING
    sacarr_scores: Optional[Dict[str, float]] = None
    prohibited_flags: List[str] = []
    moderation_notes: Optional[str] = None
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    reviewed_at: Optional[datetime] = None
    
    # Licensing
    licensing_info: Optional[Dict[str, Any]] = None
