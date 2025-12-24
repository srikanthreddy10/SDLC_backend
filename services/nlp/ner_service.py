"""Named Entity Recognition service for extracting domain entities."""

import logging
from typing import Any, Dict, List

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig

logger = logging.getLogger(__name__)


class NERService:
    """Service for Named Entity Recognition and domain entity extraction."""

    def __init__(self, model_cache: ModelCache, config: NLPConfig) -> None:
        """Initialize NER service.

        Args:
            model_cache: Model cache instance
            config: NLP configuration
        """
        self.model_cache = model_cache
        self.config = config
        self.ner_pipeline = model_cache.get_ner_pipeline()

    async def extract_entities(self, requirement: str) -> Dict[str, List[str]]:
        """Extract domain-specific entities from requirement.

        Args:
            requirement: Requirement text to analyze

        Returns:
            Dictionary with entity types and values

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If NER prediction fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Extracting entities",
                extra={"requirement_length": len(requirement)}
            )

            # Run NER pipeline
            entities_raw = self.ner_pipeline(requirement)

            # Classify entities
            entities = self._classify_entities(entities_raw)

            logger.info(
                "Entity extraction complete",
                extra={
                    "total_entities": sum(len(v) for v in entities.values()),
                    "entity_types": list(entities.keys())
                }
            )

            return entities

        except Exception as e:
            logger.error("Failed to extract entities", extra={"error": str(e)})
            raise RuntimeError(f"Failed to extract entities: {e}") from e

    async def extract_domain_concepts(
        self, requirement: str, domain: str
    ) -> Dict[str, Any]:
        """Extract domain-specific concepts from requirement.

        Args:
            requirement: Requirement text to analyze
            domain: Domain context (e.g., 'auth', 'payment')

        Returns:
            Dictionary with domain concepts

        Raises:
            ValueError: If requirement or domain is empty
            RuntimeError: If extraction fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        if not domain or not domain.strip():
            raise ValueError("Domain cannot be empty")

        try:
            logger.info(
                "Extracting domain concepts",
                extra={"requirement_length": len(requirement), "domain": domain}
            )

            # Extract entities
            entities = await self.extract_entities(requirement)

            # Extract domain-specific concepts
            domain_concepts = self._extract_domain_specific_concepts(
                requirement, domain, entities
            )

            result = {
                "domain": domain,
                "requirement": requirement,
                "entities": entities,
                "domain_concepts": domain_concepts,
                "concept_count": len(domain_concepts)
            }

            logger.info(
                "Domain concept extraction complete",
                extra={"concept_count": len(domain_concepts)}
            )

            return result

        except Exception as e:
            logger.error("Failed to extract domain concepts", extra={"error": str(e)})
            raise RuntimeError(f"Failed to extract domain concepts: {e}") from e

    def _classify_entities(self, entities_raw: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Classify entities by type.

        Args:
            entities_raw: Raw entities from NER pipeline

        Returns:
            Dictionary mapping entity types to values
        """
        classified = {
            "systems": [],
            "users": [],
            "actions": [],
            "data": [],
            "constraints": [],
            "other": []
        }

        for entity in entities_raw:
            try:
                entity_type = entity.get("entity_group", "O")
                entity_value = entity.get("word", "").strip()
                confidence = entity.get("score", 0.0)

                # Filter by confidence threshold
                if confidence < self.config.ner_confidence_threshold:
                    continue

                if not entity_value:
                    continue

                # Classify entity
                if entity_type in ["ORG", "SYSTEM"]:
                    classified["systems"].append(entity_value)
                elif entity_type in ["PERSON", "USER"]:
                    classified["users"].append(entity_value)
                elif entity_type == "ACTION":
                    classified["actions"].append(entity_value)
                elif entity_type == "DATA":
                    classified["data"].append(entity_value)
                elif entity_type == "CONSTRAINT":
                    classified["constraints"].append(entity_value)
                else:
                    classified["other"].append(entity_value)

            except Exception as e:
                logger.warning(
                    "Error classifying entity",
                    extra={"error": str(e), "entity": entity}
                )
                continue

        # Remove duplicates and sort
        for key in classified:
            classified[key] = sorted(list(set(classified[key])))

        return classified

    def _extract_domain_specific_concepts(
        self, requirement: str, domain: str, entities: Dict[str, List[str]]
    ) -> List[Dict[str, Any]]:
        """Extract domain-specific concepts.

        Args:
            requirement: Requirement text
            domain: Domain context
            entities: Extracted entities

        Returns:
            List of domain concepts
        """
        concepts = []

        # Domain-specific patterns
        domain_patterns = {
            "auth": {
                "keywords": ["login", "logout", "authenticate", "authorize", "permission", "role"],
                "entities": ["users", "systems"]
            },
            "payment": {
                "keywords": ["payment", "transaction", "charge", "refund", "invoice", "billing"],
                "entities": ["data", "systems"]
            },
            "reporting": {
                "keywords": ["report", "dashboard", "analytics", "metrics", "export", "filter"],
                "entities": ["data", "systems"]
            },
            "notification": {
                "keywords": ["notify", "alert", "email", "sms", "push", "message"],
                "entities": ["users", "systems"]
            }
        }

        # Get domain patterns
        patterns = domain_patterns.get(domain.lower(), {})
        keywords = patterns.get("keywords", [])
        relevant_entity_types = patterns.get("entities", [])

        # Find keyword matches
        requirement_lower = requirement.lower()
        for keyword in keywords:
            if keyword in requirement_lower:
                concepts.append({
                    "type": "keyword",
                    "value": keyword,
                    "domain": domain
                })

        # Find relevant entities
        for entity_type in relevant_entity_types:
            for entity_value in entities.get(entity_type, []):
                concepts.append({
                    "type": "entity",
                    "value": entity_value,
                    "entity_type": entity_type,
                    "domain": domain
                })

        return concepts
