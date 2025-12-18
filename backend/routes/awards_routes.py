from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List
from datetime import datetime
import os
from motor.motor_asyncio import AsyncIOMotorClient

from models.awards import AwardType, AwardTier, ContentAward, AwardMetrics, AwardEligibility
from services.awards_engine import get_awards_engine

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL')
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'flixsync')]

router = APIRouter(prefix="/api/awards", tags=["awards"])

async def get_db():
    return db

@router.get("/content/{content_id}/eligibility", response_model=AwardEligibility)
async def check_content_eligibility(
    content_id: str,
    db=Depends(get_db)
):
    """Check if content is eligible for awards"""
    engine = get_awards_engine(db)
    eligibility = await engine.check_eligibility(content_id)
    return eligibility

@router.get("/content/{content_id}/metrics", response_model=AwardMetrics)
async def get_content_metrics(
    content_id: str,
    db=Depends(get_db)
):
    """Get award metrics for content"""
    engine = get_awards_engine(db)
    metrics = await engine.calculate_metrics(content_id)
    return metrics

@router.get("/content/{content_id}", response_model=List[ContentAward])
async def get_content_awards(
    content_id: str,
    db=Depends(get_db)
):
    """Get all awards for a piece of content"""
    engine = get_awards_engine(db)
    awards = await engine.get_content_awards(content_id)
    return awards

@router.post("/content/{content_id}/assign")
async def assign_award(
    content_id: str,
    award_type: AwardType,
    tier: AwardTier,
    year: Optional[int] = None,
    db=Depends(get_db)
):
    """Assign an award to content (admin use)"""
    engine = get_awards_engine(db)
    award = await engine.assign_award(content_id, award_type, tier, year)
    return {"message": "Award assigned successfully", "award": award}

@router.get("/winners", response_model=List[ContentAward])
async def get_award_winners(
    award_type: Optional[AwardType] = None,
    year: Optional[int] = None,
    tier: Optional[AwardTier] = None,
    limit: int = Query(default=50, le=200),
    db=Depends(get_db)
):
    """Get award winners with optional filters"""
    engine = get_awards_engine(db)
    winners = await engine.get_award_winners(award_type, year, tier, limit)
    return winners

@router.get("/discovery/award-winning")
async def get_award_winning_content(
    limit: int = Query(default=20, le=50),
    db=Depends(get_db)
):
    """Get award-winning content for homepage row"""
    engine = get_awards_engine(db)
    
    # Get winners with active boosts first, then other winners
    winners = await engine.get_award_winners(limit=limit)
    
    if not winners:
        return {"content": []}
    
    # Get content details
    content_ids = [award.content_id for award in winners]
    content_items = await db.content_items.find(
        {"id": {"$in": content_ids}},
        {"_id": 0}
    ).to_list(limit)
    
    # Merge award info with content
    content_map = {item["id"]: item for item in content_items}
    results = []
    
    for award in winners:
        if award.content_id in content_map:
            content = content_map[award.content_id]
            content["award_info"] = {
                "award_name": award.award_name,
                "tier": award.tier,
                "year": award.year,
                "boost_active": award.boost_active
            }
            results.append(content)
    
    return {"content": results}

@router.get("/discovery/nominees")
async def get_award_nominees(
    limit: int = Query(default=20, le=50),
    db=Depends(get_db)
):
    """Get award nominees for homepage row"""
    engine = get_awards_engine(db)
    
    nominees = await engine.get_award_winners(tier=AwardTier.NOMINEE, limit=limit)
    
    if not nominees:
        return {"content": []}
    
    content_ids = [award.content_id for award in nominees]
    content_items = await db.content_items.find(
        {"id": {"$in": content_ids}},
        {"_id": 0}
    ).to_list(limit)
    
    content_map = {item["id"]: item for item in content_items}
    results = []
    
    for award in nominees:
        if award.content_id in content_map:
            content = content_map[award.content_id]
            content["award_info"] = {
                "award_name": award.award_name,
                "tier": award.tier,
                "year": award.year
            }
            results.append(content)
    
    return {"content": results}

@router.get("/discovery/gold-screen")
async def get_gold_screen_winners(
    limit: int = Query(default=20, le=50),
    db=Depends(get_db)
):
    """Get Gold Screen Award winners for homepage row"""
    engine = get_awards_engine(db)
    
    winners = await engine.get_award_winners(
        award_type=AwardType.GOLD_SCREEN,
        tier=AwardTier.TOP,
        limit=limit
    )
    
    if not winners:
        return {"content": []}
    
    content_ids = [award.content_id for award in winners]
    content_items = await db.content_items.find(
        {"id": {"$in": content_ids}},
        {"_id": 0}
    ).to_list(limit)
    
    content_map = {item["id"]: item for item in content_items}
    results = []
    
    for award in winners:
        if award.content_id in content_map:
            content = content_map[award.content_id]
            content["award_info"] = {
                "award_name": "The Gold Screen Award",
                "tier": "top",
                "year": award.year,
                "boost_active": award.boost_active
            }
            results.append(content)
    
    return {"content": results}

@router.get("/content/{content_id}/boost")
async def get_content_boost_status(
    content_id: str,
    db=Depends(get_db)
):
    """Get boost status for creator dashboard"""
    engine = get_awards_engine(db)
    
    active_boosts = await engine.get_active_boosts(content_id)
    multiplier = await engine.calculate_boost_multiplier(content_id)
    
    if not active_boosts:
        return {
            "boost_active": False,
            "boost_percentage": 0,
            "boost_multiplier": 1.0,
            "awards": []
        }
    
    total_boost = sum(award.boost_percentage for award in active_boosts)
    
    return {
        "boost_active": True,
        "boost_percentage": min(total_boost, 10.0),
        "boost_multiplier": multiplier,
        "awards": [
            {
                "award_name": award.award_name,
                "boost_percentage": award.boost_percentage,
                "days_remaining": (award.boost_end_date - datetime.now(award.boost_end_date.tzinfo)).days if award.boost_end_date else 0,
                "boost_end_date": award.boost_end_date
            }
            for award in active_boosts
        ]
    }

@router.get("/types")
async def get_award_types():
    """Get all award types and their descriptions"""
    return {
        "film_trophies": [
            {
                "type": "the_phil_award",
                "name": "The Phil Award",
                "tier": "trophy",
                "category": "film",
                "rank": 1,
                "description": "Highest Film Honor - Depth, dignity, timeless performance",
                "dedication": "Dedicated to the legacy of James Avery (1945–2013)",
                "design": "Matte black base with rising gold column",
                "icon": "🏆"
            },
            {
                "type": "the_gold_screen",
                "name": "The Gold Screen",
                "tier": "trophy",
                "category": "film",
                "rank": 2,
                "description": "Second-highest Film Honor - Visual storytelling & cinematic impact",
                "design": "Polished gold rectangular screen frame",
                "icon": "🏆"
            },
            {
                "type": "the_film_honors",
                "name": "The Film Honors",
                "tier": "trophy",
                "category": "film",
                "rank": 3,
                "description": "Third-highest Film Honor - Craft, consistency, overall excellence",
                "design": "Brushed metal film-strip arc",
                "icon": "🏆"
            }
        ],
        "tv_trophies": [
            {
                "type": "the_gold_broadcast",
                "name": "The Gold Broadcast Award",
                "tier": "trophy",
                "category": "television",
                "rank": 1,
                "description": "Highest Television Honor - Reach & sustained engagement",
                "design": "Gold vertical pillar with signal-wave cutouts",
                "icon": "📺"
            },
            {
                "type": "the_broadcast_awards",
                "name": "The Broadcast Awards",
                "tier": "trophy",
                "category": "television",
                "rank": 2,
                "description": "Second-highest Television Honor - Performance across episodes",
                "design": "Wide base with ascending signal bars",
                "icon": "📺"
            },
            {
                "type": "the_tv_honors",
                "name": "The TV Honors",
                "tier": "trophy",
                "category": "television",
                "rank": 3,
                "description": "Third-highest Television Honor - Strong series execution",
                "design": "Compact geometric tower",
                "icon": "📺"
            }
        ],
        "film_plaques": [
            {
                "type": "motion_picture_awards",
                "name": "Motion Picture Awards",
                "tier": "plaque",
                "category": "film",
                "description": "Category excellence & craft recognition",
                "design": "Matte black backing with brushed metal plate",
                "icon": "🎬"
            },
            {
                "type": "cinema_excellence_awards",
                "name": "Cinema Excellence Awards",
                "tier": "plaque",
                "category": "film",
                "description": "Technical and artistic achievement",
                "design": "Deep charcoal backing with engraved title",
                "icon": "🎬"
            },
            {
                "type": "film_achievement_awards",
                "name": "Film Achievement Awards",
                "tier": "plaque",
                "category": "film",
                "description": "Outstanding filmmaking contributions",
                "design": "Premium plaque with FlixSync seal",
                "icon": "🎬"
            }
        ],
        "tv_plaques": [
            {
                "type": "television_excellence_awards",
                "name": "Television Excellence Awards",
                "tier": "plaque",
                "category": "television",
                "description": "Episode, performance, or production excellence",
                "design": "Matte backing with signal iconography",
                "icon": "📺"
            },
            {
                "type": "broadcast_achievement_awards",
                "name": "Broadcast Achievement Awards",
                "tier": "plaque",
                "category": "television",
                "description": "Recognizes mastery without diluting top trophies",
                "design": "Premium plaque with broadcast grid pattern",
                "icon": "📺"
            }
        ]
    }

@router.post("/admin/update-boosts")
async def update_expired_boosts(db=Depends(get_db)):
    """Update expired boosts (admin/cron job)"""
    engine = get_awards_engine(db)
    count = await engine.update_boost_status()
    return {"message": f"Updated {count} expired boosts"}
