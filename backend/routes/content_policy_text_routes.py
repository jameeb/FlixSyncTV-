"""
Content Policy Text Routes
Returns the actual policy text users must accept
"""

from fastapi import APIRouter
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/content-policy", tags=["Content Policy"])


@router.get("/policy-text")
async def get_content_policy_text():
    """
    Get the full content policy that users must accept before making content public
    
    This policy is shown when creators want to make their content public
    """
    return {
        "version": "1.0.0",
        "effective_date": "2025-01-01",
        "policy_title": "CreativeSync Content Policy",
        "policy": {
            "introduction": """
Welcome to CreativeSync! Our platform is built on creativity, respect, and legal compliance.
Before making your content public, please review and accept our content policy.
            """,
            
            "sections": [
                {
                    "title": "1. Prohibited Content",
                    "content": """
The following types of content are strictly prohibited:
• Illegal content or content promoting illegal activities
• Content that infringes on intellectual property rights
• Hate speech, harassment, or discriminatory content
• Explicit sexual content (unless properly age-gated)
• Violence, gore, or content promoting self-harm
• Misleading information or scams
• Spam or excessive promotional content
                    """
                },
                {
                    "title": "2. Copyright & Licensing",
                    "content": """
You must own or have proper licensing for all content you upload:
• Only upload content you created or have rights to use
• Provide proper attribution when required
• Respect DMCA and copyright laws
• Music, images, and video clips must be properly licensed
                    """
                },
                {
                    "title": "3. Content Moderation",
                    "content": """
All public content goes through our moderation process:
• AI-powered initial screening using S.A.C.A.R.R. framework
• Human review for flagged content
• Content remains private until approved
• Violations may result in content removal or account suspension
                    """
                },
                {
                    "title": "4. Age-Appropriate Content",
                    "content": """
Content must be properly categorized:
• Mark adult content appropriately
• Age restrictions will be enforced
• Family-friendly content is encouraged
                    """
                },
                {
                    "title": "5. Community Standards",
                    "content": """
Help us maintain a positive community:
• Be respectful to other creators and viewers
• Provide accurate descriptions and titles
• Report violations you encounter
• Engage constructively with feedback
                    """
                },
                {
                    "title": "6. Your Responsibilities",
                    "content": """
As a creator, you are responsible for:
• Ensuring your content complies with all applicable laws
• Maintaining appropriate licensing documentation
• Responding to copyright claims
• Keeping content appropriate for your intended audience
                    """
                },
                {
                    "title": "7. Consequences of Violations",
                    "content": """
Policy violations may result in:
• Content removal or demonetization
• Account warnings or strikes
• Temporary or permanent account suspension
• Legal action in severe cases
                    """
                },
                {
                    "title": "8. Your Rights",
                    "content": """
You retain ownership of your content:
• You own the copyright to your original work
• You can delete your content at any time
• You can appeal moderation decisions
• You control your content's visibility settings
                    """
                }
            ],
            
            "acceptance": """
By clicking "I Accept", you confirm that:
1. You have read and understood this content policy
2. Your content complies with all sections above
3. You accept responsibility for your content
4. You understand content will be moderated before going public
5. Your content will remain on your private page until approved
            """,
            
            "contact": {
                "email": "policy@creativesync.com",
                "help_center": "https://creativesync.com/help/content-policy"
            }
        }
    }


@router.get("/policy-summary")
async def get_policy_summary():
    """
    Get a brief summary of the content policy
    Shown as a quick reference before full policy
    """
    return {
        "summary": "Content Policy Quick Summary",
        "key_points": [
            "✓ Only upload content you own or have rights to use",
            "✓ No illegal, hateful, or harmful content",
            "✓ Respect copyright and provide proper licensing",
            "✓ Mark adult content appropriately",
            "✓ Content reviewed before going public",
            "✓ Content stays on your private page until approved",
            "✓ Violations may result in removal or suspension"
        ],
        "workflow": {
            "step_1": "Upload your content (starts in private mode)",
            "step_2": "Review and accept content policy",
            "step_3": "Request public visibility",
            "step_4": "Content stays on your private page",
            "step_5": "Moderation review (AI + human)",
            "step_6": "Content approved and made public"
        }
    }
