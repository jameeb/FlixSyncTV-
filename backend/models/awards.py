from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

class AwardTier(str, Enum):
    NOMINEE = "nominee"
    MID = "mid"  # Plaque
    TOP = "top"  # Trophy

class AwardType(str, Enum):
    GOLD_SCREEN = "gold_screen"
    CINEMA_EXCELLENCE = "cinema_excellence"
    FLIXSYNC_FILM_HONORS = "flixsync_film_honors"
    GOLD_BROADCAST = "gold_broadcast"
    THE_PHIL_AWARD = "the_phil_award"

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
