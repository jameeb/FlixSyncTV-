"""
FlixSyncTV Awards Engine
Handles metrics ingestion, eligibility calculation, award assignment, and boost logic
"""

from typing import Dict, List, Optional
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import logging

from models.awards import (
    ContentAward, AwardMetrics, AwardEligibility, AwardTier, 
    AwardType, AwardStatus, BoostConfig
)

logger = logging.getLogger(__name__)

# Award Eligibility Thresholds
AWARD_THRESHOLDS = {
    # Film Trophies
    AwardType.THE_PHIL_AWARD: {
        "watch_time_hours": 15000,
        "quality_score": 4.7,
        "unique_viewers": 10000,
        "engagement_change": 20.0,
        "tier": AwardTier.TROPHY
    },
    AwardType.THE_GOLD_SCREEN: {
        "watch_time_hours": 10000,
        "quality_score": 4.5,
        "unique_viewers": 5000,
        "tier": AwardTier.TROPHY
    },
    AwardType.THE_FILM_HONORS: {
        "watch_time_hours": 7500,
        "quality_score": 4.2,
        "retention_rate": 0.70,
        "tier": AwardTier.TROPHY
    },
    # TV Trophies
    AwardType.THE_GOLD_BROADCAST: {
        "watch_time_hours": 8000,
        "quality_score": 4.3,
        "completion_rate": 0.70,
        "tier": AwardTier.TROPHY
    },
    AwardType.THE_BROADCAST_AWARDS: {
        "watch_time_hours": 6000,
        "quality_score": 4.0,
        "retention_rate": 0.65,
        "tier": AwardTier.TROPHY
    },
    AwardType.THE_TV_HONORS: {
        "watch_time_hours": 5000,
        "quality_score": 3.8,
        "total_views": 8000,
        "tier": AwardTier.TROPHY
    },
    # Film Plaques
    AwardType.CINEMA_EXCELLENCE_AWARDS: {
        "watch_time_hours": 5000,
        "quality_score": 4.0,
        "tier": AwardTier.PLAQUE
    },
    AwardType.MOTION_PICTURE_AWARDS: {
        "watch_time_hours": 4000,
        "quality_score": 3.8,
        "tier": AwardTier.PLAQUE
    },
    # TV Plaques
    AwardType.TELEVISION_EXCELLENCE_AWARDS: {
        "watch_time_hours": 4000,
        "quality_score": 3.8,
        "tier": AwardTier.PLAQUE
    },
    AwardType.BROADCAST_ACHIEVEMENT_AWARDS: {
        "watch_time_hours": 3500,
        "quality_score": 3.5,
        "tier": AwardTier.PLAQUE
    }
}

class AwardsEngine:
    """Core awards processing engine"""
    
    def __init__(self, db):
        self.db = db
        self.boost_config = BoostConfig()
    
    async def calculate_metrics(self, content_id: str) -> AwardMetrics:
        """Calculate award metrics for a piece of content"""
        # Get content analytics from database
        analytics = await self.db.content_analytics.find_one(
            {"content_id": content_id},
            {"_id": 0}
        )
        
        if not analytics:
            # Create default metrics
            return AwardMetrics(
                content_id=content_id,
                last_updated=datetime.now(timezone.utc)
            )
        
        # Calculate normalized metrics
        metrics = AwardMetrics(
            content_id=content_id,
            watch_time_hours=analytics.get("total_watch_time_seconds", 0) / 3600,
            total_views=analytics.get("total_views", 0),
            avg_watch_percentage=analytics.get("avg_watch_percentage", 0),
            quality_score=analytics.get("quality_score", 0),
            retention_rate=analytics.get("retention_rate", 0),
            unique_viewers=analytics.get("unique_viewers", 0),
            completion_rate=analytics.get("completion_rate", 0),
            last_updated=datetime.now(timezone.utc)
        )
        
        # Store metrics
        await self.db.award_metrics.update_one(
            {"content_id": content_id},
            {"$set": metrics.dict()},
            upsert=True
        )
        
        return metrics
    
    async def check_eligibility(self, content_id: str) -> AwardEligibility:
        """Check if content is eligible for any awards"""
        metrics = await self.calculate_metrics(content_id)
        
        eligible_awards = []
        missing_requirements = []
        max_score = 0.0
        
        for award_type, thresholds in AWARD_THRESHOLDS.items():
            meets_requirements = True
            score_components = []
            missing = []
            
            for metric_name, threshold_value in thresholds.items():
                if metric_name == "tier":
                    continue
                    
                metric_value = getattr(metrics, metric_name, 0)
                
                if metric_value >= threshold_value:
                    score_components.append(metric_value / threshold_value)
                else:
                    meets_requirements = False
                    missing.append(f"{metric_name}: {metric_value:.1f}/{threshold_value}")
            
            if meets_requirements:
                eligible_awards.append(award_type.value)
                score = sum(score_components) / len(score_components) if score_components else 0
                max_score = max(max_score, score)
            else:
                missing_requirements.extend(missing)
        
        eligibility = AwardEligibility(
            content_id=content_id,
            is_eligible=len(eligible_awards) > 0,
            eligible_awards=eligible_awards,
            eligibility_score=max_score,
            missing_requirements=missing_requirements[:5]  # Top 5
        )
        
        # Store eligibility
        await self.db.award_eligibility.update_one(
            {"content_id": content_id},
            {"$set": eligibility.dict()},
            upsert=True
        )
        
        return eligibility
    
    async def assign_award(
        self, 
        content_id: str, 
        award_type: AwardType,
        tier: AwardTier,
        year: Optional[int] = None
    ) -> ContentAward:
        """Assign an award to content"""
        if year is None:
            year = datetime.now(timezone.utc).year
        
        # Determine status based on tier
        status_map = {
            AwardTier.NOMINEE: AwardStatus.NOMINEE,
            AwardTier.PLAQUE: AwardStatus.WINNER_PLAQUE,
            AwardTier.TROPHY: AwardStatus.WINNER_TROPHY
        }
        
        status = status_map.get(tier, AwardStatus.NOMINEE)
        
        # Calculate boost
        boost_percentage = 0.0
        boost_start = None
        boost_end = None
        boost_active = False
        
        if tier in [AwardTier.PLAQUE, AwardTier.TROPHY]:
            boost_percentage = self.boost_config.max_boost_percentage
            boost_start = datetime.now(timezone.utc)
            boost_end = boost_start + timedelta(days=self.boost_config.boost_duration_days)
            boost_active = True
            status = AwardStatus.BOOST_ACTIVE
        
        award_names = {
            # Film Trophies
            AwardType.THE_PHIL_AWARD: "The Phil Award",
            AwardType.THE_GOLD_SCREEN: "The Gold Screen",
            AwardType.THE_FILM_HONORS: "The Film Honors",
            # TV Trophies
            AwardType.THE_GOLD_BROADCAST: "The Gold Broadcast Award",
            AwardType.THE_BROADCAST_AWARDS: "The Broadcast Awards",
            AwardType.THE_TV_HONORS: "The TV Honors",
            # Film Plaques
            AwardType.MOTION_PICTURE_AWARDS: "Motion Picture Awards",
            AwardType.CINEMA_EXCELLENCE_AWARDS: "Cinema Excellence Awards",
            AwardType.FILM_ACHIEVEMENT_AWARDS: "Film Achievement Awards",
            AwardType.SCREEN_ARTS_AWARDS: "Screen Arts Awards",
            AwardType.MOTION_ARTS_HONORS: "Motion Arts Honors",
            AwardType.CINEMATIC_EXCELLENCE_HONORS: "Cinematic Excellence Honors",
            # TV Plaques
            AwardType.TELEVISION_EXCELLENCE_AWARDS: "Television Excellence Awards",
            AwardType.BROADCAST_ACHIEVEMENT_AWARDS: "Broadcast Achievement Awards",
            AwardType.SCREEN_PERFORMANCE_AWARDS: "Screen Performance Awards",
            AwardType.SERIALIZED_CONTENT_AWARDS: "Serialized Content Awards",
            AwardType.BROADCAST_ARTS_HONORS: "Broadcast Arts Honors",
            AwardType.TELEVISION_PRODUCTION_AWARDS: "Television Production Awards"
        }
        
        award = ContentAward(
            id=str(uuid4()),
            content_id=content_id,
            award_type=award_type,
            award_name=award_names[award_type],
            tier=tier,
            status=status,
            year=year,
            awarded_at=datetime.now(timezone.utc),
            boost_percentage=boost_percentage,
            boost_start_date=boost_start,
            boost_end_date=boost_end,
            boost_active=boost_active
        )
        
        # Store award
        await self.db.content_awards.insert_one(award.dict())
        
        logger.info(f"Assigned {award_type.value} ({tier.value}) to content {content_id}")
        
        return award
    
    async def get_content_awards(self, content_id: str) -> List[ContentAward]:
        """Get all awards for a piece of content"""
        awards_data = await self.db.content_awards.find(
            {"content_id": content_id},
            {"_id": 0}
        ).to_list(100)
        
        return [ContentAward(**award) for award in awards_data]
    
    async def get_active_boosts(self, content_id: str) -> List[ContentAward]:
        """Get all active boosts for content"""
        now = datetime.now(timezone.utc)
        
        awards_data = await self.db.content_awards.find(
            {
                "content_id": content_id,
                "boost_active": True,
                "boost_end_date": {"$gt": now}
            },
            {"_id": 0}
        ).to_list(100)
        
        return [ContentAward(**award) for award in awards_data]
    
    async def calculate_boost_multiplier(self, content_id: str) -> float:
        """Calculate total boost multiplier for content (capped at max)"""
        active_boosts = await self.get_active_boosts(content_id)
        
        if not active_boosts:
            return 1.0
        
        total_boost = sum(award.boost_percentage for award in active_boosts)
        capped_boost = min(total_boost, self.boost_config.max_boost_percentage)
        
        return 1.0 + (capped_boost / 100.0)
    
    async def update_boost_status(self):
        """Update expired boosts (run periodically)"""
        now = datetime.now(timezone.utc)
        
        # Find expired boosts
        result = await self.db.content_awards.update_many(
            {
                "boost_active": True,
                "boost_end_date": {"$lt": now}
            },
            {
                "$set": {
                    "boost_active": False,
                    "status": AwardStatus.BOOST_EXPIRED.value
                }
            }
        )
        
        if result.modified_count > 0:
            logger.info(f"Expired {result.modified_count} award boosts")
        
        return result.modified_count
    
    async def get_award_winners(
        self, 
        award_type: Optional[AwardType] = None,
        year: Optional[int] = None,
        tier: Optional[AwardTier] = None,
        limit: int = 50
    ) -> List[ContentAward]:
        """Get award winners with filters"""
        query = {
            "status": {
                "$in": [
                    AwardStatus.WINNER_PLAQUE.value,
                    AwardStatus.WINNER_TROPHY.value,
                    AwardStatus.BOOST_ACTIVE.value
                ]
            }
        }
        
        if award_type:
            query["award_type"] = award_type.value
        
        if year:
            query["year"] = year
        
        if tier:
            query["tier"] = tier.value
        
        awards_data = await self.db.content_awards.find(
            query,
            {"_id": 0}
        ).sort("awarded_at", -1).limit(limit).to_list(limit)
        
        return [ContentAward(**award) for award in awards_data]
    
    async def detect_fraud(self, content_id: str) -> Dict:
        """Basic fraud detection for suspicious metrics"""
        metrics = await self.calculate_metrics(content_id)
        
        flags = []
        
        # Suspicious patterns
        if metrics.watch_time_hours > 50000 and metrics.unique_viewers < 1000:
            flags.append("abnormal_watch_time_ratio")
        
        if metrics.completion_rate > 0.95 and metrics.total_views > 10000:
            flags.append("suspicious_completion_rate")
        
        if metrics.quality_score == 5.0 and metrics.total_views > 5000:
            flags.append("perfect_score_high_volume")
        
        return {
            "content_id": content_id,
            "fraud_detected": len(flags) > 0,
            "flags": flags,
            "risk_level": "high" if len(flags) >= 2 else "medium" if len(flags) == 1 else "low"
        }


# Singleton instance
_awards_engine_instance = None

def get_awards_engine(db):
    global _awards_engine_instance
    if _awards_engine_instance is None:
        _awards_engine_instance = AwardsEngine(db)
    return _awards_engine_instance
