"""Unit tests for MLFlow tracking service."""

import os
from unittest.mock import MagicMock, patch

import pytest

from services.llm.mlflow_tracking_service import MLFlowTrackingService


class TestMLFlowTrackingService:
    """Test MLFlow tracking service."""

    def test_initialization_with_tracking_uri(self) -> None:
        """Test service initialization with explicit tracking URI."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            
            service = MLFlowTrackingService(tracking_uri="http://test:5000")
            
            assert service.tracking_uri == "http://test:5000"
            assert service.enabled is True
            mock_mlflow.set_tracking_uri.assert_called_once_with("http://test:5000")

    def test_initialization_with_env_var(self) -> None:
        """Test service initialization with environment variable."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            with patch.dict(os.environ, {"MLFLOW_TRACKING_URI": "http://env:5000"}):
                service = MLFlowTrackingService()
                
                assert service.tracking_uri == "http://env:5000"
                assert service.enabled is True

    def test_initialization_failure_disables_tracking(self) -> None:
        """Test that initialization failure disables tracking."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.side_effect = Exception("Connection failed")
            
            service = MLFlowTrackingService()
            
            assert service.enabled is False

    def test_create_experiment_when_enabled(self) -> None:
        """Test experiment creation when MLFlow is enabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            mock_mlflow.get_experiment_by_name.return_value = None
            mock_mlflow.create_experiment.return_value = "exp-123"
            
            service = MLFlowTrackingService()
            experiment_id = service.create_experiment("test-experiment")
            
            assert experiment_id == "exp-123"
            mock_mlflow.create_experiment.assert_called_once_with("test-experiment")

    def test_create_experiment_when_disabled(self) -> None:
        """Test experiment creation when MLFlow is disabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.side_effect = Exception("Connection failed")
            
            service = MLFlowTrackingService()
            experiment_id = service.create_experiment("test-experiment")
            
            assert experiment_id is None

    def test_log_parameters_when_enabled(self) -> None:
        """Test logging parameters when MLFlow is enabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            
            service = MLFlowTrackingService()
            params = {"model": "gpt-4", "temperature": 0.7}
            service.log_parameters(params)
            
            mock_mlflow.log_params.assert_called_once_with(
                {"model": "gpt-4", "temperature": "0.7"}
            )

    def test_log_parameters_when_disabled(self) -> None:
        """Test logging parameters when MLFlow is disabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.side_effect = Exception("Connection failed")
            
            service = MLFlowTrackingService()
            params = {"model": "gpt-4", "temperature": 0.7}
            
            # Should not raise exception
            service.log_parameters(params)

    def test_log_metrics_when_enabled(self) -> None:
        """Test logging metrics when MLFlow is enabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            
            service = MLFlowTrackingService()
            metrics = {"accuracy": 0.95, "latency": 1.5}
            service.log_metrics(metrics)
            
            mock_mlflow.log_metrics.assert_called_once_with(metrics)

    def test_log_metrics_when_disabled(self) -> None:
        """Test logging metrics when MLFlow is disabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.side_effect = Exception("Connection failed")
            
            service = MLFlowTrackingService()
            metrics = {"accuracy": 0.95, "latency": 1.5}
            
            # Should not raise exception
            service.log_metrics(metrics)

    def test_log_artifact_text_when_enabled(self) -> None:
        """Test logging text artifact when MLFlow is enabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            
            service = MLFlowTrackingService()
            content = "Test content"
            
            with patch("tempfile.NamedTemporaryFile") as mock_temp:
                mock_file = MagicMock()
                mock_file.name = "/tmp/test.txt"
                mock_temp.return_value.__enter__.return_value = mock_file
                
                with patch("os.unlink") as mock_unlink:
                    service.log_artifact_text(content, "test.txt")
                    
                    mock_mlflow.log_artifact.assert_called_once()
                    mock_unlink.assert_called_once_with("/tmp/test.txt")

    def test_log_artifact_json_when_enabled(self) -> None:
        """Test logging JSON artifact when MLFlow is enabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            
            service = MLFlowTrackingService()
            data = {"key": "value"}
            
            with patch("tempfile.NamedTemporaryFile") as mock_temp:
                mock_file = MagicMock()
                mock_file.name = "/tmp/test.json"
                mock_temp.return_value.__enter__.return_value = mock_file
                
                with patch("os.unlink") as mock_unlink:
                    service.log_artifact_json(data, "test.json")
                    
                    mock_mlflow.log_artifact.assert_called_once()
                    mock_unlink.assert_called_once_with("/tmp/test.json")

    def test_track_generation_when_enabled(self) -> None:
        """Test tracking complete generation when MLFlow is enabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.return_value = []
            mock_run = MagicMock()
            mock_run.info.run_id = "run-123"
            mock_mlflow.start_run.return_value = mock_run
            
            service = MLFlowTrackingService()
            
            with patch("tempfile.NamedTemporaryFile") as mock_temp:
                mock_file = MagicMock()
                mock_file.name = "/tmp/test.txt"
                mock_temp.return_value.__enter__.return_value = mock_file
                
                with patch("os.unlink"):
                    service.track_generation(
                        prompt_version="v1.0",
                        requirement_domain="auth",
                        requirement_complexity="simple",
                        llm_model="gpt-4",
                        temperature=0.7,
                        max_tokens=2000,
                        ears_compliance_score=0.85,
                        specificity_score=0.75,
                        completeness_score=0.90,
                        semantic_coherence_score=0.80,
                        overall_quality_score=0.82,
                        generation_time_ms=1500.0,
                        token_count=500,
                        cost_usd=0.01,
                        refinement_iterations=0,
                        generated_story="Test story",
                        scores={"overall": 0.82},
                        prompt_template="Test template",
                    )
                    
                    # Verify MLFlow calls
                    mock_mlflow.start_run.assert_called_once()
                    mock_mlflow.log_params.assert_called_once()
                    mock_mlflow.log_metrics.assert_called_once()
                    mock_mlflow.end_run.assert_called_once()

    def test_track_generation_when_disabled(self) -> None:
        """Test tracking complete generation when MLFlow is disabled."""
        with patch("services.llm.mlflow_tracking_service.mlflow") as mock_mlflow:
            mock_mlflow.search_experiments.side_effect = Exception("Connection failed")
            
            service = MLFlowTrackingService()
            
            # Should not raise exception
            service.track_generation(
                prompt_version="v1.0",
                requirement_domain="auth",
                requirement_complexity="simple",
                llm_model="gpt-4",
                temperature=0.7,
                max_tokens=2000,
                ears_compliance_score=0.85,
                specificity_score=0.75,
                completeness_score=0.90,
                semantic_coherence_score=0.80,
                overall_quality_score=0.82,
                generation_time_ms=1500.0,
                token_count=500,
                cost_usd=0.01,
                refinement_iterations=0,
                generated_story="Test story",
                scores={"overall": 0.82},
                prompt_template="Test template",
            )
