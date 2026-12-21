from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Literal
from enum import Enum
import uuid
from datetime import datetime, timezone, timedelta
from passlib.context import CryptContext
from jose import JWTError, jwt
import stripe

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'dev-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Stripe
stripe.api_key = os.environ.get('STRIPE_SECRET_KEY', '')

security = HTTPBearer()

app = FastAPI()
api_router = APIRouter(prefix="/api")

# ============ Models ============

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    role: Literal["creator", "viewer", "admin"] = "viewer"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    subscription_tier: Literal["free", "basic", "plus", "premium"] = "free"
    billing_status: Literal["active", "grace_period", "suspended"] = "active"
    grace_period_start: Optional[datetime] = None
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    device_limit: int = 1  # Based on subscription tier
    active_devices: List[str] = []  # Device IDs currently active

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: Literal["creator", "viewer"] = "viewer"

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: User

class Project(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    creator_id: str
    title: str
    description: str = ""
    status: Literal["private", "published"] = "private"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    published_at: Optional[datetime] = None
    thumbnail_url: Optional[str] = None

class ProjectCreate(BaseModel):
    title: str
    description: str = ""

class Season(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    season_number: int
    title: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class SeasonCreate(BaseModel):
    season_number: int
    title: str

class Episode(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    season_id: str
    episode_number: int
    title: str
    script: str = ""
    duration_seconds: int = 0
    video_url: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class EpisodeCreate(BaseModel):
    episode_number: int
    title: str
    script: str = ""

class Character(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    name: str
    description: str = ""
    design_data: dict = {}
    image_url: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CharacterCreate(BaseModel):
    name: str
    description: str = ""
    design_data: dict = {}

class AIModelType(str, Enum):
    LTX_STUDIO = "ltx-studio"
    LTX_2 = "ltx-2"
    HOLOCINE = "holocine"
    SKYREEL = "skyreel"
    LONGLIVE = "longlive"
    CHARACTER_DESIGN = "character-design"
    OMNIPAINT = "omnipaint"
    WAN_22 = "wan-2.2"
    WAN_ANIMATE = "wan-animate"
    VOICE_TTS = "voice-tts"
    MOCHA_TRANSFER = "mocha-transfer"

class AIJob(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    job_type: AIModelType
    status: Literal["pending", "processing", "completed", "failed"] = "pending"
    input_data: dict = {}
    output_data: dict = {}
    progress: float = 0.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

class AIJobCreate(BaseModel):
    job_type: AIModelType
    input_data: dict = {}

class VODContent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    project_id: str
    title: str
    description: str
    thumbnail_url: Optional[str]
    published_at: datetime
    views: int = 0
    rating: float = 0.0
    creator_email: str

class Watchlist(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    content_id: str
    added_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class WatchProgress(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    content_id: str
    progress_seconds: int = 0
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ============ Auth Utils ============

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> User:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    
    user_doc = await db.users.find_one({"id": user_id}, {"_id": 0})
    if user_doc is None:
        raise HTTPException(status_code=401, detail="User not found")
    
    if isinstance(user_doc.get('created_at'), str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    if user_doc.get('grace_period_start') and isinstance(user_doc['grace_period_start'], str):
        user_doc['grace_period_start'] = datetime.fromisoformat(user_doc['grace_period_start'])
    
    return User(**user_doc)

async def get_current_creator(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "creator":
        raise HTTPException(status_code=403, detail="Creator access required")
    return current_user

# ============ Auth Routes ============

@api_router.post("/auth/register", response_model=Token)
async def register(user_create: UserCreate):
    existing = await db.users.find_one({"email": user_create.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user = User(
        email=user_create.email,
        role=user_create.role
    )
    
    user_dict = user.model_dump()
    user_dict['password_hash'] = get_password_hash(user_create.password)
    user_dict['created_at'] = user_dict['created_at'].isoformat()
    
    await db.users.insert_one(user_dict)
    
    access_token = create_access_token(data={"sub": user.id})
    return Token(access_token=access_token, user=user)

@api_router.post("/auth/login", response_model=Token)
async def login(user_login: UserLogin):
    user_doc = await db.users.find_one({"email": user_login.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not verify_password(user_login.password, user_doc['password_hash']):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if isinstance(user_doc['created_at'], str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    if user_doc.get('grace_period_start') and isinstance(user_doc['grace_period_start'], str):
        user_doc['grace_period_start'] = datetime.fromisoformat(user_doc['grace_period_start'])
    
    user = User(**user_doc)
    access_token = create_access_token(data={"sub": user.id})
    return Token(access_token=access_token, user=user)

@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

# ============ CreatorHub - Projects ============

@api_router.post("/creator/projects", response_model=Project)
async def create_project(project_create: ProjectCreate, current_user: User = Depends(get_current_creator)):
    project = Project(
        creator_id=current_user.id,
        title=project_create.title,
        description=project_create.description
    )
    
    project_dict = project.model_dump()
    project_dict['created_at'] = project_dict['created_at'].isoformat()
    
    await db.projects.insert_one(project_dict)
    return project

@api_router.get("/creator/projects", response_model=List[Project])
async def get_my_projects(current_user: User = Depends(get_current_creator)):
    projects = await db.projects.find({"creator_id": current_user.id}, {"_id": 0}).to_list(1000)
    for p in projects:
        if isinstance(p['created_at'], str):
            p['created_at'] = datetime.fromisoformat(p['created_at'])
        if p.get('published_at') and isinstance(p['published_at'], str):
            p['published_at'] = datetime.fromisoformat(p['published_at'])
    return projects

@api_router.get("/creator/projects/{project_id}", response_model=Project)
async def get_project(project_id: str, current_user: User = Depends(get_current_creator)):
    project = await db.projects.find_one({"id": project_id, "creator_id": current_user.id}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if isinstance(project['created_at'], str):
        project['created_at'] = datetime.fromisoformat(project['created_at'])
    if project.get('published_at') and isinstance(project['published_at'], str):
        project['published_at'] = datetime.fromisoformat(project['published_at'])
    
    return Project(**project)

@api_router.put("/creator/projects/{project_id}", response_model=Project)
async def update_project(project_id: str, project_update: ProjectCreate, current_user: User = Depends(get_current_creator)):
    result = await db.projects.update_one(
        {"id": project_id, "creator_id": current_user.id},
        {"$set": project_update.model_dump()}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    
    updated = await db.projects.find_one({"id": project_id}, {"_id": 0})
    if isinstance(updated['created_at'], str):
        updated['created_at'] = datetime.fromisoformat(updated['created_at'])
    if updated.get('published_at') and isinstance(updated['published_at'], str):
        updated['published_at'] = datetime.fromisoformat(updated['published_at'])
    
    return Project(**updated)

@api_router.post("/creator/projects/{project_id}/publish", response_model=Project)
async def publish_project(project_id: str, current_user: User = Depends(get_current_creator)):
    result = await db.projects.update_one(
        {"id": project_id, "creator_id": current_user.id},
        {"$set": {"status": "published", "published_at": datetime.now(timezone.utc).isoformat()}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    
    updated = await db.projects.find_one({"id": project_id}, {"_id": 0})
    if isinstance(updated['created_at'], str):
        updated['created_at'] = datetime.fromisoformat(updated['created_at'])
    if updated.get('published_at') and isinstance(updated['published_at'], str):
        updated['published_at'] = datetime.fromisoformat(updated['published_at'])
    
    return Project(**updated)

@api_router.delete("/creator/projects/{project_id}")
async def delete_project(project_id: str, current_user: User = Depends(get_current_creator)):
    result = await db.projects.delete_one({"id": project_id, "creator_id": current_user.id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"message": "Project deleted"}

# ============ CreatorHub - Seasons ============

@api_router.post("/creator/projects/{project_id}/seasons", response_model=Season)
async def create_season(project_id: str, season_create: SeasonCreate, current_user: User = Depends(get_current_creator)):
    project = await db.projects.find_one({"id": project_id, "creator_id": current_user.id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    season = Season(
        project_id=project_id,
        season_number=season_create.season_number,
        title=season_create.title
    )
    
    season_dict = season.model_dump()
    season_dict['created_at'] = season_dict['created_at'].isoformat()
    
    await db.seasons.insert_one(season_dict)
    return season

@api_router.get("/creator/projects/{project_id}/seasons", response_model=List[Season])
async def get_seasons(project_id: str, current_user: User = Depends(get_current_creator)):
    project = await db.projects.find_one({"id": project_id, "creator_id": current_user.id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    seasons = await db.seasons.find({"project_id": project_id}, {"_id": 0}).to_list(1000)
    for s in seasons:
        if isinstance(s['created_at'], str):
            s['created_at'] = datetime.fromisoformat(s['created_at'])
    return seasons

# ============ CreatorHub - Episodes ============

@api_router.post("/creator/seasons/{season_id}/episodes", response_model=Episode)
async def create_episode(season_id: str, episode_create: EpisodeCreate, current_user: User = Depends(get_current_creator)):
    season = await db.seasons.find_one({"id": season_id})
    if not season:
        raise HTTPException(status_code=404, detail="Season not found")
    
    project = await db.projects.find_one({"id": season['project_id'], "creator_id": current_user.id})
    if not project:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    episode = Episode(
        season_id=season_id,
        episode_number=episode_create.episode_number,
        title=episode_create.title,
        script=episode_create.script
    )
    
    episode_dict = episode.model_dump()
    episode_dict['created_at'] = episode_dict['created_at'].isoformat()
    
    await db.episodes.insert_one(episode_dict)
    return episode

@api_router.get("/creator/seasons/{season_id}/episodes", response_model=List[Episode])
async def get_episodes(season_id: str, current_user: User = Depends(get_current_creator)):
    episodes = await db.episodes.find({"season_id": season_id}, {"_id": 0}).to_list(1000)
    for e in episodes:
        if isinstance(e['created_at'], str):
            e['created_at'] = datetime.fromisoformat(e['created_at'])
    return episodes

@api_router.put("/creator/episodes/{episode_id}", response_model=Episode)
async def update_episode(episode_id: str, episode_update: EpisodeCreate, current_user: User = Depends(get_current_creator)):
    result = await db.episodes.update_one(
        {"id": episode_id},
        {"$set": episode_update.model_dump()}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Episode not found")
    
    updated = await db.episodes.find_one({"id": episode_id}, {"_id": 0})
    if isinstance(updated['created_at'], str):
        updated['created_at'] = datetime.fromisoformat(updated['created_at'])
    
    return Episode(**updated)

# ============ CreatorHub - Characters ============

@api_router.post("/creator/projects/{project_id}/characters", response_model=Character)
async def create_character(project_id: str, character_create: CharacterCreate, current_user: User = Depends(get_current_creator)):
    project = await db.projects.find_one({"id": project_id, "creator_id": current_user.id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    character = Character(
        project_id=project_id,
        name=character_create.name,
        description=character_create.description,
        design_data=character_create.design_data
    )
    
    character_dict = character.model_dump()
    character_dict['created_at'] = character_dict['created_at'].isoformat()
    
    await db.characters.insert_one(character_dict)
    return character

@api_router.get("/creator/projects/{project_id}/characters", response_model=List[Character])
async def get_characters(project_id: str, current_user: User = Depends(get_current_creator)):
    project = await db.projects.find_one({"id": project_id, "creator_id": current_user.id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    characters = await db.characters.find({"project_id": project_id}, {"_id": 0}).to_list(1000)
    for c in characters:
        if isinstance(c['created_at'], str):
            c['created_at'] = datetime.fromisoformat(c['created_at'])
    return characters

# ============ CreatorHub - AI Jobs (MiniMax Agent M2) ============

@api_router.post("/creator/ai-jobs", response_model=AIJob)
async def create_ai_job(job_create: AIJobCreate, current_user: User = Depends(get_current_creator)):
    from services.minimax_agent import get_agent, TaskType
    
    # Get MiniMax Agent M2
    agent = get_agent()
    
    # Convert job_type to TaskType
    task_type_map = {
        "ltx-studio": TaskType.VIDEO_GENERATION,
        "ltx-2": TaskType.VIDEO_GENERATION,
        "character-design": TaskType.CHARACTER_ANIMATION,
        "holocine": TaskType.MULTI_SHOT,
        "skyreel": TaskType.INFINITE_VIDEO,
        "omnipaint": TaskType.IMAGE_EDITING,
        "voice-tts": TaskType.AUDIO_GENERATION,
    }
    
    task_type = task_type_map.get(job_create.job_type.value, TaskType.VIDEO_GENERATION)
    
    # Execute via Agent M2
    result = await agent.execute(
        prompt=job_create.input_data.get("prompt", ""),
        task_type=task_type,
        style=job_create.input_data.get("style", "realistic"),
        duration=job_create.input_data.get("duration", 5.0),
        resolution=job_create.input_data.get("resolution", "1024x576")
    )
    
    # Create job record
    job = AIJob(
        user_id=current_user.id,
        job_type=job_create.job_type,
        input_data=job_create.input_data,
        status="completed" if result.get("status") == "completed" else "processing",
        output_data=result,
        progress=100 if result.get("status") == "completed" else 50
    )
    
    job_dict = job.model_dump()
    job_dict['created_at'] = job_dict['created_at'].isoformat()
    
    await db.ai_jobs.insert_one(job_dict)
    
    return job

@api_router.get("/creator/ai-jobs", response_model=List[AIJob])
async def get_ai_jobs(current_user: User = Depends(get_current_creator)):
    jobs = await db.ai_jobs.find({"user_id": current_user.id}, {"_id": 0}).sort("created_at", -1).to_list(100)
    for j in jobs:
        if isinstance(j['created_at'], str):
            j['created_at'] = datetime.fromisoformat(j['created_at'])
        if j.get('completed_at') and isinstance(j['completed_at'], str):
            j['completed_at'] = datetime.fromisoformat(j['completed_at'])
    return jobs

@api_router.get("/creator/ai-jobs/{job_id}", response_model=AIJob)
async def get_ai_job(job_id: str, current_user: User = Depends(get_current_creator)):
    job = await db.ai_jobs.find_one({"id": job_id, "user_id": current_user.id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if isinstance(job['created_at'], str):
        job['created_at'] = datetime.fromisoformat(job['created_at'])
    if job.get('completed_at') and isinstance(job['completed_at'], str):
        job['completed_at'] = datetime.fromisoformat(job['completed_at'])
    
    return AIJob(**job)

# ============ FlixSyncTV - VOD Catalog ============

@api_router.get("/vod/content", response_model=List[VODContent])
async def get_vod_content(current_user: User = Depends(get_current_user)):
    projects = await db.projects.find({"status": "published"}, {"_id": 0}).to_list(1000)
    
    vod_items = []
    for p in projects:
        creator = await db.users.find_one({"id": p['creator_id']}, {"_id": 0})
        vod_items.append(VODContent(
            id=p['id'],
            project_id=p['id'],
            title=p['title'],
            description=p['description'],
            thumbnail_url=p.get('thumbnail_url'),
            published_at=datetime.fromisoformat(p['published_at']) if isinstance(p['published_at'], str) else p['published_at'],
            creator_email=creator['email'] if creator else "Unknown"
        ))
    
    return vod_items

@api_router.get("/vod/content/{content_id}", response_model=VODContent)
async def get_vod_item(content_id: str, current_user: User = Depends(get_current_user)):
    project = await db.projects.find_one({"id": content_id, "status": "published"}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Content not found")
    
    creator = await db.users.find_one({"id": project['creator_id']}, {"_id": 0})
    
    return VODContent(
        id=project['id'],
        project_id=project['id'],
        title=project['title'],
        description=project['description'],
        thumbnail_url=project.get('thumbnail_url'),
        published_at=datetime.fromisoformat(project['published_at']) if isinstance(project['published_at'], str) else project['published_at'],
        creator_email=creator['email'] if creator else "Unknown"
    )

# ============ FlixSyncTV - Watchlist ============

@api_router.post("/vod/watchlist/{content_id}")
async def add_to_watchlist(content_id: str, current_user: User = Depends(get_current_user)):
    existing = await db.watchlist.find_one({"user_id": current_user.id, "content_id": content_id})
    if existing:
        return {"message": "Already in watchlist"}
    
    watchlist_item = Watchlist(
        user_id=current_user.id,
        content_id=content_id
    )
    
    watchlist_dict = watchlist_item.model_dump()
    watchlist_dict['added_at'] = watchlist_dict['added_at'].isoformat()
    
    await db.watchlist.insert_one(watchlist_dict)
    return {"message": "Added to watchlist"}

@api_router.delete("/vod/watchlist/{content_id}")
async def remove_from_watchlist(content_id: str, current_user: User = Depends(get_current_user)):
    result = await db.watchlist.delete_one({"user_id": current_user.id, "content_id": content_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not in watchlist")
    return {"message": "Removed from watchlist"}

@api_router.get("/vod/watchlist", response_model=List[VODContent])
async def get_watchlist(current_user: User = Depends(get_current_user)):
    watchlist_items = await db.watchlist.find({"user_id": current_user.id}, {"_id": 0}).to_list(1000)
    
    vod_items = []
    for item in watchlist_items:
        project = await db.projects.find_one({"id": item['content_id'], "status": "published"}, {"_id": 0})
        if project:
            creator = await db.users.find_one({"id": project['creator_id']}, {"_id": 0})
            vod_items.append(VODContent(
                id=project['id'],
                project_id=project['id'],
                title=project['title'],
                description=project['description'],
                thumbnail_url=project.get('thumbnail_url'),
                published_at=datetime.fromisoformat(project['published_at']) if isinstance(project['published_at'], str) else project['published_at'],
                creator_email=creator['email'] if creator else "Unknown"
            ))
    
    return vod_items

# ============ FlixSyncTV - Watch Progress ============

@api_router.post("/vod/progress/{content_id}")
async def update_progress(content_id: str, progress_seconds: int, current_user: User = Depends(get_current_user)):
    existing = await db.watch_progress.find_one({"user_id": current_user.id, "content_id": content_id})
    
    if existing:
        await db.watch_progress.update_one(
            {"user_id": current_user.id, "content_id": content_id},
            {"$set": {"progress_seconds": progress_seconds, "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
    else:
        progress = WatchProgress(
            user_id=current_user.id,
            content_id=content_id,
            progress_seconds=progress_seconds
        )
        progress_dict = progress.model_dump()
        progress_dict['updated_at'] = progress_dict['updated_at'].isoformat()
        await db.watch_progress.insert_one(progress_dict)
    
    return {"message": "Progress updated"}

@api_router.get("/vod/continue-watching", response_model=List[VODContent])
async def get_continue_watching(current_user: User = Depends(get_current_user)):
    progress_items = await db.watch_progress.find({"user_id": current_user.id}, {"_id": 0}).sort("updated_at", -1).to_list(20)
    
    vod_items = []
    for item in progress_items:
        project = await db.projects.find_one({"id": item['content_id'], "status": "published"}, {"_id": 0})
        if project:
            creator = await db.users.find_one({"id": project['creator_id']}, {"_id": 0})
            vod_items.append(VODContent(
                id=project['id'],
                project_id=project['id'],
                title=project['title'],
                description=project['description'],
                thumbnail_url=project.get('thumbnail_url'),
                published_at=datetime.fromisoformat(project['published_at']) if isinstance(project['published_at'], str) else project['published_at'],
                creator_email=creator['email'] if creator else "Unknown"
            ))
    
    return vod_items

# ============ Subscription & Billing ============

@api_router.post("/billing/create-checkout")
async def create_checkout(tier: Literal["basic", "plus", "premium"], current_user: User = Depends(get_current_user)):
    # Mock Stripe integration
    return {
        "message": "Stripe checkout session created (mocked)",
        "tier": tier,
        "checkout_url": "https://stripe.com/checkout/mock"
    }

@api_router.post("/billing/manage-subscription")
async def manage_subscription(current_user: User = Depends(get_current_user)):
    return {
        "message": "Subscription management portal (mocked)",
        "portal_url": "https://stripe.com/portal/mock"
    }

@api_router.get("/billing/subscription")
async def get_subscription(current_user: User = Depends(get_current_user)):
    return {
        "tier": current_user.subscription_tier,
        "status": current_user.billing_status,
        "grace_period_days_remaining": 0 if not current_user.grace_period_start else max(0, 14 - (datetime.now(timezone.utc) - current_user.grace_period_start).days)
    }

app.include_router(api_router)

# Include Stremio routes
from routes.stremio_routes import router as stremio_router
app.include_router(stremio_router)

# Include Live Streaming routes
from routes.live_routes import router as live_router
app.include_router(live_router)

# Include Export routes
from routes.export_routes import router as export_router
app.include_router(export_router)

# Include Upload routes
from routes.upload_routes import router as upload_router
app.include_router(upload_router)

# Include Monetization routes
from routes.monetization_routes import router as monetization_router
app.include_router(monetization_router)

# Include MiniMax Agent M2 routes
from routes.minimax_routes import router as minimax_router
app.include_router(minimax_router)

# Include Stremio Local routes
from routes.stremio_local_routes import router as stremio_local_router
app.include_router(stremio_local_router)

# Include Moderation routes
from routes.moderation_routes import router as moderation_router
app.include_router(moderation_router)

# Include Video Generation routes
from routes.video_gen_routes import router as video_gen_router
app.include_router(video_gen_router)

# Include PictureMe (Image Generation) routes
from routes.pictureme_routes import router as pictureme_router
app.include_router(pictureme_router)

# Include Pipeline routes
from routes.pipeline_routes import router as pipeline_router
app.include_router(pipeline_router)

# Include Fusion Engine routes
from routes.fusion_routes import router as fusion_router
app.include_router(fusion_router)

# Include Image Fusion Engine routes
from routes.image_fusion_routes import router as image_fusion_router
app.include_router(image_fusion_router)

# Include Editing Fusion Engine routes
from routes.editing_fusion_routes import router as editing_fusion_router
app.include_router(editing_fusion_router)

# Include SportsStream routes
from routes.sportsstream_routes import router as sportsstream_router
app.include_router(sportsstream_router)

from routes.movie_mode_routes import router as movie_mode_router
app.include_router(movie_mode_router)

from routes.easyedit_routes import router as easyedit_router
app.include_router(easyedit_router)

from routes.flixsync_content_routes import router as flixsync_content_router
app.include_router(flixsync_content_router)

from routes.live_sports_routes import router as live_sports_router
app.include_router(live_sports_router)

from routes.content_aggregator_routes import router as content_aggregator_router
from routes.stream_proxy_routes import router as stream_proxy_router
from routes.iptv_routes import router as iptv_router
from routes.premium_channels_routes import router as premium_channels_router
from routes.subscription_plans_routes import router as subscription_plans_router
from routes.creator_subscription_routes import router as creator_subscription_router
app.include_router(content_aggregator_router)
app.include_router(stream_proxy_router)
app.include_router(iptv_router)
app.include_router(premium_channels_router)
app.include_router(subscription_plans_router)
app.include_router(creator_subscription_router)

# Content Policy System (FS-AICCS-12.9)
from routes.content_policy_routes import router as content_policy_router, set_mongo_client
from routes.content_policy_text_routes import router as content_policy_text_router
from routes.passcode_protection_routes import router as passcode_protection_router
app.include_router(content_policy_router)
app.include_router(content_policy_text_router)
app.include_router(passcode_protection_router)
set_mongo_client(client)

# Subtitle Editor
from routes.subtitle_routes import router as subtitle_router
app.include_router(subtitle_router)

# User Profiles
from routes.profile_routes import router as profile_router
app.include_router(profile_router)

# Awards System
from routes.awards_routes import router as awards_router
app.include_router(awards_router)

# Upcoming Content
from routes.upcoming_routes import router as upcoming_router
app.include_router(upcoming_router)

# S.A.C.A.R.R. AI Storytelling Tools
from routes.sacarr_routes import router as sacarr_router
app.include_router(sacarr_router)

# Reality Show Maker
from routes.reality_show_routes import router as reality_show_router
app.include_router(reality_show_router)

# Stripe Payment Integration
from routes.stripe_routes import router as stripe_router
app.include_router(stripe_router)

# Creator Workflow System
from routes.workflow_routes import router as workflow_router, set_mongo_client as set_workflow_mongo
app.include_router(workflow_router)
set_workflow_mongo(client)

# Blender 3D Engine Integration
from routes.blender_routes import router as blender_router
app.include_router(blender_router)

# CreatorOne v4.0 — Final System (replaces older creatorone routes)
from routes.creatorone_v4_routes import router as creatorone_router
app.include_router(creatorone_router)

# PanelVerse — STATIC / MULTIMEDIA mode system
from routes.panelverse_routes import router as panelverse_router
app.include_router(panelverse_router)

# PanelVerse Library — reader-facing chapter library (free or premium)
from routes.panelverse_library_routes import router as panelverse_library_router
app.include_router(panelverse_library_router)

# FlixSync CineVerse — virtual cinema (theaters, plaza, sync playback)
from routes.cineverse_routes import router as cineverse_router
app.include_router(cineverse_router)

# Director Engine — multimodal cinematic generation (scaffold)
from routes.director_routes import router as director_router
app.include_router(director_router)

# OmniAnime — autonomous anime production OS (scaffold)
from routes.omnianime_routes import router as omnianime_router
app.include_router(omnianime_router)

# Script Intelligence + AI Budget Engine (heuristic)
from routes.script_intel_routes import router as script_intel_router
app.include_router(script_intel_router)

# CinemaAIcast — digital actor casting
from routes.cinemacast_routes import router as cinemacast_router
app.include_router(cinemacast_router)

# Cinematic Brain — AI director (lens + camera + composition)
from routes.cinematic_brain_routes import router as cinematic_brain_router
app.include_router(cinematic_brain_router)

# PictureBoardus — storyboard engine
from routes.pictureboardus_routes import router as pictureboardus_router
app.include_router(pictureboardus_router)

# Enhancement System — upscaling + cinematic finish
from routes.enhancement_routes import router as enhancement_router
app.include_router(enhancement_router)

# Crowd System — group-based generation
from routes.crowd_routes import router as crowd_router
app.include_router(crowd_router)

# Evolution Memory — AI improvement loop
from routes.evolution_memory_routes import router as evolution_router
app.include_router(evolution_router)

# HeartMuLa AI Music Generator
from routes.heartmula_routes import router as heartmula_router
app.include_router(heartmula_router)

# Cinematography & Storyboarding Guide
from routes.cinematography_routes import router as cinematography_router
app.include_router(cinematography_router)

# CreatorOne Cinematography & Virtual Camera System (camera planning + evaluation, separate from generation)
from routes.camera_system_routes import router as camera_system_router
app.include_router(camera_system_router)

# MagaHuman - Human Synthesis Layer
from routes.magahuman_routes import router as magahuman_router
app.include_router(magahuman_router)

# OmniRender - Dual-Style Fusion Engine
from routes.omnirender_routes import router as omnirender_router
app.include_router(omnirender_router)

# S.A.C.A.R.R. Orchestration System (MiniMax + OpenClaw + Nemoclaw)
from routes.sacarr_orchestration_routes import router as sacarr_orchestration_router
app.include_router(sacarr_orchestration_router)

# Unified Security & IP Policy Framework
from routes.unified_security_routes import router as unified_security_router
app.include_router(unified_security_router)

# Perfect Casting System (220 AI Avatars)
from routes.casting_routes import router as casting_router
app.include_router(casting_router)

# Creator Onboarding (Podcast/Live, AI Content, Indie Film, Hybrid)
from routes.onboarding_routes import router as onboarding_router
app.include_router(onboarding_router)

# Auto-Pilot Orchestrator — one-click 10-stage cinematic demo reel
from routes.orchestrator_routes import router as orchestrator_router
app.include_router(orchestrator_router)

# Studio Projects — MongoDB persistence for Studio Workspace
from routes.studio_project_routes import router as studio_project_router
app.include_router(studio_project_router)

# Media — serves Nano Banana generated PNGs
from routes.media_routes import router as media_router
app.include_router(media_router)

# Asset Vault — self-hosted Nextcloud archiving
from routes.storage_routes import router as storage_router
app.include_router(storage_router)

# GPU Rotation Orchestrator — Lightning AI · Kaggle · Colab · SageMaker · Vast.ai
from routes.gpu_rotation_routes import router as gpu_rotation_router
app.include_router(gpu_rotation_router)

# Motion Engine — Kaggle+WAN 2.2 live bridge (fulfills the motion_engine node contract)
from routes.motion_engine_routes import router as motion_engine_router
app.include_router(motion_engine_router)

app.state.db = db

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    """Start video generation worker on app startup"""
    try:
        from services.video_gen_worker import start_worker
        await start_worker()
        logger.info("Video generation worker started")
    except Exception as e:
        logger.error(f"Failed to start video generation worker: {e}")

    # GPU rotation auto-transition scheduler
    try:
        from services.gpu_rotation_scheduler import start_scheduler
        await start_scheduler(app.state.db)
        logger.info("GPU rotation scheduler started")
    except Exception as e:
        logger.error(f"Failed to start GPU rotation scheduler: {e}")

    # Kaggle kernel poller — closed-loop for pushed WAN 2.2 renders
    try:
        from services.kaggle_poller import start_poller
        await start_poller(app.state.db)
        logger.info("Kaggle kernel poller started")
    except Exception as e:
        logger.error(f"Failed to start Kaggle poller: {e}")

@app.on_event("shutdown")
async def shutdown_db_client():
    """Shutdown database and video generation worker"""
    try:
        from services.video_gen_worker import stop_worker
        await stop_worker()
        logger.info("Video generation worker stopped")
    except Exception as e:
        logger.error(f"Error stopping video generation worker: {e}")
    
    client.close()