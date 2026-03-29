"""
Enforcement System Service
==========================

Manages the tiered enforcement system for IP and policy violations.

Tiers:
- Tier 1 (Warning): Content removed, creator notified
- Tier 2 (Strike): Temporary upload restriction, required revision
- Tier 3 (Removal): Account suspension or permanent ban
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum
from datetime import datetime, timezone, timedelta
import uuid
import logging

logger = logging.getLogger(__name__)


class EnforcementTier(str, Enum):
    """Enforcement action tiers"""
    WARNING = "tier_1_warning"
    STRIKE = "tier_2_strike"
    REMOVAL = "tier_3_removal"


class EnforcementStatus(str, Enum):
    """Status of enforcement action"""
    ACTIVE = "active"
    APPEALED = "appealed"
    RESOLVED = "resolved"
    EXPIRED = "expired"
    OVERTURNED = "overturned"


class ViolationType(str, Enum):
    """Types of violations"""
    IP_INFRINGEMENT = "ip_infringement"
    COPYRIGHT = "copyright"
    TRADEMARK = "trademark"
    PLATFORM_ABUSE = "platform_abuse"
    TOS_VIOLATION = "tos_violation"
    SPAM = "spam"
    HARASSMENT = "harassment"


class EnforcementAction(BaseModel):
    """A single enforcement action"""
    action_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Target
    user_id: str
    content_id: Optional[str] = None
    project_id: Optional[str] = None
    
    # Action details
    tier: EnforcementTier
    violation_type: ViolationType
    description: str
    evidence: List[str] = Field(default_factory=list)
    
    # Status
    status: EnforcementStatus = EnforcementStatus.ACTIVE
    
    # Restrictions
    content_removed: bool = False
    upload_restricted: bool = False
    restriction_until: Optional[datetime] = None
    account_suspended: bool = False
    permanent_ban: bool = False
    
    # Appeal
    appeal_submitted: bool = False
    appeal_reason: Optional[str] = None
    appeal_submitted_at: Optional[datetime] = None
    appeal_resolved_at: Optional[datetime] = None
    appeal_decision: Optional[str] = None
    
    # Resolution
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution_notes: Optional[str] = None


class UserEnforcementRecord(BaseModel):
    """Complete enforcement record for a user"""
    user_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Counts
    total_warnings: int = 0
    total_strikes: int = 0
    total_removals: int = 0
    active_warnings: int = 0
    active_strikes: int = 0
    
    # Current status
    is_restricted: bool = False
    restriction_type: Optional[str] = None
    restriction_until: Optional[datetime] = None
    is_suspended: bool = False
    is_banned: bool = False
    
    # History
    actions: List[EnforcementAction] = Field(default_factory=list)
    
    # Good standing
    in_good_standing: bool = True
    last_violation_at: Optional[datetime] = None


class Appeal(BaseModel):
    """An appeal submission"""
    appeal_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    action_id: str
    user_id: str
    reason: str
    evidence: List[str] = Field(default_factory=list)
    
    status: Literal["pending", "reviewing", "approved", "denied"] = "pending"
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[str] = None
    decision_reason: Optional[str] = None


class EnforcementService:
    """
    Enforcement System Service
    
    Manages the tiered enforcement workflow:
    
    Tier 1 - Warning:
    - Content removed
    - Creator notified
    - No restrictions
    
    Tier 2 - Strike:
    - Content removed
    - Temporary upload restriction (7 days)
    - Required content revision
    
    Tier 3 - Removal:
    - Account suspension (30 days) or permanent ban
    - All content under review
    
    Escalation Rules:
    - 3 warnings in 30 days → automatic strike
    - 3 strikes in 90 days → automatic removal review
    - Repeat violations increase severity
    """
    
    # Escalation thresholds
    WARNINGS_TO_STRIKE = 3
    WARNINGS_WINDOW_DAYS = 30
    STRIKES_TO_REMOVAL = 3
    STRIKES_WINDOW_DAYS = 90
    
    # Restriction durations
    STRIKE_RESTRICTION_DAYS = 7
    SUSPENSION_DAYS = 30
    
    def __init__(self):
        self.user_records: Dict[str, UserEnforcementRecord] = {}
        self.appeals: List[Appeal] = []
        logger.info("Enforcement Service initialized")
    
    def _get_or_create_record(self, user_id: str) -> UserEnforcementRecord:
        """Get or create user enforcement record"""
        if user_id not in self.user_records:
            self.user_records[user_id] = UserEnforcementRecord(user_id=user_id)
        return self.user_records[user_id]
    
    def _count_recent_actions(
        self,
        record: UserEnforcementRecord,
        tier: EnforcementTier,
        days: int
    ) -> int:
        """Count actions of a tier within time window"""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        return sum(
            1 for a in record.actions
            if a.tier == tier and a.created_at >= cutoff and a.status == EnforcementStatus.ACTIVE
        )
    
    def _check_escalation(self, record: UserEnforcementRecord) -> Optional[EnforcementTier]:
        """Check if user should be escalated to higher tier"""
        # Check warning → strike escalation
        recent_warnings = self._count_recent_actions(
            record, EnforcementTier.WARNING, self.WARNINGS_WINDOW_DAYS
        )
        if recent_warnings >= self.WARNINGS_TO_STRIKE:
            return EnforcementTier.STRIKE
        
        # Check strike → removal escalation
        recent_strikes = self._count_recent_actions(
            record, EnforcementTier.STRIKE, self.STRIKES_WINDOW_DAYS
        )
        if recent_strikes >= self.STRIKES_TO_REMOVAL:
            return EnforcementTier.REMOVAL
        
        return None
    
    def _apply_restrictions(self, action: EnforcementAction, record: UserEnforcementRecord):
        """Apply restrictions based on tier"""
        if action.tier == EnforcementTier.WARNING:
            action.content_removed = True
            # No account restrictions for warnings
            
        elif action.tier == EnforcementTier.STRIKE:
            action.content_removed = True
            action.upload_restricted = True
            action.restriction_until = datetime.now(timezone.utc) + timedelta(days=self.STRIKE_RESTRICTION_DAYS)
            record.is_restricted = True
            record.restriction_type = "upload"
            record.restriction_until = action.restriction_until
            
        elif action.tier == EnforcementTier.REMOVAL:
            action.content_removed = True
            action.upload_restricted = True
            
            # Check if should be permanent ban (repeat offender)
            if record.total_removals >= 1:
                action.permanent_ban = True
                record.is_banned = True
            else:
                action.account_suspended = True
                action.restriction_until = datetime.now(timezone.utc) + timedelta(days=self.SUSPENSION_DAYS)
                record.is_suspended = True
                record.restriction_until = action.restriction_until
        
        # Update good standing
        record.in_good_standing = not (record.is_restricted or record.is_suspended or record.is_banned)
    
    def issue_action(
        self,
        user_id: str,
        tier: EnforcementTier,
        violation_type: ViolationType,
        description: str,
        content_id: Optional[str] = None,
        project_id: Optional[str] = None,
        evidence: List[str] = None
    ) -> EnforcementAction:
        """
        Issue an enforcement action against a user.
        
        Automatically handles:
        - Restriction application
        - Escalation checks
        - Record updates
        """
        record = self._get_or_create_record(user_id)
        
        # Check for automatic escalation
        escalation = self._check_escalation(record)
        if escalation and tier.value < escalation.value:
            tier = escalation
            description = f"[ESCALATED] {description}"
        
        # Create action
        action = EnforcementAction(
            user_id=user_id,
            content_id=content_id,
            project_id=project_id,
            tier=tier,
            violation_type=violation_type,
            description=description,
            evidence=evidence or []
        )
        
        # Apply restrictions
        self._apply_restrictions(action, record)
        
        # Update counts
        if tier == EnforcementTier.WARNING:
            record.total_warnings += 1
            record.active_warnings += 1
        elif tier == EnforcementTier.STRIKE:
            record.total_strikes += 1
            record.active_strikes += 1
        elif tier == EnforcementTier.REMOVAL:
            record.total_removals += 1
        
        record.last_violation_at = action.created_at
        record.actions.append(action)
        
        logger.info(f"Enforcement action issued: {tier.value} for user {user_id}")
        
        return action
    
    def submit_appeal(
        self,
        action_id: str,
        user_id: str,
        reason: str,
        evidence: List[str] = None
    ) -> Appeal:
        """Submit an appeal for an enforcement action"""
        # Find the action
        record = self._get_or_create_record(user_id)
        action = next((a for a in record.actions if a.action_id == action_id), None)
        
        if not action:
            raise ValueError(f"Action {action_id} not found for user {user_id}")
        
        if action.appeal_submitted:
            raise ValueError("Appeal already submitted for this action")
        
        # Create appeal
        appeal = Appeal(
            action_id=action_id,
            user_id=user_id,
            reason=reason,
            evidence=evidence or []
        )
        
        # Update action
        action.appeal_submitted = True
        action.appeal_reason = reason
        action.appeal_submitted_at = datetime.now(timezone.utc)
        action.status = EnforcementStatus.APPEALED
        
        self.appeals.append(appeal)
        
        logger.info(f"Appeal submitted for action {action_id}")
        
        return appeal
    
    def resolve_appeal(
        self,
        appeal_id: str,
        approved: bool,
        decision_reason: str,
        reviewer_id: str
    ) -> Appeal:
        """Resolve an appeal"""
        appeal = next((a for a in self.appeals if a.appeal_id == appeal_id), None)
        
        if not appeal:
            raise ValueError(f"Appeal {appeal_id} not found")
        
        # Update appeal
        appeal.status = "approved" if approved else "denied"
        appeal.reviewed_at = datetime.now(timezone.utc)
        appeal.reviewed_by = reviewer_id
        appeal.decision_reason = decision_reason
        
        # Update action
        record = self._get_or_create_record(appeal.user_id)
        action = next((a for a in record.actions if a.action_id == appeal.action_id), None)
        
        if action:
            action.appeal_resolved_at = datetime.now(timezone.utc)
            action.appeal_decision = decision_reason
            
            if approved:
                action.status = EnforcementStatus.OVERTURNED
                # Remove restrictions
                action.upload_restricted = False
                action.account_suspended = False
                
                # Update record
                if action.tier == EnforcementTier.WARNING:
                    record.active_warnings = max(0, record.active_warnings - 1)
                elif action.tier == EnforcementTier.STRIKE:
                    record.active_strikes = max(0, record.active_strikes - 1)
                
                # Check if user can be restored
                if record.active_warnings == 0 and record.active_strikes == 0:
                    record.is_restricted = False
                    record.is_suspended = False
                    record.restriction_type = None
                    record.restriction_until = None
                    record.in_good_standing = True
            else:
                action.status = EnforcementStatus.ACTIVE
        
        logger.info(f"Appeal {appeal_id} resolved: {'approved' if approved else 'denied'}")
        
        return appeal
    
    def get_user_record(self, user_id: str) -> UserEnforcementRecord:
        """Get user's enforcement record"""
        return self._get_or_create_record(user_id)
    
    def get_user_status(self, user_id: str) -> Dict[str, Any]:
        """Get user's current enforcement status"""
        record = self._get_or_create_record(user_id)
        
        return {
            "user_id": user_id,
            "in_good_standing": record.in_good_standing,
            "is_restricted": record.is_restricted,
            "restriction_type": record.restriction_type,
            "restriction_until": record.restriction_until.isoformat() if record.restriction_until else None,
            "is_suspended": record.is_suspended,
            "is_banned": record.is_banned,
            "total_warnings": record.total_warnings,
            "total_strikes": record.total_strikes,
            "active_warnings": record.active_warnings,
            "active_strikes": record.active_strikes,
            "last_violation": record.last_violation_at.isoformat() if record.last_violation_at else None
        }
    
    def check_user_can_upload(self, user_id: str) -> Dict[str, Any]:
        """Check if user can upload content"""
        record = self._get_or_create_record(user_id)
        
        # Check if restriction has expired
        if record.restriction_until and record.restriction_until <= datetime.now(timezone.utc):
            record.is_restricted = False
            record.restriction_type = None
            record.restriction_until = None
            record.in_good_standing = True
        
        can_upload = not (record.is_restricted or record.is_suspended or record.is_banned)
        
        return {
            "can_upload": can_upload,
            "reason": None if can_upload else (
                "Account is banned" if record.is_banned else
                "Account is suspended" if record.is_suspended else
                "Upload restricted due to policy violation"
            ),
            "restriction_until": record.restriction_until.isoformat() if record.restriction_until else None
        }
    
    def get_pending_appeals(self) -> List[Appeal]:
        """Get all pending appeals"""
        return [a for a in self.appeals if a.status in ["pending", "reviewing"]]
    
    def get_enforcement_stats(self) -> Dict[str, Any]:
        """Get overall enforcement statistics"""
        total_users = len(self.user_records)
        total_actions = sum(len(r.actions) for r in self.user_records.values())
        total_warnings = sum(r.total_warnings for r in self.user_records.values())
        total_strikes = sum(r.total_strikes for r in self.user_records.values())
        total_removals = sum(r.total_removals for r in self.user_records.values())
        
        restricted_users = sum(1 for r in self.user_records.values() if r.is_restricted)
        suspended_users = sum(1 for r in self.user_records.values() if r.is_suspended)
        banned_users = sum(1 for r in self.user_records.values() if r.is_banned)
        
        return {
            "total_users_with_actions": total_users,
            "total_actions": total_actions,
            "by_tier": {
                "warnings": total_warnings,
                "strikes": total_strikes,
                "removals": total_removals
            },
            "current_restrictions": {
                "restricted": restricted_users,
                "suspended": suspended_users,
                "banned": banned_users
            },
            "pending_appeals": len(self.get_pending_appeals())
        }


# Singleton
_enforcement_service = None

def get_enforcement_service() -> EnforcementService:
    global _enforcement_service
    if _enforcement_service is None:
        _enforcement_service = EnforcementService()
    return _enforcement_service
