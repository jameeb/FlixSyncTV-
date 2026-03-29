"""
Security Monitoring Service
===========================

Provides security metrics, audit logging, and alert management.
Exposes Prometheus-style metrics for infrastructure monitoring.

Components:
- Metrics collection (CPU, GPU, memory, network)
- Audit trail logging
- Security alerts
- Creator security dashboard data
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum
from datetime import datetime, timezone, timedelta
import uuid
import logging
import random

logger = logging.getLogger(__name__)


class AlertSeverity(str, Enum):
    """Alert severity levels"""
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertCategory(str, Enum):
    """Alert categories"""
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    RATE_LIMIT = "rate_limit"
    INTRUSION = "intrusion"
    VULNERABILITY = "vulnerability"
    SYSTEM = "system"
    API = "api"
    CONTENT = "content"


class AuditAction(str, Enum):
    """Auditable actions"""
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    PASSWORD_CHANGE = "password_change"
    API_CALL = "api_call"
    CONTENT_CREATE = "content_create"
    CONTENT_UPDATE = "content_update"
    CONTENT_DELETE = "content_delete"
    CONTENT_PUBLISH = "content_publish"
    PAYMENT = "payment"
    SUBSCRIPTION_CHANGE = "subscription_change"
    SETTINGS_CHANGE = "settings_change"
    ENFORCEMENT_ACTION = "enforcement_action"
    ADMIN_ACTION = "admin_action"


class SecurityAlert(BaseModel):
    """A security alert"""
    alert_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    severity: AlertSeverity
    category: AlertCategory
    title: str
    description: str
    
    # Context
    user_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    resource: Optional[str] = None
    
    # Status
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AuditLogEntry(BaseModel):
    """An audit log entry"""
    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    action: AuditAction
    user_id: Optional[str] = None
    
    # Request context
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    endpoint: Optional[str] = None
    method: Optional[str] = None
    
    # Action details
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    
    # Result
    success: bool = True
    error_message: Optional[str] = None


class MetricType(str, Enum):
    """Metric types"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"


class SecurityMetric(BaseModel):
    """A security metric"""
    name: str
    type: MetricType
    value: float
    labels: Dict[str, str] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    help_text: str = ""


class LoginAttempt(BaseModel):
    """Record of a login attempt"""
    attempt_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    user_id: Optional[str] = None
    email: str
    ip_address: str
    user_agent: str
    success: bool
    failure_reason: Optional[str] = None
    location: Optional[str] = None


class UserSecurityDashboard(BaseModel):
    """Security dashboard data for a user"""
    user_id: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Login activity
    recent_logins: List[LoginAttempt] = Field(default_factory=list)
    failed_login_attempts: int = 0
    last_login: Optional[datetime] = None
    last_login_ip: Optional[str] = None
    
    # API activity
    api_calls_today: int = 0
    api_calls_this_week: int = 0
    most_used_endpoints: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Security status
    two_factor_enabled: bool = False
    password_last_changed: Optional[datetime] = None
    active_sessions: int = 1
    
    # Alerts
    active_alerts: List[SecurityAlert] = Field(default_factory=list)
    
    # Recommendations
    security_score: int = 0  # 0-100
    recommendations: List[str] = Field(default_factory=list)


class SecurityMonitoringService:
    """
    Security Monitoring Service
    
    Provides:
    - Prometheus-style metrics
    - Audit logging
    - Security alerts
    - Creator security dashboards
    
    Freedom Guarantee:
    - Monitors infrastructure and accounts only
    - Does NOT inspect creative content
    - Does NOT censor based on content
    """
    
    def __init__(self):
        self.alerts: List[SecurityAlert] = []
        self.audit_log: List[AuditLogEntry] = []
        self.login_attempts: List[LoginAttempt] = []
        self.metrics_cache: Dict[str, SecurityMetric] = {}
        
        # Initialize base metrics
        self._init_base_metrics()
        
        logger.info("Security Monitoring Service initialized")
    
    def _init_base_metrics(self):
        """Initialize base security metrics"""
        base_metrics = [
            ("security_login_total", MetricType.COUNTER, "Total login attempts"),
            ("security_login_failed_total", MetricType.COUNTER, "Total failed login attempts"),
            ("security_api_requests_total", MetricType.COUNTER, "Total API requests"),
            ("security_api_errors_total", MetricType.COUNTER, "Total API errors"),
            ("security_active_sessions", MetricType.GAUGE, "Number of active sessions"),
            ("security_alerts_active", MetricType.GAUGE, "Number of active alerts"),
            ("security_blocked_ips", MetricType.GAUGE, "Number of blocked IPs"),
            ("security_rate_limit_hits", MetricType.COUNTER, "Rate limit hits"),
        ]
        
        for name, metric_type, help_text in base_metrics:
            self.metrics_cache[name] = SecurityMetric(
                name=name,
                type=metric_type,
                value=0.0,
                help_text=help_text
            )
    
    # =========================================================================
    # METRICS
    # =========================================================================
    
    def increment_metric(self, name: str, value: float = 1.0, labels: Dict[str, str] = None):
        """Increment a counter metric"""
        if name in self.metrics_cache:
            self.metrics_cache[name].value += value
            self.metrics_cache[name].timestamp = datetime.now(timezone.utc)
            if labels:
                self.metrics_cache[name].labels.update(labels)
    
    def set_metric(self, name: str, value: float, labels: Dict[str, str] = None):
        """Set a gauge metric"""
        if name in self.metrics_cache:
            self.metrics_cache[name].value = value
            self.metrics_cache[name].timestamp = datetime.now(timezone.utc)
            if labels:
                self.metrics_cache[name].labels.update(labels)
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get all metrics in Prometheus-compatible format"""
        metrics_output = {}
        
        for name, metric in self.metrics_cache.items():
            metrics_output[name] = {
                "type": metric.type.value,
                "value": metric.value,
                "labels": metric.labels,
                "timestamp": metric.timestamp.isoformat(),
                "help": metric.help_text
            }
        
        # Add computed metrics
        metrics_output["security_health_score"] = {
            "type": "gauge",
            "value": self._calculate_health_score(),
            "labels": {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "help": "Overall security health score (0-100)"
        }
        
        return metrics_output
    
    def _calculate_health_score(self) -> float:
        """Calculate overall security health score"""
        score = 100.0
        
        # Deduct for active critical/high alerts
        critical_alerts = sum(1 for a in self.alerts if a.severity == AlertSeverity.CRITICAL and not a.resolved)
        high_alerts = sum(1 for a in self.alerts if a.severity == AlertSeverity.HIGH and not a.resolved)
        score -= critical_alerts * 20
        score -= high_alerts * 10
        
        # Deduct for high failed login rate
        recent_logins = [l for l in self.login_attempts if l.timestamp > datetime.now(timezone.utc) - timedelta(hours=1)]
        if recent_logins:
            fail_rate = sum(1 for l in recent_logins if not l.success) / len(recent_logins)
            if fail_rate > 0.3:
                score -= 15
        
        return max(0, min(100, score))
    
    # =========================================================================
    # AUDIT LOGGING
    # =========================================================================
    
    def log_action(
        self,
        action: AuditAction,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        endpoint: Optional[str] = None,
        method: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        details: Dict[str, Any] = None,
        success: bool = True,
        error_message: Optional[str] = None
    ) -> AuditLogEntry:
        """Log an auditable action"""
        entry = AuditLogEntry(
            action=action,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            endpoint=endpoint,
            method=method,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            success=success,
            error_message=error_message
        )
        
        self.audit_log.append(entry)
        
        # Update metrics
        self.increment_metric("security_api_requests_total")
        if not success:
            self.increment_metric("security_api_errors_total")
        
        logger.debug(f"Audit log: {action.value} by {user_id}")
        
        return entry
    
    def get_audit_log(
        self,
        user_id: Optional[str] = None,
        action: Optional[AuditAction] = None,
        since: Optional[datetime] = None,
        limit: int = 100
    ) -> List[AuditLogEntry]:
        """Get audit log entries"""
        entries = self.audit_log
        
        if user_id:
            entries = [e for e in entries if e.user_id == user_id]
        if action:
            entries = [e for e in entries if e.action == action]
        if since:
            entries = [e for e in entries if e.timestamp >= since]
        
        return sorted(entries, key=lambda e: e.timestamp, reverse=True)[:limit]
    
    # =========================================================================
    # ALERTS
    # =========================================================================
    
    def create_alert(
        self,
        severity: AlertSeverity,
        category: AlertCategory,
        title: str,
        description: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource: Optional[str] = None,
        metadata: Dict[str, Any] = None
    ) -> SecurityAlert:
        """Create a security alert"""
        alert = SecurityAlert(
            severity=severity,
            category=category,
            title=title,
            description=description,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            resource=resource,
            metadata=metadata or {}
        )
        
        self.alerts.append(alert)
        
        # Update metric
        active_count = sum(1 for a in self.alerts if not a.resolved)
        self.set_metric("security_alerts_active", active_count)
        
        logger.warning(f"Security alert: [{severity.value}] {title}")
        
        return alert
    
    def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> Optional[SecurityAlert]:
        """Acknowledge an alert"""
        alert = next((a for a in self.alerts if a.alert_id == alert_id), None)
        
        if alert:
            alert.acknowledged = True
            alert.acknowledged_at = datetime.now(timezone.utc)
            alert.acknowledged_by = acknowledged_by
        
        return alert
    
    def resolve_alert(self, alert_id: str) -> Optional[SecurityAlert]:
        """Resolve an alert"""
        alert = next((a for a in self.alerts if a.alert_id == alert_id), None)
        
        if alert:
            alert.resolved = True
            alert.resolved_at = datetime.now(timezone.utc)
            
            # Update metric
            active_count = sum(1 for a in self.alerts if not a.resolved)
            self.set_metric("security_alerts_active", active_count)
        
        return alert
    
    def get_alerts(
        self,
        severity: Optional[AlertSeverity] = None,
        category: Optional[AlertCategory] = None,
        user_id: Optional[str] = None,
        resolved: Optional[bool] = None,
        limit: int = 100
    ) -> List[SecurityAlert]:
        """Get alerts with filters"""
        alerts = self.alerts
        
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        if category:
            alerts = [a for a in alerts if a.category == category]
        if user_id:
            alerts = [a for a in alerts if a.user_id == user_id]
        if resolved is not None:
            alerts = [a for a in alerts if a.resolved == resolved]
        
        return sorted(alerts, key=lambda a: a.created_at, reverse=True)[:limit]
    
    # =========================================================================
    # LOGIN TRACKING
    # =========================================================================
    
    def record_login_attempt(
        self,
        email: str,
        ip_address: str,
        user_agent: str,
        success: bool,
        user_id: Optional[str] = None,
        failure_reason: Optional[str] = None
    ) -> LoginAttempt:
        """Record a login attempt"""
        attempt = LoginAttempt(
            user_id=user_id,
            email=email,
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            failure_reason=failure_reason
        )
        
        self.login_attempts.append(attempt)
        
        # Update metrics
        self.increment_metric("security_login_total")
        if not success:
            self.increment_metric("security_login_failed_total")
            
            # Check for brute force
            recent_failures = sum(
                1 for l in self.login_attempts
                if l.ip_address == ip_address
                and not l.success
                and l.timestamp > datetime.now(timezone.utc) - timedelta(minutes=15)
            )
            
            if recent_failures >= 5:
                self.create_alert(
                    severity=AlertSeverity.HIGH,
                    category=AlertCategory.AUTHENTICATION,
                    title="Potential brute force attack detected",
                    description=f"Multiple failed login attempts from IP {ip_address}",
                    ip_address=ip_address,
                    metadata={"failed_attempts": recent_failures, "email": email}
                )
        
        return attempt
    
    def get_login_history(self, user_id: str, limit: int = 20) -> List[LoginAttempt]:
        """Get login history for a user"""
        attempts = [l for l in self.login_attempts if l.user_id == user_id]
        return sorted(attempts, key=lambda l: l.timestamp, reverse=True)[:limit]
    
    # =========================================================================
    # CREATOR DASHBOARD
    # =========================================================================
    
    def get_user_security_dashboard(self, user_id: str) -> UserSecurityDashboard:
        """Generate security dashboard for a user"""
        # Get login history
        recent_logins = self.get_login_history(user_id, limit=10)
        failed_attempts = sum(1 for l in recent_logins if not l.success)
        
        last_login = None
        last_login_ip = None
        successful_logins = [l for l in recent_logins if l.success]
        if successful_logins:
            last_login = successful_logins[0].timestamp
            last_login_ip = successful_logins[0].ip_address
        
        # Get API activity
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = today - timedelta(days=7)
        
        user_logs = [l for l in self.audit_log if l.user_id == user_id]
        api_calls_today = sum(1 for l in user_logs if l.timestamp >= today)
        api_calls_week = sum(1 for l in user_logs if l.timestamp >= week_ago)
        
        # Get endpoint usage
        endpoint_counts: Dict[str, int] = {}
        for log in user_logs:
            if log.endpoint:
                endpoint_counts[log.endpoint] = endpoint_counts.get(log.endpoint, 0) + 1
        
        most_used = sorted(endpoint_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        # Get alerts
        user_alerts = [a for a in self.alerts if a.user_id == user_id and not a.resolved]
        
        # Calculate security score
        score = 70  # Base score
        if failed_attempts == 0:
            score += 10
        if len(user_alerts) == 0:
            score += 10
        # Would add more factors like 2FA, password age, etc.
        
        # Generate recommendations
        recommendations = []
        if failed_attempts > 0:
            recommendations.append("Review recent failed login attempts for suspicious activity")
        if len(user_alerts) > 0:
            recommendations.append(f"You have {len(user_alerts)} active security alerts to review")
        recommendations.append("Enable two-factor authentication for enhanced security")
        
        return UserSecurityDashboard(
            user_id=user_id,
            recent_logins=recent_logins,
            failed_login_attempts=failed_attempts,
            last_login=last_login,
            last_login_ip=last_login_ip,
            api_calls_today=api_calls_today,
            api_calls_this_week=api_calls_week,
            most_used_endpoints=[{"endpoint": e, "count": c} for e, c in most_used],
            active_alerts=user_alerts,
            security_score=score,
            recommendations=recommendations
        )


# Singleton
_monitoring_service = None

def get_security_monitoring_service() -> SecurityMonitoringService:
    global _monitoring_service
    if _monitoring_service is None:
        _monitoring_service = SecurityMonitoringService()
    return _monitoring_service
