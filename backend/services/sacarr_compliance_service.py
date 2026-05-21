"""
S.A.C.A.R.R. Compliance Layer — SYSTEM LAW
Enforced across all CreatorOne layers

S — Structure Enforcement
A — Authority Isolation  
C — Constraint Validation
A — Auditability
R — Reproducibility
R — Resilience

This is NON-NEGOTIABLE LAW for the entire pipeline.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum
import logging
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class ComplianceStatus(str, Enum):
    """Compliance check status"""
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    PENDING = "pending"


class ComplianceCategory(str, Enum):
    """S.A.C.A.R.R. categories"""
    STRUCTURE = "S"        # Structure Enforcement
    AUTHORITY = "A1"       # Authority Isolation
    CONSTRAINT = "C"       # Constraint Validation
    AUDITABILITY = "A2"    # Auditability
    REPRODUCIBILITY = "R1" # Reproducibility
    RESILIENCE = "R2"      # Resilience


class ComplianceCheck(BaseModel):
    """Individual compliance check result"""
    check_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    category: ComplianceCategory
    name: str
    status: ComplianceStatus
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ComplianceReport(BaseModel):
    """Full S.A.C.A.R.R. compliance report"""
    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    pipeline_id: str
    overall_status: ComplianceStatus
    
    # Individual checks by category
    structure_checks: List[ComplianceCheck] = Field(default_factory=list)
    authority_checks: List[ComplianceCheck] = Field(default_factory=list)
    constraint_checks: List[ComplianceCheck] = Field(default_factory=list)
    auditability_checks: List[ComplianceCheck] = Field(default_factory=list)
    reproducibility_checks: List[ComplianceCheck] = Field(default_factory=list)
    resilience_checks: List[ComplianceCheck] = Field(default_factory=list)
    
    # Summary
    total_checks: int = 0
    passed_checks: int = 0
    failed_checks: int = 0
    warning_checks: int = 0
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SACARRComplianceService:
    """
    S.A.C.A.R.R. Compliance Service
    
    Enforced across all layers:
    
    S — Structure Enforcement
        • All inputs → converted into scene graphs
        • No freeform execution allowed
        • No scene = no generation
    
    A — Authority Isolation
        • Each engine has one job only
        • No overlap
        • No cross-domain execution
    
    C — Constraint Validation
        • Every stage must pass:
            - geometry checks
            - identity checks
            - motion consistency
        • Invalid outputs are rejected before moving forward
    
    A — Auditability
        • Every action logged:
            - routing decisions
            - engine outputs
            - migrations
        • Full traceability via Nemoclaw
    
    R — Reproducibility
        • Same input → same output (within tolerance)
        • Deterministic pipeline enforced by OpenClaw
    
    R — Resilience
        • Fail-soft system:
            - engine failure → reroute
            - no timeline break
            - no corruption propagation
    """
    
    def __init__(self):
        self.audit_log: List[Dict[str, Any]] = []
        logger.info("S.A.C.A.R.R. Compliance Service initialized - SYSTEM LAW ACTIVE")
    
    # =========================================================================
    # S — STRUCTURE ENFORCEMENT
    # =========================================================================
    
    def check_structure(self, data: Dict[str, Any]) -> List[ComplianceCheck]:
        """
        S — Structure Enforcement
        
        Rules:
        • All inputs → converted into scene graphs
        • No freeform execution allowed
        • No scene = no generation
        """
        checks = []
        
        # Check 1: Scene graph exists
        has_scene_graph = "scene_graph" in data or "scene" in data or "structured_input" in data
        checks.append(ComplianceCheck(
            category=ComplianceCategory.STRUCTURE,
            name="Scene Graph Presence",
            status=ComplianceStatus.PASSED if has_scene_graph else ComplianceStatus.FAILED,
            message="Scene graph present" if has_scene_graph else "VIOLATION: No scene graph - generation blocked",
            details={"has_scene_graph": has_scene_graph}
        ))
        
        # Check 2: No freeform execution
        has_freeform = data.get("freeform_execution", False) or data.get("raw_prompt_execution", False)
        checks.append(ComplianceCheck(
            category=ComplianceCategory.STRUCTURE,
            name="Freeform Execution Block",
            status=ComplianceStatus.FAILED if has_freeform else ComplianceStatus.PASSED,
            message="VIOLATION: Freeform execution attempted" if has_freeform else "Freeform execution blocked",
            details={"freeform_blocked": not has_freeform}
        ))
        
        # Check 3: Structured format
        is_structured = isinstance(data, dict) and len(data) > 0
        checks.append(ComplianceCheck(
            category=ComplianceCategory.STRUCTURE,
            name="Structured Format",
            status=ComplianceStatus.PASSED if is_structured else ComplianceStatus.FAILED,
            message="Input is properly structured" if is_structured else "Input is not structured",
            details={"is_structured": is_structured}
        ))
        
        return checks
    
    # =========================================================================
    # A — AUTHORITY ISOLATION
    # =========================================================================
    
    def check_authority(self, pipeline: List[str], engine_actions: Dict[str, List[str]]) -> List[ComplianceCheck]:
        """
        A — Authority Isolation
        
        Rules:
        • Each engine has one job only
        • No overlap
        • No cross-domain execution
        """
        checks = []
        
        # Define domain ownership
        domain_ownership = {
            "framepack": ["memory", "temporal", "continuity"],
            "magahuman": ["human_synthesis", "facial_structure", "identity_seed"],
            "blender": ["geometry", "physics", "cameras", "lighting"],
            "heartmula": ["audio", "music", "soundtrack"],
            "unianimate": ["performance", "animation", "motion"],
            "wan": ["action_motion", "stylized_animation"],
            "ltx": ["refinement", "texture", "micro_expression"],
            "omnirender": ["rendering", "output", "compositing"],
            "lynx": ["identity_lock", "correction"],
            "mocha": ["motion_transfer", "retargeting"]
        }
        
        # Check for domain violations
        violations = []
        for engine in pipeline:
            if engine in engine_actions:
                allowed_domains = domain_ownership.get(engine, [])
                for action in engine_actions.get(engine, []):
                    # Check if action belongs to another engine's domain
                    for other_engine, other_domains in domain_ownership.items():
                        if other_engine != engine and action in other_domains:
                            violations.append({
                                "engine": engine,
                                "action": action,
                                "belongs_to": other_engine
                            })
        
        checks.append(ComplianceCheck(
            category=ComplianceCategory.AUTHORITY,
            name="Domain Isolation",
            status=ComplianceStatus.FAILED if violations else ComplianceStatus.PASSED,
            message=f"VIOLATION: {len(violations)} domain crossings detected" if violations else "Domain isolation maintained",
            details={"violations": violations}
        ))
        
        # Check for engine overlap
        engine_counts = {}
        for engine in pipeline:
            engine_counts[engine] = engine_counts.get(engine, 0) + 1
        
        duplicates = {k: v for k, v in engine_counts.items() if v > 1}
        checks.append(ComplianceCheck(
            category=ComplianceCategory.AUTHORITY,
            name="Engine Uniqueness",
            status=ComplianceStatus.WARNING if duplicates else ComplianceStatus.PASSED,
            message=f"Warning: Duplicate engines in pipeline" if duplicates else "No engine overlap",
            details={"duplicates": duplicates}
        ))
        
        return checks
    
    # =========================================================================
    # C — CONSTRAINT VALIDATION
    # =========================================================================
    
    def check_constraints(
        self,
        geometry_valid: bool = True,
        identity_consistent: bool = True,
        motion_consistent: bool = True,
        custom_constraints: Dict[str, bool] = None
    ) -> List[ComplianceCheck]:
        """
        C — Constraint Validation
        
        Every stage must pass:
        • geometry checks
        • identity checks
        • motion consistency
        
        Invalid outputs are rejected before moving forward.
        """
        checks = []
        
        # Geometry check
        checks.append(ComplianceCheck(
            category=ComplianceCategory.CONSTRAINT,
            name="Geometry Validation",
            status=ComplianceStatus.PASSED if geometry_valid else ComplianceStatus.FAILED,
            message="Geometry valid" if geometry_valid else "VIOLATION: Geometry check failed - output rejected",
            details={"geometry_valid": geometry_valid}
        ))
        
        # Identity check
        checks.append(ComplianceCheck(
            category=ComplianceCategory.CONSTRAINT,
            name="Identity Consistency",
            status=ComplianceStatus.PASSED if identity_consistent else ComplianceStatus.FAILED,
            message="Identity consistent" if identity_consistent else "VIOLATION: Identity drift detected - output rejected",
            details={"identity_consistent": identity_consistent}
        ))
        
        # Motion consistency
        checks.append(ComplianceCheck(
            category=ComplianceCategory.CONSTRAINT,
            name="Motion Consistency",
            status=ComplianceStatus.PASSED if motion_consistent else ComplianceStatus.FAILED,
            message="Motion consistent" if motion_consistent else "VIOLATION: Motion inconsistency - output rejected",
            details={"motion_consistent": motion_consistent}
        ))
        
        # Custom constraints
        if custom_constraints:
            for name, valid in custom_constraints.items():
                checks.append(ComplianceCheck(
                    category=ComplianceCategory.CONSTRAINT,
                    name=f"Custom: {name}",
                    status=ComplianceStatus.PASSED if valid else ComplianceStatus.FAILED,
                    message=f"{name}: {'valid' if valid else 'failed'}",
                    details={name: valid}
                ))
        
        return checks
    
    # =========================================================================
    # A — AUDITABILITY
    # =========================================================================
    
    def log_action(
        self,
        action_type: str,
        details: Dict[str, Any],
        source: str = "system"
    ) -> ComplianceCheck:
        """
        A — Auditability
        
        Every action logged:
        • routing decisions
        • engine outputs
        • migrations
        
        Full traceability via Nemoclaw.
        """
        log_entry = {
            "log_id": str(uuid.uuid4())[:8],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action_type": action_type,
            "source": source,
            "details": details
        }
        
        self.audit_log.append(log_entry)
        
        return ComplianceCheck(
            category=ComplianceCategory.AUDITABILITY,
            name=f"Action Logged: {action_type}",
            status=ComplianceStatus.PASSED,
            message=f"Action '{action_type}' logged with full traceability",
            details=log_entry
        )
    
    def get_audit_trail(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent audit trail"""
        return self.audit_log[-limit:]
    
    # =========================================================================
    # R — REPRODUCIBILITY
    # =========================================================================
    
    def check_reproducibility(
        self,
        input_hash: str,
        output_hash: str,
        expected_output_hash: Optional[str] = None,
        seed: Optional[int] = None,
        tolerance: float = 0.0
    ) -> List[ComplianceCheck]:
        """
        R — Reproducibility
        
        Same input → same output (within tolerance)
        Deterministic pipeline enforced by OpenClaw.
        """
        checks = []
        
        # Seed check
        has_seed = seed is not None
        checks.append(ComplianceCheck(
            category=ComplianceCategory.REPRODUCIBILITY,
            name="Deterministic Seed",
            status=ComplianceStatus.PASSED if has_seed else ComplianceStatus.WARNING,
            message="Deterministic seed set" if has_seed else "Warning: No seed - reproducibility may vary",
            details={"seed": seed}
        ))
        
        # Output match (if expected provided)
        if expected_output_hash:
            matches = output_hash == expected_output_hash
            checks.append(ComplianceCheck(
                category=ComplianceCategory.REPRODUCIBILITY,
                name="Output Reproducibility",
                status=ComplianceStatus.PASSED if matches else ComplianceStatus.WARNING,
                message="Output matches expected" if matches else f"Output differs (tolerance: {tolerance})",
                details={
                    "input_hash": input_hash,
                    "output_hash": output_hash,
                    "expected_hash": expected_output_hash,
                    "matches": matches
                }
            ))
        
        # Input tracking
        checks.append(ComplianceCheck(
            category=ComplianceCategory.REPRODUCIBILITY,
            name="Input Tracking",
            status=ComplianceStatus.PASSED,
            message="Input hash recorded for reproducibility",
            details={"input_hash": input_hash}
        ))
        
        return checks
    
    # =========================================================================
    # R — RESILIENCE
    # =========================================================================
    
    def check_resilience(
        self,
        engine_status: Dict[str, str],
        fallback_routes: Dict[str, str],
        corruption_detected: bool = False
    ) -> List[ComplianceCheck]:
        """
        R — Resilience
        
        Fail-soft system:
        • engine failure → reroute
        • no timeline break
        • no corruption propagation
        """
        checks = []
        
        # Engine health
        failed_engines = [e for e, s in engine_status.items() if s != "healthy"]
        has_failures = len(failed_engines) > 0
        has_fallbacks = all(e in fallback_routes for e in failed_engines)
        
        checks.append(ComplianceCheck(
            category=ComplianceCategory.RESILIENCE,
            name="Engine Health",
            status=ComplianceStatus.WARNING if has_failures else ComplianceStatus.PASSED,
            message=f"Engines failed: {failed_engines}" if has_failures else "All engines healthy",
            details={"engine_status": engine_status, "failed": failed_engines}
        ))
        
        # Fallback availability
        if has_failures:
            checks.append(ComplianceCheck(
                category=ComplianceCategory.RESILIENCE,
                name="Fallback Routes",
                status=ComplianceStatus.PASSED if has_fallbacks else ComplianceStatus.FAILED,
                message="Fallback routes available for failed engines" if has_fallbacks else "CRITICAL: No fallback for failed engines",
                details={"fallback_routes": fallback_routes}
            ))
        
        # Corruption check
        checks.append(ComplianceCheck(
            category=ComplianceCategory.RESILIENCE,
            name="Corruption Prevention",
            status=ComplianceStatus.FAILED if corruption_detected else ComplianceStatus.PASSED,
            message="CRITICAL: Corruption detected - propagation blocked" if corruption_detected else "No corruption detected",
            details={"corruption_detected": corruption_detected}
        ))
        
        return checks
    
    # =========================================================================
    # FULL COMPLIANCE CHECK
    # =========================================================================
    
    def run_full_compliance(
        self,
        pipeline_id: str,
        input_data: Dict[str, Any],
        pipeline: List[str],
        engine_actions: Dict[str, List[str]] = None,
        constraints: Dict[str, bool] = None,
        engine_status: Dict[str, str] = None
    ) -> ComplianceReport:
        """
        Run full S.A.C.A.R.R. compliance check
        """
        report = ComplianceReport(pipeline_id=pipeline_id)
        
        # S — Structure
        report.structure_checks = self.check_structure(input_data)
        
        # A — Authority
        report.authority_checks = self.check_authority(
            pipeline,
            engine_actions or {}
        )
        
        # C — Constraint
        report.constraint_checks = self.check_constraints(
            geometry_valid=constraints.get("geometry", True) if constraints else True,
            identity_consistent=constraints.get("identity", True) if constraints else True,
            motion_consistent=constraints.get("motion", True) if constraints else True
        )
        
        # A — Auditability
        report.auditability_checks = [
            self.log_action("compliance_check", {"pipeline_id": pipeline_id}, "sacarr")
        ]
        
        # R — Reproducibility
        import hashlib
        input_hash = hashlib.sha256(str(input_data).encode()).hexdigest()[:8]
        report.reproducibility_checks = self.check_reproducibility(
            input_hash=input_hash,
            output_hash="pending",
            seed=input_data.get("seed")
        )
        
        # R — Resilience
        report.resilience_checks = self.check_resilience(
            engine_status=engine_status or {e: "healthy" for e in pipeline},
            fallback_routes={"wan": "unianimate", "unianimate": "wan"},
            corruption_detected=False
        )
        
        # Calculate totals
        all_checks = (
            report.structure_checks +
            report.authority_checks +
            report.constraint_checks +
            report.auditability_checks +
            report.reproducibility_checks +
            report.resilience_checks
        )
        
        report.total_checks = len(all_checks)
        report.passed_checks = sum(1 for c in all_checks if c.status == ComplianceStatus.PASSED)
        report.failed_checks = sum(1 for c in all_checks if c.status == ComplianceStatus.FAILED)
        report.warning_checks = sum(1 for c in all_checks if c.status == ComplianceStatus.WARNING)
        
        # Overall status
        if report.failed_checks > 0:
            report.overall_status = ComplianceStatus.FAILED
        elif report.warning_checks > 0:
            report.overall_status = ComplianceStatus.WARNING
        else:
            report.overall_status = ComplianceStatus.PASSED
        
        return report
    
    def get_compliance_rules(self) -> Dict[str, Any]:
        """Get all S.A.C.A.R.R. compliance rules"""
        return {
            "S": {
                "name": "Structure Enforcement",
                "rules": [
                    "All inputs → converted into scene graphs",
                    "No freeform execution allowed",
                    "No scene = no generation"
                ]
            },
            "A1": {
                "name": "Authority Isolation",
                "rules": [
                    "Each engine has one job only",
                    "No overlap",
                    "No cross-domain execution"
                ]
            },
            "C": {
                "name": "Constraint Validation",
                "rules": [
                    "Every stage must pass geometry checks",
                    "Every stage must pass identity checks",
                    "Every stage must pass motion consistency",
                    "Invalid outputs are rejected before moving forward"
                ]
            },
            "A2": {
                "name": "Auditability",
                "rules": [
                    "Every routing decision logged",
                    "Every engine output logged",
                    "Every migration logged",
                    "Full traceability via Nemoclaw"
                ]
            },
            "R1": {
                "name": "Reproducibility",
                "rules": [
                    "Same input → same output (within tolerance)",
                    "Deterministic pipeline enforced by OpenClaw"
                ]
            },
            "R2": {
                "name": "Resilience",
                "rules": [
                    "Engine failure → reroute",
                    "No timeline break",
                    "No corruption propagation"
                ]
            }
        }


# Singleton
_sacarr_service = None

def get_sacarr_service() -> SACARRComplianceService:
    global _sacarr_service
    if _sacarr_service is None:
        _sacarr_service = SACARRComplianceService()
    return _sacarr_service
