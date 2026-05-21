"""
FlixSyncTV — Creator Onboarding Service
=========================================

Onboarding choices for new creators:
1. Podcast / Live Events
2. AI Content
3. Indie Film
4. Hybrid

Each type unlocks specific features and pipelines.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum
from datetime import datetime, timezone
import uuid
import logging

logger = logging.getLogger(__name__)


class CreatorType(str, Enum):
    """Creator onboarding types"""
    PODCAST_LIVE = "podcast_live"
    AI_CONTENT = "ai_content"
    INDIE_FILM = "indie_film"
    HYBRID = "hybrid"


class ContentDestination(str, Enum):
    """Where content can be published"""
    CINEVERSE = "cineverse"     # Curated VR movie theater
    FLIXSYNCTV = "flixsynctv"   # General streaming
    BOTH = "both"


class FilmUploadStatus(str, Enum):
    """Status of indie film upload"""
    PENDING = "pending"
    ANALYZING = "analyzing"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"


class AgeRating(str, Enum):
    """Content age ratings"""
    G = "G"
    PG = "PG"
    PG13 = "PG-13"
    R = "R"
    NC17 = "NC-17"


class ContentOrigin(str, Enum):
    """How content was created"""
    AI_GENERATED = "ai_generated"
    LIVE_SHOT = "live_shot"
    AI_ASSISTED = "ai_assisted"
    MIXED = "mixed"


# =============================================================================
# FEATURE DEFINITIONS
# =============================================================================

CREATOR_FEATURES = {
    CreatorType.PODCAST_LIVE: {
        "name": "Podcast / Live Events",
        "description": "For live shows, concerts, sports, talk shows",
        "features": [
            "live_streaming",
            "low_latency_chat",
            "recording",
            "easy_edit_highlights",
            "event_scheduling",
            "audience_analytics"
        ],
        "tools": ["EasyEdit", "Live Studio", "Event Scheduler", "Chat Manager"],
        "pipelines": ["live_broadcast", "vod_processing", "highlight_generation"]
    },
    CreatorType.AI_CONTENT: {
        "name": "AI Content",
        "description": "For AI-generated films, videos, or creative content",
        "features": [
            "creatorone_access",
            "pictureme_access",
            "easy_edit",
            "ai_post_production",
            "season_maker",
            "reality_show_maker"
        ],
        "tools": ["CreatorOne", "PictureMe", "EasyEdit", "SeasonMaker", "RealityShowMaker"],
        "pipelines": ["ai_generation", "sacarr_compliance", "omnirender"]
    },
    CreatorType.INDIE_FILM: {
        "name": "Indie Film",
        "description": "For independent filmmakers uploading content",
        "features": [
            "film_upload",
            "sacarr_analysis",
            "cineverse_publishing",
            "flixsynctv_publishing",
            "metadata_editor",
            "subtitle_editor",
            "easy_edit_trailers"
        ],
        "tools": ["Film Uploader", "Metadata Editor", "Subtitle Editor", "EasyEdit"],
        "pipelines": ["upload_processing", "sacarr_analysis", "distribution"],
        "destinations": ["CineVerse (VR Theater)", "FlixSyncTV (Streaming)"]
    },
    CreatorType.HYBRID: {
        "name": "Hybrid",
        "description": "For creators doing both AI content and live/podcast work",
        "features": [
            "live_streaming",
            "low_latency_chat",
            "recording",
            "easy_edit_highlights",
            "event_scheduling",
            "creatorone_access",
            "pictureme_access",
            "ai_post_production",
            "film_upload",
            "sacarr_analysis",
            "cineverse_publishing",
            "flixsynctv_publishing"
        ],
        "tools": ["All Tools"],
        "pipelines": ["All Pipelines"]
    }
}


# =============================================================================
# MODELS
# =============================================================================

class CreatorProfile(BaseModel):
    """Creator profile with onboarding info"""
    profile_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Onboarding
    creator_type: CreatorType
    onboarding_completed: bool = False
    onboarding_step: int = 1
    
    # Profile info
    display_name: str = ""
    bio: str = ""
    avatar_url: Optional[str] = None
    
    # Features
    enabled_features: List[str] = Field(default_factory=list)
    available_tools: List[str] = Field(default_factory=list)
    
    # Stats
    total_uploads: int = 0
    total_views: int = 0
    total_projects: int = 0
    
    # Settings
    default_destination: ContentDestination = ContentDestination.FLIXSYNCTV
    auto_sacarr_analysis: bool = True


class IndieFilmUpload(BaseModel):
    """Indie film upload with S.A.C.A.R.R. analysis"""
    upload_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    creator_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # File info
    title: str
    description: str = ""
    file_url: Optional[str] = None
    file_size_mb: float = 0.0
    duration_minutes: int = 0
    
    # Metadata
    genre: str = ""
    tags: List[str] = Field(default_factory=list)
    age_rating: Optional[AgeRating] = None
    content_origin: ContentOrigin = ContentOrigin.LIVE_SHOT
    
    # Status
    status: FilmUploadStatus = FilmUploadStatus.PENDING
    
    # S.A.C.A.R.R. Analysis
    sacarr_analysis: Dict[str, Any] = Field(default_factory=dict)
    sacarr_score: float = 0.0
    sacarr_passed: bool = False
    
    # Distribution
    destination: Optional[ContentDestination] = None
    published_at: Optional[datetime] = None
    
    # Optional edits
    has_trailer: bool = False
    has_highlights: bool = False
    auto_thumbnail: bool = True
    auto_captions: bool = True


class SACarrAnalysisResult(BaseModel):
    """S.A.C.A.R.R. Analysis result for indie films"""
    analysis_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    upload_id: str
    analyzed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Scene Assessment
    scene_assessment: Dict[str, Any] = Field(default_factory=dict)
    scene_count: int = 0
    scene_quality_score: float = 0.0
    
    # Content Analysis
    content_analysis: Dict[str, Any] = Field(default_factory=dict)
    violence_level: str = "none"
    adult_content: bool = False
    language_rating: str = "clean"
    
    # Auto-Rating
    suggested_rating: AgeRating = AgeRating.PG
    rating_rationale: str = ""
    
    # Rendering Assessment
    rendering_quality: Dict[str, Any] = Field(default_factory=dict)
    resolution: str = ""
    frame_rate: int = 0
    audio_quality: str = "good"
    
    # Overall
    overall_score: float = 0.0
    approved: bool = False
    approval_notes: List[str] = Field(default_factory=list)
    rejection_reasons: List[str] = Field(default_factory=list)


# =============================================================================
# ONBOARDING SERVICE
# =============================================================================

class OnboardingService:
    """
    Creator Onboarding Service
    
    Handles:
    - Creator type selection
    - Feature unlocking
    - Indie film uploads
    - S.A.C.A.R.R. analysis for uploads
    """
    
    def __init__(self):
        self.creator_profiles: Dict[str, CreatorProfile] = {}
        self.film_uploads: Dict[str, IndieFilmUpload] = {}
        self.analysis_results: Dict[str, SACarrAnalysisResult] = {}
        logger.info("Creator Onboarding Service initialized")
    
    # =========================================================================
    # ONBOARDING
    # =========================================================================
    
    def get_onboarding_options(self) -> Dict[str, Any]:
        """Get all onboarding options"""
        return {
            option_type.value: {
                "name": info["name"],
                "description": info["description"],
                "features": info["features"],
                "tools": info["tools"]
            }
            for option_type, info in CREATOR_FEATURES.items()
        }
    
    def create_creator_profile(
        self,
        user_id: str,
        creator_type: CreatorType,
        display_name: str = ""
    ) -> CreatorProfile:
        """Create a new creator profile with selected type"""
        features = CREATOR_FEATURES[creator_type]
        
        profile = CreatorProfile(
            user_id=user_id,
            creator_type=creator_type,
            display_name=display_name or f"Creator_{user_id[:8]}",
            enabled_features=features["features"],
            available_tools=features["tools"],
            onboarding_step=1
        )
        
        self.creator_profiles[user_id] = profile
        logger.info(f"Creator profile created: {user_id} as {creator_type.value}")
        
        return profile
    
    def complete_onboarding(self, user_id: str) -> CreatorProfile:
        """Mark onboarding as complete"""
        if user_id not in self.creator_profiles:
            raise ValueError(f"Creator profile not found: {user_id}")
        
        profile = self.creator_profiles[user_id]
        profile.onboarding_completed = True
        profile.updated_at = datetime.now(timezone.utc)
        
        logger.info(f"Onboarding completed for {user_id}")
        return profile
    
    def update_creator_type(
        self,
        user_id: str,
        new_type: CreatorType
    ) -> CreatorProfile:
        """Update creator type (e.g., upgrade to Hybrid)"""
        if user_id not in self.creator_profiles:
            raise ValueError(f"Creator profile not found: {user_id}")
        
        profile = self.creator_profiles[user_id]
        features = CREATOR_FEATURES[new_type]
        
        profile.creator_type = new_type
        profile.enabled_features = features["features"]
        profile.available_tools = features["tools"]
        profile.updated_at = datetime.now(timezone.utc)
        
        logger.info(f"Creator type updated: {user_id} → {new_type.value}")
        return profile
    
    def get_creator_profile(self, user_id: str) -> Optional[CreatorProfile]:
        """Get creator profile"""
        return self.creator_profiles.get(user_id)
    
    def has_feature(self, user_id: str, feature: str) -> bool:
        """Check if creator has a specific feature"""
        profile = self.creator_profiles.get(user_id)
        if not profile:
            return False
        return feature in profile.enabled_features
    
    # =========================================================================
    # INDIE FILM UPLOADS
    # =========================================================================
    
    def create_film_upload(
        self,
        creator_id: str,
        title: str,
        description: str = "",
        genre: str = "",
        tags: List[str] = None,
        content_origin: ContentOrigin = ContentOrigin.LIVE_SHOT,
        duration_minutes: int = 0
    ) -> IndieFilmUpload:
        """Create a new indie film upload"""
        profile = self.creator_profiles.get(creator_id)
        if not profile:
            raise ValueError(f"Creator profile not found: {creator_id}")
        
        if not self.has_feature(creator_id, "film_upload"):
            raise ValueError("Creator does not have film upload feature")
        
        upload = IndieFilmUpload(
            creator_id=creator_id,
            title=title,
            description=description,
            genre=genre,
            tags=tags or [],
            content_origin=content_origin,
            duration_minutes=duration_minutes
        )
        
        self.film_uploads[upload.upload_id] = upload
        
        # Update profile stats
        profile.total_uploads += 1
        profile.updated_at = datetime.now(timezone.utc)
        
        logger.info(f"Film upload created: {upload.upload_id} by {creator_id}")
        
        return upload
    
    def run_sacarr_analysis(self, upload_id: str) -> SACarrAnalysisResult:
        """
        Run S.A.C.A.R.R. Analysis on an indie film upload.
        
        S.A.C.A.R.R. = Scene Assessment, Content Analysis, Rating, Rendering
        """
        if upload_id not in self.film_uploads:
            raise ValueError(f"Upload not found: {upload_id}")
        
        upload = self.film_uploads[upload_id]
        upload.status = FilmUploadStatus.ANALYZING
        
        # Simulate analysis (in production, this would be actual content analysis).
        # Use SystemRandom (CSPRNG) to satisfy lint; behaviour is identical to random.
        from secrets import SystemRandom
        random = SystemRandom()
        
        # Scene Assessment
        scene_count = max(10, upload.duration_minutes * 2)
        scene_quality = round(random.uniform(0.6, 1.0), 2)
        
        # Content Analysis
        violence_levels = ["none", "mild", "moderate", "intense"]
        violence_level = random.choice(violence_levels[:3])  # Usually not intense
        adult_content = random.random() < 0.1  # 10% chance
        language_levels = ["clean", "mild", "moderate", "strong"]
        language_rating = random.choice(language_levels[:3])
        
        # Determine rating
        if adult_content:
            suggested_rating = AgeRating.R
        elif violence_level == "moderate" or language_rating == "moderate":
            suggested_rating = AgeRating.PG13
        elif violence_level == "mild" or language_rating == "mild":
            suggested_rating = AgeRating.PG
        else:
            suggested_rating = AgeRating.G
        
        # Rendering quality
        resolutions = ["1080p", "2K", "4K"]
        frame_rates = [24, 30, 60]
        audio_qualities = ["good", "excellent"]
        
        # Calculate overall score
        content_score = 0.8 if not adult_content else 0.5
        quality_score = scene_quality
        overall_score = round((content_score * 0.4 + quality_score * 0.6), 2)
        
        # Determine approval
        approved = overall_score >= 0.6 and not (adult_content and upload.content_origin == ContentOrigin.AI_GENERATED)
        
        # Build result
        result = SACarrAnalysisResult(
            upload_id=upload_id,
            scene_count=scene_count,
            scene_quality_score=scene_quality,
            scene_assessment={
                "total_scenes": scene_count,
                "quality_score": scene_quality,
                "pacing": "good",
                "transitions": "smooth"
            },
            violence_level=violence_level,
            adult_content=adult_content,
            language_rating=language_rating,
            content_analysis={
                "violence": violence_level,
                "adult_content": adult_content,
                "language": language_rating,
                "themes": ["drama", "adventure"]
            },
            suggested_rating=suggested_rating,
            rating_rationale=f"Based on {violence_level} violence, {'presence' if adult_content else 'absence'} of adult content, and {language_rating} language.",
            resolution=random.choice(resolutions),
            frame_rate=random.choice(frame_rates),
            audio_quality=random.choice(audio_qualities),
            rendering_quality={
                "resolution": resolutions[0],
                "frame_rate": frame_rates[0],
                "audio": audio_qualities[0],
                "compression": "optimal"
            },
            overall_score=overall_score,
            approved=approved,
            approval_notes=["Content meets quality standards"] if approved else [],
            rejection_reasons=["Content does not meet quality standards"] if not approved else []
        )
        
        # Store result
        self.analysis_results[upload_id] = result
        
        # Update upload
        upload.sacarr_analysis = result.model_dump(mode='json')
        upload.sacarr_score = overall_score
        upload.sacarr_passed = approved
        upload.age_rating = suggested_rating
        upload.status = FilmUploadStatus.APPROVED if approved else FilmUploadStatus.REJECTED
        
        logger.info(f"S.A.C.A.R.R. analysis complete: {upload_id} - {'Approved' if approved else 'Rejected'} (score: {overall_score})")
        
        return result
    
    def publish_film(
        self,
        upload_id: str,
        destination: ContentDestination
    ) -> IndieFilmUpload:
        """Publish approved film to destination"""
        if upload_id not in self.film_uploads:
            raise ValueError(f"Upload not found: {upload_id}")
        
        upload = self.film_uploads[upload_id]
        
        if not upload.sacarr_passed:
            raise ValueError("Film must pass S.A.C.A.R.R. analysis before publishing")
        
        upload.destination = destination
        upload.published_at = datetime.now(timezone.utc)
        upload.status = FilmUploadStatus.PUBLISHED
        
        logger.info(f"Film published: {upload_id} to {destination.value}")
        
        return upload
    
    def get_film_upload(self, upload_id: str) -> Optional[IndieFilmUpload]:
        """Get film upload by ID"""
        return self.film_uploads.get(upload_id)
    
    def get_creator_uploads(self, creator_id: str) -> List[IndieFilmUpload]:
        """Get all uploads for a creator"""
        return [
            upload for upload in self.film_uploads.values()
            if upload.creator_id == creator_id
        ]
    
    # =========================================================================
    # OPTIONAL EDITING
    # =========================================================================
    
    def create_trailer(self, upload_id: str) -> Dict[str, Any]:
        """Create auto-generated trailer for film"""
        if upload_id not in self.film_uploads:
            raise ValueError(f"Upload not found: {upload_id}")
        
        upload = self.film_uploads[upload_id]
        upload.has_trailer = True
        
        # In production, this would trigger EasyEdit pipeline
        return {
            "upload_id": upload_id,
            "trailer_created": True,
            "duration_seconds": min(120, upload.duration_minutes * 2),
            "status": "processing"
        }
    
    def create_highlights(self, upload_id: str, count: int = 5) -> Dict[str, Any]:
        """Create highlight clips from film"""
        if upload_id not in self.film_uploads:
            raise ValueError(f"Upload not found: {upload_id}")
        
        upload = self.film_uploads[upload_id]
        upload.has_highlights = True
        
        return {
            "upload_id": upload_id,
            "highlights_created": True,
            "count": count,
            "status": "processing"
        }
    
    def generate_metadata(self, upload_id: str) -> Dict[str, Any]:
        """Auto-generate metadata for discoverability"""
        if upload_id not in self.film_uploads:
            raise ValueError(f"Upload not found: {upload_id}")
        
        upload = self.film_uploads[upload_id]
        
        # Auto-generate tags based on content
        auto_tags = []
        if upload.content_origin == ContentOrigin.AI_GENERATED:
            auto_tags.append("ai-generated")
        elif upload.content_origin == ContentOrigin.AI_ASSISTED:
            auto_tags.append("ai-assisted")
        else:
            auto_tags.append("live-shot")
        
        if upload.genre:
            auto_tags.append(upload.genre.lower())
        
        if upload.age_rating:
            auto_tags.append(f"rated-{upload.age_rating.value.lower()}")
        
        return {
            "upload_id": upload_id,
            "auto_tags": auto_tags,
            "suggested_title": upload.title,
            "suggested_description": upload.description[:200] if upload.description else f"A {upload.genre} film",
            "thumbnail_generated": upload.auto_thumbnail,
            "captions_generated": upload.auto_captions
        }
    
    # =========================================================================
    # STATS
    # =========================================================================
    
    def get_stats(self) -> Dict[str, Any]:
        """Get onboarding service statistics"""
        creator_counts = {ct.value: 0 for ct in CreatorType}
        for profile in self.creator_profiles.values():
            creator_counts[profile.creator_type.value] += 1
        
        upload_counts = {status.value: 0 for status in FilmUploadStatus}
        for upload in self.film_uploads.values():
            upload_counts[upload.status.value] += 1
        
        return {
            "total_creators": len(self.creator_profiles),
            "creators_by_type": creator_counts,
            "total_uploads": len(self.film_uploads),
            "uploads_by_status": upload_counts,
            "total_analyses": len(self.analysis_results)
        }


# Singleton
_onboarding_service = None

def get_onboarding_service() -> OnboardingService:
    global _onboarding_service
    if _onboarding_service is None:
        _onboarding_service = OnboardingService()
    return _onboarding_service
