from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

class ContentType(str, Enum):
    MOVIE = "movie"
    SERIES = "series"
    CREATOR_SHOW = "creator_show"
    LIVE_EVENT = "live_event"

class ReleaseStatus(str, Enum):
    COMING_SOON = "coming_soon"
    THIS_WEEK = "this_week"
    RELEASING_TODAY = "releasing_today"
    RELEASED = "released"

class UpcomingContent(BaseModel):
    id: str
    title: str
    content_type: ContentType
    release_date: datetime
    release_time: Optional[str] = None
    poster_url: str
    backdrop_url: Optional[str] = None
    trailer_url: Optional[str] = None
    teaser_line: str
    description: str
    runtime_minutes: Optional[int] = None
    episode_count: Optional[int] = None
    creator_name: str
    creator_id: Optional[str] = None
    studio: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    cast: List[str] = Field(default_factory=list)
    status: ReleaseStatus = ReleaseStatus.COMING_SOON
    is_featured: bool = False
    anticipation_score: float = 0.0
    notify_count: int = 0
    early_access: bool = False
    has_premiere_chat: bool = False
    created_at: datetime
    
class UserNotification(BaseModel):
    id: str
    user_id: str
    content_id: str
    content_title: str
    release_date: datetime
    notified: bool = False
    email_enabled: bool = True
    push_enabled: bool = True
    created_at: datetime

class EpisodeDropSchedule(BaseModel):
    content_id: str
    episodes: List[dict] = Field(default_factory=list)  # [{episode_num, title, release_date}]
