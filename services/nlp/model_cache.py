"""Model caching and loading service for NLP models."""

import logging
from typing import Any, Dict, Optional

from apps.backend.services.nlp.nlp_config import NLPConfig

logger = logging.getLogger(__name__)


class ModelCache:
    """Cache and manage NLP models with lazy loading."""

    def __init__(self, config: NLPConfig) -> None:
        """Initialize model cache.

        Args:
            config: NLP configuration

        Raises:
            ValueError: If configuration is invalid
        """
        self.config = config
        self._models: Dict[str, Any] = {}
        self._predictors: Dict[str, Any] = {}

        logger.info(
            "ModelCache initialized",
            extra={
                "device": config.device,
                "cache_enabled": config.enable_model_cache,
                "cache_dir": config.cache_dir,
            }
        )

    def get_nli_classifier(self) -> Any:
        """Get or load NLI classifier.

        Returns:
            NLI classifier pipeline

        Raises:
            ImportError: If transformers not installed
            RuntimeError: If model loading fails
        """
        if "nli_classifier" in self._models:
            return self._models["nli_classifier"]

        try:
            from transformers import pipeline

            logger.info(
                "Loading NLI classifier",
                extra={"model": self.config.nli_model}
            )

            classifier = pipeline(
                "zero-shot-classification",
                model=self.config.nli_model,
                device=0 if self.config.device == "cuda" else -1
            )

            self._models["nli_classifier"] = classifier
            logger.info("NLI classifier loaded successfully")
            return classifier

        except ImportError as e:
            logger.error("Transformers library not installed", extra={"error": str(e)})
            raise ImportError("transformers library required for NLI") from e
        except Exception as e:
            logger.error("Failed to load NLI classifier", extra={"error": str(e)})
            raise RuntimeError(f"Failed to load NLI classifier: {e}") from e

    def get_ner_pipeline(self) -> Any:
        """Get or load NER pipeline.

        Returns:
            NER pipeline

        Raises:
            ImportError: If transformers not installed
            RuntimeError: If model loading fails
        """
        if "ner_pipeline" in self._models:
            return self._models["ner_pipeline"]

        try:
            from transformers import pipeline

            logger.info(
                "Loading NER pipeline",
                extra={"model": self.config.ner_model}
            )

            ner_pipeline = pipeline(
                "ner",
                model=self.config.ner_model,
                device=0 if self.config.device == "cuda" else -1,
                aggregation_strategy="simple"
            )

            self._models["ner_pipeline"] = ner_pipeline
            logger.info("NER pipeline loaded successfully")
            return ner_pipeline

        except ImportError as e:
            logger.error("Transformers library not installed", extra={"error": str(e)})
            raise ImportError("transformers library required for NER") from e
        except Exception as e:
            logger.error("Failed to load NER pipeline", extra={"error": str(e)})
            raise RuntimeError(f"Failed to load NER pipeline: {e}") from e

    def get_srl_predictor(self) -> Any:
        """Get or load SRL predictor (using spaCy).

        Returns:
            spaCy model with transformer support

        Raises:
            ImportError: If spacy not installed
            RuntimeError: If model loading fails
        """
        if "srl_predictor" in self._predictors:
            return self._predictors["srl_predictor"]

        try:
            import spacy

            logger.info("Loading spaCy model for SRL")

            # Try to load en_core_web_trf, fall back to en_core_web_sm
            try:
                nlp = spacy.load("en_core_web_trf")
            except OSError:
                logger.warning("en_core_web_trf not found, using en_core_web_sm")
                nlp = spacy.load("en_core_web_sm")

            self._predictors["srl_predictor"] = nlp
            logger.info("spaCy model loaded successfully")
            return nlp

        except ImportError as e:
            logger.error("spaCy library not installed", extra={"error": str(e)})
            raise ImportError("spacy library required for SRL") from e
        except Exception as e:
            logger.error("Failed to load spaCy model", extra={"error": str(e)})
            raise RuntimeError(f"Failed to load spaCy model: {e}") from e

    def get_coref_predictor(self) -> Any:
        """Get or load coreference predictor (using spaCy).

        Returns:
            spaCy model for coreference resolution

        Raises:
            ImportError: If spacy not installed
            RuntimeError: If model loading fails
        """
        if "coref_predictor" in self._predictors:
            return self._predictors["coref_predictor"]

        try:
            import spacy

            logger.info("Loading spaCy model for coreference resolution")

            # Use the same model as SRL
            try:
                nlp = spacy.load("en_core_web_trf")
            except OSError:
                logger.warning("en_core_web_trf not found, using en_core_web_sm")
                nlp = spacy.load("en_core_web_sm")

            self._predictors["coref_predictor"] = nlp
            logger.info("spaCy coreference model loaded successfully")
            return nlp

        except ImportError as e:
            logger.error("spaCy library not installed", extra={"error": str(e)})
            raise ImportError("spacy library required for coreference") from e
        except Exception as e:
            logger.error("Failed to load spaCy coreference model", extra={"error": str(e)})
            raise RuntimeError(f"Failed to load spaCy coreference model: {e}") from e

    def get_semantic_parser(self) -> Any:
        """Get or load semantic parser.

        Returns:
            Semantic parser model

        Raises:
            ImportError: If transformers not installed
            RuntimeError: If model loading fails
        """
        if "semantic_parser" in self._models:
            return self._models["semantic_parser"]

        try:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

            logger.info(
                "Loading semantic parser",
                extra={"model": self.config.semantic_parser_model}
            )

            tokenizer = AutoTokenizer.from_pretrained(
                self.config.semantic_parser_model
            )
            model = AutoModelForSeq2SeqLM.from_pretrained(
                self.config.semantic_parser_model
            )

            if self.config.device == "cuda":
                model = model.cuda()

            self._models["semantic_parser"] = {
                "tokenizer": tokenizer,
                "model": model
            }

            logger.info("Semantic parser loaded successfully")
            return self._models["semantic_parser"]

        except ImportError as e:
            logger.error("Transformers library not installed", extra={"error": str(e)})
            raise ImportError("transformers library required for semantic parsing") from e
        except Exception as e:
            logger.error("Failed to load semantic parser", extra={"error": str(e)})
            raise RuntimeError(f"Failed to load semantic parser: {e}") from e

    def clear_cache(self) -> None:
        """Clear all cached models."""
        logger.info("Clearing model cache")
        self._models.clear()
        self._predictors.clear()

    def get_cache_stats(self) -> Dict[str, int]:
        """Get cache statistics.

        Returns:
            Dictionary with cache statistics
        """
        return {
            "cached_models": len(self._models),
            "cached_predictors": len(self._predictors),
            "total_cached": len(self._models) + len(self._predictors)
        }
