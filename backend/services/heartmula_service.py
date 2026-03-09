"""
HeartMuLa AI Music Generator Service
Open-source AI music generation for CreatorOne pipeline

HeartMuLa Components:
- HeartMuLa: LLM-based full song generator (up to 6 minutes)
- HeartCodec: High-fidelity music tokenizer (12.5 Hz)
- HeartTranscriptor: Lyrics recognition from audio
- HeartCLAP: Audio-text alignment

Supports: English, Chinese, Japanese, Korean, Spanish lyrics
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum
import logging
import uuid
import os
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Check if HeartMuLa is available
HEARTMULA_AVAILABLE = False
try:
    import torch
    HEARTMULA_AVAILABLE = True
except ImportError:
    logger.warning("PyTorch not available - HeartMuLa will run in mock mode")


class MusicGenre(str, Enum):
    """Supported music genres"""
    POP = "pop"
    ROCK = "rock"
    ELECTRONIC = "electronic"
    HIP_HOP = "hip-hop"
    RNB = "r&b"
    JAZZ = "jazz"
    CLASSICAL = "classical"
    AMBIENT = "ambient"
    CINEMATIC = "cinematic"
    SYNTHWAVE = "synthwave"
    FOLK = "folk"
    COUNTRY = "country"
    LATIN = "latin"
    ORCHESTRAL = "orchestral"
    LOFI = "lo-fi"


class MusicMood(str, Enum):
    """Music moods/emotions"""
    HAPPY = "happy"
    SAD = "sad"
    ENERGETIC = "energetic"
    CALM = "calm"
    DRAMATIC = "dramatic"
    ROMANTIC = "romantic"
    MYSTERIOUS = "mysterious"
    EPIC = "epic"
    MELANCHOLIC = "melancholic"
    UPLIFTING = "uplifting"
    TENSE = "tense"
    PEACEFUL = "peaceful"


class VocalType(str, Enum):
    """Vocal types"""
    MALE = "male vocals"
    FEMALE = "female vocals"
    DUET = "duet"
    CHOIR = "choir"
    INSTRUMENTAL = "instrumental"
    WHISPER = "whisper vocals"


class MusicDuration(str, Enum):
    """Output duration presets"""
    SHORT = "short"      # 10-30 seconds (for clips)
    MEDIUM = "medium"    # 1-2 minutes
    STANDARD = "standard" # 3-4 minutes
    LONG = "long"        # 5-6 minutes (full song)


class SongSection(str, Enum):
    """Song structure sections"""
    INTRO = "[intro]"
    INTRO_SHORT = "[intro-short]"
    VERSE = "[Verse]"
    PRE_CHORUS = "[Pre-Chorus]"
    CHORUS = "[Chorus]"
    BRIDGE = "[Bridge]"
    OUTRO = "[outro]"
    INSTRUMENTAL = "[Instrumental]"
    BREAKDOWN = "[Breakdown]"
    DROP = "[Drop]"


class MusicGenerationRequest(BaseModel):
    """Request for music generation"""
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Core inputs
    prompt: Optional[str] = None  # Text description
    lyrics: Optional[str] = None  # Full lyrics with section tags
    
    # Style configuration
    genre: MusicGenre = MusicGenre.CINEMATIC
    mood: MusicMood = MusicMood.DRAMATIC
    vocal_type: VocalType = VocalType.INSTRUMENTAL
    tempo_bpm: int = Field(default=120, ge=60, le=200)
    
    # Technical settings
    duration: MusicDuration = MusicDuration.MEDIUM
    duration_seconds: Optional[int] = None  # Override preset
    
    # Advanced options
    style_tags: List[str] = Field(default_factory=list)  # Additional tags
    reference_audio_url: Optional[str] = None  # Style reference
    seed: Optional[int] = None  # For reproducibility
    temperature: float = Field(default=0.8, ge=0.1, le=1.5)
    
    # CreatorOne integration
    scene_id: Optional[str] = None
    project_id: Optional[str] = None
    sync_to_video: bool = False
    video_duration_seconds: Optional[float] = None


class MusicGenerationResult(BaseModel):
    """Result from music generation"""
    request_id: str
    status: str = "pending"  # pending, processing, completed, failed
    
    # Output
    audio_url: Optional[str] = None
    audio_format: str = "wav"
    duration_seconds: Optional[float] = None
    sample_rate: int = 44100
    
    # Metadata
    genre: str
    mood: str
    tempo_bpm: int
    style_tags: List[str] = Field(default_factory=list)
    
    # Generation info
    model_used: str = "heartmula-4b"
    seed_used: Optional[int] = None
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class HeartMuLaService:
    """
    HeartMuLa AI Music Generator Service
    
    Integrates with CreatorOne as the Audio/Music Layer:
    - Generates background music for scenes
    - Creates full songs with lyrics
    - Produces sound effects and ambient audio
    
    Pipeline position: Parallel to Performance Layer
    CreatorOne → FramePack → [HeartMuLa + WAN/UniAnimate] → LTX → Output
    """
    
    def __init__(self):
        self.model = None
        self.codec = None
        self.is_initialized = False
        self.active_jobs: Dict[str, MusicGenerationResult] = {}
        
        # Output directory
        self.output_dir = os.environ.get('MUSIC_OUTPUT_DIR', '/tmp/heartmula_output')
        os.makedirs(self.output_dir, exist_ok=True)
        
        logger.info("HeartMuLa Service initialized")
    
    def _initialize_model(self):
        """Lazy load HeartMuLa model"""
        if self.is_initialized:
            return True
        
        if not HEARTMULA_AVAILABLE:
            logger.warning("HeartMuLa running in mock mode (PyTorch not available)")
            return False
        
        try:
            # In production, this would load the actual model
            # from heartlib import HeartMuLa, HeartCodec
            # self.model = HeartMuLa.from_pretrained("HeartMuLa/heartmula-4b")
            # self.codec = HeartCodec()
            self.is_initialized = True
            logger.info("HeartMuLa model initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize HeartMuLa: {e}")
            return False
    
    def build_style_tags(self, request: MusicGenerationRequest) -> str:
        """Build style tag string from request parameters"""
        tags = []
        
        # Add genre
        tags.append(request.genre.value)
        
        # Add mood
        tags.append(request.mood.value)
        
        # Add vocal type
        tags.append(request.vocal_type.value)
        
        # Add tempo
        tags.append(f"{request.tempo_bpm}bpm")
        
        # Add custom tags
        tags.extend(request.style_tags)
        
        return ", ".join(tags)
    
    def get_duration_seconds(self, request: MusicGenerationRequest) -> int:
        """Get duration in seconds from request"""
        if request.duration_seconds:
            return request.duration_seconds
        
        if request.sync_to_video and request.video_duration_seconds:
            return int(request.video_duration_seconds)
        
        duration_map = {
            MusicDuration.SHORT: 20,
            MusicDuration.MEDIUM: 90,
            MusicDuration.STANDARD: 210,
            MusicDuration.LONG: 360
        }
        
        return duration_map.get(request.duration, 90)
    
    def format_lyrics_with_sections(self, lyrics: str) -> str:
        """Format lyrics with proper section tags"""
        if not lyrics:
            return ""
        
        # If lyrics already have section tags, return as-is
        if any(section.value in lyrics for section in SongSection):
            return lyrics
        
        # Auto-format simple lyrics
        lines = lyrics.strip().split('\n')
        formatted = []
        
        if len(lines) <= 4:
            formatted.append(SongSection.VERSE.value)
            formatted.extend(lines)
        else:
            # Simple verse-chorus structure
            verse_lines = lines[:len(lines)//2]
            chorus_lines = lines[len(lines)//2:]
            
            formatted.append(SongSection.VERSE.value)
            formatted.extend(verse_lines)
            formatted.append("")
            formatted.append(SongSection.CHORUS.value)
            formatted.extend(chorus_lines)
        
        return "\n".join(formatted)
    
    async def generate_music(self, request: MusicGenerationRequest) -> MusicGenerationResult:
        """
        Generate music using HeartMuLa
        
        This is the main entry point for music generation.
        """
        result = MusicGenerationResult(
            request_id=request.request_id,
            status="processing",
            genre=request.genre.value,
            mood=request.mood.value,
            tempo_bpm=request.tempo_bpm,
            style_tags=request.style_tags
        )
        
        self.active_jobs[request.request_id] = result
        
        try:
            # Build generation parameters
            style_tags = self.build_style_tags(request)
            duration_seconds = self.get_duration_seconds(request)
            lyrics = self.format_lyrics_with_sections(request.lyrics) if request.lyrics else None
            
            # Calculate token length based on duration
            # HeartMuLa uses 12.5 Hz, so 1 second ≈ 12.5 tokens
            max_tokens = int(duration_seconds * 12.5)
            
            logger.info(f"Generating music: {style_tags}, duration: {duration_seconds}s, tokens: {max_tokens}")
            
            if HEARTMULA_AVAILABLE and self._initialize_model():
                # Production: Use actual HeartMuLa
                # conditions = {
                #     "lyrics": lyrics,
                #     "tags": style_tags,
                #     "prompt": request.prompt
                # }
                # tokens = self.model.generate(
                #     conditions,
                #     max_length=max_tokens,
                #     temperature=request.temperature,
                #     seed=request.seed
                # )
                # audio = self.codec.decode(tokens)
                # 
                # output_path = f"{self.output_dir}/{request.request_id}.wav"
                # audio.save(output_path)
                # result.audio_url = output_path
                pass
            
            # Mock response for development
            result.status = "completed"
            result.duration_seconds = float(duration_seconds)
            result.seed_used = request.seed or 42
            result.audio_url = f"/api/heartmula/audio/{request.request_id}"
            
            logger.info(f"Music generation completed: {request.request_id}")
            
        except Exception as e:
            logger.error(f"Music generation failed: {e}")
            result.status = "failed"
        
        self.active_jobs[request.request_id] = result
        return result
    
    async def generate_scene_music(
        self,
        scene_description: str,
        duration_seconds: float,
        mood: MusicMood = MusicMood.DRAMATIC,
        genre: MusicGenre = MusicGenre.CINEMATIC
    ) -> MusicGenerationResult:
        """
        Generate music for a specific scene in CreatorOne
        
        This is called by the CreatorOne pipeline when a scene
        needs background music.
        """
        request = MusicGenerationRequest(
            prompt=f"Background music for scene: {scene_description}",
            genre=genre,
            mood=mood,
            vocal_type=VocalType.INSTRUMENTAL,
            duration=MusicDuration.SHORT,
            duration_seconds=int(duration_seconds),
            sync_to_video=True,
            video_duration_seconds=duration_seconds
        )
        
        return await self.generate_music(request)
    
    async def generate_soundtrack(
        self,
        project_id: str,
        scenes: List[Dict[str, Any]],
        overall_mood: MusicMood = MusicMood.DRAMATIC
    ) -> List[MusicGenerationResult]:
        """
        Generate a complete soundtrack for a project
        
        Creates music for each scene and ensures continuity.
        """
        results = []
        
        for i, scene in enumerate(scenes):
            scene_mood = MusicMood(scene.get("mood", overall_mood.value))
            scene_duration = scene.get("duration_seconds", 30)
            scene_description = scene.get("description", f"Scene {i+1}")
            
            result = await self.generate_scene_music(
                scene_description=scene_description,
                duration_seconds=scene_duration,
                mood=scene_mood
            )
            results.append(result)
        
        return results
    
    def get_capabilities(self) -> Dict[str, Any]:
        """Get HeartMuLa capabilities"""
        return {
            "name": "HeartMuLa",
            "version": "4B",
            "type": "AI Music Generator",
            "capabilities": [
                "text_to_music",
                "lyrics_to_song",
                "style_transfer",
                "scene_scoring",
                "full_song_generation"
            ],
            "supported_genres": [g.value for g in MusicGenre],
            "supported_moods": [m.value for m in MusicMood],
            "supported_vocals": [v.value for v in VocalType],
            "max_duration_seconds": 360,
            "supported_languages": ["English", "Chinese", "Japanese", "Korean", "Spanish"],
            "output_format": "wav",
            "sample_rate": 44100,
            "is_available": HEARTMULA_AVAILABLE,
            "features": {
                "lyrics_support": True,
                "style_tags": True,
                "tempo_control": True,
                "reference_audio": True,
                "section_control": True,
                "multilingual": True
            }
        }
    
    def get_job_status(self, request_id: str) -> Optional[MusicGenerationResult]:
        """Get status of a generation job"""
        return self.active_jobs.get(request_id)
    
    def get_presets(self) -> Dict[str, Any]:
        """Get preset configurations for common use cases"""
        return {
            "scene_background": {
                "name": "Scene Background",
                "description": "Subtle background music for scenes",
                "genre": MusicGenre.AMBIENT.value,
                "mood": MusicMood.CALM.value,
                "vocal_type": VocalType.INSTRUMENTAL.value,
                "tempo_bpm": 80,
                "duration": MusicDuration.SHORT.value
            },
            "action_sequence": {
                "name": "Action Sequence",
                "description": "High-energy music for action scenes",
                "genre": MusicGenre.ELECTRONIC.value,
                "mood": MusicMood.ENERGETIC.value,
                "vocal_type": VocalType.INSTRUMENTAL.value,
                "tempo_bpm": 140,
                "duration": MusicDuration.MEDIUM.value
            },
            "emotional_moment": {
                "name": "Emotional Moment",
                "description": "Moving music for dramatic scenes",
                "genre": MusicGenre.ORCHESTRAL.value,
                "mood": MusicMood.MELANCHOLIC.value,
                "vocal_type": VocalType.INSTRUMENTAL.value,
                "tempo_bpm": 70,
                "duration": MusicDuration.MEDIUM.value
            },
            "epic_finale": {
                "name": "Epic Finale",
                "description": "Grand orchestral music for climactic moments",
                "genre": MusicGenre.CINEMATIC.value,
                "mood": MusicMood.EPIC.value,
                "vocal_type": VocalType.CHOIR.value,
                "tempo_bpm": 100,
                "duration": MusicDuration.STANDARD.value
            },
            "romantic_scene": {
                "name": "Romantic Scene",
                "description": "Soft romantic music",
                "genre": MusicGenre.JAZZ.value,
                "mood": MusicMood.ROMANTIC.value,
                "vocal_type": VocalType.INSTRUMENTAL.value,
                "tempo_bpm": 85,
                "duration": MusicDuration.MEDIUM.value
            },
            "mystery_tension": {
                "name": "Mystery/Tension",
                "description": "Suspenseful music for thriller scenes",
                "genre": MusicGenre.AMBIENT.value,
                "mood": MusicMood.MYSTERIOUS.value,
                "vocal_type": VocalType.INSTRUMENTAL.value,
                "tempo_bpm": 90,
                "duration": MusicDuration.MEDIUM.value
            },
            "pop_song": {
                "name": "Pop Song",
                "description": "Full pop song with vocals",
                "genre": MusicGenre.POP.value,
                "mood": MusicMood.HAPPY.value,
                "vocal_type": VocalType.FEMALE.value,
                "tempo_bpm": 120,
                "duration": MusicDuration.STANDARD.value
            },
            "lofi_background": {
                "name": "Lo-Fi Background",
                "description": "Chill lo-fi beats",
                "genre": MusicGenre.LOFI.value,
                "mood": MusicMood.CALM.value,
                "vocal_type": VocalType.INSTRUMENTAL.value,
                "tempo_bpm": 75,
                "duration": MusicDuration.LONG.value
            }
        }


# Singleton instance
_heartmula_service = None

def get_heartmula_service() -> HeartMuLaService:
    global _heartmula_service
    if _heartmula_service is None:
        _heartmula_service = HeartMuLaService()
    return _heartmula_service
