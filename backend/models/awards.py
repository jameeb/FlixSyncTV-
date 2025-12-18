from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

class AwardTier(str, Enum):
    NOMINEE = "nominee"
    PLAQUE = "plaque"  # Mid-Tier: Plaques
    TROPHY = "trophy"  # Top-Tier: 3D Trophies

class AwardType(str, Enum):
    # FILM TROPHIES (Top Tier)
    THE_PHIL_AWARD = "the_phil_award"
    THE_GOLD_SCREEN = "the_gold_screen"
    THE_FILM_HONORS = "the_film_honors"
    
    # TV TROPHIES (Top Tier)
    THE_GOLD_BROADCAST = "the_gold_broadcast"
    THE_BROADCAST_AWARDS = "the_broadcast_awards"
    THE_TV_HONORS = "the_tv_honors"
    
    # FILM PLAQUES (Mid-Tier)
    MOTION_PICTURE_AWARDS = "motion_picture_awards"
    CINEMA_EXCELLENCE_AWARDS = "cinema_excellence_awards"
    FILM_ACHIEVEMENT_AWARDS = "film_achievement_awards"
    SCREEN_ARTS_AWARDS = "screen_arts_awards"
    MOTION_ARTS_HONORS = "motion_arts_honors"
    CINEMATIC_EXCELLENCE_HONORS = "cinematic_excellence_honors"
    
    # TV PLAQUES (Mid-Tier)
    TELEVISION_EXCELLENCE_AWARDS = "television_excellence_awards"
    BROADCAST_ACHIEVEMENT_AWARDS = "broadcast_achievement_awards"
    SCREEN_PERFORMANCE_AWARDS = "screen_performance_awards"
    SERIALIZED_CONTENT_AWARDS = "serialized_content_awards"
    BROADCAST_ARTS_HONORS = "broadcast_arts_honors"
    TELEVISION_PRODUCTION_AWARDS = "television_production_awards"

class AwardStatus(str, Enum):
    ELIGIBLE = "eligible"
    NOMINEE = "nominee"
    WINNER_PLAQUE = "winner_plaque"
    WINNER_TROPHY = "winner_trophy"
    BOOST_ACTIVE = "boost_active"
    BOOST_EXPIRED = "boost_expired"

class ContentAward(BaseModel):
    id: str
    content_id: str
    award_type: AwardType
    award_name: str
    tier: AwardTier
    status: AwardStatus
    year: int
    awarded_at: datetime
    boost_percentage: float = 0.0
    boost_start_date: Optional[datetime] = None
    boost_end_date: Optional[datetime] = None
    boost_active: bool = False
    visibility_increase: float = 0.0
    engagement_change: float = 0.0
    
class AwardMetrics(BaseModel):
    content_id: str
    watch_time_hours: float = 0.0
    total_views: int = 0
    avg_watch_percentage: float = 0.0
    quality_score: float = 0.0
    retention_rate: float = 0.0
    unique_viewers: int = 0
    completion_rate: float = 0.0
    last_updated: datetime

class AwardEligibility(BaseModel):
    content_id: str
    is_eligible: bool
    eligible_awards: List[str] = Field(default_factory=list)
    eligibility_score: float = 0.0
    missing_requirements: List[str] = Field(default_factory=list)
    next_milestone: Optional[str] = None

class BoostConfig(BaseModel):
    max_boost_percentage: float = 10.0
    boost_duration_days: int = 90
    decay_type: str = "linear"  # linear or engagement_based
    fraud_detection_enabled: bool = True
