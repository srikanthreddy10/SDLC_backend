"""Unit tests for SRL service."""

import pytest

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.nlp_config import NLPConfig
from apps.backend.services.nlp.srl_service import SRLService


@pytest.fixture
def nlp_config() -> NLPConfig:
    """Create NLP config for testing."""
    return NLPConfig(device="cpu")


@pytest.fixture
def model_cache(nlp_config: NLPConfig) -> ModelCache:
    """Create model cache for testing."""
    return ModelCache(nlp_config)


@pytest.fixture
def srl_service(model_cache: ModelCache, nlp_config: NLPConfig) -> SRLService:
    """Create SRL service for testing."""
    return SRLService(model_cache, nlp_config)


@pytest.mark.asyncio
async def test_extract_semantic_roles(srl_service: SRLService) -> None:
    """Test semantic role extraction."""
    requirement = "The user creates a feature."

    result = await srl_service.extract_semantic_roles(requirement)

    assert isinstance(result, list)
    # Result structure depends on model output


@pytest.mark.asyncio
async def test_extract_semantic_roles_empty_requirement(srl_service: SRLService) -> None:
    """Test semantic role extraction with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await srl_service.extract_semantic_roles("")


@pytest.mark.asyncio
async def test_extract_semantic_roles_multiple_verbs(srl_service: SRLService) -> None:
    """Test semantic role extraction with multiple verbs."""
    requirement = "The user creates a feature and edits the configuration."

    result = await srl_service.extract_semantic_roles(requirement)

    assert isinstance(result, list)
    # Should extract roles for both verbs


@pytest.mark.asyncio
async def test_extract_action_structure(srl_service: SRLService) -> None:
    """Test action structure extraction."""
    requirement = "The user creates a feature."

    result = await srl_service.extract_action_structure(requirement)

    assert isinstance(result, dict)
    assert "requirement" in result
    assert "action_count" in result
    assert "actions" in result
    assert "primary_action" in result
    assert result["requirement"] == requirement


@pytest.mark.asyncio
async def test_extract_action_structure_empty_requirement(srl_service: SRLService) -> None:
    """Test action structure extraction with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await srl_service.extract_action_structure("")


@pytest.mark.asyncio
async def test_extract_action_structure_no_verbs(srl_service: SRLService) -> None:
    """Test action structure extraction with no verbs."""
    requirement = "Feature creation."

    result = await srl_service.extract_action_structure(requirement)

    assert isinstance(result, dict)
    assert "action_count" in result
    assert "actions" in result
