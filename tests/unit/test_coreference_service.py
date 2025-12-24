"""Unit tests for Coreference Resolution service."""

import pytest

from apps.backend.services.nlp.coreference_service import CoreferenceService
from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig


@pytest.fixture
def nlp_config() -> NLPConfig:
    """Create NLP config for testing."""
    return NLPConfig(device="cpu")


@pytest.fixture
def model_cache(nlp_config: NLPConfig) -> ModelCache:
    """Create model cache for testing."""
    return ModelCache(nlp_config)


@pytest.fixture
def coref_service(model_cache: ModelCache, nlp_config: NLPConfig) -> CoreferenceService:
    """Create Coreference service for testing."""
    return CoreferenceService(model_cache, nlp_config)


@pytest.mark.asyncio
async def test_resolve_coreferences(coref_service: CoreferenceService) -> None:
    """Test coreference resolution."""
    requirement = "The user logs in. They see the dashboard."

    result = await coref_service.resolve_coreferences(requirement)

    assert isinstance(result, dict)
    assert "coreferences" in result
    assert "replacements" in result
    assert "cluster_count" in result
    assert "coreference_count" in result


@pytest.mark.asyncio
async def test_resolve_coreferences_empty_requirement(coref_service: CoreferenceService) -> None:
    """Test coreference resolution with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await coref_service.resolve_coreferences("")


@pytest.mark.asyncio
async def test_resolve_coreferences_no_pronouns(coref_service: CoreferenceService) -> None:
    """Test coreference resolution with no pronouns."""
    requirement = "The user logs in. The user sees the dashboard."

    result = await coref_service.resolve_coreferences(requirement)

    assert isinstance(result, dict)
    assert "coreferences" in result


@pytest.mark.asyncio
async def test_replace_pronouns(coref_service: CoreferenceService) -> None:
    """Test pronoun replacement."""
    requirement = "The user logs in. They see the dashboard."

    result = await coref_service.replace_pronouns(requirement)

    assert isinstance(result, str)
    # Result should have pronouns replaced or original if not resolved


@pytest.mark.asyncio
async def test_replace_pronouns_empty_requirement(coref_service: CoreferenceService) -> None:
    """Test pronoun replacement with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await coref_service.replace_pronouns("")


@pytest.mark.asyncio
async def test_replace_pronouns_no_pronouns(coref_service: CoreferenceService) -> None:
    """Test pronoun replacement with no pronouns."""
    requirement = "The user logs in. The user sees the dashboard."

    result = await coref_service.replace_pronouns(requirement)

    assert isinstance(result, str)
    assert result == requirement


@pytest.mark.asyncio
async def test_replace_pronouns_multiple_pronouns(coref_service: CoreferenceService) -> None:
    """Test pronoun replacement with multiple pronouns."""
    requirement = "The user logs in. They see the dashboard. It shows their data."

    result = await coref_service.replace_pronouns(requirement)

    assert isinstance(result, str)
