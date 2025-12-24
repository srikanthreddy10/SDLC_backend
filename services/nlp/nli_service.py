"""Natural Language Inference service for contradiction detection."""

import logging
from typing import Any, Dict, List

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig

logger = logging.getLogger(__name__)


class NLIService:
    """Service for Natural Language Inference and contradiction detection."""

    def __init__(self, model_cache: ModelCache, config: NLPConfig) -> None:
        """Initialize NLI service.

        Args:
            model_cache: Model cache instance
            config: NLP configuration
        """
        self.model_cache = model_cache
        self.config = config
        self.classifier = model_cache.get_nli_classifier()

    async def detect_contradictions(self, requirement: str) -> List[Dict[str, Any]]:
        """Detect contradictions in requirement text.

        Args:
            requirement: Requirement text to analyze

        Returns:
            List of detected contradictions with confidence scores

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If NLI prediction fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Detecting contradictions",
                extra={"requirement_length": len(requirement)}
            )

            # Split into sentences
            sentences = self._split_sentences(requirement)

            if len(sentences) < 2:
                logger.debug("Requirement has fewer than 2 sentences, no contradictions possible")
                return []

            contradictions = []

            # Check each pair of sentences
            for i, sent1 in enumerate(sentences):
                for j, sent2 in enumerate(sentences[i + 1:], start=i + 1):
                    try:
                        # Use NLI to check relationship
                        result = self.classifier(
                            sent1,
                            [sent2],
                            hypothesis_template="This text: {}",
                            multi_class=True
                        )

                        # Check if contradiction detected
                        labels = result.get("labels", [])
                        scores = result.get("scores", [])

                        if labels and labels[0] == "contradiction":
                            confidence = scores[0] if scores else 0.0

                            if confidence >= self.config.nli_confidence_threshold:
                                contradictions.append({
                                    "sentence1": sent1,
                                    "sentence2": sent2,
                                    "confidence": float(confidence),
                                    "sentence1_index": i,
                                    "sentence2_index": j
                                })

                                logger.debug(
                                    "Contradiction detected",
                                    extra={
                                        "confidence": confidence,
                                        "sentence1_index": i,
                                        "sentence2_index": j
                                    }
                                )

                    except Exception as e:
                        logger.warning(
                            "Error checking sentence pair",
                            extra={"error": str(e), "sentence1_index": i, "sentence2_index": j}
                        )
                        continue

            logger.info(
                "Contradiction detection complete",
                extra={"contradictions_found": len(contradictions)}
            )

            return contradictions

        except Exception as e:
            logger.error("Failed to detect contradictions", extra={"error": str(e)})
            raise RuntimeError(f"Failed to detect contradictions: {e}") from e

    async def check_logical_consistency(self, requirement: str) -> Dict[str, Any]:
        """Check overall logical consistency of requirement.

        Args:
            requirement: Requirement text to analyze

        Returns:
            Dictionary with consistency score and details

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If consistency check fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Checking logical consistency",
                extra={"requirement_length": len(requirement)}
            )

            # Detect contradictions
            contradictions = await self.detect_contradictions(requirement)

            # Calculate consistency score
            sentences = self._split_sentences(requirement)
            total_pairs = len(sentences) * (len(sentences) - 1) // 2

            if total_pairs == 0:
                consistency_score = 1.0
            else:
                consistency_score = 1.0 - (len(contradictions) / total_pairs)

            result = {
                "is_consistent": consistency_score >= 0.8,
                "consistency_score": float(consistency_score),
                "contradictions_found": len(contradictions),
                "total_sentence_pairs": total_pairs,
                "contradictions": contradictions
            }

            logger.info(
                "Logical consistency check complete",
                extra={
                    "consistency_score": consistency_score,
                    "is_consistent": result["is_consistent"]
                }
            )

            return result

        except Exception as e:
            logger.error("Failed to check logical consistency", extra={"error": str(e)})
            raise RuntimeError(f"Failed to check logical consistency: {e}") from e

    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences.

        Args:
            text: Text to split

        Returns:
            List of sentences
        """
        try:
            import nltk
            from nltk.tokenize import sent_tokenize

            # Download punkt tokenizer if not available
            try:
                nltk.data.find("tokenizers/punkt")
            except LookupError:
                nltk.download("punkt", quiet=True)

            sentences = sent_tokenize(text)
            return [s.strip() for s in sentences if s.strip()]

        except ImportError:
            # Fallback to simple sentence splitting
            logger.debug("NLTK not available, using simple sentence splitting")
            sentences = text.split(".")
            return [s.strip() for s in sentences if s.strip()]
