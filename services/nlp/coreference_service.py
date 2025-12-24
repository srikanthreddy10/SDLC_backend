"""Coreference Resolution service for pronoun and reference resolution."""

import logging
import re
from typing import Any, Dict, List

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig

logger = logging.getLogger(__name__)


class CoreferenceService:
    """Service for Coreference Resolution and pronoun handling."""

    def __init__(self, model_cache: ModelCache, config: NLPConfig) -> None:
        """Initialize Coreference service.

        Args:
            model_cache: Model cache instance
            config: NLP configuration
        """
        self.model_cache = model_cache
        self.config = config
        self.coref_predictor = model_cache.get_coref_predictor()

    async def resolve_coreferences(self, requirement: str) -> Dict[str, Any]:
        """Resolve coreferences in requirement text using spaCy.

        Args:
            requirement: Requirement text to analyze

        Returns:
            Dictionary mapping pronouns to their antecedents

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If coreference resolution fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Resolving coreferences",
                extra={"requirement_length": len(requirement)}
            )

            # Process with spaCy
            doc = self.coref_predictor(requirement)

            # Extract coreferences
            coreferences = self._extract_coreferences(doc, requirement)

            logger.info(
                "Coreference resolution complete",
                extra={"coreferences_found": len(coreferences.get('coreferences', {}))}
            )

            return coreferences

        except Exception as e:
            logger.error("Failed to resolve coreferences", extra={"error": str(e)})
            raise RuntimeError(f"Failed to resolve coreferences: {e}") from e

    async def replace_pronouns(self, requirement: str) -> str:
        """Replace pronouns with their antecedents.

        Args:
            requirement: Requirement text to analyze

        Returns:
            Requirement text with pronouns replaced

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If replacement fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Replacing pronouns",
                extra={"requirement_length": len(requirement)}
            )

            # Resolve coreferences
            coreferences = await self.resolve_coreferences(requirement)

            # Replace pronouns
            replaced_text = requirement
            replacements = coreferences.get("replacements", [])

            for replacement in replacements:
                pronoun = replacement.get("pronoun")
                antecedent = replacement.get("antecedent")

                if pronoun and antecedent:
                    # Replace with word boundaries to avoid partial matches
                    pattern = r"\b" + re.escape(pronoun) + r"\b"
                    replaced_text = re.sub(
                        pattern,
                        antecedent,
                        replaced_text,
                        count=1,
                        flags=re.IGNORECASE
                    )

            logger.info(
                "Pronoun replacement complete",
                extra={"replacements_made": len(replacements)}
            )

            return replaced_text

        except Exception as e:
            logger.error("Failed to replace pronouns", extra={"error": str(e)})
            raise RuntimeError(f"Failed to replace pronouns: {e}") from e

    def _extract_coreferences(
        self, doc: Any, requirement: str
    ) -> Dict[str, Any]:
        """Extract coreferences from spaCy doc.

        Args:
            doc: spaCy Doc object
            requirement: Original requirement text

        Returns:
            Dictionary with coreferences and replacements
        """
        coreferences = {}
        replacements = []

        try:
            # Extract pronouns and their likely antecedents
            pronouns = [token for token in doc if token.pos_ == "PRON"]

            for pronoun in pronouns:
                # Find antecedent by looking at previous noun phrases
                antecedent = None

                # Look for noun phrases before the pronoun
                for token in doc:
                    if token.i < pronoun.i and token.pos_ in ("NOUN", "PROPN"):
                        # Check if this noun is a good antecedent
                        if token.dep_ in ("nsubj", "nsubjpass", "obj"):
                            antecedent = token.text

                if antecedent and pronoun.text.lower() != antecedent.lower():
                    coreferences[pronoun.text] = antecedent

                    if self._is_pronoun(pronoun.text):
                        replacements.append({
                            "pronoun": pronoun.text,
                            "antecedent": antecedent,
                            "cluster_id": len(replacements)
                        })

        except Exception as e:
            logger.warning(
                "Error extracting coreferences",
                extra={"error": str(e)}
            )

        return {
            "coreferences": coreferences,
            "replacements": replacements,
            "cluster_count": len(coreferences),
            "coreference_count": len(coreferences)
        }



    def _is_pronoun(self, text: str) -> bool:
        """Check if text is a pronoun.

        Args:
            text: Text to check

        Returns:
            True if text is a pronoun
        """
        pronouns = {
            "he", "she", "it", "they", "them", "their", "theirs",
            "him", "her", "his", "hers", "its",
            "we", "us", "our", "ours",
            "i", "me", "my", "mine",
            "you", "your", "yours",
            "this", "that", "these", "those",
            "who", "whom", "whose", "which", "what"
        }

        return text.lower() in pronouns
