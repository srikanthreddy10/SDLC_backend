"""Semantic Parsing service for converting natural language to logical forms."""

import logging
from typing import Any, Dict, List

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig

logger = logging.getLogger(__name__)


class SemanticParserService:
    """Service for Semantic Parsing and logical form extraction."""

    def __init__(self, model_cache: ModelCache, config: NLPConfig) -> None:
        """Initialize Semantic Parser service.

        Args:
            model_cache: Model cache instance
            config: NLP configuration
        """
        self.model_cache = model_cache
        self.config = config
        self.parser = model_cache.get_semantic_parser()

    async def parse_to_logical_form(self, requirement: str) -> str:
        """Convert requirement to logical form.

        Args:
            requirement: Requirement text to parse

        Returns:
            Logical form representation

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If parsing fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Parsing to logical form",
                extra={"requirement_length": len(requirement)}
            )

            # Get parser components
            parser_components = self.parser
            tokenizer = parser_components.get("tokenizer")
            model = parser_components.get("model")

            if not tokenizer or not model:
                raise RuntimeError("Parser components not initialized")

            # Prepare input
            input_text = f"parse: {requirement}"
            inputs = tokenizer(input_text, return_tensors="pt", max_length=512, truncation=True)

            # Generate logical form
            outputs = model.generate(
                inputs["input_ids"],
                max_length=256,
                num_beams=4,
                early_stopping=True
            )

            # Decode output
            logical_form = tokenizer.decode(outputs[0], skip_special_tokens=True)

            logger.info(
                "Logical form parsing complete",
                extra={"logical_form_length": len(logical_form)}
            )

            return logical_form

        except Exception as e:
            logger.error("Failed to parse to logical form", extra={"error": str(e)})
            raise RuntimeError(f"Failed to parse to logical form: {e}") from e

    async def extract_predicates(self, requirement: str) -> List[Dict[str, Any]]:
        """Extract predicates and arguments from requirement.

        Args:
            requirement: Requirement text to analyze

        Returns:
            List of predicates with arguments

        Raises:
            ValueError: If requirement is empty
            RuntimeError: If extraction fails
        """
        if not requirement or not requirement.strip():
            raise ValueError("Requirement text cannot be empty")

        try:
            logger.info(
                "Extracting predicates",
                extra={"requirement_length": len(requirement)}
            )

            # Parse to logical form
            logical_form = await self.parse_to_logical_form(requirement)

            # Extract predicates from logical form
            predicates = self._extract_predicates_from_logical_form(logical_form)

            logger.info(
                "Predicate extraction complete",
                extra={"predicates_found": len(predicates)}
            )

            return predicates

        except Exception as e:
            logger.error("Failed to extract predicates", extra={"error": str(e)})
            raise RuntimeError(f"Failed to extract predicates: {e}") from e

    def _extract_predicates_from_logical_form(self, logical_form: str) -> List[Dict[str, Any]]:
        """Extract predicates from logical form string.

        Args:
            logical_form: Logical form string

        Returns:
            List of predicates with arguments
        """
        predicates = []

        try:
            # Simple predicate extraction using regex
            import re

            # Pattern: predicate_name(arg1, arg2, ...)
            pattern = r"(\w+)\s*\(\s*([^)]*)\s*\)"
            matches = re.finditer(pattern, logical_form)

            for match in matches:
                predicate_name = match.group(1)
                args_str = match.group(2)

                # Parse arguments
                args = [arg.strip() for arg in args_str.split(",") if arg.strip()]

                predicates.append({
                    "predicate": predicate_name,
                    "arguments": args,
                    "arity": len(args)
                })

        except Exception as e:
            logger.warning(
                "Error extracting predicates from logical form",
                extra={"error": str(e), "logical_form": logical_form}
            )

        return predicates
