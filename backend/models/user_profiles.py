"""
User Profile Models for FlixSyncTV
Supports Netflix-style multi-profile feature
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class ProfileType(str, Enum):
    ADULT = "adult"
    KIDS = "kids"
    GUEST = "guest"


class ProfileAvatar(str, Enum):
    DEFAULT = "default"
    ANIMAL_CAT = "animal_cat"
    ANIMAL_DOG = "animal_dog"
    ANIMAL_BEAR = "animal_bear"
    ICON_STAR = "icon_star"
    ICON_HEART = "icon_heart"
    ICON_CROWN = "icon_crown"
    EMOJI_SMILE = "emoji_smile"
    EMOJI_COOL = "emoji_cool"
    CREATOR_FAN = "creator_fan"


class UserProfile(BaseModel):
    """Individual profile within a user account"""
    profile_id: str
    user_id: str  # Parent user account
    
    # Profile Info
    username: str = Field(..., min_length=1, max_length=30)
    avatar: ProfileAvatar = ProfileAvatar.DEFAULT
    profile_type: ProfileType = ProfileType.ADULT
    
    # Watch Data
    last_watched_at: Optional[datetime] = None
    total_watch_hours: float = 0.0
    continue_watching: List[str] = []  # Content IDs
    watchlist: List[str] = []  # Content IDs
    
    # Preferences
    favorite_genres: List[str] = []
    favorite_creators: List[str] = []
    
    # Privacy & Safety
    is_kids_mode: bool = False
    age_lock_enabled: bool = False
    age_lock_pin: Optional[str] = None  # Hashed PIN
    content_filter_level: str = "none"  # none, mild, strict
    
    # Features
    nsfw_disabled: bool = False
    comments_disabled: bool = False
    hide_adult_creators: bool = False
    
    # Stats (private)
    total_content_watched: int = 0
    top_categories: Dict[str, int] = {}  # category: watch_count
    
    # Timestamps
    created_at: datetime
    updated_at: datetime


class CreateProfileRequest(BaseModel):
    """Request to create new profile"""
    username: str = Field(..., min_length=1, max_length=30)
    avatar: Optional[ProfileAvatar] = ProfileAvatar.DEFAULT
    profile_type: ProfileType = ProfileType.ADULT
    is_kids_mode: bool = False


class UpdateProfileRequest(BaseModel):
    """Request to update profile"""
    username: Optional[str] = Field(None, min_length=1, max_length=30)
    avatar: Optional[ProfileAvatar] = None
    age_lock_enabled: Optional[bool] = None
    age_lock_pin: Optional[str] = None
    content_filter_level: Optional[str] = None


class ProfileStats(BaseModel):
    """Profile statistics (private)"""
    total_watch_hours: float
    total_content_watched: int
    favorite_genres: List[str]
    favorite_creators: List[str]
    top_categories: Dict[str, int]
    continue_watching_count: int
    watchlist_count: int


class WatchHistoryEntry(BaseModel):
    """Single watch history entry"""
    content_id: str
    content_title: str
    thumbnail: Optional[str]
    watched_at: datetime
    progress_seconds: int
    duration_seconds: int
    progress_percentage: float


# Profile limits per subscription tier
PROFILE_LIMITS = {
    "free": 1,      # Free tier: 1 profile only
    "basic": 2,     # Basic: 2 profiles
    "plus": 4,      # Plus: 4 profiles
    "premium": 8    # Premium: 8 profiles (family plan)
}


def get_max_profiles_for_tier(tier: str) -> int:
    """Get maximum profiles allowed for subscription tier"""
    return PROFILE_LIMITS.get(tier.lower(), 1)
