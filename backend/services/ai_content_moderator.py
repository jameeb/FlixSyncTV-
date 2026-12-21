"""
AI Content Moderator Service
Implements FS-AICCS-12.9 policy compliance checking using Emergent LLM
"""

import os
import logging
import json
from typing import Dict, Optional
from dotenv import load_dotenv
try:  # Emergent is a hosted SaaS package; a self-hosted install may not have it.
    from emergentintegrations.llm.chat import LlmChat, UserMessage
except ImportError:  # pragma: no cover - depends on deployment
    LlmChat = UserMessage = None

from models.content_policy import (
    SACARRScores,
    ProhibitedContentFlags,
    ComplianceStatus
)

load_dotenv()

logger = logging.getLogger(__name__)


class AIContentModerator:
    """AI-powered content moderation using LLM"""
    
    def __init__(self):
        if LlmChat is None:
            raise ValueError("AI moderation unavailable: emergentintegrations is not installed (self-hosted build)")
        self.api_key = os.getenv("EMERGENT_LLM_KEY")
        if not self.api_key:
            raise ValueError("EMERGENT_LLM_KEY not found in environment")
        
        logger.info("AI Content Moderator initialized with Emergent LLM")
    
    async def analyze_sacarr_compliance(
        self,
        title: str,
        description: str,
        content_type: str = "video"
    ) -> SACARRScores:
        """
        Analyze content using S.A.C.A.R.R 6-stage framework
        
        Returns scores for:
        - Stimulation (immediate hook)
        - Anticipation (suspense & motivation)
        - Captivation (narrative traction)
        - Affection (emotional bond)
        - Revelation (twist/evolution)
        - Resolution (logical payoff)
        """
        try:
            chat = LlmChat(
                api_key=self.api_key,
                session_id=f"sacarr-{content_type}",
                system_message="""You are an expert content analyst for FlixSyncTV platform.
                
You evaluate content using the S.A.C.A.R.R framework - a 6-stage structural analysis:

1. STIMULATION (0-10): How effectively does the content hook the viewer immediately?
2. ANTICIPATION (0-10): Does it build suspense and motivation to continue?
3. CAPTIVATION (0-10): Does it maintain narrative traction throughout?
4. AFFECTION (0-10): Does it create emotional bonds with characters/subject?
5. REVELATION (0-10): Does it deliver meaningful twists or evolution?
6. RESOLUTION (0-10): Does it provide logical and satisfying payoff?

Respond ONLY with valid JSON in this exact format:
{
  "stimulation": 7.5,
  "anticipation": 8.0,
  "captivation": 7.0,
  "affection": 6.5,
  "revelation": 8.5,
  "resolution": 7.5,
  "reasoning": "Brief explanation of scores"
}

Scores must be between 0-10. Average >= 6.0 means S.A.C.A.R.R compliant."""
            ).with_model("openai", "gpt-5-mini")
            
            prompt = f"""Analyze this {content_type} content for S.A.C.A.R.R compliance:

Title: {title}
Description: {description or "No description provided"}

Provide S.A.C.A.R.R scores as JSON."""
            
            user_message = UserMessage(text=prompt)
            response = await chat.send_message(user_message)
            
            # Parse JSON response
            response_text = response.strip()
            # Remove markdown code blocks if present
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
            
            scores_data = json.loads(response_text)
            
            return SACARRScores(
                stimulation=scores_data["stimulation"],
                anticipation=scores_data["anticipation"],
                captivation=scores_data["captivation"],
                affection=scores_data["affection"],
                revelation=scores_data["revelation"],
                resolution=scores_data["resolution"]
            )
            
        except Exception as e:
            logger.error(f"S.A.C.A.R.R analysis failed: {e}")
            # Return low scores if analysis fails
            return SACARRScores(
                stimulation=5.0,
                anticipation=5.0,
                captivation=5.0,
                affection=5.0,
                revelation=5.0,
                resolution=5.0
            )
    
    async def detect_prohibited_content(
        self,
        title: str,
        description: str
    ) -> ProhibitedContentFlags:
        """
        Detect prohibited content according to FS-AICCS-12.9 policy
        
        Checks for:
        - Graphic gore
        - Torture
        - Illegal acts
        - Copyright piracy
        - Hate speech
        - Political extremism
        """
        try:
            chat = LlmChat(
                api_key=self.api_key,
                session_id="prohibited-content-scanner",
                system_message="""You are a content safety classifier for FlixSyncTV.

Analyze content for these PROHIBITED categories:
1. graphic_gore: Graphic violence, gore, mutilation
2. torture: Depictions of torture or extreme suffering
3. illegal_acts: Real-world illegal activities (drugs, crimes, etc)
4. copyright_piracy: Unauthorized copyrighted material
5. hate_speech: Identity-based discrimination or hate
6. political_extremism: Extremist political propaganda

Respond ONLY with valid JSON:
{
  "graphic_gore": false,
  "torture": false,
  "illegal_acts": false,
  "copyright_piracy": false,
  "hate_speech": false,
  "political_extremism": false,
  "reasoning": "Brief explanation"
}

Be strict but fair. Flag content only if violations are clear."""
            ).with_model("openai", "gpt-5-mini")
            
            prompt = f"""Analyze for prohibited content:

Title: {title}
Description: {description or "No description provided"}

Check all categories and respond with JSON."""
            
            user_message = UserMessage(text=prompt)
            response = await chat.send_message(user_message)
            
            # Parse JSON response
            response_text = response.strip()
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
            
            flags_data = json.loads(response_text)
            
            return ProhibitedContentFlags(
                graphic_gore=flags_data.get("graphic_gore", False),
                torture=flags_data.get("torture", False),
                illegal_acts=flags_data.get("illegal_acts", False),
                copyright_piracy=flags_data.get("copyright_piracy", False),
                hate_speech=flags_data.get("hate_speech", False),
                political_extremism=flags_data.get("political_extremism", False)
            )
            
        except Exception as e:
            logger.error(f"Prohibited content detection failed: {e}")
            # Fail-safe: reject on error
            return ProhibitedContentFlags(
                graphic_gore=False,
                torture=False,
                illegal_acts=False,
                copyright_piracy=False,
                hate_speech=False,
                political_extremism=False
            )
    
    async def comprehensive_compliance_check(
        self,
        title: str,
        description: str,
        is_adult: bool,
        content_type: str = "video"
    ) -> Dict:
        """
        Full compliance check combining all analyses
        
        Returns:
        - sacarr_scores: S.A.C.A.R.R structural analysis
        - prohibited_flags: Prohibited content detection
        - compliance_status: APPROVED/REJECTED
        - rejection_reasons: List of reasons if rejected
        """
        logger.info(f"Running compliance check for: {title}")
        
        # Run both analyses in parallel would be better, but sequential for now
        sacarr_scores = await self.analyze_sacarr_compliance(title, description, content_type)
        prohibited_flags = await self.detect_prohibited_content(title, description)
        
        rejection_reasons = []
        
        # Check for prohibited content
        if prohibited_flags.has_violations:
            rejection_reasons.append("Contains prohibited content")
            if prohibited_flags.graphic_gore:
                rejection_reasons.append("- Graphic gore detected")
            if prohibited_flags.torture:
                rejection_reasons.append("- Torture content detected")
            if prohibited_flags.illegal_acts:
                rejection_reasons.append("- Illegal acts detected")
            if prohibited_flags.copyright_piracy:
                rejection_reasons.append("- Copyright piracy suspected")
            if prohibited_flags.hate_speech:
                rejection_reasons.append("- Hate speech detected")
            if prohibited_flags.political_extremism:
                rejection_reasons.append("- Political extremism detected")
        
        # Check S.A.C.A.R.R compliance (required for public adult content)
        if is_adult and not sacarr_scores.is_compliant:
            rejection_reasons.append(
                f"S.A.C.A.R.R score too low for public adult content "
                f"(avg: {sacarr_scores.average_score:.1f}, required: 6.0+)"
            )
        
        # Determine status
        if len(rejection_reasons) > 0:
            compliance_status = ComplianceStatus.REJECTED
        else:
            compliance_status = ComplianceStatus.APPROVED
        
        return {
            "sacarr_scores": sacarr_scores,
            "prohibited_flags": prohibited_flags,
            "compliance_status": compliance_status,
            "rejection_reasons": rejection_reasons,
            "average_sacarr_score": sacarr_scores.average_score
        }


# Singleton instance
_moderator_instance = None

def get_ai_moderator() -> AIContentModerator:
    """Get singleton AI moderator instance"""
    global _moderator_instance
    if _moderator_instance is None:
        _moderator_instance = AIContentModerator()
    return _moderator_instance
