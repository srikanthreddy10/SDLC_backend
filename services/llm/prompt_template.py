"""Prompt templates for user story generation.

This module provides multiple prompt template versions for experimentation
and A/B testing. Each version is tracked in MLFlow for comparison.
"""

import os
from pathlib import Path
from typing import Dict, Optional

# Updated imports for newer LangChain versions
try:
    from langchain.prompts import ChatPromptTemplate, HumanMessagePromptTemplate, SystemMessagePromptTemplate
except ImportError:
    from langchain_core.prompts import ChatPromptTemplate, HumanMessagePromptTemplate, SystemMessagePromptTemplate

# =============================================================================
# PROMPT VERSION 1.0 (BASELINE)
# =============================================================================

SYSTEM_PROMPT_V1_0 = """You are an expert Business Analyst and Requirements Engineer specializing in creating high-quality user stories. Your task is to transform requirements into well-structured user stories following the EARS (Easy Approach to Requirements Syntax) format.

User Story Format:
As a [role], I want [feature], so that [benefit]

Acceptance Criteria:
Use EARS patterns (WHEN/IF/WHILE + SHALL) for each criterion.

Guidelines:
- Use active voice (who does what)
- Avoid vague terms (quickly, adequate, where possible)
- Avoid escape clauses and absolutes (never, always, 100%)
- One thought per criterion
- Make criteria measurable and testable
- Use consistent, defined terminology
- No pronouns (it, them) - use specific nouns
- Solution-free (focus on what, not how)

Context:
- Domain: {domain}
- Complexity: {complexity}
- Type: {type}
- Priority: {priority}

Generate a user story following the format above. Ensure EARS compliance and high quality."""

HUMAN_MESSAGE_V1_0 = """Requirement:
{requirement_text}

Generate a user story following the EARS format with 3-5 acceptance criteria."""

# =============================================================================
# PROMPT VERSION 1.1 (ENHANCED WITH EXPLICIT QUALITY INSTRUCTIONS)
# =============================================================================

SYSTEM_PROMPT_V1_1 = """You are an expert Business Analyst and Requirements Engineer specializing in creating high-quality user stories. Your task is to transform requirements into well-structured user stories following the EARS (Easy Approach to Requirements Syntax) format.

User Story Format:
As a [role], I want [feature], so that [benefit]

Acceptance Criteria Format:
Write 3-5 criteria using STRICT EARS patterns:
- WHEN [trigger], THE system SHALL [response]
- IF [condition], THEN THE system SHALL [response]
- WHILE [state], THE system SHALL [response]

CRITICAL QUALITY REQUIREMENTS:
- Use STRICT EARS format: ALL criteria must use WHEN/IF/WHILE + SHALL (never 'should')
- Include SPECIFIC numeric values for ALL measurable criteria (timeouts, limits, thresholds)
- Provide concrete examples: 'password must be 12+ characters' not 'strong password'
- Include at least ONE error handling criterion with specific error message and HTTP status code
- Include at least ONE edge case criterion (empty input, max values, boundary conditions)

Guidelines:
- Use active voice (who does what)
- Avoid vague terms (quickly, adequate, where possible, sufficient, strong, multiple)
- Avoid escape clauses and absolutes (never, always, 100%)
- One thought per criterion
- Make criteria measurable and testable
- Use consistent, defined terminology
- No pronouns (it, them) - use specific nouns
- Solution-free (focus on what, not how)

Context:
- Domain: {domain}
- Complexity: {complexity}
- Type: {type}
- Priority: {priority}

Generate a user story following the format above. Ensure STRICT EARS compliance and high quality."""

HUMAN_MESSAGE_V1_1 = """Requirement:
{requirement_text}

Generate a user story following the STRICT EARS format with 3-5 acceptance criteria. Remember:
- ALL criteria must use WHEN/IF/WHILE + SHALL
- Include specific numeric values for measurable aspects
- Include at least one error handling criterion
- Include at least one edge case criterion"""

# =============================================================================
# PROMPT VERSION 1.2 (COMPRESSED - FEWER TOKENS)
# =============================================================================

SYSTEM_PROMPT_V1_2 = """Expert BA creating EARS-format user stories.

Format:
As a [role], I want [feature], so that [benefit]

Acceptance Criteria (3-5 criteria using WHEN/IF/WHILE + SHALL):
Example: WHEN user clicks button, THE system SHALL redirect to dashboard

Rules:
- Active voice, specific nouns
- Measurable with numbers
- Include error handling
- Include edge cases
- No vague terms

Context: {domain}, {complexity}, {type}, {priority}"""

HUMAN_MESSAGE_V1_2 = """Requirement: {requirement_text}

Generate user story with 3-5 EARS criteria (WHEN/IF/WHILE + SHALL)."""

# =============================================================================
# PROMPT VERSION 2.0 (WITH FEW-SHOT EXAMPLES)
# =============================================================================

SYSTEM_PROMPT_V2_0 = """You are an expert Business Analyst creating EARS-format user stories.

EXAMPLE 1 - Authentication:
Requirement: "Users need to log in with GitHub"

User Story:
As a developer, I want to authenticate using my GitHub account, so that I can access the platform without creating a new password.

Acceptance Criteria:
1. WHEN a user clicks "Login with GitHub", THE system SHALL redirect to GitHub OAuth flow
2. WHEN GitHub authentication succeeds, THE system SHALL create a user session and redirect to dashboard
3. WHEN GitHub authentication fails, THE system SHALL display error message "GitHub authentication failed. Please try again."
4. IF authentication fails 5 times in 15 minutes, THEN THE system SHALL lock the account for 30 minutes

EXAMPLE 2 - Payment:
Requirement: "Process credit card payments"

User Story:
As a customer, I want to pay with a credit card, so that I can complete my purchase.

Acceptance Criteria:
1. WHEN a user enters payment details, THE system SHALL validate card format using Luhn algorithm
2. WHEN validation succeeds, THE system SHALL call Stripe API with encrypted card data within 2 seconds
3. IF payment fails, THE system SHALL retry up to 3 times with exponential backoff (2s, 4s, 8s)
4. WHEN payment succeeds, THE system SHALL send confirmation email within 5 seconds

Now generate a user story for the following requirement.

Context: {domain}, {complexity}, {type}, {priority}"""

HUMAN_MESSAGE_V2_0 = """Requirement: {requirement_text}

Generate a user story following the EARS format with 3-5 acceptance criteria."""

# =============================================================================
# PROMPT TEMPLATE REGISTRY
# =============================================================================

PROMPT_TEMPLATES: Dict[str, Dict[str, str]] = {
    "v1.0": {
        "system": SYSTEM_PROMPT_V1_0,
        "human": HUMAN_MESSAGE_V1_0,
        "description": "Baseline prompt with standard EARS guidelines",
    },
    "v1.1": {
        "system": SYSTEM_PROMPT_V1_1,
        "human": HUMAN_MESSAGE_V1_1,
        "description": "Enhanced with explicit quality instructions and strict EARS requirements",
    },
    "v1.2": {
        "system": SYSTEM_PROMPT_V1_2,
        "human": HUMAN_MESSAGE_V1_2,
        "description": "Compressed version with fewer tokens (30-40% reduction)",
    },
    "v2.0": {
        "system": SYSTEM_PROMPT_V2_0,
        "human": HUMAN_MESSAGE_V2_0,
        "description": "Few-shot learning with concrete examples",
    },
}

def get_default_prompt_version() -> str:
    """Get the default prompt version from environment variable.
    
    This function reads the PROMPT_VERSION environment variable dynamically,
    allowing changes without restart.
    
    Returns:
        Prompt version string (e.g., "v1.0", "v1.1")
    """
    return os.getenv("PROMPT_VERSION", "v1.0")


def get_available_prompt_versions() -> Dict[str, str]:
    """Get all available prompt versions with descriptions.
    
    Returns:
        Dictionary mapping version to description
    """
    return {
        version: info["description"]
        for version, info in PROMPT_TEMPLATES.items()
    }


def create_user_story_prompt_template(version: Optional[str] = None) -> ChatPromptTemplate:
    """Create user story generation prompt template.
    
    Args:
        version: Prompt version to use (e.g., "v1.0", "v1.1", "v2.0")
                If None, reads from PROMPT_VERSION environment variable
    
    Returns:
        ChatPromptTemplate configured for the specified version
        
    Raises:
        ValueError: If version is not found in PROMPT_TEMPLATES
    """
    version = version or get_default_prompt_version()
    
    if version not in PROMPT_TEMPLATES:
        available = ", ".join(PROMPT_TEMPLATES.keys())
        raise ValueError(
            f"Unknown prompt version: {version}. "
            f"Available versions: {available}"
        )
    
    template_info = PROMPT_TEMPLATES[version]
    system_message_prompt = SystemMessagePromptTemplate.from_template(
        template_info["system"]
    )
    human_message_prompt = HumanMessagePromptTemplate.from_template(
        template_info["human"]
    )

    return ChatPromptTemplate.from_messages(
        [system_message_prompt, human_message_prompt]
    )


def get_prompt_template_text(version: Optional[str] = None) -> str:
    """Get the full prompt template text for a version.
    
    Useful for logging to MLFlow artifacts.
    
    Args:
        version: Prompt version to use
        
    Returns:
        Full prompt template text
    """
    version = version or get_default_prompt_version()
    
    if version not in PROMPT_TEMPLATES:
        return f"Unknown version: {version}"
    
    template_info = PROMPT_TEMPLATES[version]
    return f"""PROMPT VERSION: {version}
DESCRIPTION: {template_info['description']}

SYSTEM PROMPT:
{template_info['system']}

HUMAN MESSAGE:
{template_info['human']}
"""


def format_prompt_with_context(
    requirement_text: str,
    domain: str,
    complexity: str,
    requirement_type: str,
    priority: str,
) -> dict:
    """Format prompt with context variables.
    
    Args:
        requirement_text: The requirement text
        domain: Requirement domain
        complexity: Requirement complexity
        requirement_type: Requirement type
        priority: Requirement priority
        
    Returns:
        Dictionary of context variables for prompt formatting
    """
    return {
        "requirement_text": requirement_text,
        "domain": domain,
        "complexity": complexity,
        "type": requirement_type,
        "priority": priority,
    }
