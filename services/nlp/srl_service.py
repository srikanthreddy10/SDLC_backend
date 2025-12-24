"""Semantic Role Labeling service for extracting requirement structure."""

import logging
from typing import Any, Dict, List, Optional

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig

logger = logging.getLogger(__name__)


class SRLService:
    """Service for Semantic Role Labeling and action structure extraction."""

    def __init__(self, model_cache: ModelCache, config: NLPConfig) -> None:
        """Initialize SRL service.

        Args:
            model_cache: Model cache instance
            config: NLP configuration
        """
        self.model_cache = model_cache
        self.config = config
        self.predictor = model_cache.get_srl_predictor()

    async def extract_semantic_roles(self, requirement: str) -> List[Dict[str, Any]]:
        """Extract semantic roles from requirement using spaCy.

        Args:
            requirement: Requirement text to analyze

        Returns:
            List of semantic role structures

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If SRL prediction fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Extracting semantic roles",
                extra={"requirement_length": len(requirement)}
            )

            # Process with spaCy
            doc = self.predictor(requirement)

            roles = []
            verb_idx = 0

            for token in doc:
                if token.pos_ == "VERB":
                    try:
                        role_structure = self._extract_role_structure(
                            doc, verb_idx, requirement
                        )
                        if role_structure:
                            roles.append(role_structure)
                        verb_idx += 1

                    except Exception as e:
                        logger.warning(
                            "Error extracting role structure",
                            extra={"error": str(e), "verb_index": verb_idx}
                        )
                        verb_idx += 1
                        continue

            logger.info(
                "Semantic role extraction complete",
                extra={"roles_found": len(roles)}
            )

            return roles

        except Exception as e:
            logger.error("Failed to extract semantic roles", extra={"error": str(e)})
            raise RuntimeError(f"Failed to extract semantic roles: {e}") from e

    async def extract_action_structure(self, requirement: str) -> Dict[str, Any]:
        """Extract action structure (agent, action, patient, etc.).

        Args:
            requirement: Requirement text to analyze

        Returns:
            Dictionary with action structure

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If extraction fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Extracting action structure",
                extra={"requirement_length": len(requirement)}
            )

            # Extract semantic roles
            roles = await self.extract_semantic_roles(requirement)

            # Aggregate action structures
            action_structures = []

            for role in roles:
                action_structure = {
                    "verb": role.get("verb"),
                    "agent": role.get("agent"),
                    "action": role.get("action"),
                    "patient": role.get("patient"),
                    "instrument": role.get("instrument"),
                    "location": role.get("location"),
                    "temporal": role.get("temporal"),
                    "beneficiary": role.get("beneficiary"),
                    "purpose": role.get("purpose")
                }
                action_structures.append(action_structure)

            result = {
                "requirement": requirement,
                "action_count": len(action_structures),
                "actions": action_structures,
                "primary_action": action_structures[0] if action_structures else None
            }

            logger.info(
                "Action structure extraction complete",
                extra={"action_count": len(action_structures)}
            )

            return result

        except Exception as e:
            logger.error("Failed to extract action structure", extra={"error": str(e)})
            raise RuntimeError(f"Failed to extract action structure: {e}") from e

    def _extract_role_structure(
        self, doc: Any, verb_idx: int, requirement: str
    ) -> Dict[str, Any]:
        """Extract role structure for a specific verb using spaCy.

        Args:
            doc: spaCy Doc object
            verb_idx: Index of verb
            requirement: Original requirement text

        Returns:
            Dictionary with role structure
        """
        # Extract verbs and their dependencies
        verbs = [token for token in doc if token.pos_ == "VERB"]

        if verb_idx >= len(verbs):
            return {}

        verb = verbs[verb_idx]

        # Extract subject (agent)
        agent = None
        for child in verb.children:
            if child.dep_ in ("nsubj", "nsubjpass"):
                agent = child.text
                break

        # Extract object (patient)
        patient = None
        for child in verb.children:
            if child.dep_ in ("dobj", "attr"):
                patient = child.text
                break

        # Extract other roles from dependencies
        location = None
        temporal = None
        for child in verb.children:
            if child.dep_ == "prep":
                if child.text.lower() in ("in", "at", "on"):
                    location = " ".join([t.text for t in child.subtree])
                elif child.text.lower() in ("before", "after", "during"):
                    temporal = " ".join([t.text for t in child.subtree])

        return {
            "verb": verb.text,
            "verb_index": verb_idx,
            "agent": agent,
            "action": verb.text,
            "patient": patient,
            "instrument": None,
            "location": location,
            "temporal": temporal,
            "beneficiary": None,
            "purpose": None,
            "all_roles": {
                "agent": agent,
                "patient": patient,
                "location": location,
                "temporal": temporal
            }
        }

    def _extract_roles_from_tags(
        self, tags: List[str], words: List[str]
    ) -> Dict[str, str]:
        """Extract roles from BIO tags.

        Args:
            tags: BIO tags
            words: Words

        Returns:
            Dictionary mapping role types to text
        """
        roles = {}
        current_role = None
        current_text = []

        for tag, word in zip(tags, words):
            if tag == "O":
                # Outside any role
                if current_role and current_text:
                    roles[current_role] = " ".join(current_text)
                current_role = None
                current_text = []
            else:
                # Inside a role
                prefix, role_type = tag.split("-", 1) if "-" in tag else ("B", tag)

                if prefix == "B" or role_type != current_role:
                    # Start new role
                    if current_role and current_text:
                        roles[current_role] = " ".join(current_text)
                    current_role = role_type
                    current_text = [word]
                else:
                    # Continue current role
                    current_text.append(word)

        # Handle last role
        if current_role and current_text:
            roles[current_role] = " ".join(current_text)

        return roles
