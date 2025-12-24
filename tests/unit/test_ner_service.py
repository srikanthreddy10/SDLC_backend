"""Unit tests for NER service."""

import pytest

from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.ner_service import NERService
from apps.backend.services.nlp.nlp_config import NLPConfig


@pytest.fixture
def nlp_config() -> NLPConfig:
    """Create NLP config for testing."""
    return NLPConfig(device="cpu", ner_confidence_threshold=0.7)


@pytest.fixture
def model_cache(nlp_config: NLPConfig) -> ModelCache:
    """Create model cache for testing."""
    return ModelCache(nlp_config)


@pytest.fixture
def ner_service(model_cache: ModelCache, nlp_config: NLPConfig) -> NERService:
    """Create NER service for testing."""
    return NERService(model_cache, nlp_config)


@pytest.mark.asyncio
async def test_extract_entities(ner_service: NERService) -> None:
    """Test entity extraction."""
    requirement = "The user logs into the system."

    result = await ner_service.extract_entities(requirement)

    assert isinstance(result, dict)
    assert "systems" in result
    assert "users" in result
    assert "actions" in result
    assert "data" in result
    assert "constraints" in result
    assert "other" in result


@pytest.mark.asyncio
async def test_extract_entities_empty_requirement(ner_service: NERService) -> None:
    """Test entity extraction with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await ner_service.extract_entities("")


@pytest.mark.asyncio
async def test_extract_entities_with_organizations(ner_service: NERService) -> None:
    """Test entity extraction with organization names."""
    requirement = "The GitHub user can authenticate."

    result = await ner_service.extract_entities(requirement)

    assert isinstance(result, dict)
    # GitHub should be recognized as organization/system


@pytest.mark.asyncio
async def test_extract_domain_concepts(ner_service: NERService) -> None:
    """Test domain concept extraction."""
    requirement = "The user logs into the system."
    domain = "auth"

    result = await ner_service.extract_domain_concepts(requirement, domain)

    assert isinstance(result, dict)
    assert "domain" in result
    assert "requirement" in result
    assert "entities" in result
    assert "domain_concepts" in result
    assert "concept_count" in result
    assert result["domain"] == domain


@pytest.mark.asyncio
async def test_extract_domain_concepts_empty_requirement(ner_service: NERService) -> None:
    """Test domain concept extraction with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await ner_service.extract_domain_concepts("", "auth")


@pytest.mark.asyncio
async def test_extract_domain_concepts_empty_domain(ner_service: NERService) -> None:
    """Test domain concept extraction with empty domain."""
    with pytest.raises(ValueError, match="Domain cannot be empty"):
        await ner_service.extract_domain_concepts("The user logs in.", "")


@pytest.mark.asyncio
async def test_extract_domain_concepts_auth_domain(ner_service: NERService) -> None:
    """Test domain concept extraction for auth domain."""
    requirement = "User can login with permission."
    domain = "auth"

    result = await ner_service.extract_domain_concepts(requirement, domain)

    assert result["domain"] == "auth"
    assert isinstance(result["domain_concepts"], list)


@pytest.mark.asyncio
async def test_extract_domain_concepts_payment_domain(ner_service: NERService) -> None:
    """Test domain concept extraction for payment domain."""
    requirement = "User can process payment transaction."
    domain = "payment"

    result = await ner_service.extract_domain_concepts(requirement, domain)

    assert result["domain"] == "payment"
    assert isinstance(result["domain_concepts"], list)
