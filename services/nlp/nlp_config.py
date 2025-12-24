"""NLP service configuration and settings."""

from typing import Optional

from pydantic import BaseModel, Field


class NLPConfig(BaseModel):
    """Configuration for NLP services."""

    # Model names and paths
    nli_model: str = Field(
        default="roberta-large-mnli",
        description="Model for Natural Language Inference"
    )
    srl_model_url: str = Field(
        default="https://storage.googleapis.com/allennlp-public-models/structured-prediction-srl-bert.2020.12.15.tar.gz",
        description="URL for Semantic Role Labeling model"
    )
    ner_model: str = Field(
        default="dslim/bert-base-multilingual-cased-ner",
        description="Model for Named Entity Recognition"
    )
    coref_model_url: str = Field(
        default="https://storage.googleapis.com/allennlp-public-models/coref-spanbert-large-2021.03.09.tar.gz",
        description="URL for Coreference Resolution model"
    )
    semantic_parser_model: str = Field(
        default="t5-base",
        description="Model for Semantic Parsing"
    )

    # Performance settings
    device: str = Field(
        default="cpu",
        description="Device to run models on (cpu or cuda)"
    )
    batch_size: int = Field(
        default=32,
        description="Batch size for processing"
    )
    max_sequence_length: int = Field(
        default=512,
        description="Maximum sequence length for models"
    )

    # Caching settings
    enable_model_cache: bool = Field(
        default=True,
        description="Enable model caching"
    )
    cache_dir: Optional[str] = Field(
        default=None,
        description="Directory for caching models"
    )
    cache_ttl_seconds: int = Field(
        default=3600,
        description="Cache TTL in seconds"
    )

    # Accuracy thresholds
    nli_confidence_threshold: float = Field(
        default=0.8,
        description="Confidence threshold for NLI predictions"
    )
    ner_confidence_threshold: float = Field(
        default=0.7,
        description="Confidence threshold for NER predictions"
    )

    class Config:
        """Pydantic configuration."""

        frozen = True
