"""Unit tests for Advanced Quality Scorer."""

import pytest

from apps.backend.services.nlp.advanced_quality_scorer import AdvancedQualityScorer
from apps.backend.services.nlp.coreference_service import CoreferenceService
from apps.backend.services.nlp.model_cache import ModelCache
from apps.backend.services.nlp.ner_service import NERService
from apps.backend.services.nlp.nli_service import NLIService
from apps.backend.services.nlp.nlp_config import NLPConfig
from apps.backend.services.nlp.semantic_parser_service import SemanticParserService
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
def nli_service(model_cache: ModelCache, nlp_config: NLPConfig) -> NLIService:
    """Create NLI service for testing."""
    return NLIService(model_cache, nlp_config)


@pytest.fixture
def srl_service(model_cache: ModelCache, nlp_config: NLPConfig) -> SRLService:
    """Create SRL service for testing."""
    return SRLService(model_cache, nlp_config)


@pytest.fixture
def ner_service(model_cache: ModelCache, nlp_config: NLPConfig) -> NERService:
    """Create NER service for testing."""
    return NERService(model_cache, nlp_config)


@pytest.fixture
def coref_service(model_cache: ModelCache, nlp_config: NLPConfig) -> CoreferenceService:
    """Create Coreference service for testing."""
    return CoreferenceService(model_cache, nlp_config)


@pytest.fixture
def parser_service(model_cache: ModelCache, nlp_config: NLPConfig) -> SemanticParserService:
    """Create Semantic Parser service for testing."""
    return SemanticParserService(model_cache, nlp_config)


@pytest.fixture
def quality_scorer(
    model_cache: ModelCache,
    nlp_config: NLPConfig,
    nli_service: NLIService,
    srl_service: SRLService,
    ner_service: NERService,
    coref_service: CoreferenceService,
    parser_service: SemanticParserService
) -> AdvancedQualityScorer:
    """Create Advanced Quality Scorer for testing."""
    return AdvancedQualityScorer(
        model_cache,
        nlp_config,
        nli_service,
        srl_service,
        ner_service,
        coref_service,
        parser_service
    )


@pytest.mark.asyncio
async def test_score_requirement(quality_scorer: AdvancedQualityScorer) -> None:
    """Test requirement scoring."""
    requirement = "The user can create a feature."
    domain = "auth"

    result = await quality_scorer.score_requirement(requirement, domain)

    assert isinstance(result, dict)
    assert "requirement" in result
    assert "domain" in result
    assert "overall_score" in result
    assert "scores" in result
    assert "details" in result
    assert "is_high_quality" in result
    assert 0.0 <= result["overall_score"] <= 1.0


@pytest.mark.asyncio
async def test_score_requirement_empty_requirement(quality_scorer: AdvancedQualityScorer) -> None:
    """Test requirement scoring with empty requirement."""
    with pytest.raises(ValueError, match="Requirement text cannot be empty"):
        await quality_scorer.score_requirement("", "auth")


@pytest.mark.asyncio
async def test_score_requirement_empty_domain(quality_scorer: AdvancedQualityScorer) -> None:
    """Test requirement scoring with empty domain."""
    with pytest.raises(ValueError, match="Domain cannot be empty"):
        await quality_scorer.score_requirement("The user can create a feature.", "")


@pytest.mark.asyncio
async def test_score_requirement_all_scores_present(quality_scorer: AdvancedQualityScorer) -> None:
    """Test that all scores are present in result."""
    requirement = "The user can create a feature."
    domain = "auth"

    result = await quality_scorer.score_requirement(requirement, domain)

    scores = result["scores"]
    assert "logical_consistency" in scores
    assert "semantic_structure" in scores
    assert "entity_clarity" in scores
    assert "reference_clarity" in scores
    assert "semantic_completeness" in scores

    # All scores should be between 0 and 1
    for score in scores.values():
        assert 0.0 <= score <= 1.0


@pytest.mark.asyncio
async def test_score_requirement_details_present(quality_scorer: AdvancedQualityScorer) -> None:
    """Test that all details are present in result."""
    requirement = "The user can create a feature."
    domain = "auth"

    result = await quality_scorer.score_requirement(requirement, domain)

    details = result["details"]
    assert "logical_consistency" in details
    assert "semantic_structure" in details
    assert "entity_clarity" in details
    assert "reference_clarity" in details
    assert "semantic_completeness" in details


@pytest.mark.asyncio
async def test_score_requirement_high_quality(quality_scorer: AdvancedQualityScorer) -> None:
    """Test scoring of high-quality requirement."""
    requirement = "As a user, I want to create a feature so that I can organize my work."
    domain = "auth"

    result = await quality_scorer.score_requirement(requirement, domain)

    assert isinstance(result, dict)
    assert "is_high_quality" in result
    assert isinstance(result["is_high_quality"], bool)


@pytest.mark.asyncio
async def test_score_requirement_low_quality(quality_scorer: AdvancedQualityScorer) -> None:
    """Test scoring of low-quality requirement."""
    requirement = "stuff"
    domain = "auth"

    result = await quality_scorer.score_requirement(requirement, domain)

    assert isinstance(result, dict)
    assert "is_high_quality" in result
    assert isinstance(result["is_high_quality"], bool)
