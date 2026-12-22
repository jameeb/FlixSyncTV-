from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, status, Header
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
    creator_tier: Literal["basic", "pro", "premium", "ultimate"] = "basic"  # CreatorOneAiStudio plan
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

# ============ CreatorOne Studios - Projects ============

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

# ============ CreatorOne Studios - Seasons ============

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

# ============ CreatorOne Studios - Episodes ============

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

# ============ CreatorOne Studios - Characters ============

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

# ============ CreatorOne Studios - AI Jobs (MiniMax Agent M2) ============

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

# Test-mode Stripe; the work is in services/stripe_billing.py. These three addresses are the ones the Account page has always used.
async def _billing(work):
    from services.stripe_billing import BillingError
    try:
        return await work
    except BillingError as e:
        raise HTTPException(status_code=e.status, detail=e.message, headers={"X-Billing-Code": e.code or ""})

@api_router.post("/billing/create-checkout")
async def create_checkout(tier: Literal["basic", "plus", "premium"], request: Request, current_user: User = Depends(get_current_user)):
    from services import stripe_billing as billing
    async def go():
        return await billing.start_subscription(db, current_user, f"viewer_{tier}", billing.site_url(request.headers.get("origin"), request.headers.get("host")))
    return dict(await _billing(go()), tier=tier)

@api_router.post("/billing/manage-subscription")
async def manage_subscription(request: Request, current_user: User = Depends(get_current_user)):
    from services import stripe_billing as billing
    async def go():
        return await billing.portal(db, current_user, billing.site_url(request.headers.get("origin"), request.headers.get("host")))
    return await _billing(go())

@api_router.get("/billing/subscription")
async def get_subscription(current_user: User = Depends(get_current_user)):
    from services import stripe_billing as billing
    everything = await billing.account(db, current_user)
    return {**everything["viewer"], "creator": everything["creator"]}

app.include_router(api_router)

# --- Optional AI routers (added Dec 21 2026 for self-hosted CPU deployment) ---
# The API tier runs without the torch/diffusers stack. Routers whose modules need those
# packages are skipped with a log line; they load in the AI worker image
# (deploy/flixsynctv/Dockerfile.backend.ai). Any other import error still stops startup.
import importlib as _importlib
_AI_ONLY_PACKAGES = {"torch", "torchvision", "torchaudio", "diffusers", "transformers", "accelerate", "emergentintegrations"}
SKIPPED_AI_ROUTERS = []
from ecosystem import product as _product  # FLIXSYNC_PRODUCT = studios | viewer | all (Dec 22 2026)
def _include_router_module(module_name, attr="router"):
    if not _product.allows(module_name):
        return None
    try:
        mod = _importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if (exc.name or "").split(".")[0] in _AI_ONLY_PACKAGES:
            SKIPPED_AI_ROUTERS.append({"module": module_name, "missing": exc.name})
            logging.getLogger("flixsynctv.startup").warning("Skipping %s: needs %s (AI worker image)", module_name, exc.name)
            return None
        raise
    app.include_router(getattr(mod, attr))
    return mod

# Include Stremio routes
_include_router_module("routes.stremio_routes")
# Include Live Streaming routes
_include_router_module("routes.live_routes")
# Include Export routes
_include_router_module("routes.export_routes")
# Include Upload routes
_include_router_module("routes.upload_routes")
# Include Monetization routes
_include_router_module("routes.monetization_routes")
# Include MiniMax Agent M2 routes
_include_router_module("routes.minimax_routes")
# Include Stremio Local routes
_include_router_module("routes.stremio_local_routes")
# Include Moderation routes
_include_router_module("routes.moderation_routes")
# Include Video Generation routes
_include_router_module("routes.video_gen_routes")
# Include PictureMe (Image Generation) routes
_include_router_module("routes.pictureme_routes")
# Include Pipeline routes
_include_router_module("routes.pipeline_routes")
# Include Fusion Engine routes
_include_router_module("routes.fusion_routes")
# Include Image Fusion Engine routes
_include_router_module("routes.image_fusion_routes")
# Include Editing Fusion Engine routes
_include_router_module("routes.editing_fusion_routes")
# Include SportsStream routes
_include_router_module("routes.sportsstream_routes")
_include_router_module("routes.movie_mode_routes")
_include_router_module("routes.easyedit_routes")
_include_router_module("routes.flixsync_content_routes")
_include_router_module("routes.live_sports_routes")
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
_include_router_module("routes.subtitle_routes")
# User Profiles
_include_router_module("routes.profile_routes")
# Awards System
_include_router_module("routes.awards_routes")
# Upcoming Content
_include_router_module("routes.upcoming_routes")
# S.A.C.A.R.R. AI Storytelling Tools
_include_router_module("routes.sacarr_routes")
# Reality Show Maker
_include_router_module("routes.reality_show_routes")
# Stripe Payment Integration
_include_router_module("routes.stripe_routes")
# Creator Workflow System
from routes.workflow_routes import router as workflow_router, set_mongo_client as set_workflow_mongo
app.include_router(workflow_router)
set_workflow_mongo(client)

# Blender 3D Engine Integration
_include_router_module("routes.blender_routes")
# CreatorOne v4.0 — Final System (replaces older creatorone routes)
_include_router_module("routes.creatorone_v4_routes")
# PanelVerse — STATIC / MULTIMEDIA mode system
_include_router_module("routes.panelverse_routes")
# PanelVerse Library — reader-facing chapter library (free or premium)
_include_router_module("routes.panelverse_library_routes")
# FlixSync CineVerse — virtual cinema (theaters, plaza, sync playback)
_include_router_module("routes.cineverse_routes")
# Director Engine — multimodal cinematic generation (scaffold)
_include_router_module("routes.director_routes")
# OmniAnime — autonomous anime production OS (scaffold)
_include_router_module("routes.omnianime_routes")
# Script Intelligence + AI Budget Engine (heuristic)
_include_router_module("routes.script_intel_routes")
# CinemaAIcast — digital actor casting
_include_router_module("routes.cinemacast_routes")
# Cinematic Brain — AI director (lens + camera + composition)
_include_router_module("routes.cinematic_brain_routes")
# PictureBoardus — storyboard engine
_include_router_module("routes.pictureboardus_routes")
# Enhancement System — upscaling + cinematic finish
_include_router_module("routes.enhancement_routes")
# Crowd System — group-based generation
_include_router_module("routes.crowd_routes")
# Evolution Memory — AI improvement loop
_include_router_module("routes.evolution_memory_routes")
# HeartMuLa AI Music Generator
_include_router_module("routes.heartmula_routes")
# Cinematography & Storyboarding Guide
_include_router_module("routes.cinematography_routes")
# CreatorOne Cinematography & Virtual Camera System (camera planning + evaluation, separate from generation)
_include_router_module("routes.camera_system_routes")

# MagaHuman - Human Synthesis Layer
_include_router_module("routes.magahuman_routes")
# OmniRender - Dual-Style Fusion Engine
_include_router_module("routes.omnirender_routes")
# S.A.C.A.R.R. Orchestration System (MiniMax + OpenClaw + Nemoclaw)
_include_router_module("routes.sacarr_orchestration_routes")
# Unified Security & IP Policy Framework
_include_router_module("routes.unified_security_routes")
# Perfect Casting System (220 AI Avatars)
_include_router_module("routes.casting_routes")
# Master AI Avatar Cast - permanent 220-slot database, casting workflow, identity checks (services/avatar_cast)
_include_router_module("routes.avatar_cast_routes")

# Creator Onboarding (Podcast/Live, AI Content, Indie Film, Hybrid)
_include_router_module("routes.onboarding_routes")
# Auto-Pilot Orchestrator — one-click 10-stage cinematic demo reel
_include_router_module("routes.orchestrator_routes")
# Studio Projects — MongoDB persistence for Studio Workspace
_include_router_module("routes.studio_project_routes")
# Media — serves Nano Banana generated PNGs
_include_router_module("routes.media_routes")
# Asset Vault — self-hosted Nextcloud archiving
_include_router_module("routes.storage_routes")
# GPU Rotation Orchestrator — Lightning AI · Kaggle · Colab · SageMaker · Vast.ai
_include_router_module("routes.gpu_rotation_routes")
# Motion Engine — Kaggle+WAN 2.2 live bridge (fulfills the motion_engine node contract)
_include_router_module("routes.motion_engine_routes")
# CreatorOne Studios <-> FlixSyncTV ecosystem layer (Dec 22 2026): production workflow, continuity, publishing,
# distribution, destinations, After Dark age gating. See ecosystem/__init__.py.
_include_router_module("ecosystem.routes_studios")
_include_router_module("ecosystem.routes_viewer")

# Product split: drop every route that belongs to the other product (covers routers included directly above
# and the endpoints defined in this file), so a studios deployment serves no viewer API and the reverse.
from fastapi.routing import APIRoute as _APIRoute
def _route_allowed(r):
    if not isinstance(r, _APIRoute):
        return True
    mod = getattr(r.endpoint, "__module__", "") or ""
    if mod == __name__ or mod == "server":
        return not _product.blocked_path(r.path)
    if mod.startswith(("routes.", "ecosystem.")):
        return _product.allows(mod)
    return True
PRODUCT_DROPPED_ROUTES = [r.path for r in app.router.routes if not _route_allowed(r)]
app.router.routes = [r for r in app.router.routes if _route_allowed(r)]

@app.get("/api/product")
async def which_product():
    return {**_product.describe(), "dropped_routes": len(PRODUCT_DROPPED_ROUTES)}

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
    if _product.product() != "studios":
        import asyncio
        from services import stripe_billing
        try:
            await stripe_billing.ensure_indexes(db)
        except Exception as e:
            logger.error(f"Billing indexes not ready: {type(e).__name__}")
        app.state.billing_sweep = asyncio.create_task(stripe_billing.sweep_forever(db))
    if _product.product() == "viewer":
        return  # the FlixSyncTV viewer deployment runs no generation worker or GPU scheduler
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
# VOD media engine (CPU HLS transcoding + playback), added Dec 21 2026
_include_router_module("routes.vod_media_routes")
# Multiroom screen limits + billing integrity (added Dec 21 2026)
_include_router_module("routes.stream_session_routes")
_include_router_module("routes.billing_integrity_routes")
# Long-form episodes and films at the CreatorOne runtime standards (added Dec 21 2026)
_include_router_module("routes.longform_routes")
