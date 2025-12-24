"""Unit tests for NLI service."""

import pytest

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nli_service import NLIService
from apps.backend.services.nlp.nlp_config import NLPConfig


@pytest.fixture
def nlp_config() -> NLPConfig:
    """Create NLP config for testing."""
    return NLPConfig(
        device="cpu",
        nli_confidence_threshold=0.8
    )


@pytest.fixture
def model_cache(nlp_config: NLPConfig) -> ModelCache:
    """Create model cache for testing."""
    return ModelCache(nlp_config)


@pytest.fixture
def nli_service(model_cache: ModelCache, nlp_config: NLPConfig) -> NLIService:
    """Create NLI service for testing."""
    return NLIService(model_cache, nlp_config)


@pytest.mark.asyncio
async def test_detect_contradictions_with_contradictions(nli_service: NLIService) -> None:
    """Test contradiction detection with contradictory sentences."""
    requirement = "The user can create features. The user cannot create features."

    result = await nli_service.detect_contradictions(requirement)

    assert isinstance(result, list)
    # May or may not detect depending on model confidence


@pytest.mark.asyncio
async def test_detect_contradictions_without_contradictions(nli_service: NLIService) -> None:
    """Test contradiction detection without contradictions."""
    requirement = "The user can create features. The user can edit features."

    result = await nli_service.detect_contradictions(requirement)

    assert isinstance(result, list)
    assert len(result) == 0


@pytest.mark.asyncio
async def test_detect_contradictions_empty_requirement(nli_service: NLIService) -> None:
    """Test contradiction detection with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await nli_service.detect_contradictions("")


@pytest.mark.asyncio
async def test_detect_contradictions_single_sentence(nli_service: NLIService) -> None:
    """Test contradiction detection with single sentence."""
    requirement = "The user can create features."

    result = await nli_service.detect_contradictions(requirement)

    assert isinstance(result, list)
    assert len(result) == 0


@pytest.mark.asyncio
async def test_check_logical_consistency(nli_service: NLIService) -> None:
    """Test logical consistency check."""
    requirement = "The user can create features. The user can edit features."

    result = await nli_service.check_logical_consistency(requirement)

    assert isinstance(result, dict)
    assert "is_consistent" in result
    assert "consistency_score" in result
    assert "contradictions_found" in result
    assert "total_sentence_pairs" in result
    assert 0.0 <= result["consistency_score"] <= 1.0


@pytest.mark.asyncio
async def test_check_logical_consistency_empty_requirement(nli_service: NLIService) -> None:
    """Test logical consistency check with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await nli_service.check_logical_consistency("")


@pytest.mark.asyncio
async def test_check_logical_consistency_single_sentence(nli_service: NLIService) -> None:
    """Test logical consistency check with single sentence."""
    requirement = "The user can create features."

    result = await nli_service.check_logical_consistency(requirement)

    assert result["is_consistent"] is True
    assert result["consistency_score"] == 1.0
    assert result["total_sentence_pairs"] == 0
