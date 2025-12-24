"""MLFlow tracking service for prompt performance monitoring.

Single Responsibility: Track LLM generation metrics and artifacts in MLFlow.
"""

import json
import os
import tempfile
from datetime import datetime
from typing import Any, Dict, Optional

import mlflow
from mlflow.exceptions import MlflowException

from log_config import get_logger

logger = get_logger(__name__)


class MLFlowTrackingService:
    """Service for tracking LLM generation performance in MLFlow.
    
    Single Responsibility: Log parameters, metrics, and artifacts to MLFlow
    for prompt version comparison and optimization.
    """

    def __init__(self, tracking_uri: Optional[str] = None) -> None:
        """Initialize MLFlow tracking service.

        Args:
            tracking_uri: MLFlow tracking URI (defaults to MLFLOW_TRACKING_URI env var)
        """
        self.tracking_uri = tracking_uri or os.getenv(
            "MLFLOW_TRACKING_URI", "http://localhost:5000"
        )
        self.enabled = self._initialize_mlflow()

    def _initialize_mlflow(self) -> bool:
        """Initialize MLFlow connection.

        Returns:
            True if MLFlow is available, False otherwise
        """
        try:
            mlflow.set_tracking_uri(self.tracking_uri)
            # Test connection by listing experiments
            mlflow.search_experiments()
            logger.info(
                "MLFlow tracking initialized successfully",
                extra={"context": {"tracking_uri": self.tracking_uri}},
            )
            return True
        except Exception as e:
            logger.warning(
                "MLFlow tracking unavailable - will log locally only",
                extra={"context": {"error": str(e), "tracking_uri": self.tracking_uri}},
            )
            return False

    def create_experiment(self, experiment_name: str) -> Optional[str]:
        """Create or get MLFlow experiment.

        Args:
            experiment_name: Name of the experiment (e.g., "prompt-v1.0")

        Returns:
            Experiment ID if successful, None otherwise
        """
        if not self.enabled:
            return None

        try:
            experiment = mlflow.get_experiment_by_name(experiment_name)
            if experiment:
                return experiment.experiment_id

            experiment_id = mlflow.create_experiment(experiment_name)
            logger.info(
                "Created MLFlow experiment",
                extra={"context": {"experiment_name": experiment_name, "experiment_id": experiment_id}},
            )
            return experiment_id
        except MlflowException as e:
            logger.error(
                "Failed to create MLFlow experiment",
                extra={"context": {"error": str(e), "experiment_name": experiment_name}},
            )
            return None

    def start_run(
        self,
        run_name: str,
        experiment_name: Optional[str] = None,
    ) -> Optional[Any]:
        """Start MLFlow run.

        Args:
            run_name: Name of the run (e.g., "generation-2024-01-15-10-30-00")
            experiment_name: Optional experiment name to use

        Returns:
            MLFlow run object if successful, None otherwise
        """
        if not self.enabled:
            return None

        try:
            if experiment_name:
                experiment_id = self.create_experiment(experiment_name)
                if experiment_id:
                    mlflow.set_experiment(experiment_name=experiment_name)

            run = mlflow.start_run(run_name=run_name)
            logger.info(
                "Started MLFlow run",
                extra={"context": {"run_name": run_name, "run_id": run.info.run_id}},
            )
            return run
        except Exception as e:
            logger.error(
                "Failed to start MLFlow run",
                extra={"context": {"error": str(e), "run_name": run_name}},
            )
            return None

    def log_parameters(self, params: Dict[str, Any]) -> None:
        """Log parameters to MLFlow.

        Args:
            params: Dictionary of parameters to log
        """
        if not self.enabled:
            logger.debug("MLFlow disabled - logging parameters locally", extra={"context": params})
            return

        try:
            # MLFlow requires string values for parameters
            string_params = {k: str(v) for k, v in params.items()}
            mlflow.log_params(string_params)
            logger.debug("Logged parameters to MLFlow", extra={"context": params})
        except Exception as e:
            logger.error(
                "Failed to log parameters to MLFlow",
                extra={"context": {"error": str(e), "params": params}},
            )

    def log_metrics(self, metrics: Dict[str, float]) -> None:
        """Log metrics to MLFlow.

        Args:
            metrics: Dictionary of metrics to log (must be numeric)
        """
        if not self.enabled:
            logger.debug("MLFlow disabled - logging metrics locally", extra={"context": metrics})
            return

        try:
            mlflow.log_metrics(metrics)
            logger.debug("Logged metrics to MLFlow", extra={"context": metrics})
        except Exception as e:
            logger.error(
                "Failed to log metrics to MLFlow",
                extra={"context": {"error": str(e), "metrics": metrics}},
            )

    def log_artifact_text(self, content: str, filename: str) -> None:
        """Log text artifact to MLFlow.

        Args:
            content: Text content to log
            filename: Name of the artifact file
        """
        if not self.enabled:
            logger.debug(
                "MLFlow disabled - logging artifact locally",
                extra={"context": {"filename": filename, "content_length": len(content)}},
            )
            return

        try:
            # Create temporary file
            with tempfile.NamedTemporaryFile(mode="w", suffix=f"_{filename}", delete=False) as f:
                f.write(content)
                temp_path = f.name

            # Log artifact
            mlflow.log_artifact(temp_path, artifact_path="")

            # Clean up
            os.unlink(temp_path)

            logger.debug(
                "Logged text artifact to MLFlow",
                extra={"context": {"filename": filename, "content_length": len(content)}},
            )
        except Exception as e:
            logger.error(
                "Failed to log text artifact to MLFlow",
                extra={"context": {"error": str(e), "filename": filename}},
            )

    def log_artifact_json(self, data: Dict[str, Any], filename: str) -> None:
        """Log JSON artifact to MLFlow.

        Args:
            data: Dictionary to log as JSON
            filename: Name of the artifact file
        """
        if not self.enabled:
            logger.debug(
                "MLFlow disabled - logging JSON artifact locally",
                extra={"context": {"filename": filename, "data": data}},
            )
            return

        try:
            # Create temporary file
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=f"_{filename}", delete=False
            ) as f:
                json.dump(data, f, indent=2)
                temp_path = f.name

            # Log artifact
            mlflow.log_artifact(temp_path, artifact_path="")

            # Clean up
            os.unlink(temp_path)

            logger.debug(
                "Logged JSON artifact to MLFlow",
                extra={"context": {"filename": filename}},
            )
        except Exception as e:
            logger.error(
                "Failed to log JSON artifact to MLFlow",
                extra={"context": {"error": str(e), "filename": filename}},
            )

    def end_run(self) -> None:
        """End current MLFlow run."""
        if not self.enabled:
            return

        try:
            mlflow.end_run()
            logger.debug("Ended MLFlow run")
        except Exception as e:
            logger.error(
                "Failed to end MLFlow run",
                extra={"context": {"error": str(e)}},
            )

    def track_generation(
        self,
        prompt_version: str,
        requirement_domain: str,
        requirement_complexity: str,
        llm_model: str,
        temperature: float,
        max_tokens: int,
        ears_compliance_score: float,
        specificity_score: float,
        completeness_score: float,
        semantic_coherence_score: float,
        overall_quality_score: float,
        generation_time_ms: float,
        token_count: int,
        cost_usd: float,
        refinement_iterations: int,
        generated_story: str,
        scores: Dict[str, Any],
        prompt_template: str,
    ) -> None:
        """Track complete generation workflow in MLFlow.

        Args:
            prompt_version: Version of the prompt used
            requirement_domain: Domain of the requirement
            requirement_complexity: Complexity level
            llm_model: LLM model used
            temperature: Temperature parameter
            max_tokens: Max tokens parameter
            ears_compliance_score: EARS compliance score
            specificity_score: Specificity score
            completeness_score: Completeness score
            semantic_coherence_score: Semantic coherence score
            overall_quality_score: Overall quality score
            generation_time_ms: Generation time in milliseconds
            token_count: Total tokens used
            cost_usd: Cost in USD
            refinement_iterations: Number of refinement iterations
            generated_story: Generated user story text
            scores: Complete scores dictionary
            prompt_template: Prompt template used
        """
        if not self.enabled:
            logger.info(
                "MLFlow disabled - logging generation locally",
                extra={
                    "context": {
                        "prompt_version": prompt_version,
                        "overall_quality_score": overall_quality_score,
                        "generation_time_ms": generation_time_ms,
                    }
                },
            )
            return

        timestamp = datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
        run_name = f"generation-{timestamp}"
        experiment_name = f"prompt-{prompt_version}"

        try:
            # Start run
            run = self.start_run(run_name=run_name, experiment_name=experiment_name)
            if not run:
                return

            # Log parameters
            self.log_parameters(
                {
                    "prompt_version": prompt_version,
                    "requirement_domain": requirement_domain,
                    "requirement_complexity": requirement_complexity,
                    "llm_model": llm_model,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
            )

            # Log metrics
            self.log_metrics(
                {
                    "ears_compliance_score": ears_compliance_score,
                    "specificity_score": specificity_score,
                    "completeness_score": completeness_score,
                    "semantic_coherence_score": semantic_coherence_score,
                    "overall_quality_score": overall_quality_score,
                    "generation_time_ms": generation_time_ms,
                    "token_count": float(token_count),
                    "cost_usd": cost_usd,
                    "refinement_iterations": float(refinement_iterations),
                }
            )

            # Log artifacts
            self.log_artifact_text(generated_story, "generated_story.txt")
            self.log_artifact_json(scores, "scores.json")
            self.log_artifact_text(prompt_template, "prompt_template.txt")

            # End run
            self.end_run()

            logger.info(
                "Successfully tracked generation in MLFlow",
                extra={
                    "context": {
                        "run_name": run_name,
                        "experiment_name": experiment_name,
                        "overall_quality_score": overall_quality_score,
                    }
                },
            )

        except Exception as e:
            logger.error(
                "Failed to track generation in MLFlow",
                extra={
                    "context": {
                        "error": str(e),
                        "prompt_version": prompt_version,
                    }
                },
            )
            # Don't raise - tracking failure shouldn't break generation


    def log_refinement(
        self,
        story_id: str,
        original_scores: Dict[str, float],
        refined_scores: Dict[str, float],
        user_comment: str,
        parsed_instructions: Dict[str, Any],
        token_count: int,
        cost_usd: float,
        generation_time_ms: int,
        refinement_iteration: int,
    ) -> None:
        """Log refinement interaction to MLFlow.

        Args:
            story_id: User story ID
            original_scores: Original quality scores
            refined_scores: Refined quality scores
            user_comment: User's refinement comment
            parsed_instructions: Parsed refinement instructions
            token_count: Tokens used for refinement
            cost_usd: Cost of refinement in USD
            generation_time_ms: Refinement generation time in milliseconds
            refinement_iteration: Current refinement iteration (1-3)
        """
        if not self.enabled:
            logger.info(
                "MLFlow disabled - logging refinement locally",
                extra={
                    "context": {
                        "story_id": story_id,
                        "refinement_iteration": refinement_iteration,
                        "score_improvement": refined_scores.get("overall_quality_score", 0)
                        - original_scores.get("overall_quality_score", 0),
                    }
                },
            )
            return

        timestamp = datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
        run_name = f"refinement-{story_id[:8]}-{timestamp}"
        experiment_name = "refinement-tracking"

        try:
            # Start run
            run = self.start_run(run_name=run_name, experiment_name=experiment_name)
            if not run:
                return

            # Log parameters
            self.log_parameters(
                {
                    "story_id": story_id,
                    "refinement_iteration": refinement_iteration,
                    "user_comment": user_comment[:200],  # Truncate for MLFlow
                    "detected_patterns": ",".join(parsed_instructions.get("detected_patterns", [])),
                    "add_specifics": str(parsed_instructions.get("add_specifics", False)),
                    "add_scenarios": str(parsed_instructions.get("add_scenarios", False)),
                    "clarify": str(parsed_instructions.get("clarify", False)),
                    "make_concise": str(parsed_instructions.get("make_concise", False)),
                    "add_detail": str(parsed_instructions.get("add_detail", False)),
                }
            )

            # Calculate improvements
            score_improvements = {
                f"improvement_{key}": refined_scores.get(key, 0) - original_scores.get(key, 0)
                for key in [
                    "ears_compliance_score",
                    "semantic_coherence_score",
                    "specificity_score",
                    "completeness_score",
                    "overall_quality_score",
                ]
            }

            # Log metrics
            self.log_metrics(
                {
                    # Original scores
                    "original_ears": original_scores.get("ears_compliance_score", 0),
                    "original_coherence": original_scores.get("semantic_coherence_score", 0),
                    "original_specificity": original_scores.get("specificity_score", 0),
                    "original_completeness": original_scores.get("completeness_score", 0),
                    "original_overall": original_scores.get("overall_quality_score", 0),
                    # Refined scores
                    "refined_ears": refined_scores.get("ears_compliance_score", 0),
                    "refined_coherence": refined_scores.get("semantic_coherence_score", 0),
                    "refined_specificity": refined_scores.get("specificity_score", 0),
                    "refined_completeness": refined_scores.get("completeness_score", 0),
                    "refined_overall": refined_scores.get("overall_quality_score", 0),
                    # Improvements
                    **score_improvements,
                    # Performance metrics
                    "generation_time_ms": float(generation_time_ms),
                    "token_count": float(token_count),
                    "cost_usd": cost_usd,
                    "refinement_iteration": float(refinement_iteration),
                }
            )

            # Log artifacts
            self.log_artifact_json(
                {
                    "story_id": story_id,
                    "user_comment": user_comment,
                    "parsed_instructions": parsed_instructions,
                    "original_scores": original_scores,
                    "refined_scores": refined_scores,
                    "score_improvements": score_improvements,
                },
                "refinement_details.json",
            )

            # End run
            self.end_run()

            logger.info(
                "Successfully tracked refinement in MLFlow",
                extra={
                    "context": {
                        "run_name": run_name,
                        "story_id": story_id,
                        "refinement_iteration": refinement_iteration,
                        "score_improvement": score_improvements.get("improvement_overall_quality_score", 0),
                    }
                },
            )

        except Exception as e:
            logger.error(
                "Failed to track refinement in MLFlow",
                extra={
                    "context": {
                        "error": str(e),
                        "story_id": story_id,
                    }
                },
            )
            # Don't raise - tracking failure shouldn't break refinement
