"""
Content Moderation Service
Handles content policy enforcement, age verification, and compliance checks
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from enum import Enum

logger = logging.getLogger(__name__)

class ContentRating(str, Enum):
    G = "G"
    PG = "PG"
    PG_13 = "PG-13"
    R = "R"
    NC_17 = "NC-17"
    NSFW_18 = "NSFW/18+"

class ViolationType(str, Enum):
    COPYRIGHT = "copyright"
    HATE_SPEECH = "hate_speech"
    VIOLENCE = "violence"
    TERRORISM = "terrorism"
    ILLEGAL_CONTENT = "illegal_content"
    NSFW_UNVERIFIED = "nsfw_unverified"
    LGBTQ_PROMOTION = "lgbtq_promotion"
    OBSCENITY = "obscenity"

class ContentModerationService:
    """Service for content policy enforcement and moderation"""
    
    # Prohibited keywords for automatic flagging
    PROHIBITED_KEYWORDS = {
        "terrorism": ["terrorist", "terrorism", "bomb making", "jihad instructions"],
        "hate_speech": ["racial slur", "hate group", "discrimination"],
        "violence": ["extreme gore", "torture", "murder tutorial", "killing guide"],
        "illegal": ["child pornography", "human trafficking", "drug dealing"],
        "lgbtq_promotion": ["lgbtq agenda", "pride promotion", "lgbt advocacy"]
    }
    
    # Age-restricted content indicators
    NSFW_KEYWORDS = [
        "explicit", "adult content", "nsfw", "pornography", 
        "sexual content", "nudity", "mature"
    ]
    
    @staticmethod
    def check_content_compliance(
        title: str,
        description: str,
        tags: List[str],
        rating: str,
        user_verified_18: bool
    ) -> Dict[str, Any]:
        """
        Check if content complies with platform guidelines
        Returns flags and compliance status
        """
        flags = []
        violations = []
        
        content_text = f"{title} {description} {' '.join(tags)}".lower()
        
        # Check for prohibited content
        for violation_type, keywords in ContentModerationService.PROHIBITED_KEYWORDS.items():
            for keyword in keywords:
                if keyword in content_text:
                    flags.append({
                        "type": violation_type,
                        "keyword": keyword,
                        "severity": "high"
                    })
                    violations.append(violation_type)
        
        # Check NSFW compliance
        is_nsfw_content = any(keyword in content_text for keyword in ContentModerationService.NSFW_KEYWORDS)
        is_nsfw_rated = rating in ["NC-17", "NSFW/18+"]
        
        if is_nsfw_content or is_nsfw_rated:
            if not user_verified_18:
                flags.append({
                    "type": "nsfw_unverified",
                    "message": "NSFW content requires 18+ age verification",
                    "severity": "high"
                })
                violations.append("nsfw_unverified")
        
        # Determine compliance status
        is_compliant = len(violations) == 0
        requires_review = len(flags) > 0
        
        return {
            "compliant": is_compliant,
            "requires_review": requires_review,
            "flags": flags,
            "violations": list(set(violations)),
            "can_monetize": is_compliant and not requires_review
        }
    
    @staticmethod
    def verify_age(date_of_birth: str) -> Dict[str, Any]:
        """
        Verify if user is 18+ years old
        """
        try:
            from dateutil import parser
            dob = parser.parse(date_of_birth)
            today = datetime.now(timezone.utc)
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            
            is_verified = age >= 18
            
            return {
                "verified": is_verified,
                "age": age,
                "verification_date": today.isoformat()
            }
        except Exception as e:
            logger.error(f"Age verification failed: {str(e)}")
            return {
                "verified": False,
                "error": "Invalid date of birth"
            }
    
    @staticmethod
    async def flag_content(
        db,
        content_id: str,
        content_type: str,
        reason: str,
        reporter_id: str,
        details: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Flag content for review
        """
        flag = {
            "flag_id": f"flag_{content_id}_{datetime.now(timezone.utc).timestamp()}",
            "content_id": content_id,
            "content_type": content_type,
            "reason": reason,
            "details": details,
            "reporter_id": reporter_id,
            "status": "pending",
            "flagged_at": datetime.now(timezone.utc).isoformat(),
            "reviewed_at": None,
            "reviewed_by": None,
            "action_taken": None
        }
        
        await db.content_flags.insert_one(flag)
        
        return {
            "success": True,
            "flag_id": flag["flag_id"],
            "message": "Content flagged for review"
        }
    
    @staticmethod
    async def review_flagged_content(
        db,
        flag_id: str,
        reviewer_id: str,
        action: str,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Admin review of flagged content
        Actions: approve, remove, warn_user, strike_user, ban_user
        """
        flag = await db.content_flags.find_one({"flag_id": flag_id})
        
        if not flag:
            return {"success": False, "error": "Flag not found"}
        
        # Update flag status
        await db.content_flags.update_one(
            {"flag_id": flag_id},
            {
                "$set": {
                    "status": "reviewed",
                    "reviewed_at": datetime.now(timezone.utc).isoformat(),
                    "reviewed_by": reviewer_id,
                    "action_taken": action,
                    "review_notes": notes
                }
            }
        )
        
        # Take action on content
        if action == "remove":
            # Mark content as removed
            if flag["content_type"] == "project":
                await db.projects.update_one(
                    {"id": flag["content_id"]},
                    {"$set": {"status": "removed", "removed_reason": notes}}
                )
        
        # Apply user strikes if needed
        if action in ["warn_user", "strike_user", "ban_user"]:
            await ContentModerationService.apply_user_strike(
                db, 
                flag["reporter_id"],  # This should be content owner
                action,
                flag["reason"],
                notes
            )
        
        return {
            "success": True,
            "message": f"Action '{action}' applied to flagged content"
        }
    
    @staticmethod
    async def apply_user_strike(
        db,
        user_id: str,
        strike_type: str,
        reason: str,
        notes: Optional[str] = None
    ):
        """
        Apply strike to user account
        System: Warning → Strike → Suspension → Ban
        """
        user = await db.users.find_one({"id": user_id})
        if not user:
            return
        
        current_strikes = user.get("strikes", 0)
        
        strike_record = {
            "type": strike_type,
            "reason": reason,
            "notes": notes,
            "issued_at": datetime.now(timezone.utc).isoformat()
        }
        
        new_status = user.get("account_status", "active")
        
        if strike_type == "warn_user":
            new_status = "warned"
        elif strike_type == "strike_user":
            current_strikes += 1
            if current_strikes >= 3:
                new_status = "suspended"
        elif strike_type == "ban_user":
            new_status = "banned"
        
        await db.users.update_one(
            {"id": user_id},
            {
                "$set": {
                    "strikes": current_strikes,
                    "account_status": new_status
                },
                "$push": {
                    "strike_history": strike_record
                }
            }
        )
    
    @staticmethod
    def get_rating_requirements(rating: str) -> Dict[str, Any]:
        """
        Get requirements for each content rating
        """
        requirements = {
            "G": {
                "age_required": 0,
                "verification_needed": False,
                "description": "General Audiences - All ages admitted"
            },
            "PG": {
                "age_required": 0,
                "verification_needed": False,
                "description": "Parental Guidance Suggested"
            },
            "PG-13": {
                "age_required": 13,
                "verification_needed": False,
                "description": "Parents Strongly Cautioned"
            },
            "R": {
                "age_required": 17,
                "verification_needed": True,
                "description": "Restricted - Under 17 requires parent"
            },
            "NC-17": {
                "age_required": 18,
                "verification_needed": True,
                "description": "Adults Only - No one 17 and under"
            },
            "NSFW/18+": {
                "age_required": 18,
                "verification_needed": True,
                "description": "Adult Content - 18+ verification required"
            }
        }
        
        return requirements.get(rating, requirements["G"])
