"""
Reality Show Maker - AI-Powered Reality TV Simulation
Engines: Neighborly, OASIS, AgentSociety, GenSim
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import logging
import random as _random_module  # kept for type compatibility
from secrets import SystemRandom
random = SystemRandom()  # cryptographically secure drop-in for mock data RNG
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/reality-show", tags=["Reality Show Maker"])

EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')

# ==================== DATA MODELS ====================

class ContestantProfile(BaseModel):
    id: str
    name: str
    age: int
    occupation: str
    personality_traits: List[str]
    backstory: str
    strategy: str
    strengths: List[str]
    weaknesses: List[str]
    relationships: Dict[str, str] = {}  # contestant_id -> relationship_type
    stats: Dict[str, float] = {}  # influence, trust, threat_level, likability

class Environment(BaseModel):
    name: str
    type: str  # house, island, compound, mansion
    locations: List[Dict[str, Any]]
    rules: List[str]
    schedule: Dict[str, str]

class Interaction(BaseModel):
    episode: int
    participants: List[str]
    location: str
    type: str  # conversation, argument, alliance, betrayal, romance
    summary: str
    dialogue: List[Dict[str, str]]
    relationship_changes: Dict[str, Dict[str, float]]
    drama_score: float

class EpisodeState(BaseModel):
    episode_number: int
    contestants: List[ContestantProfile]
    interactions: List[Interaction]
    rankings: List[Dict[str, Any]]
    eliminated: Optional[str] = None
    cliffhanger: str = ""

# ==================== NEIGHBORLY ENGINE ====================
# Character Foundation - Creates contestants

class NeighborlyRequest(BaseModel):
    show_name: str
    show_type: str = "competition"  # competition, dating, survival, social_experiment
    num_contestants: int = 12
    age_range: tuple = (21, 45)
    include_archetypes: List[str] = []  # villain, hero, underdog, strategist, wildcard

@router.post("/neighborly/generate-cast")
async def generate_cast(request: NeighborlyRequest):
    """
    NEIGHBORLY ENGINE - Generate contestant profiles with relationships
    Used ONCE at the start to create the cast
    """
    try:
        system_prompt = """You are a reality TV casting director and character designer.
Create detailed, compelling contestant profiles that will generate drama and entertainment.
Each contestant should have clear personality traits, a backstory that creates sympathy or conflict,
and a strategy that defines how they'll play the game.
Include a mix of archetypes: heroes, villains, underdogs, strategists, wildcards, and romantics."""

        prompt = f"""Create {request.num_contestants} contestants for a reality show called "{request.show_name}".
Show type: {request.show_type}
Age range: {request.age_range[0]}-{request.age_range[1]}
{"Include these archetypes: " + ", ".join(request.include_archetypes) if request.include_archetypes else ""}

For each contestant, provide:
1. Name (creative, memorable)
2. Age
3. Occupation (interesting, diverse)
4. 3-4 personality traits
5. Backstory (2-3 sentences, emotionally engaging)
6. Game strategy (how they plan to win)
7. Strengths (2-3)
8. Weaknesses (2-3)
9. Archetype (hero, villain, underdog, strategist, wildcard, romantic, wildcard)

Also define initial relationships between contestants:
- 2-3 pairs who will be allies
- 2-3 pairs who will be rivals/enemies
- 1-2 potential romantic connections
- 1 wildcard relationship (unexpected alliance or rivalry)

Format as JSON with 'contestants' array and 'initial_relationships' array."""

        response = await call_llm(prompt, system_prompt)
        
        # Parse response and create contestant objects
        contestants = parse_contestants_response(response, request.num_contestants)
        
        return {
            "success": True,
            "show_name": request.show_name,
            "show_type": request.show_type,
            "contestants": contestants,
            "cast_size": len(contestants)
        }
        
    except Exception as e:
        logger.error(f"Neighborly generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== AGENTSOCIETY ENGINE ====================
# Environment Rules - Defines settings and constraints

class AgentSocietyRequest(BaseModel):
    show_name: str
    environment_type: str = "luxury_mansion"  # luxury_mansion, tropical_island, urban_loft, wilderness_camp
    contestant_count: int = 12
    include_twists: bool = True

@router.post("/agentsociety/create-environment")
async def create_environment(request: AgentSocietyRequest):
    """
    AGENTSOCIETY ENGINE - Create environment rules and structure
    Used AS CONTEXT for interactions
    """
    try:
        system_prompt = """You are a reality TV production designer.
Create detailed environment rules that will maximize drama and strategic gameplay.
Include locations that force interactions, private spaces for scheming, and public areas for confrontations."""

        prompt = f"""Design the environment for "{request.show_name}" with {request.contestant_count} contestants.
Environment type: {request.environment_type}

Create:
1. LOCATIONS (8-10 distinct areas)
   - Name, description, capacity
   - What interactions happen here
   - Privacy level (public, semi-private, private)

2. HOUSE RULES
   - Daily schedule (wake up, meals, challenges, eliminations)
   - Sleeping arrangements (shared rooms = forced proximity)
   - Off-limits areas and times
   - Communication restrictions

3. SOCIAL ZONES
   - Where alliances form (private areas)
   - Where confrontations happen (public areas)
   - Where romances bloom
   - Where strategy is discussed

{"4. TWISTS & SURPRISES" if request.include_twists else ""}
{"   - Secret rooms, hidden advantages" if request.include_twists else ""}
{"   - Schedule disruptions" if request.include_twists else ""}
{"   - Power shifts" if request.include_twists else ""}

Format as JSON with 'environment' object containing 'locations', 'rules', 'schedule', and 'social_zones'."""

        response = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "show_name": request.show_name,
            "environment": parse_environment_response(response, request.environment_type)
        }
        
    except Exception as e:
        logger.error(f"AgentSociety generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== OASIS ENGINE ====================
# Social Drama Engine - Runs interactions and drama

class OASISRequest(BaseModel):
    show_name: str
    episode_number: int
    contestants: List[Dict[str, Any]]
    environment: Dict[str, Any]
    previous_events: List[str] = []
    num_interactions: int = 5
    drama_level: str = "high"  # low, medium, high, explosive

@router.post("/oasis/run-interactions")
async def run_interactions(request: OASISRequest):
    """
    OASIS ENGINE - Social Drama Engine
    Used EVERY episode to generate interactions and drama
    """
    try:
        system_prompt = """You are a reality TV drama writer and social dynamics expert.
Create realistic, entertaining interactions between contestants.
Include:
- Natural dialogue that reveals character
- Strategic gameplay moments
- Emotional confrontations
- Alliance building and breaking
- Romantic tension where appropriate
- Confessional-style inner thoughts

Write like a reality TV editor would cut scenes - dramatic, punchy, entertaining."""

        # Build context from previous events
        context = ""
        if request.previous_events:
            context = f"\n\nPrevious events to reference:\n" + "\n".join(request.previous_events[-10:])

        contestant_summaries = "\n".join([
            f"- {c['name']}: {c.get('personality_traits', ['unknown'])[0] if c.get('personality_traits') else 'unknown'}, {c.get('strategy', 'playing it safe')}"
            for c in request.contestants
        ])

        prompt = f"""Generate {request.num_interactions} dramatic interactions for Episode {request.episode_number} of "{request.show_name}".

CONTESTANTS:
{contestant_summaries}

DRAMA LEVEL: {request.drama_level}
{context}

For each interaction, provide:
1. PARTICIPANTS (2-4 contestants)
2. LOCATION (from the house)
3. TYPE (conversation, argument, alliance, betrayal, romance, scheming, confrontation)
4. SETUP (what triggers this scene)
5. DIALOGUE (4-8 exchanges, natural reality TV style)
6. CONFESSIONALS (1-2 contestants giving private reactions)
7. OUTCOME (what changed - relationships, power dynamics)
8. DRAMA SCORE (1-10)

Include at least:
- 1 major confrontation or argument
- 1 secret alliance moment
- 1 emotional/vulnerable moment
- 1 strategic gameplay scene
{"- 1 romantic or flirtatious interaction" if request.drama_level in ["high", "explosive"] else ""}

Format as JSON with 'interactions' array."""

        response = await call_llm(prompt, system_prompt)
        
        interactions = parse_interactions_response(response)
        
        # Calculate relationship changes
        relationship_updates = calculate_relationship_changes(interactions, request.contestants)
        
        return {
            "success": True,
            "episode": request.episode_number,
            "interactions": interactions,
            "relationship_updates": relationship_updates,
            "drama_summary": generate_drama_summary(interactions)
        }
        
    except Exception as e:
        logger.error(f"OASIS generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== GENSIM ENGINE ====================
# Scale & Elimination Logic - Rankings and voting

class GenSimRequest(BaseModel):
    show_name: str
    episode_number: int
    contestants: List[Dict[str, Any]]
    interactions: List[Dict[str, Any]]
    elimination_type: str = "vote"  # vote, challenge, producer_choice, audience
    safe_contestants: List[str] = []  # IDs of contestants with immunity

@router.post("/gensim/calculate-standings")
async def calculate_standings(request: GenSimRequest):
    """
    GENSIM ENGINE - Calculate rankings and elimination
    Used for math, not dialogue
    """
    try:
        # Calculate stats for each contestant
        standings = []
        
        for contestant in request.contestants:
            c_id = contestant.get('id', contestant.get('name'))
            
            # Base stats
            influence = contestant.get('stats', {}).get('influence', 50)
            likability = contestant.get('stats', {}).get('likability', 50)
            threat_level = contestant.get('stats', {}).get('threat_level', 50)
            alliances = contestant.get('stats', {}).get('alliances', 0)
            enemies = contestant.get('stats', {}).get('enemies', 0)
            
            # Adjust based on interactions
            for interaction in request.interactions:
                participants = interaction.get('participants', [])
                if c_id in participants or contestant.get('name') in participants:
                    drama_score = interaction.get('drama_score', 5)
                    interaction_type = interaction.get('type', 'conversation')
                    
                    if interaction_type in ['argument', 'confrontation']:
                        threat_level += drama_score * 2
                        likability -= drama_score
                    elif interaction_type in ['alliance', 'scheming']:
                        influence += drama_score
                        alliances += 1
                    elif interaction_type == 'betrayal':
                        threat_level += drama_score * 3
                        enemies += 2
                        likability -= drama_score * 2
                    elif interaction_type in ['romance', 'emotional']:
                        likability += drama_score
            
            # Calculate survival score
            survival_score = (
                likability * 0.35 +
                influence * 0.25 +
                (100 - threat_level) * 0.25 +
                (alliances * 10 - enemies * 15) * 0.15
            )
            
            # Randomness factor (reality TV is unpredictable)
            survival_score += random.uniform(-10, 10)
            
            # Immunity check
            is_safe = c_id in request.safe_contestants or contestant.get('name') in request.safe_contestants
            
            standings.append({
                "id": c_id,
                "name": contestant.get('name'),
                "influence": min(100, max(0, influence)),
                "likability": min(100, max(0, likability)),
                "threat_level": min(100, max(0, threat_level)),
                "alliances": alliances,
                "enemies": enemies,
                "survival_score": round(survival_score, 2),
                "is_safe": is_safe,
                "rank": 0
            })
        
        # Sort by survival score
        standings.sort(key=lambda x: x['survival_score'], reverse=True)
        
        # Assign ranks
        for i, s in enumerate(standings):
            s['rank'] = i + 1
        
        # Determine elimination candidates (bottom 3 who aren't safe)
        elimination_candidates = [
            s for s in standings 
            if not s['is_safe']
        ][-3:]
        
        # The eliminated contestant (lowest survival score not safe)
        eliminated = None
        if elimination_candidates:
            eliminated = elimination_candidates[-1]
        
        return {
            "success": True,
            "episode": request.episode_number,
            "standings": standings,
            "elimination_candidates": elimination_candidates,
            "eliminated": eliminated,
            "elimination_type": request.elimination_type
        }
        
    except Exception as e:
        logger.error(f"GenSim calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== STORY OUTPUT ====================
# Turn logs into episode recap

class StoryOutputRequest(BaseModel):
    show_name: str
    episode_number: int
    interactions: List[Dict[str, Any]]
    eliminated: Optional[Dict[str, Any]]
    standings: List[Dict[str, Any]]
    style: str = "dramatic"  # dramatic, comedic, documentary

@router.post("/story/generate-episode")
async def generate_episode(request: StoryOutputRequest):
    """
    Generate episode recap, confessionals, and cliffhanger
    """
    try:
        system_prompt = f"""You are a reality TV editor creating an episode recap.
Style: {request.style}
Write compelling, binge-worthy content that makes viewers want to see the next episode."""

        interaction_summaries = "\n".join([
            f"- {i.get('type', 'scene')}: {i.get('summary', 'interaction between contestants')}"
            for i in request.interactions
        ])
        
        eliminated_text = ""
        if request.eliminated:
            eliminated_text = f"\nELIMINATED: {request.eliminated.get('name')} (survival score: {request.eliminated.get('survival_score')})"

        prompt = f"""Create an episode recap for Episode {request.episode_number} of "{request.show_name}".

KEY EVENTS:
{interaction_summaries}
{eliminated_text}

CURRENT STANDINGS (top 5):
{chr(10).join([f"{s['rank']}. {s['name']} (score: {s['survival_score']})" for s in request.standings[:5]])}

Generate:
1. EPISODE TITLE (catchy, dramatic)
2. COLD OPEN (30-second hook that starts mid-drama)
3. EPISODE SUMMARY (3-4 paragraphs, narrative style)
4. KEY CONFESSIONALS (3-4 contestant quotes about the episode)
5. ELIMINATION MOMENT (if applicable - dramatic description)
6. NEXT EPISODE TEASER (cliffhanger that hooks viewers)
7. EPISODE HASHTAGS (3-4 social media hashtags)

Format as JSON."""

        response = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "episode_number": request.episode_number,
            "episode_content": parse_episode_response(response)
        }
        
    except Exception as e:
        logger.error(f"Story generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== FULL EPISODE WORKFLOW ====================

class FullEpisodeRequest(BaseModel):
    show_name: str
    show_type: str = "competition"
    episode_number: int
    contestants: List[Dict[str, Any]]
    environment: Dict[str, Any]
    previous_events: List[str] = []
    drama_level: str = "high"
    elimination_type: str = "vote"
    safe_contestants: List[str] = []

@router.post("/run-episode")
async def run_full_episode(request: FullEpisodeRequest):
    """
    Run a complete episode workflow:
    1. OASIS - Generate interactions
    2. GenSim - Calculate standings
    3. Story - Generate episode content
    """
    try:
        # Step 1: OASIS - Run interactions
        oasis_result = await run_interactions(OASISRequest(
            show_name=request.show_name,
            episode_number=request.episode_number,
            contestants=request.contestants,
            environment=request.environment,
            previous_events=request.previous_events,
            num_interactions=5,
            drama_level=request.drama_level
        ))
        
        # Step 2: GenSim - Calculate standings
        gensim_result = await calculate_standings(GenSimRequest(
            show_name=request.show_name,
            episode_number=request.episode_number,
            contestants=request.contestants,
            interactions=oasis_result['interactions'],
            elimination_type=request.elimination_type,
            safe_contestants=request.safe_contestants
        ))
        
        # Step 3: Story - Generate episode
        story_result = await generate_episode(StoryOutputRequest(
            show_name=request.show_name,
            episode_number=request.episode_number,
            interactions=oasis_result['interactions'],
            eliminated=gensim_result.get('eliminated'),
            standings=gensim_result['standings'],
            style="dramatic"
        ))
        
        return {
            "success": True,
            "episode_number": request.episode_number,
            "interactions": oasis_result['interactions'],
            "relationship_updates": oasis_result.get('relationship_updates', {}),
            "standings": gensim_result['standings'],
            "eliminated": gensim_result.get('eliminated'),
            "episode_content": story_result.get('episode_content', {}),
            "next_episode_setup": {
                "remaining_contestants": [
                    c for c in request.contestants 
                    if c.get('id') != gensim_result.get('eliminated', {}).get('id')
                ],
                "carry_forward_events": oasis_result.get('drama_summary', [])
            }
        }
        
    except Exception as e:
        logger.error(f"Full episode failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== HELPER FUNCTIONS ====================

async def call_llm(prompt: str, system_prompt: str = None) -> str:
    """Call LLM using Emergent Integration"""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        session_id = str(uuid.uuid4())
        system_msg = system_prompt or "You are a helpful assistant."
        
        chat_client = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=session_id,
            system_message=system_msg
        ).with_model("openai", "gpt-4o")
        
        user_message = UserMessage(text=prompt)
        response = await chat_client.send_message(user_message)
        
        return response
    except Exception as e:
        logger.error(f"LLM call failed: {str(e)}")
        raise


def parse_contestants_response(response: str, count: int) -> List[Dict]:
    """Parse LLM response into contestant profiles"""
    import json
    import re
    
    try:
        # Try to extract JSON
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            data = json.loads(json_match.group())
            if 'contestants' in data:
                return data['contestants'][:count]
    except:
        pass
    
    # Fallback: generate basic contestants
    archetypes = ["Hero", "Villain", "Underdog", "Strategist", "Wildcard", "Romantic"]
    contestants = []
    
    for i in range(count):
        contestants.append({
            "id": str(uuid.uuid4())[:8],
            "name": f"Contestant {i+1}",
            "age": random.randint(22, 40),
            "occupation": random.choice(["Model", "Entrepreneur", "Fitness Coach", "Artist", "Chef", "Nurse"]),
            "personality_traits": random.sample(["Competitive", "Charming", "Strategic", "Emotional", "Bold", "Sneaky"], 3),
            "backstory": "A driven individual looking to prove themselves.",
            "strategy": "Play smart, make allies, win challenges.",
            "strengths": ["Social skills", "Competition"],
            "weaknesses": ["Temper", "Trust issues"],
            "archetype": archetypes[i % len(archetypes)],
            "stats": {
                "influence": 50,
                "likability": 50,
                "threat_level": 50,
                "alliances": 0,
                "enemies": 0
            }
        })
    
    return contestants


def parse_environment_response(response: str, env_type: str) -> Dict:
    """Parse LLM response into environment structure"""
    import json
    import re
    
    try:
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            data = json.loads(json_match.group())
            if 'environment' in data:
                return data['environment']
            return data
    except:
        pass
    
    # Fallback environment
    return {
        "name": env_type.replace("_", " ").title(),
        "type": env_type,
        "locations": [
            {"name": "Living Room", "privacy": "public", "capacity": 12},
            {"name": "Kitchen", "privacy": "semi-private", "capacity": 6},
            {"name": "Bedroom 1", "privacy": "private", "capacity": 4},
            {"name": "Bedroom 2", "privacy": "private", "capacity": 4},
            {"name": "Pool Area", "privacy": "public", "capacity": 10},
            {"name": "Confessional Booth", "privacy": "private", "capacity": 1},
            {"name": "Game Room", "privacy": "semi-private", "capacity": 6},
            {"name": "Garden", "privacy": "semi-private", "capacity": 4}
        ],
        "rules": [
            "No outside communication",
            "Must attend all group events",
            "Elimination ceremonies are mandatory",
            "No physical altercations"
        ],
        "schedule": {
            "7:00 AM": "Wake up call",
            "8:00 AM": "Breakfast",
            "10:00 AM": "Challenge",
            "1:00 PM": "Lunch",
            "3:00 PM": "Free time",
            "7:00 PM": "Dinner",
            "9:00 PM": "Elimination ceremony (elimination days)",
            "11:00 PM": "Lights out"
        }
    }


def parse_interactions_response(response: str) -> List[Dict]:
    """Parse LLM response into interactions"""
    import json
    import re
    
    try:
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            data = json.loads(json_match.group())
            if 'interactions' in data:
                return data['interactions']
    except:
        pass
    
    # Return raw response as single interaction
    return [{
        "participants": ["Unknown"],
        "location": "Living Room",
        "type": "conversation",
        "summary": response[:500] if response else "Contestants interact",
        "dialogue": [],
        "drama_score": 5
    }]


def calculate_relationship_changes(interactions: List[Dict], contestants: List[Dict]) -> Dict:
    """Calculate how relationships changed based on interactions"""
    changes = {}
    
    for interaction in interactions:
        participants = interaction.get('participants', [])
        interaction_type = interaction.get('type', 'conversation')
        drama_score = interaction.get('drama_score', 5)
        
        if len(participants) >= 2:
            for i, p1 in enumerate(participants):
                for p2 in participants[i+1:]:
                    key = f"{p1}_{p2}"
                    
                    if key not in changes:
                        changes[key] = {"trust": 0, "hostility": 0, "romance": 0}
                    
                    if interaction_type in ['alliance', 'emotional']:
                        changes[key]['trust'] += drama_score
                    elif interaction_type in ['argument', 'confrontation', 'betrayal']:
                        changes[key]['hostility'] += drama_score
                        changes[key]['trust'] -= drama_score
                    elif interaction_type == 'romance':
                        changes[key]['romance'] += drama_score
                        changes[key]['trust'] += drama_score / 2
    
    return changes


def generate_drama_summary(interactions: List[Dict]) -> List[str]:
    """Generate summary of dramatic events"""
    summaries = []
    
    for interaction in interactions:
        if interaction.get('drama_score', 0) >= 7:
            summaries.append(
                f"{interaction.get('type', 'Event').title()}: {interaction.get('summary', 'Major drama occurred')}"
            )
    
    return summaries


def parse_episode_response(response: str) -> Dict:
    """Parse LLM response into episode content"""
    import json
    import re
    
    try:
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            return json.loads(json_match.group())
    except:
        pass
    
    return {
        "title": "Episode",
        "cold_open": "",
        "summary": response[:1000] if response else "",
        "confessionals": [],
        "elimination_moment": "",
        "next_episode_teaser": "Who will survive the next elimination?",
        "hashtags": ["#RealityTV", "#Drama", "#Elimination"]
    }
