from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class UserProfile(BaseModel):
    id: str
    user_id: str
    profile_name: str
    avatar_url: Optional[str] = None
    is_kids_mode: bool = False
    is_guest: bool = False
    watch_history: List[str] = Field(default_factory=list)
    favorite_categories: List[str] = Field(default_factory=list)
    currently_watching: Optional[dict] = None
    created_at: datetime
    last_used: Optional[datetime] = None

class CreateProfileRequest(BaseModel):
    profile_name: str
    avatar_url: Optional[str] = None
    is_kids_mode: bool = False
    is_guest: bool = False

class UpdateProfileRequest(BaseModel):
    profile_name: Optional[str] = None
    avatar_url: Optional[str] = None
    is_kids_mode: Optional[bool] = None
    favorite_categories: Optional[List[str]] = None
