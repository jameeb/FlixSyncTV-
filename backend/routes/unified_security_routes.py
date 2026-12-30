"""
Unified Security API Routes
============================

Combines all security services into a single API namespace:
- IP Originality Check
- Enforcement System
- Security Monitoring
- Content Policy Validation

This is the security gateway for FlixSyncTV and CreatorOne Studios.
"""

from fastapi import APIRouter, HTTPException, Query, Depends
from ecosystem.common import current_admin_id
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from services.ip_originality_service import (
    get_ip_originality_service,
    IPRiskLevel,
    IPCategory
)
from services.enforcement_service import (
    get_enforcement_service,
    EnforcementTier,
    ViolationType,
    EnforcementStatus
)
from services.security_monitoring_service import (
    get_security_monitoring_service,
    AlertSeverity,
    AlertCategory,
    AuditAction
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/security", tags=["Unified Security"])


# =============================================================================
# Request Models
# =============================================================================

class IPCheckRequest(BaseModel):
    """Request for IP originality check"""
    content: str
    content_type: str = "prompt"  # prompt, script, character_name, project_title
    user_id: Optional[str] = None
    project_id: Optional[str] = None


class ContentValidationRequest(BaseModel):
    """Request for content policy validation"""
    content: str
    content_type: str = "prompt"
    user_id: Optional[str] = None
    project_id: Optional[str] = None
    pre_publish: bool = True  # If true, blocks on violations


class EnforcementActionRequest(BaseModel):
    """Request to issue enforcement action"""
    user_id: str
    tier: str  # tier_1_warning, tier_2_strike, tier_3_removal
    violation_type: str
    description: str
    content_id: Optional[str] = None
    project_id: Optional[str] = None
    evidence: List[str] = Field(default_factory=list)


class AppealRequest(BaseModel):
    """Request to submit an appeal"""
    action_id: str
    user_id: str
    reason: str
    evidence: List[str] = Field(default_factory=list)


class AppealResolutionRequest(BaseModel):
    """Request to resolve an appeal"""
    appeal_id: str
    approved: bool
    decision_reason: str
    reviewer_id: str


class AlertCreateRequest(BaseModel):
    """Request to create a security alert"""
    severity: str
    category: str
    title: str
    description: str
    user_id: Optional[str] = None
    ip_address: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AuditLogRequest(BaseModel):
    """Request to log an action"""
    action: str
    user_id: Optional[str] = None
    endpoint: Optional[str] = None
    method: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    success: bool = True


# =============================================================================
# IP ORIGINALITY CHECK ENDPOINTS
# =============================================================================

@router.post("/ip-check")
async def check_ip_originality(request: IPCheckRequest):
    """
    Check content for IP/copyright violations.
    
    Returns:
    - Risk level (clear, low, medium, high, critical)
    - Matched violations
    - Suggestions for original alternatives
    """
    service = get_ip_originality_service()
    
    result = service.check_content(
        content_text=request.content,
        content_type=request.content_type,
        user_id=request.user_id,
        project_id=request.project_id
    )
    
    return {
        "check_id": result.check_id,
        "risk_level": result.risk_level.value,
        "is_original": result.is_original,
        "should_block": result.should_block,
        "matches": [
            {
                "category": m.category.value,
                "matched_term": m.matched_term,
                "original_ip": m.original_ip,
                "confidence": m.confidence,
                "context": m.context,
                "suggestion": m.suggestion
            }
            for m in result.matches
        ],
        "suggestions": result.suggestions,
        "scan_duration_ms": result.scan_duration_ms
    }


@router.get("/ip-check/history")
async def get_ip_check_history(
    user_id: Optional[str] = None,
    limit: int = Query(default=50, le=100)
):
    """Get IP check history"""
    service = get_ip_originality_service()
    history = service.get_check_history(user_id=user_id, limit=limit)
    
    return {
        "history": [
            {
                "check_id": h.check_id,
                "created_at": h.created_at.isoformat(),
                "content_type": h.content_type,
                "risk_level": h.risk_level.value,
                "is_original": h.is_original,
                "matches_count": len(h.matches)
            }
            for h in history
        ],
        "total": len(history)
    }


@router.get("/ip-check/archetypes")
async def get_safe_archetypes():
    """Get list of safe archetypes that are NOT IP violations"""
    service = get_ip_originality_service()
    return {
        "archetypes": service.get_safe_archetypes(),
        "description": "These generic character types are safe to use and do not constitute IP violations"
    }


@router.get("/ip-check/policy")
async def get_ip_policy():
    """Get IP policy summary"""
    service = get_ip_originality_service()
    return service.get_policy_summary()


# =============================================================================
# CONTENT VALIDATION ENDPOINTS
# =============================================================================

@router.post("/validate-content")
async def validate_content(request: ContentValidationRequest):
    """
    Pre-publish content validation.
    
    Combines IP check with policy enforcement.
    If pre_publish=True and violations found, returns blocking recommendation.
    """
    ip_service = get_ip_originality_service()
    enforcement_service = get_enforcement_service()
    
    # Run IP check
    ip_result = ip_service.check_content(
        content_text=request.content,
        content_type=request.content_type,
        user_id=request.user_id,
        project_id=request.project_id
    )
    
    # Check user's enforcement status
    can_upload = {"can_upload": True, "reason": None}
    if request.user_id:
        can_upload = enforcement_service.check_user_can_upload(request.user_id)
    
    # Determine overall validation result
    validation_passed = ip_result.is_original and can_upload["can_upload"]
    should_block = (
        request.pre_publish and 
        (ip_result.should_block or not can_upload["can_upload"])
    )
    
    return {
        "validation_passed": validation_passed,
        "should_block": should_block,
        "ip_check": {
            "check_id": ip_result.check_id,
            "risk_level": ip_result.risk_level.value,
            "is_original": ip_result.is_original,
            "matches_count": len(ip_result.matches),
            "suggestions": ip_result.suggestions
        },
        "user_status": can_upload,
        "recommendation": (
            "Content is clear for publishing" if validation_passed else
            "Content blocked due to IP violations" if ip_result.should_block else
            "Content blocked due to account restrictions" if not can_upload["can_upload"] else
            "Review IP concerns before publishing"
        )
    }


@router.get("/policy/rules")
async def get_policy_rules():
    """Get all content policy rules"""
    ip_service = get_ip_originality_service()
    
    return {
        "ip_policy": ip_service.get_policy_summary(),
        "enforcement_tiers": {
            "tier_1_warning": {
                "name": "Warning",
                "description": "Content removed, creator notified",
                "restrictions": "None"
            },
            "tier_2_strike": {
                "name": "Strike",
                "description": "Temporary upload restriction, required revision",
                "restrictions": "7-day upload restriction"
            },
            "tier_3_removal": {
                "name": "Removal",
                "description": "Account suspension or permanent ban",
                "restrictions": "30-day suspension or permanent ban"
            }
        },
        "escalation_rules": {
            "warnings_to_strike": "3 warnings in 30 days",
            "strikes_to_removal": "3 strikes in 90 days"
        },
        "platform_statement": "FlixSyncTV is a platform for original storytelling. We don't host copies—we build the next generation of creators."
    }


# =============================================================================
# ENFORCEMENT SYSTEM ENDPOINTS
# =============================================================================

@router.post("/enforcement/action")
async def issue_enforcement_action(request: EnforcementActionRequest, _admin: str = Depends(current_admin_id)):
    """Issue an enforcement action against a user"""
    service = get_enforcement_service()
    
    # Convert string to enum
    try:
        tier = EnforcementTier(request.tier)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid tier: {request.tier}")
    
    try:
        violation_type = ViolationType(request.violation_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid violation type: {request.violation_type}")
    
    action = service.issue_action(
        user_id=request.user_id,
        tier=tier,
        violation_type=violation_type,
        description=request.description,
        content_id=request.content_id,
        project_id=request.project_id,
        evidence=request.evidence
    )
    
    return {
        "action_id": action.action_id,
        "tier": action.tier.value,
        "violation_type": action.violation_type.value,
        "status": action.status.value,
        "content_removed": action.content_removed,
        "upload_restricted": action.upload_restricted,
        "restriction_until": action.restriction_until.isoformat() if action.restriction_until else None,
        "account_suspended": action.account_suspended,
        "permanent_ban": action.permanent_ban
    }


@router.get("/enforcement/user/{user_id}")
async def get_user_enforcement_record(user_id: str):
    """Get enforcement record for a user"""
    service = get_enforcement_service()
    record = service.get_user_record(user_id)
    
    return {
        "user_id": record.user_id,
        "in_good_standing": record.in_good_standing,
        "total_warnings": record.total_warnings,
        "total_strikes": record.total_strikes,
        "total_removals": record.total_removals,
        "active_warnings": record.active_warnings,
        "active_strikes": record.active_strikes,
        "is_restricted": record.is_restricted,
        "restriction_type": record.restriction_type,
        "restriction_until": record.restriction_until.isoformat() if record.restriction_until else None,
        "is_suspended": record.is_suspended,
        "is_banned": record.is_banned,
        "last_violation": record.last_violation_at.isoformat() if record.last_violation_at else None,
        "actions": [
            {
                "action_id": a.action_id,
                "tier": a.tier.value,
                "violation_type": a.violation_type.value,
                "description": a.description,
                "status": a.status.value,
                "created_at": a.created_at.isoformat()
            }
            for a in record.actions
        ]
    }


@router.get("/enforcement/user/{user_id}/status")
async def get_user_enforcement_status(user_id: str):
    """Get quick enforcement status for a user"""
    service = get_enforcement_service()
    return service.get_user_status(user_id)


@router.get("/enforcement/user/{user_id}/can-upload")
async def check_user_can_upload(user_id: str):
    """Check if user can upload content"""
    service = get_enforcement_service()
    return service.check_user_can_upload(user_id)


@router.post("/enforcement/appeal")
async def submit_appeal(request: AppealRequest):
    """Submit an appeal for an enforcement action"""
    service = get_enforcement_service()
    
    try:
        appeal = service.submit_appeal(
            action_id=request.action_id,
            user_id=request.user_id,
            reason=request.reason,
            evidence=request.evidence
        )
        
        return {
            "appeal_id": appeal.appeal_id,
            "action_id": appeal.action_id,
            "status": appeal.status,
            "created_at": appeal.created_at.isoformat()
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/enforcement/appeal/resolve")
async def resolve_appeal(request: AppealResolutionRequest, _admin: str = Depends(current_admin_id)):
    """Resolve an appeal (admin only)"""
    service = get_enforcement_service()
    
    try:
        appeal = service.resolve_appeal(
            appeal_id=request.appeal_id,
            approved=request.approved,
            decision_reason=request.decision_reason,
            reviewer_id=request.reviewer_id
        )
        
        return {
            "appeal_id": appeal.appeal_id,
            "status": appeal.status,
            "decision_reason": appeal.decision_reason,
            "reviewed_at": appeal.reviewed_at.isoformat() if appeal.reviewed_at else None
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/enforcement/appeals/pending")
async def get_pending_appeals():
    """Get all pending appeals"""
    service = get_enforcement_service()
    appeals = service.get_pending_appeals()
    
    return {
        "appeals": [
            {
                "appeal_id": a.appeal_id,
                "action_id": a.action_id,
                "user_id": a.user_id,
                "reason": a.reason,
                "status": a.status,
                "created_at": a.created_at.isoformat()
            }
            for a in appeals
        ],
        "total": len(appeals)
    }


@router.get("/enforcement/stats")
async def get_enforcement_stats():
    """Get enforcement system statistics"""
    service = get_enforcement_service()
    return service.get_enforcement_stats()


# =============================================================================
# SECURITY MONITORING ENDPOINTS
# =============================================================================

@router.get("/metrics")
async def get_security_metrics():
    """Get security metrics (Prometheus-compatible format)"""
    service = get_security_monitoring_service()
    return service.get_metrics()


@router.get("/audit-log")
async def get_audit_log(
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = Query(default=100, le=500)
):
    """Get audit log entries"""
    service = get_security_monitoring_service()
    
    action_enum = None
    if action:
        try:
            action_enum = AuditAction(action)
        except ValueError:
            pass
    
    entries = service.get_audit_log(
        user_id=user_id,
        action=action_enum,
        limit=limit
    )
    
    return {
        "entries": [
            {
                "log_id": e.log_id,
                "timestamp": e.timestamp.isoformat(),
                "action": e.action.value,
                "user_id": e.user_id,
                "endpoint": e.endpoint,
                "method": e.method,
                "resource_type": e.resource_type,
                "resource_id": e.resource_id,
                "success": e.success
            }
            for e in entries
        ],
        "total": len(entries)
    }


@router.post("/audit-log")
async def log_audit_action(request: AuditLogRequest, _admin: str = Depends(current_admin_id)):
    """Log an auditable action"""
    service = get_security_monitoring_service()
    
    try:
        action_enum = AuditAction(request.action)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid action: {request.action}")
    
    entry = service.log_action(
        action=action_enum,
        user_id=request.user_id,
        endpoint=request.endpoint,
        method=request.method,
        resource_type=request.resource_type,
        resource_id=request.resource_id,
        details=request.details,
        success=request.success
    )
    
    return {
        "log_id": entry.log_id,
        "timestamp": entry.timestamp.isoformat(),
        "action": entry.action.value
    }


@router.get("/alerts")
async def get_alerts(
    severity: Optional[str] = None,
    category: Optional[str] = None,
    user_id: Optional[str] = None,
    resolved: Optional[bool] = None,
    limit: int = Query(default=100, le=500)
):
    """Get security alerts"""
    service = get_security_monitoring_service()
    
    severity_enum = None
    if severity:
        try:
            severity_enum = AlertSeverity(severity)
        except ValueError:
            pass
    
    category_enum = None
    if category:
        try:
            category_enum = AlertCategory(category)
        except ValueError:
            pass
    
    alerts = service.get_alerts(
        severity=severity_enum,
        category=category_enum,
        user_id=user_id,
        resolved=resolved,
        limit=limit
    )
    
    return {
        "alerts": [
            {
                "alert_id": a.alert_id,
                "created_at": a.created_at.isoformat(),
                "severity": a.severity.value,
                "category": a.category.value,
                "title": a.title,
                "description": a.description,
                "user_id": a.user_id,
                "acknowledged": a.acknowledged,
                "resolved": a.resolved
            }
            for a in alerts
        ],
        "total": len(alerts)
    }


@router.post("/alerts")
async def create_alert(request: AlertCreateRequest):
    """Create a security alert"""
    service = get_security_monitoring_service()
    
    try:
        severity_enum = AlertSeverity(request.severity)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid severity: {request.severity}")
    
    try:
        category_enum = AlertCategory(request.category)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid category: {request.category}")
    
    alert = service.create_alert(
        severity=severity_enum,
        category=category_enum,
        title=request.title,
        description=request.description,
        user_id=request.user_id,
        ip_address=request.ip_address,
        metadata=request.metadata
    )
    
    return {
        "alert_id": alert.alert_id,
        "created_at": alert.created_at.isoformat(),
        "severity": alert.severity.value,
        "category": alert.category.value
    }


@router.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str, acknowledged_by: str, _admin: str = Depends(current_admin_id)):
    """Acknowledge an alert"""
    service = get_security_monitoring_service()
    
    alert = service.acknowledge_alert(alert_id, acknowledged_by)
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    return {
        "alert_id": alert.alert_id,
        "acknowledged": alert.acknowledged,
        "acknowledged_at": alert.acknowledged_at.isoformat() if alert.acknowledged_at else None
    }


@router.post("/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: str, _admin: str = Depends(current_admin_id)):
    """Resolve an alert"""
    service = get_security_monitoring_service()
    
    alert = service.resolve_alert(alert_id)
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    return {
        "alert_id": alert.alert_id,
        "resolved": alert.resolved,
        "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None
    }


@router.get("/dashboard/{user_id}")
async def get_user_security_dashboard(user_id: str):
    """Get security dashboard for a user"""
    service = get_security_monitoring_service()
    dashboard = service.get_user_security_dashboard(user_id)
    
    return {
        "user_id": dashboard.user_id,
        "generated_at": dashboard.generated_at.isoformat(),
        "security_score": dashboard.security_score,
        "login_activity": {
            "recent_logins": [
                {
                    "timestamp": l.timestamp.isoformat(),
                    "ip_address": l.ip_address,
                    "success": l.success
                }
                for l in dashboard.recent_logins
            ],
            "failed_attempts": dashboard.failed_login_attempts,
            "last_login": dashboard.last_login.isoformat() if dashboard.last_login else None,
            "last_login_ip": dashboard.last_login_ip
        },
        "api_activity": {
            "calls_today": dashboard.api_calls_today,
            "calls_this_week": dashboard.api_calls_this_week,
            "most_used_endpoints": dashboard.most_used_endpoints
        },
        "security_status": {
            "two_factor_enabled": dashboard.two_factor_enabled,
            "active_sessions": dashboard.active_sessions
        },
        "active_alerts": len(dashboard.active_alerts),
        "recommendations": dashboard.recommendations
    }


# =============================================================================
# HEALTH & INFO
# =============================================================================

@router.get("/health")
async def get_security_health():
    """Get overall security system health"""
    monitoring = get_security_monitoring_service()
    enforcement = get_enforcement_service()
    ip_service = get_ip_originality_service()
    
    metrics = monitoring.get_metrics()
    
    return {
        "status": "healthy",
        "health_score": metrics.get("security_health_score", {}).get("value", 100),
        "components": {
            "ip_originality": "active",
            "enforcement": "active",
            "monitoring": "active"
        },
        "stats": {
            "active_alerts": metrics.get("security_alerts_active", {}).get("value", 0),
            "enforcement": enforcement.get_enforcement_stats(),
            "ip_checks_performed": len(ip_service.check_history)
        }
    }


@router.get("/info")
async def get_security_info():
    """Get security system information"""
    return {
        "name": "FlixSyncTV Unified Security & IP Policy Framework",
        "version": "1.0.0",
        "components": [
            {
                "name": "IP Originality Check",
                "description": "AI-powered scanning for IP similarity before publishing"
            },
            {
                "name": "Enforcement System",
                "description": "Tiered enforcement for policy violations (Warning → Strike → Removal)"
            },
            {
                "name": "Security Monitoring",
                "description": "Metrics, audit logging, alerts, and creator dashboards"
            },
            {
                "name": "Content Validation",
                "description": "Pre-publish validation combining IP check and policy enforcement"
            }
        ],
        "core_principle": "Security protects infrastructure and accounts. It never touches creative content.",
        "freedom_guarantee": "Creators retain full creative freedom. IP rules ensure original content ownership."
    }
