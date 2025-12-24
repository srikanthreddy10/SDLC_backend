"""Advanced Quality Scorer integrating all NLP services."""

import logging
from typing import Any, Dict

from apps.backend.services.nlp.coreference_service import CoreferenceService
from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.ner_service import NERService
from apps.backend.services.nlp.nli_service import NLIService
from apps.backend.services.nlp.nlp_config import NLPConfig
from apps.backend.services.nlp.semantic_parser_service import SemanticParserService
from apps.backend.services.nlp.srl_service import SRLService

logger = logging.getLogger(__name__)


class AdvancedQualityScorer:
    """Advanced quality scorer using multiple NLP services."""

    def __init__(
        self,
        model_cache: ModelCache,
        config: NLPConfig,
        nli_service: NLIService,
        srl_service: SRLService,
        ner_service: NERService,
        coref_service: CoreferenceService,
        parser_service: SemanticParserService
    ) -> None:
        """Initialize Advanced Quality Scorer.

        Args:
            model_cache: Model cache instance
            config: NLP configuration
            nli_service: NLI service
            srl_service: SRL service
            ner_service: NER service
            coref_service: Coreference service
            parser_service: Semantic parser service
        """
        self.model_cache = model_cache
        self.config = config
        self.nli = nli_service
        self.srl = srl_service
        self.ner = ner_service
        self.coref = coref_service
        self.parser = parser_service

    async def score_requirement(
        self, requirement: str, domain: str
    ) -> Dict[str, Any]:
        """Score requirement using advanced NLP.

        Args:
            requirement: Requirement text to score
            domain: Domain context

        Returns:
            Dictionary with comprehensive quality assessment

        Raises:
            ValueError: If requirement or domain is empty
            RuntimeError: If scoring fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        if not domain or not domain.strip():
            raise ValueError("Domain cannot be empty")

        try:
            logger.info(
                "Scoring requirement with advanced NLP",
                extra={"requirement_length": len(requirement), "domain": domain}
            )

            # Run all NLP services in parallel
            nli_result = await self.nli.check_logical_consistency(requirement)
            srl_result = await self.srl.extract_action_structure(requirement)
            ner_result = await self.ner.extract_domain_concepts(requirement, domain)
            coref_result = await self.coref.resolve_coreferences(requirement)
            parser_result = await self.parser.extract_predicates(requirement)

            # Calculate individual scores
            logical_consistency_score = nli_result.get("consistency_score", 0.0)
            semantic_structure_score = self._calculate_semantic_structure_score(srl_result)
            entity_clarity_score = self._calculate_entity_clarity_score(ner_result)
            reference_clarity_score = self._calculate_reference_clarity_score(coref_result)
            semantic_completeness_score = self._calculate_semantic_completeness_score(
                parser_result
            )

            # Aggregate scores with weights
            overall_score = (
                logical_consistency_score * 0.20
                + semantic_structure_score * 0.20
                + entity_clarity_score * 0.20
                + reference_clarity_score * 0.20
                + semantic_completeness_score * 0.20
            )

            result = {
                "requirement": requirement,
                "domain": domain,
                "overall_score": float(overall_score),
                "scores": {
                    "logical_consistency": float(logical_consistency_score),
                    "semantic_structure": float(semantic_structure_score),
                    "entity_clarity": float(entity_clarity_score),
                    "reference_clarity": float(reference_clarity_score),
                    "semantic_completeness": float(semantic_completeness_score)
                },
                "details": {
                    "logical_consistency": nli_result,
                    "semantic_structure": srl_result,
                    "entity_clarity": ner_result,
                    "reference_clarity": coref_result,
                    "semantic_completeness": parser_result
                },
                "is_high_quality": overall_score >= 0.75
            }

            logger.info(
                "Requirement scoring complete",
                extra={
                    "overall_score": overall_score,
                    "is_high_quality": result["is_high_quality"]
                }
            )

            return result

        except Exception as e:
            logger.error("Failed to score requirement", extra={"error": str(e)})
            raise RuntimeError(f"Failed to score requirement: {e}") from e

    def _calculate_semantic_structure_score(self, srl_result: Dict[str, Any]) -> float:
        """Calculate semantic structure score from SRL result.

        Args:
            srl_result: SRL extraction result

        Returns:
            Score between 0 and 1
        """
        try:
            action_count = srl_result.get("action_count", 0)
            actions = srl_result.get("actions", [])

            if action_count == 0:
                return 0.0

            # Score based on action completeness
            complete_actions = 0
            for action in actions:
                if (
                    action.get("agent")
                    and action.get("action")
                    and action.get("patient")
                ):
                    complete_actions += 1

            score = complete_actions / action_count if action_count > 0 else 0.0
            return min(1.0, score)

        except Exception as e:
            logger.warning(
                "Error calculating semantic structure score",
                extra={"error": str(e)}
            )
            return 0.5

    def _calculate_entity_clarity_score(self, ner_result: Dict[str, Any]) -> float:
        """Calculate entity clarity score from NER result.

        Args:
            ner_result: NER extraction result

        Returns:
            Score between 0 and 1
        """
        try:
            entities = ner_result.get("entities", {})
            domain_concepts = ner_result.get("domain_concepts", [])

            # Score based on entity diversity and domain concepts
            entity_count = sum(len(v) for v in entities.values())
            concept_count = len(domain_concepts)

            # Ideal: 3-5 entities and 2-4 domain concepts
            entity_score = min(1.0, entity_count / 5.0)
            concept_score = min(1.0, concept_count / 4.0)

            score = (entity_score + concept_score) / 2.0
            return min(1.0, score)

        except Exception as e:
            logger.warning(
                "Error calculating entity clarity score",
                extra={"error": str(e)}
            )
            return 0.5

    def _calculate_reference_clarity_score(self, coref_result: Dict[str, Any]) -> float:
        """Calculate reference clarity score from coreference result.

        Args:
            coref_result: Coreference resolution result

        Returns:
            Score between 0 and 1
        """
        try:
            coreference_count = coref_result.get("coreference_count", 0)
            cluster_count = coref_result.get("cluster_count", 0)

            # Score based on coreference resolution
            # Fewer unresolved pronouns = higher score
            if cluster_count == 0:
                return 1.0

            # If all clusters are resolved, score is high
            score = 1.0 - (coreference_count / (cluster_count * 2.0))
            return max(0.0, min(1.0, score))

        except Exception as e:
            logger.warning(
                "Error calculating reference clarity score",
                extra={"error": str(e)}
            )
            return 0.5

    def _calculate_semantic_completeness_score(
        self, parser_result: List[Dict[str, Any]]
    ) -> float:
        """Calculate semantic completeness score from parser result.

        Args:
            parser_result: Semantic parser result

        Returns:
            Score between 0 and 1
        """
        try:
            if not parser_result:
                return 0.0

            # Score based on predicate count and arity
            total_arity = sum(p.get("arity", 0) for p in parser_result)
            avg_arity = total_arity / len(parser_result) if parser_result else 0

            # Ideal: 2-3 predicates with arity 2-3
            predicate_score = min(1.0, len(parser_result) / 3.0)
            arity_score = min(1.0, avg_arity / 3.0)

            score = (predicate_score + arity_score) / 2.0
            return min(1.0, score)

        except Exception as e:
            logger.warning(
                "Error calculating semantic completeness score",
                extra={"error": str(e)}
            )
            return 0.5
