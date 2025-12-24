"""User story refinement service with smart comment parsing.

Single Responsibility: Handle user story refinement based on user feedback and comments.
"""

import re
from typing import Dict, List, Tuple
from datetime import datetime

from log_config import get_logger

logger = get_logger(__name__)


class RefinementService:
    """Service for refining user stories based on user feedback.
    
    Responsibilities:
    - Parse user comments to detect refinement intentions
    - Build refinement prompts with parsed instructions
    - Track refinement iterations
    """

    def __init__(self):
        """Initialize refinement service."""
        pass

    def parse_refinement_comment(self, comment: str) -> Dict[str, any]:
        """Parse user comment to detect refinement intentions.
        
        Uses regex patterns to detect:
        - Requests for specifics: "specific", "exact", "numeric", "timeout"
        - Requests for scenarios: "error", "edge case", "failure"
        - Clarification needs: "clarify", "unclear", "vague"
        - Style adjustments: "verbose", "concise", "too short"
        - Examples: "like 30 seconds", "such as X"
        
        Args:
            comment: User's refinement comment
            
        Returns:
            Dictionary with parsed instructions and examples
        """
        comment_lower = comment.lower()
        
        parsed = {
            "add_specifics": False,
            "add_scenarios": False,
            "clarify": False,
            "make_concise": False,
            "add_detail": False,
            "examples": [],
            "detected_patterns": [],
        }
        
        # Detect requests for specifics
        specifics_patterns = [
            r'\b(specific|exact|numeric|timeout|threshold|limit|value)\b',
            r'\b(how (many|much|long))\b',
            r'\b(what (number|value|amount))\b',
        ]
        for pattern in specifics_patterns:
            if re.search(pattern, comment_lower):
                parsed["add_specifics"] = True
                parsed["detected_patterns"].append("add_specifics")
                break
        
        # Detect requests for scenarios
        scenario_patterns = [
            r'\b(error|edge case|failure|exception|invalid)\b',
            r'\b(what (if|happens when))\b',
            r'\b(handle|handling)\b',
        ]
        for pattern in scenario_patterns:
            if re.search(pattern, comment_lower):
                parsed["add_scenarios"] = True
                parsed["detected_patterns"].append("add_scenarios")
                break
        
        # Detect clarification needs
        clarify_patterns = [
            r'\b(clarify|unclear|vague|ambiguous|confusing)\b',
            r'\b(what (do you mean|does this mean))\b',
            r'\b(not (clear|specific) enough)\b',
        ]
        for pattern in clarify_patterns:
            if re.search(pattern, comment_lower):
                parsed["clarify"] = True
                parsed["detected_patterns"].append("clarify")
                break
        
        # Detect style adjustments
        if re.search(r'\b(verbose|wordy|too long|too much)\b', comment_lower):
            parsed["make_concise"] = True
            parsed["detected_patterns"].append("make_concise")
        
        if re.search(r'\b(too short|not enough|more detail|elaborate)\b', comment_lower):
            parsed["add_detail"] = True
            parsed["detected_patterns"].append("add_detail")
        
        # Extract examples from comment
        # Pattern: "like X", "such as X", "e.g. X", "for example X"
        example_patterns = [
            r'like\s+([^,\.]+)',
            r'such as\s+([^,\.]+)',
            r'e\.g\.\s+([^,\.]+)',
            r'for example\s+([^,\.]+)',
            r'example:\s+([^,\.]+)',
        ]
        for pattern in example_patterns:
            matches = re.findall(pattern, comment_lower)
            for match in matches:
                example = match.strip()
                if example and len(example) < 100:  # Reasonable length
                    parsed["examples"].append(example)
        
        logger.info(
            "Comment parsed successfully",
            extra={
                "context": {
                    "detected_patterns": parsed["detected_patterns"],
                    "examples_count": len(parsed["examples"]),
                }
            },
        )
        
        return parsed

    def build_refinement_prompt(
        self,
        original_story: str,
        user_comment: str,
        parsed_instructions: Dict[str, any],
        feedback_scores: Dict[str, int],
        requirement_text: str,
    ) -> str:
        """Build refinement prompt with parsed instructions.
        
        Args:
            original_story: Original user story text
            user_comment: User's refinement comment
            parsed_instructions: Parsed instructions from comment
            feedback_scores: User's feedback scores (1-5 scale)
            requirement_text: Original requirement text
            
        Returns:
            Refinement prompt for LLM
        """
        prompt_parts = []
        
        # System instruction
        prompt_parts.append(
            "You are an expert Business Analyst refining a user story based on specific user feedback. "
            "Your goal is to address the user's concerns while maintaining EARS format compliance."
        )
        
        # Original requirement
        prompt_parts.append(f"\n\nOriginal Requirement:\n{requirement_text}")
        
        # Original story
        prompt_parts.append(f"\n\nOriginal User Story:\n{original_story}")
        
        # User's specific comment
        prompt_parts.append(f"\n\nUser's Feedback Comment:\n{user_comment}")
        
        # Feedback scores context
        avg_score = sum(feedback_scores.values()) / len(feedback_scores)
        prompt_parts.append(
            f"\n\nUser's Ratings (1-5 scale, average: {avg_score:.1f}):\n"
            f"- Clarity: {feedback_scores.get('clarity_score', 0)}/5\n"
            f"- Completeness: {feedback_scores.get('completeness_score', 0)}/5\n"
            f"- Accuracy: {feedback_scores.get('accuracy_score', 0)}/5\n"
            f"- Actionability: {feedback_scores.get('actionability_score', 0)}/5\n"
            f"- Scope: {feedback_scores.get('scope_score', 0)}/5"
        )
        
        # Parsed instructions
        prompt_parts.append("\n\nDetected Refinement Needs:")
        
        if parsed_instructions["add_specifics"]:
            prompt_parts.append(
                "- ADD SPECIFIC VALUES: Include concrete numeric values for timeouts, limits, thresholds. "
                "Example: Change 'fast response' to 'response time < 500ms (p95)'"
            )
        
        if parsed_instructions["add_scenarios"]:
            prompt_parts.append(
                "- ADD ERROR/EDGE CASE SCENARIOS: Include at least one acceptance criterion for error handling "
                "with specific error messages and HTTP status codes. Include edge cases like empty input, "
                "maximum values, boundary conditions."
            )
        
        if parsed_instructions["clarify"]:
            prompt_parts.append(
                "- CLARIFY VAGUE LANGUAGE: Replace vague terms with specific, measurable criteria. "
                "Ensure all acceptance criteria are clear and unambiguous."
            )
        
        if parsed_instructions["make_concise"]:
            prompt_parts.append(
                "- MAKE MORE CONCISE: Remove unnecessary words while preserving all essential information. "
                "Keep acceptance criteria focused and to the point."
            )
        
        if parsed_instructions["add_detail"]:
            prompt_parts.append(
                "- ADD MORE DETAIL: Expand acceptance criteria with more specific details, examples, "
                "and context. Ensure completeness."
            )
        
        # Examples from user comment
        if parsed_instructions["examples"]:
            prompt_parts.append("\n\nUser-Provided Examples to Incorporate:")
            for example in parsed_instructions["examples"]:
                prompt_parts.append(f"- {example}")
        
        # Final instruction
        prompt_parts.append(
            "\n\nRefinement Instructions:\n"
            "1. Address ALL the user's concerns mentioned in their comment\n"
            "2. Maintain strict EARS format (WHEN/IF/WHILE + SHALL)\n"
            "3. Keep the same user story structure (As a..., I want..., so that...)\n"
            "4. Improve the specific dimensions that scored low\n"
            "5. Incorporate any examples the user provided\n"
            "6. Ensure all acceptance criteria are specific, measurable, and testable\n"
            "\nProvide ONLY the refined user story text, no explanations or meta-commentary."
        )
        
        return "\n".join(prompt_parts)

    def calculate_score_improvements(
        self,
        original_scores: Dict[str, float],
        refined_scores: Dict[str, float],
    ) -> List[Dict[str, any]]:
        """Calculate score improvements for each dimension.
        
        Args:
            original_scores: Original quality scores
            refined_scores: Refined quality scores
            
        Returns:
            List of score improvements by dimension
        """
        improvements = []
        
        dimensions = [
            "ears_compliance_score",
            "semantic_coherence_score",
            "specificity_score",
            "completeness_score",
            "overall_quality_score",
        ]
        
        dimension_names = {
            "ears_compliance_score": "EARS Compliance",
            "semantic_coherence_score": "Semantic Coherence",
            "specificity_score": "Specificity",
            "completeness_score": "Completeness",
            "overall_quality_score": "Overall Quality",
        }
        
        for dim in dimensions:
            original = original_scores.get(dim, 0.0)
            refined = refined_scores.get(dim, 0.0)
            delta = refined - original
            
            improvements.append({
                "dimension": dimension_names[dim],
                "original_score": original,
                "refined_score": refined,
                "improvement_delta": delta,
            })
        
        return improvements

    def generate_change_summary(
        self,
        original_story: str,
        refined_story: str,
        parsed_instructions: Dict[str, any],
    ) -> List[Dict[str, str]]:
        """Generate summary of changes made during refinement.
        
        Args:
            original_story: Original user story text
            refined_story: Refined user story text
            parsed_instructions: Parsed instructions from comment
            
        Returns:
            List of change summaries
        """
        changes = []
        
        # Count acceptance criteria
        original_criteria_count = original_story.lower().count("shall")
        refined_criteria_count = refined_story.lower().count("shall")
        
        if refined_criteria_count > original_criteria_count:
            added = refined_criteria_count - original_criteria_count
            changes.append({
                "description": f"Added {added} acceptance {'criterion' if added == 1 else 'criteria'}",
                "category": "completeness",
            })
        
        # Check for specific numeric values
        numeric_pattern = r'\b\d+\s*(ms|seconds?|minutes?|hours?|%|percent)\b'
        original_numerics = len(re.findall(numeric_pattern, original_story, re.IGNORECASE))
        refined_numerics = len(re.findall(numeric_pattern, refined_story, re.IGNORECASE))
        
        if refined_numerics > original_numerics:
            added = refined_numerics - original_numerics
            changes.append({
                "description": f"Specified {added} numeric {'value' if added == 1 else 'values'} (timeouts, limits, etc.)",
                "category": "specificity",
            })
        
        # Check for error handling
        error_keywords = ["error", "fail", "exception", "invalid", "http"]
        original_errors = sum(1 for kw in error_keywords if kw in original_story.lower())
        refined_errors = sum(1 for kw in error_keywords if kw in refined_story.lower())
        
        if refined_errors > original_errors:
            changes.append({
                "description": "Added error handling criteria",
                "category": "error_handling",
            })
        
        # Check for edge cases
        edge_keywords = ["edge case", "empty", "maximum", "minimum", "boundary", "null"]
        original_edges = sum(1 for kw in edge_keywords if kw in original_story.lower())
        refined_edges = sum(1 for kw in edge_keywords if kw in refined_story.lower())
        
        if refined_edges > original_edges:
            changes.append({
                "description": "Added edge case criteria",
                "category": "edge_cases",
            })
        
        # Check for clarifications based on parsed instructions
        if parsed_instructions.get("clarify"):
            changes.append({
                "description": "Clarified vague language and ambiguous terms",
                "category": "clarity",
            })
        
        if parsed_instructions.get("make_concise"):
            original_words = len(original_story.split())
            refined_words = len(refined_story.split())
            if refined_words < original_words:
                reduction = ((original_words - refined_words) / original_words) * 100
                changes.append({
                    "description": f"Made more concise ({reduction:.0f}% word reduction)",
                    "category": "style",
                })
        
        if parsed_instructions.get("add_detail"):
            original_words = len(original_story.split())
            refined_words = len(refined_story.split())
            if refined_words > original_words:
                increase = ((refined_words - original_words) / original_words) * 100
                changes.append({
                    "description": f"Added more detail ({increase:.0f}% more content)",
                    "category": "completeness",
                })
        
        # If no specific changes detected, add generic message
        if not changes:
            changes.append({
                "description": "Refined user story based on feedback",
                "category": "general",
            })
        
        return changes
