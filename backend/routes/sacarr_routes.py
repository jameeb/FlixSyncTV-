"""
S.A.C.A.R.R. AI Storytelling Routes
Powered by CreatorOne's own Script Intelligence node for script generation, scene breakdown,
character development, dialogue suggestions, and plot analysis.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sacarr", tags=["S.A.C.A.R.R. AI Tools"])

# S.A.C.A.R.R. Framework Definition
SACARR_FRAMEWORK = """
S.A.C.A.R.R. STORYTELLING FRAMEWORK:

1. STIMULATION - Create an immediate hook that grabs attention
   - Start with conflict, mystery, or striking visuals
   - Make the audience curious within the first moments

2. ANTICIPATION - Build suspense and forward momentum
   - Create questions that demand answers
   - Establish stakes and consequences

3. CAPTIVATION - Maintain narrative traction
   - Develop compelling characters
   - Escalate tension progressively
   - Reveal new layers and complications

4. AFFECTION - Create emotional bonds
   - Show vulnerability and relatable struggles
   - Build empathy through shared experiences
   - Connect characters to universal themes

5. REVELATION - Deliver satisfying twists
   - Surprise but satisfy expectations
   - Transform characters meaningfully
   - Reframe earlier events with new context

6. RETENTION - Create memorable impact
   - Deliver satisfying resolution
   - Leave lingering emotions
   - Create call-backs to earlier moments
"""

class ScriptGenerationRequest(BaseModel):
    concept: str
    genre: str = "drama"
    format: str = "short"  # short, micro_series, feature
    num_scenes: int = 5
    characters: Optional[List[str]] = None
    tone: str = "dramatic"
    include_sacarr: bool = True

class SceneBreakdownRequest(BaseModel):
    script_text: str
    detail_level: str = "detailed"  # basic, detailed, comprehensive

class DialogueSuggestionRequest(BaseModel):
    scene_context: str
    characters: List[str]
    emotion: str = "neutral"
    subtext: Optional[str] = None
    num_suggestions: int = 3

class CharacterDevelopmentRequest(BaseModel):
    character_name: str
    role: str = "protagonist"  # protagonist, antagonist, supporting
    backstory_prompt: Optional[str] = None
    traits: Optional[List[str]] = None
    arc_type: str = "transformation"  # transformation, growth, fall, redemption

class PlotAnalysisRequest(BaseModel):
    plot_summary: str
    genre: str = "drama"
    analyze_sacarr: bool = True

class SAACARROptimizeRequest(BaseModel):
    content: str
    content_type: str = "script"  # script, story, scene

async def call_llm(prompt: str, system_prompt: str = None) -> str:
    """Write with CreatorOne's own Script Intelligence node (any self-hosted OpenAI-style server; attach it under Nodes or
    set SCRIPT_INTEL_ENDPOINT). The hosted Emergent service this used before is no longer part of the site."""
    from services import motion_engine
    try:
        return await motion_engine.script_intelligence_via_node(
            prompt, system_message=system_prompt or "You are a helpful AI assistant specialized in storytelling and screenwriting.", max_tokens=4000)
    except motion_engine.MotionEngineError as e:
        logger.error(f"Story model unavailable: {e}")
        raise HTTPException(status_code=503, detail=f"The story tools need a language model: {e}")


@router.get("/info")
async def get_sacarr_info():
    """Get information about the S.A.C.A.R.R. framework"""
    return {
        "framework": "S.A.C.A.R.R.",
        "full_name": "Stimulation, Anticipation, Captivation, Affection, Revelation, Retention",
        "description": "6-stage storytelling framework for maximum audience engagement",
        "stages": [
            {"id": "stimulation", "name": "Stimulation", "description": "Immediate hook that grabs attention"},
            {"id": "anticipation", "name": "Anticipation", "description": "Build suspense and motivation"},
            {"id": "captivation", "name": "Captivation", "description": "Maintain narrative traction"},
            {"id": "affection", "name": "Affection", "description": "Create emotional bonds"},
            {"id": "revelation", "name": "Revelation", "description": "Deliver twists and evolution"},
            {"id": "retention", "name": "Retention", "description": "Memorable, lasting impact"}
        ],
        "available_tools": [
            "script_generation",
            "scene_breakdown",
            "dialogue_suggestions",
            "character_development",
            "plot_analysis"
        ]
    }


@router.post("/generate-script")
async def generate_script(request: ScriptGenerationRequest):
    """Generate a script using S.A.C.A.R.R. framework"""
    
    system_prompt = f"""You are a professional screenwriter who specializes in creating engaging scripts.
{SACARR_FRAMEWORK if request.include_sacarr else ''}

Write scripts in proper screenplay format with:
- Scene headings (INT./EXT. LOCATION - TIME)
- Action descriptions
- Character names in CAPS before dialogue
- Dialogue formatting

Genre: {request.genre}
Tone: {request.tone}"""

    characters_text = ""
    if request.characters:
        characters_text = f"\nMain Characters: {', '.join(request.characters)}"
    
    prompt = f"""Write a {request.format} {request.genre} script based on this concept:

{request.concept}
{characters_text}

Requirements:
- Create {request.num_scenes} scenes
- Follow the S.A.C.A.R.R. framework for maximum engagement
- Include compelling dialogue and clear action descriptions
- Make each scene contribute to the overall narrative arc

Provide the complete script in proper screenplay format."""

    try:
        script = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "script": script,
            "metadata": {
                "genre": request.genre,
                "format": request.format,
                "num_scenes": request.num_scenes,
                "framework": "S.A.C.A.R.R."
            }
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/scene-breakdown")
async def breakdown_scene(request: SceneBreakdownRequest):
    """Break down a script into detailed scene analysis"""
    
    system_prompt = f"""You are a script analyst and story consultant.
{SACARR_FRAMEWORK}

Analyze scripts scene by scene, identifying:
- Scene purpose and function
- Character beats and arcs
- Emotional progression
- S.A.C.A.R.R. stage alignment
- Visual and production notes"""

    prompt = f"""Analyze this script and provide a {request.detail_level} scene-by-scene breakdown:

{request.script_text}

For each scene, provide:
1. Scene number and heading
2. Scene purpose (why this scene exists)
3. Character objectives (what each character wants)
4. S.A.C.A.R.R. stage (which framework stage this scene serves)
5. Emotional beat (the feeling this scene should evoke)
6. Key moments to highlight
7. Transition notes (how it connects to next scene)

Format as a structured analysis."""

    try:
        breakdown = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "breakdown": breakdown,
            "detail_level": request.detail_level
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/dialogue-suggestions")
async def suggest_dialogue(request: DialogueSuggestionRequest):
    """Generate dialogue suggestions for a scene"""
    
    system_prompt = """You are a dialogue specialist who crafts authentic, engaging dialogue.
Create dialogue that:
- Sounds natural and character-specific
- Contains subtext and layers
- Advances the story
- Reveals character through speech patterns
- Uses active, dynamic exchanges"""

    subtext_text = ""
    if request.subtext:
        subtext_text = f"\nUnspoken subtext: {request.subtext}"
    
    prompt = f"""Generate {request.num_suggestions} different dialogue options for this scene:

Scene Context: {request.scene_context}
Characters: {', '.join(request.characters)}
Desired Emotion: {request.emotion}{subtext_text}

For each option, provide:
1. The dialogue exchange
2. Brief direction notes for delivery
3. What makes this version work

Make each option distinct in approach while serving the same scene purpose."""

    try:
        suggestions = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "suggestions": suggestions,
            "characters": request.characters,
            "emotion": request.emotion
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/character-development")
async def develop_character(request: CharacterDevelopmentRequest):
    """Generate comprehensive character development"""
    
    system_prompt = f"""You are a character development specialist.
{SACARR_FRAMEWORK}

Create deep, multidimensional characters that:
- Have clear wants and needs (often different)
- Possess flaws that create conflict
- Have a distinctive voice and worldview
- Can carry an emotional arc
- Feel authentic and relatable"""

    traits_text = ""
    if request.traits:
        traits_text = f"\nKey traits to incorporate: {', '.join(request.traits)}"
    
    backstory_text = ""
    if request.backstory_prompt:
        backstory_text = f"\nBackstory direction: {request.backstory_prompt}"
    
    prompt = f"""Develop a comprehensive character profile for:

Character Name: {request.character_name}
Role: {request.role}
Arc Type: {request.arc_type}{traits_text}{backstory_text}

Provide:

1. CORE IDENTITY
   - One-line essence (who they are at their core)
   - Primary want (external goal)
   - Primary need (internal growth needed)
   - Fatal flaw (what holds them back)
   - Ghost (past trauma or defining moment)

2. PSYCHOLOGY
   - Worldview and beliefs
   - Defense mechanisms
   - How they handle conflict
   - What they fear most
   - What they secretly desire

3. VOICE & PRESENCE
   - Speech patterns and vocabulary
   - Physical mannerisms
   - How others perceive them
   - Their tell (when lying/nervous)

4. ARC PROGRESSION
   - Starting point (Act 1 state)
   - Midpoint shift (what changes)
   - Low point (darkest moment)
   - Resolution (end state)

5. RELATIONSHIPS
   - How they relate to other characters
   - Key relationship dynamics
   - Potential conflicts

6. S.A.C.A.R.R. INTEGRATION
   - How they serve Stimulation (hook)
   - How they build Anticipation
   - How they maintain Captivation
   - How they create Affection
   - Their Revelation moment
   - Their Retention impact"""

    try:
        character = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "character_profile": character,
            "character_name": request.character_name,
            "role": request.role,
            "arc_type": request.arc_type
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/plot-analysis")
async def analyze_plot(request: PlotAnalysisRequest):
    """Analyze a plot for strengths and S.A.C.A.R.R. alignment"""
    
    system_prompt = f"""You are a story consultant and plot analyst.
{SACARR_FRAMEWORK}

Analyze stories for:
- Structure and pacing
- Character arcs
- Theme clarity
- Engagement potential
- S.A.C.A.R.R. framework alignment"""

    prompt = f"""Analyze this {request.genre} plot:

{request.plot_summary}

Provide a comprehensive analysis including:

1. STRUCTURE ANALYSIS
   - Three-act breakdown
   - Key turning points
   - Pacing assessment

2. CHARACTER ANALYSIS
   - Protagonist strength
   - Antagonist effectiveness
   - Supporting cast utility

3. THEME ANALYSIS
   - Central theme identification
   - Theme execution
   - Resonance potential

4. S.A.C.A.R.R. SCORE (rate each 1-10):
   - Stimulation: Does it hook immediately?
   - Anticipation: Does it build suspense?
   - Captivation: Does it maintain interest?
   - Affection: Does it create emotional bonds?
   - Revelation: Does it deliver satisfying twists?
   - Retention: Will it be memorable?

5. STRENGTHS
   - What works well
   - Unique elements
   - Emotional high points

6. OPPORTUNITIES
   - Areas for improvement
   - Missing elements
   - Suggestions for enhancement

7. OVERALL ASSESSMENT
   - Overall score (1-10)
   - Commercial potential
   - Audience appeal
   - Recommendations"""

    try:
        analysis = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "analysis": analysis,
            "genre": request.genre,
            "framework_used": "S.A.C.A.R.R." if request.analyze_sacarr else "Standard"
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/optimize")
async def optimize_content(request: SAACARROptimizeRequest):
    """Optimize content for S.A.C.A.R.R. framework"""
    
    system_prompt = f"""You are a storytelling optimization expert.
{SACARR_FRAMEWORK}

Your job is to enhance content to maximize engagement using the S.A.C.A.R.R. framework."""

    prompt = f"""Optimize this {request.content_type} for maximum S.A.C.A.R.R. engagement:

{request.content}

Provide:

1. CURRENT S.A.C.A.R.R. SCORES (1-10 for each stage)

2. SPECIFIC IMPROVEMENTS for each stage:
   - Stimulation enhancements
   - Anticipation builders
   - Captivation maintainers
   - Affection creators
   - Revelation opportunities
   - Retention strengtheners

3. REWRITTEN/ENHANCED VERSION
   - Apply all suggested improvements
   - Maintain the original voice and intent
   - Maximize engagement at each stage

4. FINAL S.A.C.A.R.R. SCORES (projected after improvements)"""

    try:
        optimization = await call_llm(prompt, system_prompt)
        
        return {
            "success": True,
            "optimization": optimization,
            "content_type": request.content_type,
            "framework": "S.A.C.A.R.R."
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}
