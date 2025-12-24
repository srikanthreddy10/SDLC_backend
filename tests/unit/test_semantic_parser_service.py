"""Unit tests for Semantic Parser service."""

import pytest

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig
from apps.backend.services.nlp.semantic_parser_service import SemanticParserService


@pytest.fixture
def nlp_config() -> NLPConfig:
    """Create NLP config for testing."""
    return NLPConfig(device="cpu")


@pytest.fixture
def model_cache(nlp_config: NLPConfig) -> ModelCache:
    """Create model cache for testing."""
    return ModelCache(nlp_config)


@pytest.fixture
def parser_service(model_cache: ModelCache, nlp_config: NLPConfig) -> SemanticParserService:
    """Create Semantic Parser service for testing."""
    return SemanticParserService(model_cache, nlp_config)


@pytest.mark.asyncio
async def test_parse_to_logical_form(parser_service: SemanticParserService) -> None:
    """Test parsing to logical form."""
    requirement = "The user can create a feature."

    result = await parser_service.parse_to_logical_form(requirement)

    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.asyncio
async def test_parse_to_logical_form_empty_requirement(parser_service: SemanticParserService) -> None:
    """Test parsing to logical form with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await parser_service.parse_to_logical_form("")


@pytest.mark.asyncio
async def test_parse_to_logical_form_complex_requirement(parser_service: SemanticParserService) -> None:
    """Test parsing to logical form with complex requirement."""
    requirement = "The user can create a feature if they have the required permissions."

    result = await parser_service.parse_to_logical_form(requirement)

    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.asyncio
async def test_extract_predicates(parser_service: SemanticParserService) -> None:
    """Test predicate extraction."""
    requirement = "The user can create a feature."

    result = await parser_service.extract_predicates(requirement)

    assert isinstance(result, list)
    # Result structure depends on model output


@pytest.mark.asyncio
async def test_extract_predicates_empty_requirement(parser_service: SemanticParserService) -> None:
    """Test predicate extraction with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await parser_service.extract_predicates("")


@pytest.mark.asyncio
async def test_extract_predicates_multiple_verbs(parser_service: SemanticParserService) -> None:
    """Test predicate extraction with multiple verbs."""
    requirement = "The user can create and edit features."

    result = await parser_service.extract_predicates(requirement)

    assert isinstance(result, list)
